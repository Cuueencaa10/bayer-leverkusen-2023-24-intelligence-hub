"""Autenticación y gestión del estado de sesión de la aplicación."""

from __future__ import annotations

import hmac
import os
from pathlib import Path

from dotenv import load_dotenv

import streamlit as st


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=False)

AUTH_USERNAME = os.getenv("AUTH_USERNAME")
AUTH_PASSWORD = os.getenv("AUTH_PASSWORD")

if not AUTH_USERNAME or not AUTH_PASSWORD:
    raise RuntimeError(
        "Faltan AUTH_USERNAME o AUTH_PASSWORD en la configuración."
    )

SESSION_AUTHENTICATED = "auth_authenticated"
SESSION_USERNAME = "auth_username"


def initialize_auth_state() -> None:
    """Inicializa las claves de autenticación de la sesión."""

    if SESSION_AUTHENTICATED not in st.session_state:
        st.session_state[
            SESSION_AUTHENTICATED
        ] = False

    if SESSION_USERNAME not in st.session_state:
        st.session_state[
            SESSION_USERNAME
        ] = None


def is_authenticated() -> bool:
    """Indica si la sesión actual está autenticada."""

    initialize_auth_state()

    return bool(
        st.session_state[
            SESSION_AUTHENTICATED
        ]
    )


def authenticate(
    username: str,
    password: str,
) -> bool:
    """Comprueba las credenciales académicas requeridas."""

    username_ok = hmac.compare_digest(
        str(username),
        AUTH_USERNAME,
    )

    password_ok = hmac.compare_digest(
        str(password),
        AUTH_PASSWORD,
    )

    return (
        username_ok
        and password_ok
    )


def login(
    username: str,
    password: str,
) -> bool:
    """Autentica al usuario y actualiza el estado de sesión."""

    initialize_auth_state()

    if not authenticate(
        username,
        password,
    ):
        return False

    st.session_state[
        SESSION_AUTHENTICATED
    ] = True

    st.session_state[
        SESSION_USERNAME
    ] = AUTH_USERNAME

    return True


def logout() -> None:
    """Elimina el estado autenticado de la sesión."""

    st.session_state[
        SESSION_AUTHENTICATED
    ] = False

    st.session_state[
        SESSION_USERNAME
    ] = None


def get_authenticated_username() -> str | None:
    """Devuelve el usuario autenticado, si existe."""

    initialize_auth_state()

    return st.session_state[
        SESSION_USERNAME
    ]


def require_authentication() -> None:
    """Detiene una vista protegida cuando no existe autenticación."""

    if is_authenticated():
        return

    st.error(
        "Acceso restringido. "
        "Inicia sesión para consultar esta página."
    )

    st.stop()
