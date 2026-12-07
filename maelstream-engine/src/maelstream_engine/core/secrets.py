"""Secretos (tokens OAuth, claves) en el almacén seguro del sistema operativo.

En Windows es el Administrador de credenciales. En la base de datos solo se guarda
la *referencia* (``token_ref``), nunca el valor.
"""

from __future__ import annotations

from contextlib import suppress

import keyring
from keyring.errors import PasswordDeleteError

from maelstream_engine.core.config import APP_NAME

SERVICE_NAME = APP_NAME


def social_token_ref(profile_id: int, network: str, external_id: str) -> str:
    return f"profile:{profile_id}:{network}:{external_id}"


def set_secret(ref: str, value: str) -> None:
    keyring.set_password(SERVICE_NAME, ref, value)


def get_secret(ref: str) -> str | None:
    return keyring.get_password(SERVICE_NAME, ref)


def delete_secret(ref: str) -> None:
    with suppress(PasswordDeleteError):  # si ya no existía, no pasa nada
        keyring.delete_password(SERVICE_NAME, ref)
