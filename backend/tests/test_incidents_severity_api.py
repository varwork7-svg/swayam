from __future__ import annotations

import json
import uuid
from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.schemas import AIStatus
from app.ai.severity.schemas import SeverityAnalysisRequest, SeverityAnalysisResult, SeverityAnalysisSource
from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models.audit_log import AdminAuditLog
from app.models.enums import IncidentSeverity, IncidentStatus, IncidentType, UserRole
from app.models.incident import Incident
from app.models.user import User
from app.core.security import create_access_token


@pytest.fixture
def db():
    """Database session fixture."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client():
    """FastAPI TestClient fixture."""
    return TestClient(app)


@pytest.fixture
def test_user(db: Session) -> User:
    """Create or retrieve a standard citizen test user."""
    user = db.query(User).filter(User.phone_number == "+919999900013").first()
    if not user:
        user = User(
            full_name="Phase 13 Citizen",
            phone_number="+919999900013",
            email="citizen13@swayam.test",
            role=UserRole.CITIZEN,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@pytest.fixture
def test_admin(db: Session) -> User:
    """Create or retrieve an admin test user."""
    admin = db.query(User).filter(User.phone_number == "+919999900014").first()
    if not admin:
        admin = User(
            full_name="Phase 13 Admin",
            phone_number="+919999900014",
            email="admin13@swayam.test",
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
    return admin


@pytest.fixture
def user_token(test_user: User) -> str:
    """JWT bearer token for citizen user."""
    return create_access_token(subject=test_user.id, role=test_user.role.value)


@pytest.fixture
def admin_token(test_admin: User) -> str:
    """JWT bearer token for admin user."""
    return create_access_token(subject=test_admin.id, role=test_admin.role.value)


def test_preview_endpoint_success(client: TestClient, user_token: str):
    """POST /api/v1/incidents/analyze-severity returns accurate advisory recommendation."""
    headers = {"Authorization": f"Bearer {user_token}"}
    payload = {
        "title": "Severe road accident",
        "description": "Multi-vehicle collision on highway with passengers trapped inside.",
        "incident_type": "ROAD_ACCIDENT",
    }
    response = client.post("/api/v1/incidents/analyze-severity", json=payload, headers=headers)
    assert response.status_code == 200
    data = response.json()

    assert data["suggested_severity"] in ("HIGH", "CRITICAL")
    assert data["confidence"] >= 0.80
    assert data["status"] == "SUCCESS"
    assert data["is_critical_override"] is True
    assert "trapped" in data["reasoning"].lower()


def test_preview_endpoint_unauthenticated(client: TestClient):
    """POST /api/v1/incidents/analyze-severity requires authentication."""
    response = client.post("/api/v1/incidents/analyze-severity", json={"description": "Fire"})
    assert response.status_code == 401


def test_incident_creation_independent_and_preserves_citizen_severity(
    client: TestClient, db: Session, user_token: str, test_user: User
):
    """POST /api/v1/incidents preserves citizen severity while generating advisory AI triage."""
    headers = {"Authorization": f"Bearer {user_token}"}
    # Citizen reports LOW, but description indicates a severe structural collapse with trapped victims
    payload = {
        "title": "Building wall fell",
        "description": "Roof collapsed and family is trapped under debris.",
        "incident_type": "BUILDING_COLLAPSE",
        "severity": "LOW",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "address": "Connaught Place, New Delhi",
    }
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    # 1. Citizen severity is strictly preserved as LOW
    assert data["severity"] == "LOW"
    # 2. Operational priority defaults initially to citizen severity
    assert data["operational_priority"] == "LOW"
    # 3. AI advisory predicts CRITICAL
    assert data["ai_suggested_severity"] in ("HIGH", "CRITICAL")
    assert data["ai_severity_status"] == "SUCCESS"
    assert data["ai_severity_confidence"] >= 0.80
    # 4. Discrepancy flag is True (citizen LOW vs AI CRITICAL)
    assert data["is_severity_discrepancy"] is True


def test_incident_creation_fault_tolerance_when_ai_fails(
    client: TestClient, db: Session, user_token: str
):
    """AI failure must NEVER block incident creation or notifications."""
    headers = {"Authorization": f"Bearer {user_token}"}
    payload = {
        "title": "Minor leak",
        "description": "Small water leakage.",
        "incident_type": "FLOOD",
        "severity": "LOW",
        "latitude": 19.0760,
        "longitude": 72.8777,
    }

    # Simulate unexpected runtime exception in severity analyzer
    with patch("app.api.v1.endpoints.incidents.get_severity_analyzer") as mock_get_analyzer:
        mock_analyzer = MagicMock = mock_get_analyzer.return_value
        mock_analyzer.analyze_severity.side_effect = RuntimeError("Simulated AI Crash")

        response = client.post("/api/v1/incidents", json=payload, headers=headers)
        assert response.status_code == 201
        data = response.json()

        # Incident created cleanly with fallback status
        assert data["severity"] == "LOW"
        assert data["operational_priority"] == "LOW"
        assert data["ai_severity_status"] == "FAILED"
        assert "AI processing error" in (data["ai_severity_reasoning"] or "")


def test_admin_priority_override_with_audit_trail(
    client: TestClient, db: Session, admin_token: str, test_admin: User, test_user: User
):
    """PATCH /api/v1/admin/incidents/{id}/priority overrides operational priority with audit record."""
    # Create test incident with LOW citizen severity
    inc = Incident(
        title="Discrepancy Incident",
        description="Massive gas cylinder burst.",
        incident_type=IncidentType.FIRE,
        severity=IncidentSeverity.LOW,
        operational_priority=IncidentSeverity.LOW,
        ai_suggested_severity=IncidentSeverity.CRITICAL,
        ai_severity_confidence=0.92,
        status=IncidentStatus.PENDING,
        latitude=Decimal("28.6139"),
        longitude=Decimal("77.2090"),
        reporter_id=test_user.id,
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)

    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    override_payload = {
        "operational_priority": "CRITICAL",
        "reason": "Dispatcher verified video feed; cylinder burst confirmed with severe risk.",
    }

    response = client.patch(
        f"/api/v1/admin/incidents/{inc.id}/priority",
        json=override_payload,
        headers=admin_headers,
    )
    assert response.status_code == 200
    data = response.json()

    # 1. Operational priority updated to CRITICAL
    assert data["operational_priority"] == "CRITICAL"
    # 2. Citizen-reported severity remains LOW
    assert data["severity"] == "LOW"

    # 3. Verify AdminAuditLog record
    audit_entry = (
        db.query(AdminAuditLog)
        .filter(
            AdminAuditLog.target_id == inc.id,
            AdminAuditLog.action == "OPERATIONAL_PRIORITY_OVERRIDE",
        )
        .first()
    )
    assert audit_entry is not None
    assert audit_entry.admin_id == test_admin.id
    assert audit_entry.reason == override_payload["reason"]
    details = json.loads(audit_entry.details or "{}")
    assert details["previous_priority"] == "LOW"
    assert details["new_priority"] == "CRITICAL"
    assert details["citizen_severity"] == "LOW"


def test_admin_priority_override_unauthorized_for_citizen(
    client: TestClient, db: Session, user_token: str, test_user: User
):
    """Non-admin users cannot override operational priority."""
    inc = Incident(
        title="Unauthorized test",
        severity=IncidentSeverity.LOW,
        operational_priority=IncidentSeverity.LOW,
        status=IncidentStatus.PENDING,
        latitude=Decimal("28.6139"),
        longitude=Decimal("77.2090"),
        reporter_id=test_user.id,
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)

    headers = {"Authorization": f"Bearer {user_token}"}
    response = client.patch(
        f"/api/v1/admin/incidents/{inc.id}/priority",
        json={"operational_priority": "CRITICAL", "reason": "Attempt by citizen"},
        headers=headers,
    )
    assert response.status_code == 403
