"""Hash de contraseñas con Argon2id (nunca se guarda la contraseña en claro)."""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_hasher = PasswordHasher()

# Hash de una contraseña cualquiera: se verifica contra él cuando el email no existe,
# para que el login tarde lo mismo y no revele qué emails están registrados.
_DUMMY_HASH = _hasher.hash("maelstream-dummy-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """True si el hash usa parámetros antiguos y conviene regenerarlo al hacer login."""
    return _hasher.check_needs_rehash(password_hash)
