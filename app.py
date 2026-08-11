"""Punto de entrada de Bayer Leverkusen 2023/24 Intelligence Hub."""

from __future__ import annotations

import streamlit as st

from common.auth import (
    get_authenticated_username,
    initialize_auth_state,
    is_authenticated,
    logout,
)


st.set_page_config(
    page_title="Bayer Leverkusen 2023/24 Intelligence Hub",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)


initialize_auth_state()


if not is_authenticated():
    paginas = [
        st.Page(
            "pages/login.py",
            title="Acceso",
            icon="🔐",
            default=True,
        ),
    ]

else:
    st.sidebar.caption(
        "Sesión iniciada como "
        f"**{get_authenticated_username()}**"
    )

    if st.sidebar.button(
        "Cerrar sesión",
        use_container_width=True,
    ):
        logout()
        st.rerun()

    paginas = [
        st.Page(
            "pages/season.py",
            title="Temporada",
            icon="📊",
            default=True,
        ),
        st.Page(
            "pages/match_player.py",
            title="Partido / Jugador",
            icon="⚽",
        ),
    ]


navegacion = st.navigation(
    paginas,
    position="sidebar",
)

navegacion.run()
