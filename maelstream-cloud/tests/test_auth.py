from datetime import timedelta

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from maelstream_cloud.config import get_settings
from maelstream_cloud.models import AuthSession, User
from maelstream_cloud.models.base import utcnow
from maelstream_cloud.security.keys import get_private_key
from tests.conftest import PASSWORD, bearer, login, register

# --- Registro --------------------------------------------------------------------------


def test_register_creates_user_with_normalized_email(client: TestClient) -> None:
    r = client.post(
        "/auth/register",
        json={"email": "  Juan@Correo.COM ", "password": PASSWORD, "display_name": "Juan"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["email"] == "juan@correo.com"
    assert body["display_name"] == "Juan"
    assert "password" not in r.text and "hash" not in r.text


def test_password_is_stored_hashed(client: TestClient, db: Session) -> None:
    register(client)
    user = db.scalar(select(User))
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


def test_register_duplicate_email_any_case(client: TestClient) -> None:
    assert register(client).status_code == 201
    r = register(client, email="JUAN@correo.com")
    assert r.status_code == 409


def test_register_rejects_weak_password(client: TestClient) -> None:
    for weak in ("corta", "aaaaaaaaaaaa", "          "):
        r = register(client, password=weak)
        assert r.status_code == 422, weak


def test_register_rejects_invalid_email(client: TestClient) -> None:
    assert register(client, email="no-es-un-email").status_code == 422


# --- Login y /me -----------------------------------------------------------------------


def test_login_returns_tokens_and_me_works(client: TestClient) -> None:
    register(client)
    r = login(client)
    assert r.status_code == 200, r.text
    tokens = r.json()
    assert tokens["token_type"] == "bearer"
    assert 0 < tokens["expires_in"] <= get_settings().access_token_ttl_minutes * 60

    me = client.get("/auth/me", headers=bearer(tokens["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "juan@correo.com"


def test_login_wrong_password_and_unknown_email_look_the_same(client: TestClient) -> None:
    register(client)
    wrong = login(client, password="OtraClave999")
    unknown = login(client, email="nadie@correo.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_login_inactive_user_forbidden(client: TestClient, db: Session) -> None:
    register(client)
    user = db.scalar(select(User))
    user.is_active = False
    db.commit()
    assert login(client).status_code == 403


def test_me_requires_valid_token(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers=bearer("basura")).status_code == 401


def test_me_rejects_expired_token(client: TestClient, db: Session) -> None:
    register(client)
    user = db.scalar(select(User))
    past = utcnow() - timedelta(hours=1)
    token = jwt.encode(
        {
            "sub": str(user.id),
            "iss": get_settings().jwt_issuer,
            "iat": past,
            "exp": past + timedelta(minutes=1),
            "typ": "access",
        },
        get_private_key(),
        algorithm="EdDSA",
    )
    r = client.get("/auth/me", headers=bearer(token))
    assert r.status_code == 401


def test_me_rejects_token_signed_by_another_key(client: TestClient, db: Session) -> None:
    register(client)
    user = db.scalar(select(User))
    now = utcnow()
    forged = jwt.encode(
        {
            "sub": str(user.id),
            "iss": get_settings().jwt_issuer,
            "iat": now,
            "exp": now + timedelta(minutes=5),
            "typ": "access",
        },
        Ed25519PrivateKey.generate(),
        algorithm="EdDSA",
    )
    assert client.get("/auth/me", headers=bearer(forged)).status_code == 401


# --- Refresh, rotación y logout --------------------------------------------------------


def test_refresh_rotates_token(client: TestClient) -> None:
    register(client)
    first = login(client).json()

    r = client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert r.status_code == 200, r.text
    second = r.json()
    assert second["refresh_token"] != first["refresh_token"]
    assert client.get("/auth/me", headers=bearer(second["access_token"])).status_code == 200

    # El refresh token anterior ya no sirve
    again = client.post("/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert again.status_code == 401


def test_reusing_rotated_token_revokes_all_sessions(client: TestClient, db: Session) -> None:
    register(client)
    stolen = login(client).json()["refresh_token"]
    legit = client.post("/auth/refresh", json={"refresh_token": stolen}).json()["refresh_token"]

    # El "ladrón" usa el token viejo → se cierran todas las sesiones, también la legítima
    assert client.post("/auth/refresh", json={"refresh_token": stolen}).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": legit}).status_code == 401
    assert all(s.revoked_at is not None for s in db.scalars(select(AuthSession)))


def test_logout_invalidates_refresh_token(client: TestClient) -> None:
    register(client)
    refresh_token = login(client).json()["refresh_token"]

    assert client.post("/auth/logout", json={"refresh_token": refresh_token}).status_code == 204
    assert client.post("/auth/refresh", json={"refresh_token": refresh_token}).status_code == 401
    # Repetir el logout no falla
    assert client.post("/auth/logout", json={"refresh_token": refresh_token}).status_code == 204


def test_expired_refresh_token_rejected(client: TestClient, db: Session) -> None:
    register(client)
    refresh_token = login(client).json()["refresh_token"]
    session = db.scalar(select(AuthSession))
    session.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert client.post("/auth/refresh", json={"refresh_token": refresh_token}).status_code == 401


def test_refresh_token_stored_only_as_hash(client: TestClient, db: Session) -> None:
    register(client)
    refresh_token = login(client).json()["refresh_token"]
    session = db.scalar(select(AuthSession))
    assert session.token_hash != refresh_token
    assert len(session.token_hash) == 64


# --- Clave pública ---------------------------------------------------------------------


def test_public_key_verifies_access_tokens(client: TestClient) -> None:
    register(client)
    access = login(client).json()["access_token"]
    pem = client.get("/auth/public-key").json()["public_key_pem"]
    public_key = serialization.load_pem_public_key(pem.encode())
    claims = jwt.decode(access, public_key, algorithms=["EdDSA"], issuer=get_settings().jwt_issuer)
    assert claims["typ"] == "access"


def test_health_reports_database(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"
