from __future__ import annotations

import uuid
from urllib.parse import quote
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.device_token import DeviceToken
from app.models.enums import DevicePlatform
from app.services.device_token_service import (
    deregister_device_token,
    get_device_tokens_for_user,
    register_or_update_device_token,
)


@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db_session():
    """Database session fixture for checking database state."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def create_test_user(client: TestClient) -> tuple[dict, dict]:
    """Helper to register and login a test user, returning (user_data, auth_headers)."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"user_{uuid.uuid4().hex[:6]}@example.com"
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


# ============================================================================
# 1. Authenticated Android registration
# ============================================================================
def test_register_device_token_android_authenticated(client: TestClient, db_session):
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])
    token_str = f"fcm_android_token_{uuid.uuid4().hex}"

    res = client.post(
        "/api/v1/notifications/devices",
        json={"token": token_str, "platform": "ANDROID"},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["message"] == "Device token registered successfully"
    assert data["platform"] == "ANDROID"

    # Verify in DB
    db_record = db_session.query(DeviceToken).filter(DeviceToken.token == token_str).first()
    assert db_record is not None
    assert db_record.user_id == user_id
    assert db_record.platform == DevicePlatform.ANDROID


# ============================================================================
# 2. Authenticated iOS registration
# ============================================================================
def test_register_device_token_ios_authenticated(client: TestClient, db_session):
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])
    token_str = f"apns_ios_token_{uuid.uuid4().hex}"

    res = client.post(
        "/api/v1/notifications/devices",
        json={"token": token_str, "platform": "IOS"},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["message"] == "Device token registered successfully"
    assert data["platform"] == "IOS"

    db_record = db_session.query(DeviceToken).filter(DeviceToken.token == token_str).first()
    assert db_record is not None
    assert db_record.user_id == user_id
    assert db_record.platform == DevicePlatform.IOS


# ============================================================================
# 3. Missing or invalid token
# ============================================================================
def test_register_device_token_missing_or_invalid(client: TestClient):
    _, headers = create_test_user(client)

    # Missing token field
    res_missing = client.post(
        "/api/v1/notifications/devices",
        json={"platform": "ANDROID"},
        headers=headers,
    )
    assert res_missing.status_code == 422

    # Empty token string
    res_empty = client.post(
        "/api/v1/notifications/devices",
        json={"token": "", "platform": "ANDROID"},
        headers=headers,
    )
    assert res_empty.status_code == 422

    # Whitespace-only token string
    res_ws = client.post(
        "/api/v1/notifications/devices",
        json={"token": "   ", "platform": "ANDROID"},
        headers=headers,
    )
    assert res_ws.status_code == 422

    # Over 512 characters
    res_long = client.post(
        "/api/v1/notifications/devices",
        json={"token": "a" * 513, "platform": "ANDROID"},
        headers=headers,
    )
    assert res_long.status_code == 422


# ============================================================================
# 4. Unsupported platform
# ============================================================================
def test_register_device_token_unsupported_platform(client: TestClient):
    _, headers = create_test_user(client)

    res = client.post(
        "/api/v1/notifications/devices",
        json={"token": "valid_token_123", "platform": "WINDOWS"},
        headers=headers,
    )
    assert res.status_code == 422

    res_lower = client.post(
        "/api/v1/notifications/devices",
        json={"token": "valid_token_123", "platform": "web"},
        headers=headers,
    )
    assert res_lower.status_code == 422


# ============================================================================
# 5. Idempotent re-registration of the same token
# ============================================================================
def test_register_device_token_idempotent(client: TestClient, db_session):
    user_data, headers = create_test_user(client)
    user_id = uuid.UUID(user_data["id"])
    token_str = f"idempotent_token_{uuid.uuid4().hex}"

    # First registration
    res1 = client.post(
        "/api/v1/notifications/devices",
        json={"token": token_str, "platform": "ANDROID"},
        headers=headers,
    )
    assert res1.status_code == 200

    # Second registration with identical payload
    res2 = client.post(
        "/api/v1/notifications/devices",
        json={"token": token_str, "platform": "ANDROID"},
        headers=headers,
    )
    assert res2.status_code == 200
    assert res2.json()["platform"] == "ANDROID"

    # Verify only 1 record exists in DB
    count = db_session.query(DeviceToken).filter(DeviceToken.token == token_str).count()
    assert count == 1


# ============================================================================
# 6. Updating platform for an existing token
# ============================================================================
def test_register_device_token_updates_platform(client: TestClient, db_session):
    _, headers = create_test_user(client)
    token_str = f"switch_platform_token_{uuid.uuid4().hex}"

    # Register as ANDROID
    res1 = client.post(
        "/api/v1/notifications/devices",
        json={"token": token_str, "platform": "ANDROID"},
        headers=headers,
    )
    assert res1.status_code == 200

    # Re-register same token as IOS
    res2 = client.post(
        "/api/v1/notifications/devices",
        json={"token": token_str, "platform": "IOS"},
        headers=headers,
    )
    assert res2.status_code == 200
    assert res2.json()["platform"] == "IOS"

    # Verify platform was updated in DB
    db_record = db_session.query(DeviceToken).filter(DeviceToken.token == token_str).first()
    assert db_record is not None
    assert db_record.platform == DevicePlatform.IOS


# ============================================================================
# 7. Transferring token ownership between users
# ============================================================================
def test_register_device_token_ownership_transfer(client: TestClient, db_session):
    user_a_data, headers_a = create_test_user(client)
    user_b_data, headers_b = create_test_user(client)
    user_a_id = uuid.UUID(user_a_data["id"])
    user_b_id = uuid.UUID(user_b_data["id"])
    shared_device_token = f"shared_device_{uuid.uuid4().hex}"

    # User A registers the device
    res_a = client.post(
        "/api/v1/notifications/devices",
        json={"token": shared_device_token, "platform": "ANDROID"},
        headers=headers_a,
    )
    assert res_a.status_code == 200

    # Confirm User A owns it
    record_a = db_session.query(DeviceToken).filter(DeviceToken.token == shared_device_token).first()
    assert record_a is not None
    assert record_a.user_id == user_a_id

    # User B logs in on same device and registers the token
    res_b = client.post(
        "/api/v1/notifications/devices",
        json={"token": shared_device_token, "platform": "ANDROID"},
        headers=headers_b,
    )
    assert res_b.status_code == 200

    # Confirm ownership transferred to User B
    db_session.expire_all()
    record_b = db_session.query(DeviceToken).filter(DeviceToken.token == shared_device_token).first()
    assert record_b is not None
    assert record_b.user_id == user_b_id

    # User A should no longer have this token
    user_a_tokens = db_session.query(DeviceToken).filter(DeviceToken.user_id == user_a_id).all()
    assert all(t.token != shared_device_token for t in user_a_tokens)


# ============================================================================
# 8. Successful deregistration by the owner
# ============================================================================
def test_deregister_device_token_success(client: TestClient, db_session):
    _, headers = create_test_user(client)
    token_str = f"to_delete_{uuid.uuid4().hex}"

    # Register
    res_reg = client.post(
        "/api/v1/notifications/devices",
        json={"token": token_str, "platform": "ANDROID"},
        headers=headers,
    )
    assert res_reg.status_code == 200

    # Deregister
    res_del = client.delete(f"/api/v1/notifications/devices/{token_str}", headers=headers)
    assert res_del.status_code == 200
    assert res_del.json()["message"] == "Device token deregistered successfully"

    # Confirm deleted from DB
    db_record = db_session.query(DeviceToken).filter(DeviceToken.token == token_str).first()
    assert db_record is None


# ============================================================================
# 9. Deregistration of a missing token
# ============================================================================
def test_deregister_device_token_missing_returns_404(client: TestClient):
    _, headers = create_test_user(client)
    missing_token = f"non_existent_{uuid.uuid4().hex}"

    res = client.delete(f"/api/v1/notifications/devices/{missing_token}", headers=headers)
    assert res.status_code == 404
    assert res.json()["detail"] == "Device token not found"


# ============================================================================
# 10. Attempted deregistration of another user's token
# ============================================================================
def test_deregister_device_token_other_user_returns_404(client: TestClient, db_session):
    user_a_data, headers_a = create_test_user(client)
    _, headers_b = create_test_user(client)
    user_a_id = uuid.UUID(user_a_data["id"])
    token_str = f"user_a_token_{uuid.uuid4().hex}"

    # User A registers token
    res_reg = client.post(
        "/api/v1/notifications/devices",
        json={"token": token_str, "platform": "IOS"},
        headers=headers_a,
    )
    assert res_reg.status_code == 200

    # User B attempts to delete User A's token -> 404
    res_del = client.delete(f"/api/v1/notifications/devices/{token_str}", headers=headers_b)
    assert res_del.status_code == 404
    assert res_del.json()["detail"] == "Device token not found"

    # Token remains active and owned by User A
    db_record = db_session.query(DeviceToken).filter(DeviceToken.token == token_str).first()
    assert db_record is not None
    assert db_record.user_id == user_a_id


# ============================================================================
# 11. URL encoded token with special characters
# ============================================================================
def test_deregister_device_token_url_encoded(client: TestClient, db_session):
    _, headers = create_test_user(client)
    complex_token = f"fcm:token/with+special_chars-{uuid.uuid4().hex}"

    # Register
    res_reg = client.post(
        "/api/v1/notifications/devices",
        json={"token": complex_token, "platform": "ANDROID"},
        headers=headers,
    )
    assert res_reg.status_code == 200

    # Delete with URL encoding
    encoded = quote(complex_token, safe="")
    res_del = client.delete(f"/api/v1/notifications/devices/{encoded}", headers=headers)
    assert res_del.status_code == 200

    # Confirm deleted
    db_record = db_session.query(DeviceToken).filter(DeviceToken.token == complex_token).first()
    assert db_record is None


# ============================================================================
# 12. Unauthenticated registration and deletion
# ============================================================================
def test_device_token_unauthenticated_rejected(client: TestClient):
    # Registration unauthenticated
    res_reg = client.post(
        "/api/v1/notifications/devices",
        json={"token": "some_token", "platform": "ANDROID"},
    )
    assert res_reg.status_code == 401

    # Deletion unauthenticated
    res_del = client.delete("/api/v1/notifications/devices/some_token")
    assert res_del.status_code == 401


# ============================================================================
# 13. Service layer concurrency and conflict handling
# ============================================================================
def test_service_register_or_update_atomic_conflict(db_session, client: TestClient):
    user_a_data, _ = create_test_user(client)
    user_b_data, _ = create_test_user(client)
    user_a_id = uuid.UUID(user_a_data["id"])
    user_b_id = uuid.UUID(user_b_data["id"])
    token_str = f"atomic_token_{uuid.uuid4().hex}"

    # 1. Register for User A
    rec1 = register_or_update_device_token(
        db_session,
        user_id=user_a_id,
        token=token_str,
        platform=DevicePlatform.ANDROID,
    )
    db_session.commit()
    assert rec1.user_id == user_a_id
    assert rec1.platform == DevicePlatform.ANDROID

    # 2. Re-register for User B
    rec2 = register_or_update_device_token(
        db_session,
        user_id=user_b_id,
        token=token_str,
        platform=DevicePlatform.IOS,
    )
    db_session.commit()
    assert rec2.id == rec1.id  # Same primary key updated
    assert rec2.user_id == user_b_id
    assert rec2.platform == DevicePlatform.IOS


# ============================================================================
# 14. Existing notification API endpoints unaffected
# ============================================================================
def test_existing_notifications_api_unaffected(client: TestClient):
    _, headers = create_test_user(client)

    # List notifications
    res_list = client.get("/api/v1/notifications", headers=headers)
    assert res_list.status_code == 200
    assert isinstance(res_list.json(), list)

    # Unread count
    res_count = client.get("/api/v1/notifications/unread-count", headers=headers)
    assert res_count.status_code == 200
    assert "unread_count" in res_count.json()
