"""Clave Ed25519 que firma los tokens.

La privada solo existe en el servidor. La pública se publica (``GET /auth/public-key``)
para que la app de escritorio pueda verificar tokens y permisos sin conexión.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from maelstream_cloud.config import get_settings


class SigningKeyMissingError(RuntimeError):
    pass


def load_or_create_private_key(path: Path, *, allow_create: bool) -> Ed25519PrivateKey:
    if path.exists():
        key = serialization.load_pem_private_key(path.read_bytes(), password=None)
        if not isinstance(key, Ed25519PrivateKey):
            raise SigningKeyMissingError(f"{path} no contiene una clave Ed25519")
        return key
    if not allow_create:
        raise SigningKeyMissingError(
            f"No existe la clave de firma {path}. En producción debe crearse y protegerse aparte."
        )
    key = Ed25519PrivateKey.generate()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    return key


@lru_cache(maxsize=1)
def get_private_key() -> Ed25519PrivateKey:
    s = get_settings()
    return load_or_create_private_key(s.jwt_private_key_file, allow_create=s.can_create_signing_key)


def get_public_key() -> Ed25519PublicKey:
    return get_private_key().public_key()


def public_key_pem() -> str:
    return (
        get_public_key()
        .public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode()
    )
