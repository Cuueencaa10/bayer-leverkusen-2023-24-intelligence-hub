"""Página de autenticación de la aplicación."""

from __future__ import annotations

import streamlit as st

from common.auth import (
    is_authenticated,
    login,
)


if is_authenticated():
    st.info(
        "La sesión ya está autenticada."
    )

    st.stop()


st.title(
    "Bayer Leverkusen 2023/24 Intelligence Hub"
)

st.subheader("Acceso")

st.write(
    "Introduce las credenciales de evaluación "
    "para acceder al área analítica."
)


with st.form(
    "login_form",
    clear_on_submit=False,
):
    username = st.text_input(
        "Usuario",
        autocomplete="username",
    )

    password = st.text_input(
        "Contraseña",
        type="password",
        autocomplete="current-password",
    )

    submitted = st.form_submit_button(
        "Iniciar sesión",
        use_container_width=True,
    )


if submitted:
    if login(
        username=username,
        password=password,
    ):
        st.rerun()

    else:
        st.error(
            "Usuario o contraseña incorrectos."
        )
