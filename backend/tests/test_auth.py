import uuid
import pytest
import httpx
from sqlalchemy import text

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models.credential import UserCredential
from app.models.enums import UserRole
from app.models.user import User
from app.models.volunteer import Volunteer


from fastapi.testclient import TestClient

@pytest.fixture(scope="module")
def client():
    """Create FastAPI test client."""
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def db():
    """Database session fixture."""
    session = SessionLocal()
    yield session
    session.close()


def test_health_check(client):
    """Test /api/v1/health endpoint."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"


def test_register_citizen(client, db):
    """Test successful citizen user registration."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    unique_email = f"citizen_{uuid.uuid4().hex[:6]}@example.com"
    payload = {
        "full_name": "Aarav Sharma",
        "phone_number": unique_phone,
        "email": unique_email,
        "password": "StrongPassword123!",
        "role": "CITIZEN",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["full_name"] == "Aarav Sharma"
    assert data["phone_number"] == unique_phone
    assert data["email"] == unique_email
    assert data["role"] == "CITIZEN"
    assert data["is_active"] is True
    assert "password" not in data
    assert "hashed_password" not in data

    # Verify credentials stored in user_credentials table
    user_id = uuid.UUID(data["id"])
    cred = db.query(UserCredential).filter(UserCredential.user_id == user_id).first()
    assert cred is not None
    assert cred.hashed_password != "StrongPassword123!"


def test_register_volunteer(client, db):
    """Test volunteer registration automatically initializes volunteer profile."""
    unique_phone = f"+9198{uuid.uuid4().hex[:8]}"
    payload = {
        "full_name": "Pooja Patel",
        "phone_number": unique_phone,
        "password": "VolunteerPassword123!",
        "role": "VOLUNTEER",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["role"] == "VOLUNTEER"

    # Verify volunteer profile created in volunteers table
    user_id = uuid.UUID(data["id"])
    vol = db.query(Volunteer).filter(Volunteer.user_id == user_id).first()
    assert vol is not None
    assert vol.is_available is True


def test_register_rejects_admin_role(client):
    """Test that public registration strictly prohibits ADMIN self-registration."""
    payload = {
        "full_name": "Malicious User",
        "phone_number": f"+9198{uuid.uuid4().hex[:8]}",
        "password": "Password123!",
        "role": "ADMIN",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 422
    assert "Administrator registration is not permitted" in response.text


def test_register_duplicate_phone(client):
    """Test duplicate phone registration returns 409 Conflict."""
    phone = f"+9198{uuid.uuid4().hex[:8]}"
    payload = {
        "full_name": "Original User",
        "phone_number": phone,
        "password": "Password123!",
    }
    res1 = client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    payload_dup = {
        "full_name": "Duplicate User",
        "phone_number": phone,
        "password": "Password456!",
    }
    res2 = client.post("/api/v1/auth/register", json=payload_dup)
    assert res2.status_code == 409
    assert "Phone number is already registered" in res2.json()["detail"]


def test_register_duplicate_email(client):
    """Test duplicate email registration returns 409 Conflict."""
    email = f"dup_{uuid.uuid4().hex[:6]}@example.com"
    payload1 = {
        "full_name": "User One",
        "phone_number": f"+9198{uuid.uuid4().hex[:8]}",
        "email": email,
        "password": "Password123!",
    }
    res1 = client.post("/api/v1/auth/register", json=payload1)
    assert res1.status_code == 201

    payload2 = {
        "full_name": "User Two",
        "phone_number": f"+9198{uuid.uuid4().hex[:8]}",
        "email": email,
        "password": "Password456!",
    }
    res2 = client.post("/api/v1/auth/register", json=payload2)
    assert res2.status_code == 409
    assert "Email address is already registered" in res2.json()["detail"]


def test_login_with_phone_success(client):
    """Test login using phone number returns valid JWT access token."""
    phone = f"+9198{uuid.uuid4().hex[:8]}"
    password = "LoginPass123!"
    client.post("/api/v1/auth/register", json={
        "full_name": "Login User",
        "phone_number": phone,
        "password": password,
    })

    res = client.post("/api/v1/auth/login", json={
        "identifier": phone,
        "password": password,
    })
    assert res.status_code == 200
    token_data = res.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"


def test_login_with_email_success(client):
    """Test login using email returns valid JWT access token."""
    phone = f"+9198{uuid.uuid4().hex[:8]}"
    email = f"login_{uuid.uuid4().hex[:6]}@example.com"
    password = "LoginPass456!"
    client.post("/api/v1/auth/register", json={
        "full_name": "Email Login User",
        "phone_number": phone,
        "email": email,
        "password": password,
    })

    res = client.post("/api/v1/auth/login", json={
        "identifier": email,
        "password": password,
    })
    assert res.status_code == 200
    token_data = res.json()
    assert "access_token" in token_data


def test_login_invalid_password(client):
    """Test login with incorrect password returns 401 Unauthorized."""
    phone = f"+9198{uuid.uuid4().hex[:8]}"
    client.post("/api/v1/auth/register", json={
        "full_name": "Wrong Pass User",
        "phone_number": phone,
        "password": "CorrectPassword123!",
    })

    res = client.post("/api/v1/auth/login", json={
        "identifier": phone,
        "password": "IncorrectPassword!",
    })
    assert res.status_code == 401
    assert "Incorrect phone/email or password" in res.json()["detail"]


def test_login_nonexistent_user(client):
    """Test login with unknown identifier returns 401 Unauthorized."""
    res = client.post("/api/v1/auth/login", json={
        "identifier": "+919999999999",
        "password": "SomePassword123!",
    })
    assert res.status_code == 401


def test_me_authenticated_flow(client):
    """Test /me returns profile for valid JWT."""
    phone = f"+9198{uuid.uuid4().hex[:8]}"
    password = "MePassword123!"
    reg_res = client.post("/api/v1/auth/register", json={
        "full_name": "Me Profile User",
        "phone_number": phone,
        "password": password,
    })
    user_id = reg_res.json()["id"]

    login_res = client.post("/api/v1/auth/login", json={
        "identifier": phone,
        "password": password,
    })
    token = login_res.json()["access_token"]

    # Valid authenticated request
    me_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["id"] == user_id
    assert me_data["full_name"] == "Me Profile User"
    assert me_data["phone_number"] == phone


def test_me_missing_or_invalid_token(client):
    """Test /me returns 401 when token is missing or malformed."""
    # Missing token
    res_no_token = client.get("/api/v1/auth/me")
    assert res_no_token.status_code == 401

    # Malformed token
    res_bad_token = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt-token"},
    )
    assert res_bad_token.status_code == 401


def test_role_based_authorization(client, db):
    """Test that role restriction prevents unauthorized access."""
    # 1. Citizen attempting to access admin-test -> 403 Forbidden
    citizen_phone = f"+9198{uuid.uuid4().hex[:8]}"
    citizen_pass = "CitizenPass123!"
    client.post("/api/v1/auth/register", json={
        "full_name": "Regular Citizen",
        "phone_number": citizen_phone,
        "password": citizen_pass,
        "role": "CITIZEN",
    })
    login_citizen = client.post("/api/v1/auth/login", json={
        "identifier": citizen_phone,
        "password": citizen_pass,
    })
    citizen_token = login_citizen.json()["access_token"]

    res_forbidden = client.get(
        "/api/v1/auth/admin-test",
        headers={"Authorization": f"Bearer {citizen_token}"},
    )
    assert res_forbidden.status_code == 403
    assert "Operation not permitted" in res_forbidden.json()["detail"]

    # 2. Admin accessing admin-test -> 200 OK
    admin_phone = f"+9198{uuid.uuid4().hex[:8]}"
    admin_pass = "AdminPass123!"
    admin_user = User(
        full_name="System Administrator",
        phone_number=admin_phone,
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(admin_user)
    db.flush()
    db.add(UserCredential(
        user_id=admin_user.id,
        hashed_password=hash_password(admin_pass),
    ))
    db.commit()

    login_admin = client.post("/api/v1/auth/login", json={
        "identifier": admin_phone,
        "password": admin_pass,
    })
    admin_token = login_admin.json()["access_token"]

    res_ok = client.get(
        "/api/v1/auth/admin-test",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["message"] == "Access granted: Administrator role verified"
    assert res_ok.json()["admin_name"] == "System Administrator"
