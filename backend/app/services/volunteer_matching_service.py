"""Geospatial Volunteer Matching Service for SWAYAM.

Calculates Haversine distances, filters eligible on-duty volunteers, enforces freshness,
executes deterministic nearest-N matching with fallback radii, and prepares dispatch notifications.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.assignment import IncidentAssignment
from app.models.enums import AssignmentStatus
from app.models.incident import Incident
from app.models.user import User
from app.models.volunteer import Volunteer


# WGS-84 mean radius in kilometers
EARTH_RADIUS_KM = 6371.0088


def haversine_distance(
    lat1: float | Decimal,
    lon1: float | Decimal,
    lat2: float | Decimal,
    lon2: float | Decimal,
) -> float:
    """Calculate the great-circle distance between two points in kilometers.

    Uses the exact Haversine formula with safe argument clamping to avoid domain errors.
    """
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    delta_phi = math.radians(float(lat2) - float(lat1))
    delta_lambda = math.radians(float(lon2) - float(lon1))

    # Haversine formula
    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    # Safe clamp to [0.0, 1.0] for floating point precision safety
    a_clamped = min(1.0, max(0.0, a))
    c = 2.0 * math.asin(math.sqrt(a_clamped))

    return EARTH_RADIUS_KM * c


@dataclass(frozen=True)
class CandidateMatch:
    """Selected volunteer responder with calculated geospatial metrics."""

    volunteer_id: uuid.UUID
    user_id: uuid.UUID
    distance_km: float
    rank: int


@dataclass(frozen=True)
class MatchingResult:
    """Comprehensive matching outcome for dispatching and audit logging."""

    status: str  # "SUCCESS", "NO_VOLUNTEERS_IN_RADIUS", "NO_GEO_ELIGIBLE_VOLUNTEERS", "DISABLED"
    demanded_count: int
    matched_count: int
    search_radius_km: float
    fallback_extended_radius_used: bool
    candidates: list[CandidateMatch] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class VolunteerMatchingService:
    """Geospatial matching engine for emergency volunteer response."""

    STATUS_SUCCESS = "SUCCESS"
    STATUS_NO_VOLUNTEERS_IN_RADIUS = "NO_VOLUNTEERS_IN_RADIUS"
    STATUS_NO_GEO_ELIGIBLE = "NO_GEO_ELIGIBLE_VOLUNTEERS"
    STATUS_DISABLED = "DISABLED"

    @classmethod
    def find_nearest_volunteers(
        cls,
        db: Session,
        incident: Incident,
        target_count: int,
        excluded_volunteer_ids: set[uuid.UUID] | Sequence[uuid.UUID] | None = None,
    ) -> MatchingResult:
        """Find the nearest eligible, on-duty volunteers for an emergency incident.

        Adheres strictly to the non-broadcasting fallback escalation policy:
        If no volunteers are found within default or extended search radius,
        the incident is marked with an audit status and alerts dispatchers,
        NEVER silently mass broadcasting to all volunteers.
        """
        if not getattr(settings, "VOLUNTEER_MATCHING_ENABLED", True):
            return MatchingResult(
                status=cls.STATUS_DISABLED,
                demanded_count=target_count,
                matched_count=0,
                search_radius_km=0.0,
                fallback_extended_radius_used=False,
                candidates=[],
                metadata={"reason": "Volunteer matching is disabled by configuration"},
            )

        # 1. Validate incident coordinates
        if incident.latitude is None or incident.longitude is None:
            return MatchingResult(
                status=cls.STATUS_NO_GEO_ELIGIBLE,
                demanded_count=target_count,
                matched_count=0,
                search_radius_km=0.0,
                fallback_extended_radius_used=False,
                candidates=[],
                metadata={"reason": "Incident missing valid GPS coordinates"},
            )

        inc_lat = float(incident.latitude)
        inc_lon = float(incident.longitude)
        if not (-90.0 <= inc_lat <= 90.0 and -180.0 <= inc_lon <= 180.0):
            return MatchingResult(
                status=cls.STATUS_NO_GEO_ELIGIBLE,
                demanded_count=target_count,
                matched_count=0,
                search_radius_km=0.0,
                fallback_extended_radius_used=False,
                candidates=[],
                metadata={"reason": "Incident GPS coordinates out of geographical range"},
            )

        # 2. Compute location freshness cutoff
        stale_hours = getattr(settings, "VOLUNTEER_LOCATION_STALE_HOURS", 24)
        freshness_cutoff = datetime.now(timezone.utc) - timedelta(hours=stale_hours)

        # 3. Query eligible volunteers
        query = (
            select(Volunteer)
            .join(User, Volunteer.user_id == User.id)
            .where(
                Volunteer.is_available.is_(True),
                Volunteer.current_latitude.isnot(None),
                Volunteer.current_longitude.isnot(None),
                Volunteer.updated_at >= freshness_cutoff,
                User.is_active.is_(True),
            )
        )

        # Exclude reporter so citizens aren't dispatched to their own reports
        if incident.reporter_id:
            query = query.where(Volunteer.user_id != incident.reporter_id)

        # Exclude previously contacted or manually excluded volunteers
        if excluded_volunteer_ids:
            query = query.where(Volunteer.id.notin_(list(excluded_volunteer_ids)))

        volunteers = db.scalars(query).all()

        # Filter out volunteers with active assignments
        active_statuses = {
            AssignmentStatus.ASSIGNED,
            AssignmentStatus.ACCEPTED,
            AssignmentStatus.IN_PROGRESS,
        }
        active_assigned_vids = set(
            db.scalars(
                select(IncidentAssignment.volunteer_id).where(
                    IncidentAssignment.status.in_(active_statuses)
                )
            ).all()
        )

        eligible_volunteers = [v for v in volunteers if v.id not in active_assigned_vids]

        if not eligible_volunteers:
            return MatchingResult(
                status=cls.STATUS_NO_VOLUNTEERS_IN_RADIUS,
                demanded_count=target_count,
                matched_count=0,
                search_radius_km=getattr(settings, "VOLUNTEER_DEFAULT_SEARCH_RADIUS_KM", 15.0),
                fallback_extended_radius_used=False,
                candidates=[],
                metadata={"reason": "No active on-duty volunteers with fresh coordinates"},
            )

        # 4. Compute distances for all eligible candidates
        candidate_distances: list[tuple[float, datetime, uuid.UUID, Volunteer]] = []
        for vol in eligible_volunteers:
            dist_km = haversine_distance(
                inc_lat,
                inc_lon,
                float(vol.current_latitude),
                float(vol.current_longitude),
            )
            # Tuple for deterministic tie-breaking: (distance, created_at, volunteer_id, volunteer)
            candidate_distances.append((dist_km, vol.created_at, vol.id, vol))

        # 5. Filter by radius (Default 15 km, then fallback to Extended 30 km)
        default_radius = getattr(settings, "VOLUNTEER_DEFAULT_SEARCH_RADIUS_KM", 15.0)
        extended_radius = getattr(settings, "VOLUNTEER_EXTENDED_SEARCH_RADIUS_KM", 30.0)

        in_default_radius = [c for c in candidate_distances if c[0] <= default_radius]
        used_radius = default_radius
        fallback_used = False

        if in_default_radius:
            candidates_to_sort = in_default_radius
        else:
            in_extended_radius = [c for c in candidate_distances if c[0] <= extended_radius]
            if in_extended_radius:
                candidates_to_sort = in_extended_radius
                used_radius = extended_radius
                fallback_used = True
            else:
                return MatchingResult(
                    status=cls.STATUS_NO_VOLUNTEERS_IN_RADIUS,
                    demanded_count=target_count,
                    matched_count=0,
                    search_radius_km=extended_radius,
                    fallback_extended_radius_used=True,
                    candidates=[],
                    metadata={
                        "reason": f"No volunteers found within default ({default_radius} km) or extended ({extended_radius} km) radius"
                    },
                )

        # 6. Sort deterministically: distance ascending, then volunteer creation time, then id
        candidates_to_sort.sort(key=lambda x: (x[0], x[1], x[2]))

        # 7. Take nearest N
        selected = candidates_to_sort[:target_count]

        result_candidates: list[CandidateMatch] = []
        anonymized_telemetry: list[dict] = []
        for idx, (dist, _, _, vol) in enumerate(selected, start=1):
            result_candidates.append(
                CandidateMatch(
                    volunteer_id=vol.id,
                    user_id=vol.user_id,
                    distance_km=round(dist, 2),
                    rank=idx,
                )
            )
            # Strict privacy: NO name, phone number, or raw GPS in incident audit metadata
            anonymized_telemetry.append(
                {
                    "volunteer_id": str(vol.id),
                    "distance_km": round(dist, 2),
                    "rank": idx,
                }
            )

        metadata = {
            "target_count": target_count,
            "matched_count": len(result_candidates),
            "search_radius_km": used_radius,
            "fallback_extended_radius_used": fallback_used,
            "anonymized_candidates": anonymized_telemetry,
        }

        return MatchingResult(
            status=cls.STATUS_SUCCESS,
            demanded_count=target_count,
            matched_count=len(result_candidates),
            search_radius_km=used_radius,
            fallback_extended_radius_used=fallback_used,
            candidates=result_candidates,
            metadata=metadata,
        )


volunteer_matching_service = VolunteerMatchingService()
