from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


def create_test_user(client: TestClient) -> tuple[dict, dict]:
    """Helper to register and login a unique citizen user, returning (user_data, auth_headers)."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"citizen_{uuid.uuid4().hex[:6]}@example.com"
    password = "SecurePassword123!"
    reg_payload = {
        "full_name": f"User {uuid.uuid4().hex[:4]}",
        "phone_number": unique_phone,
        "email": unique_email,
        "password": password,
        "role": "CITIZEN",
    }
    reg_res = client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    user_data = reg_res.json()

    login_res = client.post(
        "/api/v1/auth/login",
        json={"identifier": unique_phone, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return user_data, headers


def test_create_incident(client: TestClient):
    """Test creating an emergency incident with valid payload and default severity."""
    user_data, headers = create_test_user(client)
    payload = {
        "title": "Test Road Accident",
        "description": "Two vehicles collided near the college gate.",
        "incident_type": "ROAD_ACCIDENT",
        "latitude": 23.0225,
        "longitude": 72.5714,
        "address": "Near college main gate",
    }
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    # Assert required fields in response
    assert "id" in data
    assert data["id"] is not None
    assert data["title"] == "Test Road Accident"
    assert data["description"] == payload["description"]
    assert data["incident_type"] == "ROAD_ACCIDENT"
    assert data["severity"] == "MEDIUM"
    assert data["status"] == "PENDING"
    assert float(data["latitude"]) == payload["latitude"]
    assert float(data["longitude"]) == payload["longitude"]
    assert data["address"] == payload["address"]
    assert "reporter_id" in data
    assert data["reporter_id"] is not None
    assert "created_at" in data
    assert "updated_at" in data

    # Verify reporter_id belongs to the authenticated user
    assert data["reporter_id"] == user_data["id"]


def test_create_incident_requires_authentication(client: TestClient):
    """Test that creating an incident without auth headers returns 401 Unauthorized."""
    payload = {
        "title": "Unauthenticated Incident",
        "description": "This should fail authentication.",
        "incident_type": "FIRE",
        "latitude": 23.0225,
        "longitude": 72.5714,
        "address": "Some street",
    }
    response = client.post("/api/v1/incidents", json=payload)
    assert response.status_code == 401


def test_create_incident_rejects_invalid_coordinates(client: TestClient):
    """Test that creating an incident with out-of-bounds latitude returns 422 Unprocessable Entity."""
    user_data, headers = create_test_user(client)
    payload = {
        "title": "Invalid Coordinates Incident",
        "description": "Invalid latitude coordinate.",
        "incident_type": "FLOOD",
        "latitude": 100.0,
        "longitude": 72.5714,
        "address": "Out of bounds",
    }
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 422


def test_create_incident_missing_required_field(client: TestClient):
    """Test that creating an incident without latitude/longitude returns 422 Unprocessable Entity."""
    user_data, headers = create_test_user(client)
    payload = {
        "title": "Missing Coordinates Incident",
        "description": "Missing coordinates incident.",
        "incident_type": "CRIME",
        "address": "Downtown",
    }
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Case A — title omitted
# ---------------------------------------------------------------------------
def test_create_incident_case_a_title_omitted(client: TestClient):
    """Case A: An authenticated user can create an incident without title."""
    user_data, headers = create_test_user(client)
    payload = {
        "incident_type": "ROAD_ACCIDENT",
        "latitude": 23.0225,
        "longitude": 72.5714,
        "description": "Accident occurred without a title provided",
        "address": "SG Highway, Ahmedabad",
    }
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    assert data["id"] is not None
    assert data["title"] is None
    assert data["incident_type"] == "ROAD_ACCIDENT"
    assert data["severity"] == "MEDIUM"
    assert data["status"] == "PENDING"
    assert float(data["latitude"]) == payload["latitude"]
    assert float(data["longitude"]) == payload["longitude"]
    assert data["description"] == payload["description"]
    assert data["address"] == payload["address"]
    assert data["reporter_id"] == user_data["id"]


# ---------------------------------------------------------------------------
# Case B — incident type omitted
# ---------------------------------------------------------------------------
def test_create_incident_case_b_incident_type_omitted(client: TestClient):
    """Case B: An authenticated user can create an incident without incident_type."""
    user_data, headers = create_test_user(client)
    payload = {
        "title": "Emergency Situation",
        "latitude": 23.0225,
        "longitude": 72.5714,
        "description": "Incident reported with title but no type",
    }
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    assert data["id"] is not None
    assert data["title"] == "Emergency Situation"
    assert data["incident_type"] is None
    assert data["severity"] == "MEDIUM"
    assert data["status"] == "PENDING"
    assert float(data["latitude"]) == payload["latitude"]
    assert float(data["longitude"]) == payload["longitude"]
    assert data["description"] == payload["description"]
    assert data["reporter_id"] == user_data["id"]


# ---------------------------------------------------------------------------
# Case C — both omitted
# ---------------------------------------------------------------------------
def test_create_incident_case_c_both_omitted(client: TestClient):
    """Case C: An authenticated user can create an incident with neither title nor incident_type."""
    user_data, headers = create_test_user(client)
    payload = {
        "latitude": 23.0225,
        "longitude": 72.5714,
        "severity": "MEDIUM",
    }
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    # Verify:
    # * HTTP success status remains correct (201)
    # * incident ID is generated
    # * title is NULL
    # * incident_type is NULL
    # * severity still defaults correctly
    # * latitude/longitude are stored
    # * status remains PENDING
    assert data["id"] is not None
    assert uuid.UUID(data["id"])
    assert data["title"] is None
    assert data["incident_type"] is None
    assert data["severity"] == "MEDIUM"
    assert data["status"] == "PENDING"
    assert float(data["latitude"]) == payload["latitude"]
    assert float(data["longitude"]) == payload["longitude"]
    assert data["reporter_id"] == user_data["id"]

    # Verify it can also be retrieved via GET /incidents/{id}
    get_res = client.get(f"/api/v1/incidents/{data['id']}", headers=headers)
    assert get_res.status_code == 200
    get_data = get_res.json()
    assert get_data["id"] == data["id"]
    assert get_data["title"] is None
    assert get_data["incident_type"] is None
    assert get_data["severity"] == "MEDIUM"
    assert get_data["status"] == "PENDING"

    # Verify it can be listed in /incidents and /incidents/my without serialization errors
    list_res = client.get("/api/v1/incidents", headers=headers)
    assert list_res.status_code == 200
    my_res = client.get("/api/v1/incidents/my", headers=headers)
    assert my_res.status_code == 200


# ---------------------------------------------------------------------------
# Case D — existing behavior preserved
# ---------------------------------------------------------------------------
def test_create_incident_case_d_existing_behavior_preserved(client: TestClient):
    """Case D: A request containing both title and incident_type still works."""
    user_data, headers = create_test_user(client)
    payload = {
        "title": "Road accident",
        "description": "Two vehicles collided",
        "incident_type": "ROAD_ACCIDENT",
        "severity": "HIGH",
        "latitude": 23.0225,
        "longitude": 72.5714,
        "address": "Example location",
    }
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    assert data["id"] is not None
    assert data["title"] == "Road accident"
    assert data["description"] == "Two vehicles collided"
    assert data["incident_type"] == "ROAD_ACCIDENT"
    assert data["severity"] == "HIGH"
    assert data["status"] == "PENDING"
    assert float(data["latitude"]) == payload["latitude"]
    assert float(data["longitude"]) == payload["longitude"]
    assert data["address"] == "Example location"


# ---------------------------------------------------------------------------
# Case E — invalid incident type
# ---------------------------------------------------------------------------
def test_create_incident_case_e_invalid_incident_type_rejected(client: TestClient):
    """Case E: If an incident type is supplied, invalid enum values must still be rejected."""
    user_data, headers = create_test_user(client)
    payload = {
        "title": "Invalid Type Incident",
        "incident_type": "SOMETHING_NOT_SUPPORTED",
        "latitude": 23.0225,
        "longitude": 72.5714,
    }
    response = client.post("/api/v1/incidents", json=payload, headers=headers)
    assert response.status_code == 422


def test_create_incident_rejects_empty_or_whitespace_title(client: TestClient):
    """Test that supplying an empty or whitespace-only title still fails validation with 422."""
    user_data, headers = create_test_user(client)
    payload_empty = {
        "title": "",
        "latitude": 23.0225,
        "longitude": 72.5714,
    }
    res_empty = client.post("/api/v1/incidents", json=payload_empty, headers=headers)
    assert res_empty.status_code == 422

    payload_whitespace = {
        "title": "   ",
        "latitude": 23.0225,
        "longitude": 72.5714,
    }
    res_ws = client.post("/api/v1/incidents", json=payload_whitespace, headers=headers)
    assert res_ws.status_code == 422


def test_list_incidents_requires_authentication(client: TestClient):
    """Test that listing incidents without auth headers returns 401 Unauthorized."""
    response = client.get("/api/v1/incidents")
    assert response.status_code == 401


def test_list_incidents(client: TestClient):
    """Test listing all emergency incidents ordered by created_at descending."""
    user1, headers1 = create_test_user(client)
    user2, headers2 = create_test_user(client)

    payload1 = {
        "title": "Incident User One",
        "description": "First incident report",
        "incident_type": "FIRE",
        "latitude": 12.9716,
        "longitude": 77.5946,
        "address": "Brigade Road, Bangalore",
    }
    res1 = client.post("/api/v1/incidents", json=payload1, headers=headers1)
    assert res1.status_code == 201
    inc1 = res1.json()

    payload2 = {
        "title": "Incident User Two",
        "description": "Second incident report",
        "incident_type": "FLOOD",
        "latitude": 19.0760,
        "longitude": 72.8777,
        "address": "Dadar, Mumbai",
    }
    res2 = client.post("/api/v1/incidents", json=payload2, headers=headers2)
    assert res2.status_code == 201
    inc2 = res2.json()

    # GET /api/v1/incidents using an authenticated user
    list_res = client.get("/api/v1/incidents", headers=headers1)
    assert list_res.status_code == 200
    data = list_res.json()

    # Assert response is a list
    assert isinstance(data, list)

    # Assert both newly-created incident IDs are present
    returned_ids = [item["id"] for item in data]
    assert inc1["id"] in returned_ids
    assert inc2["id"] in returned_ids

    # Assert each returned object contains required fields
    required_fields = {
        "id",
        "title",
        "incident_type",
        "severity",
        "status",
        "latitude",
        "longitude",
        "address",
        "created_at",
    }
    for item in data:
        assert required_fields.issubset(item.keys())

    # Assert the list is ordered newest-first by created_at
    parsed_timestamps = [datetime.fromisoformat(item["created_at"]) for item in data]
    assert parsed_timestamps == sorted(parsed_timestamps, reverse=True)

    # Confirm relative order of the two newly created incidents
    assert returned_ids.index(inc2["id"]) < returned_ids.index(inc1["id"])


def test_my_incidents_requires_authentication(client: TestClient):
    """Test that GET /api/v1/incidents/my without auth headers returns 401 Unauthorized."""
    response = client.get("/api/v1/incidents/my")
    assert response.status_code == 401


def test_my_incidents_returns_only_current_users_incidents(client: TestClient):
    """Test that GET /api/v1/incidents/my returns exclusively the authenticated user's incidents."""
    user_a, headers_a = create_test_user(client)
    user_b, headers_b = create_test_user(client)

    # User A creates incident 1
    res_a1 = client.post(
        "/api/v1/incidents",
        json={
            "title": "User A First Incident",
            "description": "First incident by user A",
            "incident_type": "FIRE",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "address": "Location A1",
        },
        headers=headers_a,
    )
    assert res_a1.status_code == 201
    inc_a1 = res_a1.json()

    # User A creates incident 2
    res_a2 = client.post(
        "/api/v1/incidents",
        json={
            "title": "User A Second Incident",
            "description": "Second incident by user A",
            "incident_type": "MEDICAL_EMERGENCY",
            "latitude": 12.9720,
            "longitude": 77.5950,
            "address": "Location A2",
        },
        headers=headers_a,
    )
    assert res_a2.status_code == 201
    inc_a2 = res_a2.json()

    # User B creates incident 1
    res_b1 = client.post(
        "/api/v1/incidents",
        json={
            "title": "User B Incident",
            "description": "Incident reported by user B",
            "incident_type": "CRIME",
            "latitude": 19.0760,
            "longitude": 72.8777,
            "address": "Location B1",
        },
        headers=headers_b,
    )
    assert res_b1.status_code == 201
    inc_b1 = res_b1.json()

    # User A requests their own incidents
    my_res = client.get("/api/v1/incidents/my", headers=headers_a)
    assert my_res.status_code == 200
    my_data = my_res.json()

    assert isinstance(my_data, list)
    my_ids = [item["id"] for item in my_data]

    # User A's incidents must be present
    assert inc_a1["id"] in my_ids
    assert inc_a2["id"] in my_ids

    # User B's incident must NOT be present
    assert inc_b1["id"] not in my_ids

    # Assert newest-first ordering by created_at
    parsed_timestamps = [datetime.fromisoformat(item["created_at"]) for item in my_data]
    assert parsed_timestamps == sorted(parsed_timestamps, reverse=True)
    assert my_ids.index(inc_a2["id"]) < my_ids.index(inc_a1["id"])


def test_my_incidents_empty(client: TestClient):
    """Test that GET /api/v1/incidents/my returns an empty list for a user with no reports."""
    fresh_user, fresh_headers = create_test_user(client)
    response = client.get("/api/v1/incidents/my", headers=fresh_headers)
    assert response.status_code == 200
    assert response.json() == []


def test_get_incident_requires_authentication(client: TestClient):
    """Test that GET /api/v1/incidents/{id} without auth headers returns 401 Unauthorized."""
    user, headers = create_test_user(client)
    res = client.post(
        "/api/v1/incidents",
        json={
            "title": "Auth Test Incident",
            "description": "Checking unauthenticated access",
            "incident_type": "FIRE",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "address": "Bangalore",
        },
        headers=headers,
    )
    assert res.status_code == 201
    incident_id = res.json()["id"]

    get_res = client.get(f"/api/v1/incidents/{incident_id}")
    assert get_res.status_code == 401


def test_get_incident(client: TestClient):
    """Test retrieving full incident details by ID."""
    user_a, headers_a = create_test_user(client)
    create_payload = {
        "title": "Detailed Fire Incident",
        "description": "Building fire reported on 4th floor",
        "incident_type": "FIRE",
        "severity": "HIGH",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "address": "Connaught Place, New Delhi",
    }
    create_res = client.post("/api/v1/incidents", json=create_payload, headers=headers_a)
    assert create_res.status_code == 201
    created_data = create_res.json()
    incident_id = created_data["id"]

    get_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers_a)
    assert get_res.status_code == 200
    data = get_res.json()

    assert data["id"] == incident_id
    assert data["title"] == create_payload["title"]
    assert data["description"] == create_payload["description"]
    assert data["incident_type"] == create_payload["incident_type"]
    assert data["severity"] == "HIGH"
    assert data["status"] == "PENDING"
    assert float(data["latitude"]) == create_payload["latitude"]
    assert float(data["longitude"]) == create_payload["longitude"]
    assert data["address"] == create_payload["address"]
    assert data["reporter_id"] == user_a["id"]
    assert "created_at" in data
    assert "updated_at" in data


def test_get_incident_can_be_viewed_by_another_authenticated_user(client: TestClient):
    """Test that any authenticated user can view an incident, not only the reporter."""
    user_a, headers_a = create_test_user(client)
    user_b, headers_b = create_test_user(client)

    create_res = client.post(
        "/api/v1/incidents",
        json={
            "title": "User A Incident for User B Viewing",
            "description": "Cross-user visibility test",
            "incident_type": "ROAD_ACCIDENT",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "address": "Anna Salai, Chennai",
        },
        headers=headers_a,
    )
    assert create_res.status_code == 201
    incident_id = create_res.json()["id"]

    # User B calls GET /api/v1/incidents/{incident_id}
    get_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers_b)
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["id"] == incident_id
    assert data["reporter_id"] == user_a["id"]


def test_get_incident_not_found(client: TestClient):
    """Test that requesting a non-existent incident UUID returns 404 Not Found."""
    _, headers = create_test_user(client)
    random_uuid = str(uuid.uuid4())
    response = client.get(f"/api/v1/incidents/{random_uuid}", headers=headers)
    assert response.status_code == 404
    assert "Incident not found" in response.json()["detail"]


def test_get_incident_invalid_uuid(client: TestClient):
    """Test that requesting an invalid non-UUID path returns 422 Unprocessable Entity."""
    _, headers = create_test_user(client)
    response = client.get("/api/v1/incidents/not-a-valid-uuid", headers=headers)
    assert response.status_code == 422


def test_update_incident_requires_authentication(client: TestClient):
    """Test that PUT /api/v1/incidents/{id} without auth headers returns 401 Unauthorized."""
    user, headers = create_test_user(client)
    res = client.post(
        "/api/v1/incidents",
        json={
            "title": "Incident For Auth PUT",
            "description": "Auth PUT check",
            "incident_type": "FIRE",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "address": "Bangalore",
        },
        headers=headers,
    )
    assert res.status_code == 201
    incident_id = res.json()["id"]

    put_res = client.put(f"/api/v1/incidents/{incident_id}", json={"title": "Updated Title"})
    assert put_res.status_code == 401


def test_update_own_incident(client: TestClient):
    """Test updating multiple allowed fields on an incident by its owner."""
    user_a, headers_a = create_test_user(client)
    create_payload = {
        "title": "Original Incident Title",
        "description": "Original description",
        "incident_type": "ROAD_ACCIDENT",
        "severity": "LOW",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "address": "Original Address, Pune",
    }
    create_res = client.post("/api/v1/incidents", json=create_payload, headers=headers_a)
    assert create_res.status_code == 201
    original_data = create_res.json()
    incident_id = original_data["id"]

    update_payload = {
        "title": "Changed Incident Title",
        "description": "Changed detailed description",
        "severity": "CRITICAL",
        "address": "Changed Address, Pune",
    }
    put_res = client.put(f"/api/v1/incidents/{incident_id}", json=update_payload, headers=headers_a)
    assert put_res.status_code == 200
    updated_data = put_res.json()

    # Verify all supplied fields changed
    assert updated_data["title"] == "Changed Incident Title"
    assert updated_data["description"] == "Changed detailed description"
    assert updated_data["severity"] == "CRITICAL"
    assert updated_data["address"] == "Changed Address, Pune"

    # Verify unchanged fields remain unchanged
    assert updated_data["incident_type"] == original_data["incident_type"]
    assert float(updated_data["latitude"]) == float(original_data["latitude"])
    assert float(updated_data["longitude"]) == float(original_data["longitude"])
    assert updated_data["reporter_id"] == original_data["reporter_id"]
    assert updated_data["status"] == "PENDING"


def test_update_incident_partial_update(client: TestClient):
    """Test partial update containing only a single field."""
    user_a, headers_a = create_test_user(client)
    create_payload = {
        "title": "Title Before Partial Update",
        "description": "Stable description",
        "incident_type": "FLOOD",
        "severity": "MEDIUM",
        "latitude": 22.5726,
        "longitude": 88.3639,
        "address": "Kolkata",
    }
    create_res = client.post("/api/v1/incidents", json=create_payload, headers=headers_a)
    assert create_res.status_code == 201
    original_data = create_res.json()
    incident_id = original_data["id"]

    put_res = client.put(f"/api/v1/incidents/{incident_id}", json={"title": "Updated title"}, headers=headers_a)
    assert put_res.status_code == 200
    updated_data = put_res.json()

    assert updated_data["title"] == "Updated title"
    assert updated_data["description"] == original_data["description"]
    assert updated_data["incident_type"] == original_data["incident_type"]
    assert updated_data["severity"] == original_data["severity"]
    assert updated_data["status"] == original_data["status"]
    assert float(updated_data["latitude"]) == float(original_data["latitude"])
    assert float(updated_data["longitude"]) == float(original_data["longitude"])
    assert updated_data["address"] == original_data["address"]
    assert updated_data["reporter_id"] == original_data["reporter_id"]


def test_update_other_users_incident_forbidden(client: TestClient):
    """Test that a user cannot update an incident reported by another user."""
    user_a, headers_a = create_test_user(client)
    user_b, headers_b = create_test_user(client)

    create_res = client.post(
        "/api/v1/incidents",
        json={
            "title": "User A Incident",
            "description": "Owned by user A",
            "incident_type": "FIRE",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "address": "Bangalore",
        },
        headers=headers_a,
    )
    assert create_res.status_code == 201
    incident_id = create_res.json()["id"]

    # User B attempts to update User A's incident
    put_res = client.put(f"/api/v1/incidents/{incident_id}", json={"title": "Hijacked Title"}, headers=headers_b)
    assert put_res.status_code == 403
    assert "not permitted" in put_res.json()["detail"].lower()

    # Verify incident was not modified
    get_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers_a)
    assert get_res.status_code == 200
    assert get_res.json()["title"] == "User A Incident"


def test_update_status_forbidden(client: TestClient):
    """Test that updating status directly via citizen endpoint returns 403 Forbidden."""
    user_a, headers_a = create_test_user(client)
    create_res = client.post(
        "/api/v1/incidents",
        json={
            "title": "Status Update Target",
            "description": "Checking status modification refusal",
            "incident_type": "MEDICAL_EMERGENCY",
            "latitude": 17.3850,
            "longitude": 78.4867,
            "address": "Hyderabad",
        },
        headers=headers_a,
    )
    assert create_res.status_code == 201
    incident_id = create_res.json()["id"]

    # Send status update
    put_res = client.put(f"/api/v1/incidents/{incident_id}", json={"status": "RESOLVED"}, headers=headers_a)
    assert put_res.status_code == 403
    assert "status" in put_res.json()["detail"].lower()

    # Verify status is still PENDING
    get_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers_a)
    assert get_res.status_code == 200
    assert get_res.json()["status"] == "PENDING"


def test_update_status_with_other_fields_forbidden(client: TestClient):
    """Test that including status alongside valid fields still fails with 403 without partial updates."""
    user_a, headers_a = create_test_user(client)
    create_res = client.post(
        "/api/v1/incidents",
        json={
            "title": "Original Unchanged Title",
            "description": "Checking atomic failure on status",
            "incident_type": "CRIME",
            "latitude": 26.9124,
            "longitude": 75.7873,
            "address": "Jaipur",
        },
        headers=headers_a,
    )
    assert create_res.status_code == 201
    incident_id = create_res.json()["id"]

    # Send mixed update with status and title
    mixed_payload = {
        "title": "Should Not Be Applied",
        "status": "RESOLVED",
    }
    put_res = client.put(f"/api/v1/incidents/{incident_id}", json=mixed_payload, headers=headers_a)
    assert put_res.status_code == 403

    # Verify title was NOT changed and status is still PENDING
    get_res = client.get(f"/api/v1/incidents/{incident_id}", headers=headers_a)
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["title"] == "Original Unchanged Title"
    assert data["status"] == "PENDING"


def test_update_incident_not_found(client: TestClient):
    """Test that updating a non-existent incident UUID returns 404 Not Found."""
    _, headers = create_test_user(client)
    random_uuid = str(uuid.uuid4())
    put_res = client.put(
        f"/api/v1/incidents/{random_uuid}",
        json={"title": "Non-existent Incident"},
        headers=headers,
    )
    assert put_res.status_code == 404
    assert "Incident not found" in put_res.json()["detail"]


def test_update_incident_invalid_uuid(client: TestClient):
    """Test that updating with an invalid UUID path parameter returns 422 Unprocessable Entity."""
    _, headers = create_test_user(client)
    put_res = client.put(
        "/api/v1/incidents/not-a-valid-uuid",
        json={"title": "Invalid UUID update"},
        headers=headers,
    )
    assert put_res.status_code == 422


def test_update_incident_empty_payload(client: TestClient):
    """Test that an empty update payload {} returns 422 Unprocessable Entity."""
    _, headers = create_test_user(client)
    random_uuid = str(uuid.uuid4())
    put_res = client.put(f"/api/v1/incidents/{random_uuid}", json={}, headers=headers)
    assert put_res.status_code == 422


def test_update_incident_invalid_coordinates(client: TestClient):
    """Test that updating with out-of-bounds coordinates returns 422 Unprocessable Entity."""
    user, headers = create_test_user(client)
    create_res = client.post(
        "/api/v1/incidents",
        json={
            "title": "Coordinate Test Incident",
            "description": "Before invalid coords update",
            "incident_type": "FIRE",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "address": "Bangalore",
        },
        headers=headers,
    )
    assert create_res.status_code == 201
    incident_id = create_res.json()["id"]

    put_res = client.put(f"/api/v1/incidents/{incident_id}", json={"latitude": 100.0}, headers=headers)
    assert put_res.status_code == 422




