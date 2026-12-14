"""Unit tests for the VolunteerMatchingService and Haversine geospatial calculations."""
import math
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.assignment import IncidentAssignment
from app.models.enums import AssignmentStatus, IncidentSeverity, IncidentStatus, IncidentType, UserRole
from app.models.incident import Incident
from app.models.user import User
from app.models.volunteer import Volunteer
from app.services.volunteer_matching_service import (
    VolunteerMatchingService,
    haversine_distance,
)


@pytest.fixture
def db_session():
    """Database session fixture with automatic cleanup of test data."""
    session = SessionLocal()
    created_user_ids = []
    created_incident_ids = []

    try:
        yield session
    finally:
        # Clean up any records created during the test
        if created_incident_ids:
            session.query(Incident).filter(Incident.id.in_(created_incident_ids)).delete(synchronize_session=False)
        if created_user_ids:
            session.query(User).filter(User.id.in_(created_user_ids)).delete(synchronize_session=False)
        session.commit()
        session.close()


def make_user(session: Session, role=UserRole.VOLUNTEER, is_active=True) -> User:
    hex_str = uuid.uuid4().hex[:8]
    random_digits = f"{uuid.uuid4().int % 1000000000:09d}"
    user = User(
        id=uuid.uuid4(),
        email=f"user_{uuid.uuid4().hex[:10]}@matchingtest.org",
        full_name=f"User {hex_str}",
        phone_number=f"+918{random_digits}",
        role=role,
        is_active=is_active,
    )
    session.add(user)
    session.flush()
    return user


def test_haversine_distance_accuracy():
    """Verify Haversine formula against known real-world benchmark coordinates."""
    # Connaught Place (28.6304, 77.2177) to India Gate (28.6129, 77.2295) in New Delhi
    cp_lat, cp_lon = 28.6304, 77.2177
    ig_lat, ig_lon = 28.6129, 77.2295

    dist = haversine_distance(cp_lat, cp_lon, ig_lat, ig_lon)
    # Ground truth is ~2.25 km
    assert 2.1 < dist < 2.4

    # Identical coordinates must yield 0.0
    assert haversine_distance(cp_lat, cp_lon, cp_lat, cp_lon) == 0.0


def test_haversine_safe_clamping_no_domain_error():
    """Verify safe clamping handles edge cases without raising ValueError."""
    # Antipodal points
    dist = haversine_distance(90.0, 0.0, -90.0, 0.0)
    assert math.isclose(dist, 20015.08, rel_tol=0.01)


def test_nearest_five_volunteers_selection(db_session: Session):
    """Verify the core requirement: selecting only the nearest 5 volunteers when demand is 5."""
    # Bengaluru coordinates (12.9716, 77.5946)
    inc_lat = 12.9716
    inc_lon = 77.5946

    incident = Incident(
        id=uuid.uuid4(),
        title="High Medical Emergency BLR",
        description="Patient experiencing cardiac arrest",
        incident_type=IncidentType.MEDICAL_EMERGENCY,
        severity=IncidentSeverity.HIGH,
        operational_priority=IncidentSeverity.HIGH,
        status=IncidentStatus.PENDING,
        latitude=Decimal(str(inc_lat)),
        longitude=Decimal(str(inc_lon)),
    )
    db_session.add(incident)
    db_session.commit()

    # Create 8 on-duty volunteers placed at strictly increasing distances:
    # i * 0.01 degrees lat is approx 1.11 km, 2.22 km, 3.33 km, ...
    volunteers = []
    created_users = []
    for i in range(1, 9):
        user = make_user(db_session)
        created_users.append(user)

        vol = Volunteer(
            id=uuid.uuid4(),
            user_id=user.id,
            is_available=True,
            current_latitude=Decimal(str(inc_lat + (i * 0.01))),
            current_longitude=Decimal(str(inc_lon)),
            updated_at=datetime.now(timezone.utc),
        )
        db_session.add(vol)
        volunteers.append(vol)

    db_session.commit()

    try:
        # Run matching for 5 volunteers
        result = VolunteerMatchingService.find_nearest_volunteers(
            db=db_session,
            incident=incident,
            target_count=5,
        )

        assert result.status == VolunteerMatchingService.STATUS_SUCCESS
        assert result.matched_count == 5
        assert len(result.candidates) == 5

        # Verify the selected 5 are exactly the closest 5 in ascending order
        selected_ids = [c.volunteer_id for c in result.candidates]
        expected_ids = [v.id for v in volunteers[:5]]
        assert selected_ids == expected_ids

        # Volunteers 6, 7, 8 must NOT be selected
        for unselected_vol in volunteers[5:]:
            assert unselected_vol.id not in selected_ids

        # Verify distance is strictly monotonic
        distances = [c.distance_km for c in result.candidates]
        assert distances == sorted(distances)

        # Verify strict privacy: telemetry does not leak phone number or full name
        for anon in result.metadata["anonymized_candidates"]:
            assert "phone_number" not in anon
            assert "full_name" not in anon
            assert "latitude" not in anon
    finally:
        db_session.delete(incident)
        for v in volunteers:
            db_session.delete(v)
        for u in created_users:
            db_session.delete(u)
        db_session.commit()


def test_volunteer_eligibility_filtering(db_session: Session):
    """Verify volunteers who are off-duty, have stale locations, or active assignments are excluded."""
    inc_lat = 12.9716
    inc_lon = 77.5946

    incident = Incident(
        id=uuid.uuid4(),
        title="Accident BLR",
        incident_type=IncidentType.ROAD_ACCIDENT,
        severity=IncidentSeverity.MEDIUM,
        operational_priority=IncidentSeverity.MEDIUM,
        status=IncidentStatus.PENDING,
        latitude=Decimal(str(inc_lat)),
        longitude=Decimal(str(inc_lon)),
    )
    db_session.add(incident)
    db_session.commit()

    now = datetime.now(timezone.utc)
    users_to_clean = []
    vols_to_clean = []

    # 1. Off-duty volunteer (is_available = False)
    u_off = make_user(db_session)
    users_to_clean.append(u_off)
    v_off = Volunteer(id=uuid.uuid4(), user_id=u_off.id, is_available=False, current_latitude=Decimal(str(inc_lat + 0.01)), current_longitude=Decimal(str(inc_lon)))
    db_session.add(v_off)
    vols_to_clean.append(v_off)

    # 2. Stale volunteer (updated 48 hours ago)
    u_stale = make_user(db_session)
    users_to_clean.append(u_stale)
    v_stale = Volunteer(id=uuid.uuid4(), user_id=u_stale.id, is_available=True, current_latitude=Decimal(str(inc_lat + 0.01)), current_longitude=Decimal(str(inc_lon)), updated_at=now - timedelta(hours=48))
    db_session.add(v_stale)
    vols_to_clean.append(v_stale)

    # 3. Busy volunteer (already has ACCEPTED active assignment)
    u_busy = make_user(db_session)
    users_to_clean.append(u_busy)
    v_busy = Volunteer(id=uuid.uuid4(), user_id=u_busy.id, is_available=True, current_latitude=Decimal(str(inc_lat + 0.01)), current_longitude=Decimal(str(inc_lon)))
    db_session.add(v_busy)
    db_session.flush()
    vols_to_clean.append(v_busy)
    busy_assign = IncidentAssignment(id=uuid.uuid4(), incident_id=incident.id, volunteer_id=v_busy.id, status=AssignmentStatus.ACCEPTED)
    db_session.add(busy_assign)

    # 4. Valid available volunteer
    u_valid = make_user(db_session)
    users_to_clean.append(u_valid)
    v_valid = Volunteer(id=uuid.uuid4(), user_id=u_valid.id, is_available=True, current_latitude=Decimal(str(inc_lat + 0.01)), current_longitude=Decimal(str(inc_lon)), updated_at=now)
    db_session.add(v_valid)
    vols_to_clean.append(v_valid)

    db_session.commit()

    try:
        result = VolunteerMatchingService.find_nearest_volunteers(
            db=db_session,
            incident=incident,
            target_count=5,
        )

        assert result.status == VolunteerMatchingService.STATUS_SUCCESS
        assert result.matched_count == 1
        assert result.candidates[0].volunteer_id == v_valid.id
    finally:
        db_session.delete(busy_assign)
        db_session.delete(incident)
        for v in vols_to_clean:
            db_session.delete(v)
        for u in users_to_clean:
            db_session.delete(u)
        db_session.commit()


def test_reporter_excluded_from_own_incident(db_session: Session):
    """Verify a volunteer cannot be dispatched to an incident they personally reported."""
    inc_lat = 12.9716
    inc_lon = 77.5946

    reporter = make_user(db_session)

    incident = Incident(
        id=uuid.uuid4(),
        title="Reporter Incident BLR",
        incident_type=IncidentType.MEDICAL_EMERGENCY,
        severity=IncidentSeverity.HIGH,
        operational_priority=IncidentSeverity.HIGH,
        status=IncidentStatus.PENDING,
        latitude=Decimal(str(inc_lat)),
        longitude=Decimal(str(inc_lon)),
        reporter_id=reporter.id,
    )
    db_session.add(incident)

    rep_vol = Volunteer(
        id=uuid.uuid4(),
        user_id=reporter.id,
        is_available=True,
        current_latitude=Decimal(str(inc_lat)),
        current_longitude=Decimal(str(inc_lon)),
    )
    db_session.add(rep_vol)
    db_session.commit()

    try:
        result = VolunteerMatchingService.find_nearest_volunteers(
            db=db_session,
            incident=incident,
            target_count=5,
        )

        # Reporter is excluded; since no other volunteer exists in BLR, returns NO_VOLUNTEERS_IN_RADIUS
        assert result.status == VolunteerMatchingService.STATUS_NO_VOLUNTEERS_IN_RADIUS
        assert result.matched_count == 0
    finally:
        db_session.delete(incident)
        db_session.delete(rep_vol)
        db_session.delete(reporter)
        db_session.commit()


def test_fallback_extended_radius_used_when_default_empty(db_session: Session):
    """Verify system falls back to extended search radius (30km) if default (15km) has no volunteers."""
    inc_lat = 12.9716
    inc_lon = 77.5946

    incident = Incident(
        id=uuid.uuid4(),
        title="Suburban Incident BLR",
        incident_type=IncidentType.FIRE,
        severity=IncidentSeverity.HIGH,
        operational_priority=IncidentSeverity.HIGH,
        status=IncidentStatus.PENDING,
        latitude=Decimal(str(inc_lat)),
        longitude=Decimal(str(inc_lon)),
    )
    db_session.add(incident)
    db_session.flush()

    # Place volunteer 22 km away (~0.2 degrees lat)
    user = make_user(db_session)
    vol = Volunteer(
        id=uuid.uuid4(),
        user_id=user.id,
        is_available=True,
        current_latitude=Decimal(str(inc_lat + 0.2)),
        current_longitude=Decimal(str(inc_lon)),
    )
    db_session.add(vol)
    db_session.commit()

    try:
        result = VolunteerMatchingService.find_nearest_volunteers(
            db=db_session,
            incident=incident,
            target_count=5,
        )

        assert result.status == VolunteerMatchingService.STATUS_SUCCESS
        assert result.fallback_extended_radius_used is True
        assert result.search_radius_km == 30.0
        assert result.matched_count == 1
        assert result.candidates[0].volunteer_id == vol.id
    finally:
        db_session.delete(incident)
        db_session.delete(vol)
        db_session.delete(user)
        db_session.commit()


def test_non_broadcasting_policy_when_outside_extended_radius(db_session: Session):
    """Verify that if volunteers are only found beyond extended radius, no broadcast occurs."""
    inc_lat = 12.9716
    inc_lon = 77.5946

    incident = Incident(
        id=uuid.uuid4(),
        title="Remote Incident BLR",
        incident_type=IncidentType.OTHER,
        severity=IncidentSeverity.LOW,
        operational_priority=IncidentSeverity.LOW,
        status=IncidentStatus.PENDING,
        latitude=Decimal(str(inc_lat)),
        longitude=Decimal(str(inc_lon)),
    )
    db_session.add(incident)
    db_session.flush()

    # Place volunteer 60 km away (~0.55 deg)
    user = make_user(db_session)
    vol = Volunteer(
        id=uuid.uuid4(),
        user_id=user.id,
        is_available=True,
        current_latitude=Decimal(str(inc_lat + 0.55)),
        current_longitude=Decimal(str(inc_lon)),
    )
    db_session.add(vol)
    db_session.commit()

    try:
        result = VolunteerMatchingService.find_nearest_volunteers(
            db=db_session,
            incident=incident,
            target_count=5,
        )

        assert result.status == VolunteerMatchingService.STATUS_NO_VOLUNTEERS_IN_RADIUS
        assert result.matched_count == 0
        assert len(result.candidates) == 0
    finally:
        db_session.delete(incident)
        db_session.delete(vol)
        db_session.delete(user)
        db_session.commit()
