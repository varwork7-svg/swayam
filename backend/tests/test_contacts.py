from __future__ import annotations

import uuid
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


# 1. CREATE CONTACT — SUCCESS
def test_create_contact_success(client: TestClient):
    user_data, headers = create_test_user(client)
    contact_payload = {
        "name": "Test Emergency Contact",
        "phone_number": "9876543210",
        "relationship": "Parent",
    }
    response = client.post("/api/v1/contacts", json=contact_payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    # Assert required fields in response
    assert "id" in data
    assert "user_id" in data
    assert "name" in data
    assert "phone_number" in data
    assert "relationship" in data
    assert "created_at" in data
    assert "updated_at" in data

    # Assert values match
    assert data["user_id"] == user_data["id"]
    assert data["name"] == "Test Emergency Contact"
    assert data["phone_number"] == "9876543210"
    assert data["relationship"] == "Parent"


# 2. CREATE CONTACT — USER CANNOT CHOOSE OWNER
def test_create_contact_user_cannot_choose_owner(client: TestClient):
    user_data, headers = create_test_user(client)
    arbitrary_user_id = str(uuid.uuid4())

    # Send payload containing arbitrary user_id
    payload = {
        "name": "Forced Owner Contact",
        "phone_number": "9123456789",
        "relationship": "Friend",
        "user_id": arbitrary_user_id,
    }
    response = client.post("/api/v1/contacts", json=payload, headers=headers)
    assert response.status_code == 201
    data = response.json()

    # The contact MUST belong to authenticated user, not arbitrary_user_id
    assert data["user_id"] == user_data["id"]
    assert data["user_id"] != arbitrary_user_id


# 3. GET CONTACTS — SUCCESS
def test_get_contacts_success(client: TestClient):
    user_data, headers = create_test_user(client)

    # Create two contacts
    c1_res = client.post(
        "/api/v1/contacts",
        json={"name": "First Contact", "phone_number": "1111111111", "relationship": "Doctor"},
        headers=headers,
    )
    assert c1_res.status_code == 201

    c2_res = client.post(
        "/api/v1/contacts",
        json={"name": "Second Contact", "phone_number": "2222222222", "relationship": "Neighbor"},
        headers=headers,
    )
    assert c2_res.status_code == 201

    # Fetch contacts
    get_res = client.get("/api/v1/contacts", headers=headers)
    assert get_res.status_code == 200
    contacts = get_res.json()
    assert len(contacts) == 2

    # Assert ownership
    for c in contacts:
        assert c["user_id"] == user_data["id"]

    # Verify deterministic ordering: created_at ascending
    assert contacts[0]["created_at"] <= contacts[1]["created_at"]
    assert contacts[0]["name"] == "First Contact"
    assert contacts[1]["name"] == "Second Contact"


# 4. GET CONTACTS — USER DATA ISOLATION
def test_get_contacts_user_data_isolation(client: TestClient):
    user_a, headers_a = create_test_user(client)
    user_b, headers_b = create_test_user(client)

    # Create contacts for both users
    res_a = client.post(
        "/api/v1/contacts",
        json={"name": "Contact of User A", "phone_number": "1234567890"},
        headers=headers_a,
    )
    contact_a_id = res_a.json()["id"]

    res_b = client.post(
        "/api/v1/contacts",
        json={"name": "Contact of User B", "phone_number": "0987654321"},
        headers=headers_b,
    )
    contact_b_id = res_b.json()["id"]

    # User A listing
    get_a = client.get("/api/v1/contacts", headers=headers_a)
    assert get_a.status_code == 200
    contacts_a = get_a.json()
    ids_a = [c["id"] for c in contacts_a]
    assert contact_a_id in ids_a
    assert contact_b_id not in ids_a

    # User B listing
    get_b = client.get("/api/v1/contacts", headers=headers_b)
    assert get_b.status_code == 200
    contacts_b = get_b.json()
    ids_b = [c["id"] for c in contacts_b]
    assert contact_b_id in ids_b
    assert contact_a_id not in ids_b


# 5. UPDATE CONTACT — SUCCESS
def test_update_contact_success(client: TestClient):
    user_data, headers = create_test_user(client)

    # Create initial contact
    create_res = client.post(
        "/api/v1/contacts",
        json={"name": "Initial Contact", "phone_number": "1111111111", "relationship": "Parent"},
        headers=headers,
    )
    contact_id = create_res.json()["id"]

    # Update contact
    update_payload = {
        "name": "Updated Contact",
        "phone_number": "9999999999",
        "relationship": "Sibling",
    }
    update_res = client.put(f"/api/v1/contacts/{contact_id}", json=update_payload, headers=headers)
    assert update_res.status_code == 200
    updated_data = update_res.json()

    # Verify updated fields
    assert updated_data["name"] == "Updated Contact"
    assert updated_data["phone_number"] == "9999999999"
    assert updated_data["relationship"] == "Sibling"

    # Verify id and user_id did not change
    assert updated_data["id"] == contact_id
    assert updated_data["user_id"] == user_data["id"]


# 6. UPDATE CONTACT — PARTIAL UPDATE
def test_update_contact_partial_update(client: TestClient):
    user_data, headers = create_test_user(client)

    create_res = client.post(
        "/api/v1/contacts",
        json={"name": "Original Name", "phone_number": "5555555555", "relationship": "Friend"},
        headers=headers,
    )
    contact_id = create_res.json()["id"]

    # Update only name
    update_res = client.put(
        f"/api/v1/contacts/{contact_id}",
        json={"name": "Only Name Changed"},
        headers=headers,
    )
    assert update_res.status_code == 200
    data = update_res.json()
    assert data["name"] == "Only Name Changed"
    assert data["phone_number"] == "5555555555"
    assert data["relationship"] == "Friend"


# 7. UPDATE CONTACT — CLEAR RELATIONSHIP
def test_update_contact_clear_relationship(client: TestClient):
    user_data, headers = create_test_user(client)

    create_res = client.post(
        "/api/v1/contacts",
        json={"name": "Relative Contact", "phone_number": "7777777777", "relationship": "Parent"},
        headers=headers,
    )
    contact_id = create_res.json()["id"]

    # Set relationship explicitly to null
    update_res = client.put(
        f"/api/v1/contacts/{contact_id}",
        json={"relationship": None},
        headers=headers,
    )
    assert update_res.status_code == 200
    data = update_res.json()
    assert data["relationship"] is None


# 8. UPDATE CONTACT — EMPTY UPDATE REJECTED
def test_update_contact_empty_update_rejected(client: TestClient):
    user_data, headers = create_test_user(client)

    create_res = client.post(
        "/api/v1/contacts",
        json={"name": "Valid Contact", "phone_number": "1234567890"},
        headers=headers,
    )
    contact_id = create_res.json()["id"]

    # Empty payload
    update_res = client.put(f"/api/v1/contacts/{contact_id}", json={}, headers=headers)
    assert update_res.status_code == 422


# 9. UPDATE CONTACT — EXPLICIT NULL FOR REQUIRED FIELDS REJECTED
def test_update_contact_null_for_required_fields_rejected(client: TestClient):
    user_data, headers = create_test_user(client)

    create_res = client.post(
        "/api/v1/contacts",
        json={"name": "Valid Contact", "phone_number": "1234567890"},
        headers=headers,
    )
    contact_id = create_res.json()["id"]

    # name: null
    res_null_name = client.put(
        f"/api/v1/contacts/{contact_id}",
        json={"name": None},
        headers=headers,
    )
    assert res_null_name.status_code == 422

    # phone_number: null
    res_null_phone = client.put(
        f"/api/v1/contacts/{contact_id}",
        json={"phone_number": None},
        headers=headers,
    )
    assert res_null_phone.status_code == 422


# 10. UPDATE CONTACT — NONEXISTENT CONTACT
def test_update_contact_nonexistent(client: TestClient):
    user_data, headers = create_test_user(client)
    nonexistent_id = str(uuid.uuid4())

    res = client.put(
        f"/api/v1/contacts/{nonexistent_id}",
        json={"name": "Does Not Matter"},
        headers=headers,
    )
    assert res.status_code == 404
    assert "Emergency contact not found" in res.json()["detail"]


# 11. UPDATE CONTACT — OWNERSHIP PROTECTION
def test_update_contact_ownership_protection(client: TestClient):
    user_a, headers_a = create_test_user(client)
    user_b, headers_b = create_test_user(client)

    # User B creates contact
    res_b = client.post(
        "/api/v1/contacts",
        json={"name": "User B Contact", "phone_number": "8888888888", "relationship": "Cousin"},
        headers=headers_b,
    )
    contact_b_id = res_b.json()["id"]

    # User A tries to update User B's contact
    res_unauthorized_update = client.put(
        f"/api/v1/contacts/{contact_b_id}",
        json={"name": "Hacked Name"},
        headers=headers_a,
    )
    assert res_unauthorized_update.status_code == 404

    # User B verifies contact is unchanged
    get_b = client.get("/api/v1/contacts", headers=headers_b)
    contacts_b = get_b.json()
    assert len(contacts_b) == 1
    assert contacts_b[0]["id"] == contact_b_id
    assert contacts_b[0]["name"] == "User B Contact"


# 12. DELETE CONTACT — SUCCESS
def test_delete_contact_success(client: TestClient):
    user_data, headers = create_test_user(client)

    create_res = client.post(
        "/api/v1/contacts",
        json={"name": "To Be Deleted", "phone_number": "1234567890"},
        headers=headers,
    )
    contact_id = create_res.json()["id"]

    # Delete
    del_res = client.delete(f"/api/v1/contacts/{contact_id}", headers=headers)
    assert del_res.status_code == 204
    assert not del_res.content

    # Confirm it is gone
    get_res = client.get("/api/v1/contacts", headers=headers)
    assert get_res.status_code == 200
    assert len(get_res.json()) == 0


# 13. DELETE CONTACT — NONEXISTENT CONTACT
def test_delete_contact_nonexistent(client: TestClient):
    user_data, headers = create_test_user(client)
    nonexistent_id = str(uuid.uuid4())

    del_res = client.delete(f"/api/v1/contacts/{nonexistent_id}", headers=headers)
    assert del_res.status_code == 404
    assert "Emergency contact not found" in del_res.json()["detail"]


# 14. DELETE CONTACT — OWNERSHIP PROTECTION
def test_delete_contact_ownership_protection(client: TestClient):
    user_a, headers_a = create_test_user(client)
    user_b, headers_b = create_test_user(client)

    # User B creates contact
    res_b = client.post(
        "/api/v1/contacts",
        json={"name": "Protected Contact", "phone_number": "9999999999"},
        headers=headers_b,
    )
    contact_b_id = res_b.json()["id"]

    # User A tries to delete User B's contact
    del_res = client.delete(f"/api/v1/contacts/{contact_b_id}", headers=headers_a)
    assert del_res.status_code == 404

    # User B verifies contact still exists
    get_b = client.get("/api/v1/contacts", headers=headers_b)
    contacts_b = get_b.json()
    assert len(contacts_b) == 1
    assert contacts_b[0]["id"] == contact_b_id


# 15. UNAUTHENTICATED ACCESS
def test_unauthenticated_access(client: TestClient):
    valid_uuid = str(uuid.uuid4())

    # POST
    res_post = client.post(
        "/api/v1/contacts",
        json={"name": "No Auth", "phone_number": "1234567890"},
    )
    assert res_post.status_code == 401

    # GET
    res_get = client.get("/api/v1/contacts")
    assert res_get.status_code == 401

    # PUT
    res_put = client.put(
        f"/api/v1/contacts/{valid_uuid}",
        json={"name": "No Auth"},
    )
    assert res_put.status_code == 401

    # DELETE
    res_del = client.delete(f"/api/v1/contacts/{valid_uuid}")
    assert res_del.status_code == 401


# 16. INVALID UUID
def test_invalid_uuid(client: TestClient):
    user_data, headers = create_test_user(client)

    # PUT with invalid UUID
    res_put = client.put(
        "/api/v1/contacts/not-a-valid-uuid",
        json={"name": "Test Name"},
        headers=headers,
    )
    assert res_put.status_code == 422

    # DELETE with invalid UUID
    res_del = client.delete(
        "/api/v1/contacts/not-a-valid-uuid",
        headers=headers,
    )
    assert res_del.status_code == 422


# 17. CREATE VALIDATION
def test_create_validation(client: TestClient):
    user_data, headers = create_test_user(client)

    # Missing name
    res1 = client.post(
        "/api/v1/contacts",
        json={"phone_number": "9876543210"},
        headers=headers,
    )
    assert res1.status_code == 422

    # Missing phone_number
    res2 = client.post(
        "/api/v1/contacts",
        json={"name": "Test Name"},
        headers=headers,
    )
    assert res2.status_code == 422

    # Empty/whitespace-only name
    res3 = client.post(
        "/api/v1/contacts",
        json={"name": "   ", "phone_number": "9876543210"},
        headers=headers,
    )
    assert res3.status_code == 422

    # Empty/whitespace-only phone_number
    res4 = client.post(
        "/api/v1/contacts",
        json={"name": "Test Name", "phone_number": "   "},
        headers=headers,
    )
    assert res4.status_code == 422

    # Name longer than 255 characters
    res5 = client.post(
        "/api/v1/contacts",
        json={"name": "A" * 256, "phone_number": "9876543210"},
        headers=headers,
    )
    assert res5.status_code == 422

    # Phone number longer than 32 characters
    res6 = client.post(
        "/api/v1/contacts",
        json={"name": "Test Name", "phone_number": "1" * 33},
        headers=headers,
    )
    assert res6.status_code == 422

    # Relationship longer than 100 characters
    res7 = client.post(
        "/api/v1/contacts",
        json={"name": "Test Name", "phone_number": "9876543210", "relationship": "R" * 101},
        headers=headers,
    )
    assert res7.status_code == 422


# 18. UPDATE VALIDATION
def test_update_validation(client: TestClient):
    user_data, headers = create_test_user(client)

    create_res = client.post(
        "/api/v1/contacts",
        json={"name": "Valid Contact", "phone_number": "9876543210"},
        headers=headers,
    )
    contact_id = create_res.json()["id"]

    # Whitespace-only name
    res1 = client.put(
        f"/api/v1/contacts/{contact_id}",
        json={"name": "   "},
        headers=headers,
    )
    assert res1.status_code == 422

    # Whitespace-only phone_number
    res2 = client.put(
        f"/api/v1/contacts/{contact_id}",
        json={"phone_number": "   "},
        headers=headers,
    )
    assert res2.status_code == 422

    # Name longer than 255
    res3 = client.put(
        f"/api/v1/contacts/{contact_id}",
        json={"name": "A" * 256},
        headers=headers,
    )
    assert res3.status_code == 422

    # Phone number longer than 32
    res4 = client.put(
        f"/api/v1/contacts/{contact_id}",
        json={"phone_number": "1" * 33},
        headers=headers,
    )
    assert res4.status_code == 422

    # Relationship longer than 100
    res5 = client.put(
        f"/api/v1/contacts/{contact_id}",
        json={"relationship": "R" * 101},
        headers=headers,
    )
    assert res5.status_code == 422


# 19. DELETE DOES NOT AFFECT OTHER USERS
def test_delete_does_not_affect_other_users(client: TestClient):
    user_a, headers_a = create_test_user(client)
    user_b, headers_b = create_test_user(client)

    # Create contacts for User A and User B
    res_a = client.post(
        "/api/v1/contacts",
        json={"name": "User A Contact", "phone_number": "1111111111"},
        headers=headers_a,
    )
    contact_a_id = res_a.json()["id"]

    res_b = client.post(
        "/api/v1/contacts",
        json={"name": "User B Contact", "phone_number": "2222222222"},
        headers=headers_b,
    )
    contact_b_id = res_b.json()["id"]

    # Delete User A's contact
    del_res = client.delete(f"/api/v1/contacts/{contact_a_id}", headers=headers_a)
    assert del_res.status_code == 204

    # Verify User A's list is empty
    get_a = client.get("/api/v1/contacts", headers=headers_a)
    assert len(get_a.json()) == 0

    # Verify User B's contact is completely unaffected
    get_b = client.get("/api/v1/contacts", headers=headers_b)
    contacts_b = get_b.json()
    assert len(contacts_b) == 1
    assert contacts_b[0]["id"] == contact_b_id
    assert contacts_b[0]["name"] == "User B Contact"
