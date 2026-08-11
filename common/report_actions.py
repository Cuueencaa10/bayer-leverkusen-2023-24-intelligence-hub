"""Acciones comunes de impresión y descarga de informes."""

from __future__ import annotations

import streamlit as st


def render_report_actions(
    *,
    pdf_bytes: bytes,
    file_name: str,
    key_prefix: str,
) -> None:
    """Renderiza las acciones de impresión y exportación PDF."""

    if not isinstance(
        pdf_bytes,
        bytes,
    ):
        raise TypeError(
            "pdf_bytes debe ser un objeto bytes."
        )

    if not pdf_bytes.startswith(
        b"%PDF-"
    ):
        raise ValueError(
            "El contenido recibido no tiene "
            "una cabecera PDF válida."
        )

    if not file_name.lower().endswith(
        ".pdf"
    ):
        raise ValueError(
            "file_name debe terminar en .pdf."
        )

    if not key_prefix.strip():
        raise ValueError(
            "key_prefix no puede estar vacío."
        )


    print_col, pdf_col = (
        st.columns(2)
    )


    with print_col:

        print_requested = st.button(
            "Imprimir",
            key=(
                f"{key_prefix}_print"
            ),
            icon="🖨️",
            width="stretch",
            help=(
                "Abre el diálogo de impresión "
                "del navegador para la página actual."
            ),
        )


    with pdf_col:

        st.download_button(
            "Exportar a PDF",
            data=pdf_bytes,
            file_name=file_name,
            mime="application/pdf",
            key=(
                f"{key_prefix}_pdf"
            ),
            icon="📄",
            width="stretch",
            on_click="ignore",
            help=(
                "Descarga un informe PDF correspondiente "
                "a la selección actual."
            ),
        )


    if print_requested:

        st.html(
            """
            <script>
                window.print();
            </script>
            """,
            unsafe_allow_javascript=True,
        )
