"""Generación portable de informes PDF de la aplicación."""

from __future__ import annotations

from html import escape
from io import BytesIO
from pathlib import Path
from typing import Any, Mapping

import pandas as pd
import reportlab

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import (
    ParagraphStyle,
    getSampleStyleSheet,
)
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


REPORTLAB_EXPECTED_VERSION = "5.0.0"

PDF_FONT_REGULAR = "AppVera"
PDF_FONT_BOLD = "AppVeraBold"


class PDFGenerationError(RuntimeError):
    """Error producido durante la construcción de un informe PDF."""


# ---------------------------------------------------------------------
# Atribución StatsBomb Open Data
# ---------------------------------------------------------------------

STATSBOMB_LOGO_PATH = (
    Path(__file__).resolve().parents[1]
    / "assets"
    / "statsbomb_logo.png"
)


def _statsbomb_logo_flowable() -> Image:
    """Construye el logotipo de atribución de StatsBomb."""

    if not STATSBOMB_LOGO_PATH.is_file():
        raise PDFGenerationError(
            "No se encuentra el logotipo de atribución "
            "de StatsBomb Open Data."
        )

    logo_width = 36 * mm

    logo_height = (
        logo_width
        * 943
        / 5885
    )

    return Image(
        str(STATSBOMB_LOGO_PATH),
        width=logo_width,
        height=logo_height,
    )


# ---------------------------------------------------------------------
# Fuentes tipográficas
# ---------------------------------------------------------------------

def _reportlab_root() -> Path:
    """Devuelve la raíz instalada de ReportLab."""

    return (
        Path(reportlab.__file__)
        .resolve()
        .parent
    )


def _register_fonts() -> None:
    """Registra las fuentes Vera incluidas en ReportLab."""

    font_dir = (
        _reportlab_root()
        / "fonts"
    )

    regular = (
        font_dir
        / "Vera.ttf"
    )

    bold = (
        font_dir
        / "VeraBd.ttf"
    )

    if not regular.is_file():
        raise PDFGenerationError(
            f"No se encuentra la fuente portable: {regular}"
        )

    if not bold.is_file():
        raise PDFGenerationError(
            f"No se encuentra la fuente portable: {bold}"
        )

    registered = set(
        pdfmetrics.getRegisteredFontNames()
    )

    if PDF_FONT_REGULAR not in registered:
        pdfmetrics.registerFont(
            TTFont(
                PDF_FONT_REGULAR,
                str(regular),
            )
        )

    if PDF_FONT_BOLD not in registered:
        pdfmetrics.registerFont(
            TTFont(
                PDF_FONT_BOLD,
                str(bold),
            )
        )


# ---------------------------------------------------------------------
# Estilos comunes
# ---------------------------------------------------------------------

def _build_styles() -> dict[str, ParagraphStyle]:
    """Construye los estilos tipográficos del documento."""

    _register_fonts()

    sample = getSampleStyleSheet()

    return {
        "title": ParagraphStyle(
            "AppTitle",
            parent=sample["Title"],
            fontName=PDF_FONT_BOLD,
            fontSize=17,
            leading=21,
            alignment=TA_CENTER,
            spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "AppSubtitle",
            parent=sample["BodyText"],
            fontName=PDF_FONT_REGULAR,
            fontSize=8.5,
            leading=12,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#5F6673"),
            spaceAfter=9,
        ),
        "heading": ParagraphStyle(
            "AppHeading",
            parent=sample["Heading2"],
            fontName=PDF_FONT_BOLD,
            fontSize=11.5,
            leading=14,
            spaceBefore=5,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "AppBody",
            parent=sample["BodyText"],
            fontName=PDF_FONT_REGULAR,
            fontSize=8.5,
            leading=12,
        ),
        "body_bold": ParagraphStyle(
            "AppBodyBold",
            parent=sample["BodyText"],
            fontName=PDF_FONT_BOLD,
            fontSize=8.5,
            leading=12,
        ),
        "small": ParagraphStyle(
            "AppSmall",
            parent=sample["BodyText"],
            fontName=PDF_FONT_REGULAR,
            fontSize=7,
            leading=9,
            textColor=colors.HexColor("#676E7A"),
        ),
    }


# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------

def _safe_text(value: Any) -> str:
    """Convierte un valor en texto seguro para Paragraph."""

    if value is None:
        return ""

    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass

    return escape(
        str(value)
    )


def _fmt_number(
    value: Any,
    decimals: int = 2,
) -> str:
    """Formatea un valor numérico tolerando nulos."""

    try:
        if pd.isna(value):
            return "-"
    except (TypeError, ValueError):
        pass

    try:
        return f"{float(value):.{decimals}f}"
    except (TypeError, ValueError):
        return str(value)


def _fmt_int(value: Any) -> str:
    """Formatea un valor como entero."""

    try:
        if pd.isna(value):
            return "-"
    except (TypeError, ValueError):
        pass

    try:
        return str(
            int(
                round(
                    float(value)
                )
            )
        )
    except (TypeError, ValueError):
        return str(value)


def _make_paragraph(
    value: Any,
    style: ParagraphStyle,
) -> Paragraph:
    """Construye un Paragraph escapando contenido dinámico."""

    return Paragraph(
        _safe_text(value),
        style,
    )


def _table_style(
    header_background: str = "#E9EEF6",
    font_size: float = 7.0,
) -> TableStyle:
    """Estilo base de tablas."""

    return TableStyle(
        [
            (
                "FONTNAME",
                (0, 0),
                (-1, -1),
                PDF_FONT_REGULAR,
            ),
            (
                "FONTNAME",
                (0, 0),
                (-1, 0),
                PDF_FONT_BOLD,
            ),
            (
                "FONTSIZE",
                (0, 0),
                (-1, -1),
                font_size,
            ),
            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor(
                    header_background
                ),
            ),
            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.30,
                colors.HexColor(
                    "#B8C0CC"
                ),
            ),
            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE",
            ),
            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                4,
            ),
            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                4,
            ),
        ]
    )


def _draw_footer(
    canvas,
    doc,
) -> None:
    """Dibuja el pie de página común."""

    canvas.saveState()

    canvas.setFont(
        PDF_FONT_REGULAR,
        6.5,
    )

    canvas.setFillColor(
        colors.HexColor(
            "#626975"
        )
    )

    canvas.drawCentredString(
        doc.pagesize[0] / 2,
        7 * mm,
        (
            "Bayer Leverkusen 2023/24 Intelligence Hub"
            f" - página {doc.page}"
        ),
    )

    canvas.restoreState()


def _build_document_bytes(
    story: list,
    *,
    title: str,
    pagesize=A4,
) -> bytes:
    """Construye un documento y devuelve sus bytes."""

    _register_fonts()

    buffer = BytesIO()

    try:
        document = SimpleDocTemplate(
            buffer,
            pagesize=pagesize,
            rightMargin=14 * mm,
            leftMargin=14 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title=title,
            author=(
                "Bayer Leverkusen 2023/24 "
                "Intelligence Hub"
            ),
        )

        document.build(
            story,
            onFirstPage=_draw_footer,
            onLaterPages=_draw_footer,
        )

        pdf_bytes = (
            buffer.getvalue()
        )

    except Exception as exc:
        raise PDFGenerationError(
            "No se ha podido construir el informe PDF."
        ) from exc

    finally:
        buffer.close()

    validation = validate_pdf_bytes(
        pdf_bytes
    )

    if not validation["valid"]:
        raise PDFGenerationError(
            "ReportLab generó un documento "
            "que no supera la validación binaria."
        )

    return pdf_bytes


def validate_pdf_bytes(
    pdf_bytes: bytes,
) -> dict[str, Any]:
    """Valida contratos binarios mínimos de un documento PDF."""

    header_ok = (
        isinstance(
            pdf_bytes,
            bytes,
        )
        and
        pdf_bytes.startswith(
            b"%PDF-"
        )
    )

    eof_ok = (
        isinstance(
            pdf_bytes,
            bytes,
        )
        and
        b"%%EOF"
        in pdf_bytes[-1024:]
    )

    size_ok = (
        isinstance(
            pdf_bytes,
            bytes,
        )
        and
        len(pdf_bytes)
        > 5_000
    )

    return {
        "header_ok": header_ok,
        "eof_ok": eof_ok,
        "size_ok": size_ok,
        "size_bytes": (
            len(pdf_bytes)
            if isinstance(
                pdf_bytes,
                bytes,
            )
            else 0
        ),
        "valid": (
            header_ok
            and
            eof_ok
            and
            size_ok
        ),
    }


def _summary_bar_chart(
    labels: list[str],
    values: list[float],
    *,
    width: int = 430,
    height: int = 180,
) -> Drawing:
    """Construye un gráfico vectorial de barras."""

    drawing = Drawing(
        width,
        height,
    )

    chart = VerticalBarChart()

    chart.x = 45
    chart.y = 35
    chart.height = 110
    chart.width = width - 90

    chart.data = [
        [
            float(value)
            for value in values
        ]
    ]

    chart.categoryAxis.categoryNames = (
        labels
    )

    maximum = max(
        [
            float(value)
            for value in values
        ]
        + [1.0]
    )

    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = (
        maximum
        * 1.18
    )

    chart.barLabelFormat = "%.2f"
    chart.barLabels.fontName = (
        PDF_FONT_REGULAR
    )
    chart.barLabels.fontSize = 6.5
    chart.barLabels.nudge = 7

    chart.categoryAxis.labels.fontName = (
        PDF_FONT_REGULAR
    )
    chart.categoryAxis.labels.fontSize = 6.5

    chart.valueAxis.labels.fontName = (
        PDF_FONT_REGULAR
    )
    chart.valueAxis.labels.fontSize = 6

    drawing.add(
        chart
    )

    return drawing


# ---------------------------------------------------------------------
# Informe de temporada
# ---------------------------------------------------------------------

def build_season_report_pdf(
    *,
    season_matches: pd.DataFrame,
    summary: Mapping[str, Any],
    filters: Mapping[str, Any],
    interpretation: str,
    openligadb_metadata: Mapping[str, Any],
) -> bytes:
    """Genera el PDF correspondiente al filtro actual de Temporada."""

    if season_matches.empty:
        raise PDFGenerationError(
            "No se puede generar un informe "
            "de temporada sin partidos."
        )

    styles = _build_styles()

    story = []

    story.append(
        Paragraph(
            "Bayer Leverkusen 2023/24 Intelligence Hub",
            styles["title"],
        )
    )

    story.append(
        Paragraph(
            "Informe de Temporada - Bundesliga 2023/24",
            styles["subtitle"],
        )
    )


    # Fuentes
    story.append(
        Paragraph(
            "Fuentes de datos",
            styles["heading"],
        )
    )

    story.append(
        _statsbomb_logo_flowable()
    )

    story.append(
        Spacer(
            1,
            1.5 * mm,
        )
    )

    source_table = Table(
        [
            [
                "Fuente",
                "Uso",
            ],
            [
                "StatsBomb Open Data / SQLite",
                (
                    "Métricas de rendimiento "
                    "en modo de solo lectura"
                ),
            ],
            [
                "OpenLigaDB",
                (
                    "Contexto competitivo y resultados "
                    f"- origen: "
                    f"{openligadb_metadata.get('source_used', '-')}"
                ),
            ],
        ],
        colWidths=[
            65 * mm,
            115 * mm,
        ],
    )

    source_table.setStyle(
        _table_style(
            font_size=7.5
        )
    )

    story.append(
        source_table
    )

    story.append(
        Spacer(
            1,
            4 * mm,
        )
    )


    # Filtros
    story.append(
        Paragraph(
            "Filtros aplicados",
            styles["heading"],
        )
    )

    filter_rows = [
        [
            "Criterio",
            "Selección",
        ]
    ]

    for key, value in filters.items():

        if isinstance(
            value,
            (list, tuple, set),
        ):
            rendered = (
                ", ".join(
                    str(item)
                    for item in value
                )
                if value
                else "Todos"
            )
        else:
            rendered = str(
                value
            )

        filter_rows.append(
            [
                str(key),
                rendered,
            ]
        )

    filter_table = Table(
        filter_rows,
        colWidths=[
            55 * mm,
            125 * mm,
        ],
    )

    filter_table.setStyle(
        _table_style(
            font_size=7.5
        )
    )

    story.append(
        filter_table
    )

    story.append(
        Spacer(
            1,
            4 * mm,
        )
    )


    # KPIs
    story.append(
        Paragraph(
            "Resumen del periodo seleccionado",
            styles["heading"],
        )
    )

    xg_difference = (
        float(
            summary["xg"]
        )
        -
        float(
            summary["xg_against"]
        )
    )

    kpi_data = [
        [
            "Partidos",
            "Puntos",
            "Goles",
            "Balance xG",
            "Field Tilt",
            "PPDA",
        ],
        [
            _fmt_int(
                summary["matches"]
            ),
            _fmt_int(
                summary["points"]
            ),
            _fmt_int(
                summary["goals_for"]
            ),
            _fmt_number(
                xg_difference,
                2,
            ),
            (
                _fmt_number(
                    summary[
                        "average_field_tilt_pct"
                    ],
                    1,
                )
                + " %"
            ),
            _fmt_number(
                summary[
                    "average_ppda"
                ],
                2,
            ),
        ],
    ]

    kpi_table = Table(
        kpi_data,
        colWidths=[
            30 * mm,
            30 * mm,
            30 * mm,
            32 * mm,
            32 * mm,
            26 * mm,
        ],
    )

    kpi_table.setStyle(
        _table_style(
            font_size=7.5
        )
    )

    story.append(
        kpi_table
    )

    story.append(
        Spacer(
            1,
            4 * mm,
        )
    )


    expectation_data = [
        [
            "Indicador",
            "Real",
            "Esperado",
            "Diferencia",
        ],
        [
            "Puntos",
            _fmt_int(
                summary["points"]
            ),
            _fmt_number(
                summary["xpoints"],
                2,
            ),
            _fmt_number(
                summary[
                    "points_minus_xpoints"
                ],
                2,
            ),
        ],
        [
            "Goles",
            _fmt_int(
                summary["goals_for"]
            ),
            _fmt_number(
                summary["xg"],
                2,
            ),
            _fmt_number(
                summary[
                    "goals_minus_xg"
                ],
                2,
            ),
        ],
    ]

    expectation_table = Table(
        expectation_data,
        colWidths=[
            55 * mm,
            40 * mm,
            45 * mm,
            40 * mm,
        ],
    )

    expectation_table.setStyle(
        _table_style(
            font_size=7.5
        )
    )

    story.append(
        expectation_table
    )

    story.append(
        Spacer(
            1,
            4 * mm,
        )
    )


    story.append(
        Paragraph(
            "<b>Lectura descriptiva:</b> "
            + _safe_text(
                interpretation
            ),
            styles["body"],
        )
    )

    story.append(
        Paragraph(
            (
                "La interpretación es descriptiva "
                "y no implica una relación causal."
            ),
            styles["small"],
        )
    )

    story.append(
        Spacer(
            1,
            5 * mm,
        )
    )


    # Gráfico comparativo
    story.append(
        KeepTogether(
            [
                Paragraph(
                    "Resultado real frente a expectativa",
                    styles["heading"],
                ),
                _summary_bar_chart(
                    labels=[
                        "Puntos",
                        "xPoints",
                        "Goles",
                        "xG",
                    ],
                    values=[
                        float(
                            summary["points"]
                        ),
                        float(
                            summary["xpoints"]
                        ),
                        float(
                            summary["goals_for"]
                        ),
                        float(
                            summary["xg"]
                        ),
                    ],
                ),
            ]
        )
    )


    story.append(
        PageBreak()
    )


    # Detalle
    story.append(
        Paragraph(
            "Detalle de partidos",
            styles["heading"],
        )
    )

    detail_rows = [
        [
            "J",
            "Fecha",
            "Partido",
            "Cond.",
            "Res.",
            "Pts",
            "xG",
            "xGA",
            "xPts",
            "FT %",
            "PPDA",
        ]
    ]

    ordered_matches = (
        season_matches
        .sort_values(
            [
                "match_week",
                "statsbomb_match_id",
            ]
        )
    )

    for row in ordered_matches.itertuples(
        index=False
    ):

        match_date = getattr(
            row,
            "match_date",
            None,
        )

        if isinstance(
            match_date,
            pd.Timestamp,
        ):
            date_text = (
                match_date.strftime(
                    "%d/%m/%Y"
                )
            )
        else:
            date_text = str(
                match_date
            )

        detail_rows.append(
            [
                _fmt_int(
                    getattr(
                        row,
                        "match_week"
                    )
                ),
                date_text,
                str(
                    getattr(
                        row,
                        "match_label"
                    )
                ),
                str(
                    getattr(
                        row,
                        "bayer_condition"
                    )
                ),
                str(
                    getattr(
                        row,
                        "bayer_result"
                    )
                ),
                _fmt_int(
                    getattr(
                        row,
                        "bayer_points"
                    )
                ),
                _fmt_number(
                    getattr(
                        row,
                        "xg"
                    ),
                    2,
                ),
                _fmt_number(
                    getattr(
                        row,
                        "xg_against"
                    ),
                    2,
                ),
                _fmt_number(
                    getattr(
                        row,
                        "xpoints"
                    ),
                    2,
                ),
                _fmt_number(
                    getattr(
                        row,
                        "field_tilt_pct"
                    ),
                    1,
                ),
                _fmt_number(
                    getattr(
                        row,
                        "ppda"
                    ),
                    2,
                ),
            ]
        )

    detail_table = LongTable(
        detail_rows,
        repeatRows=1,
        colWidths=[
            9 * mm,
            19 * mm,
            70 * mm,
            20 * mm,
            21 * mm,
            11 * mm,
            14 * mm,
            14 * mm,
            14 * mm,
            15 * mm,
            15 * mm,
        ],
    )

    detail_table.setStyle(
        _table_style(
            font_size=6.2
        )
    )

    story.append(
        detail_table
    )


    return _build_document_bytes(
        story,
        title=(
            "Informe de Temporada - "
            "Bayer Leverkusen 2023/24"
        ),
        pagesize=landscape(
            A4
        ),
    )


# ---------------------------------------------------------------------
# Informe Partido / Jugador
# ---------------------------------------------------------------------

def build_match_player_report_pdf(
    *,
    match_context: Mapping[str, Any],
    goals_openliga: pd.DataFrame,
    eligible_players: pd.DataFrame,
    player_match: Mapping[str, Any],
    player_season: Mapping[str, Any],
    metric_label: str,
    metric_column: str,
    minimum_minutes: int,
    openligadb_metadata: Mapping[str, Any],
) -> bytes:
    """Genera el PDF de la selección actual de Partido/Jugador."""

    if eligible_players.empty:
        raise PDFGenerationError(
            "No se puede generar el informe "
            "sin jugadores elegibles."
        )

    if metric_column not in eligible_players.columns:
        raise PDFGenerationError(
            "La métrica seleccionada no existe "
            "en la capa jugador-partido."
        )

    if metric_column not in player_season:
        raise PDFGenerationError(
            "La métrica seleccionada no existe "
            "en la referencia estacional."
        )

    styles = _build_styles()

    story = []

    story.append(
        Paragraph(
            "Bayer Leverkusen 2023/24 Intelligence Hub",
            styles["title"],
        )
    )

    story.append(
        Paragraph(
            "Informe de Partido / Jugador",
            styles["subtitle"],
        )
    )


    # Fuentes
    story.append(
        Paragraph(
            "Fuentes de datos",
            styles["heading"],
        )
    )

    story.append(
        _statsbomb_logo_flowable()
    )

    story.append(
        Spacer(
            1,
            1.5 * mm,
        )
    )

    source_table = Table(
        [
            [
                "Fuente",
                "Uso",
            ],
            [
                "StatsBomb Open Data / SQLite",
                "Métricas individuales de rendimiento",
            ],
            [
                "OpenLigaDB",
                (
                    "Contexto, marcador y goles "
                    f"- origen: "
                    f"{openligadb_metadata.get('source_used', '-')}"
                ),
            ],
        ],
        colWidths=[
            65 * mm,
            115 * mm,
        ],
    )

    source_table.setStyle(
        _table_style(
            font_size=7.5
        )
    )

    story.append(
        source_table
    )

    story.append(
        Spacer(
            1,
            4 * mm,
        )
    )


    # Contexto
    story.append(
        Paragraph(
            "Contexto del partido",
            styles["heading"],
        )
    )

    context_rows = [
        [
            "Partido",
            _safe_text(
                match_context.get(
                    "match_label",
                    ""
                )
            ),
        ],
        [
            "Jornada",
            _fmt_int(
                match_context.get(
                    "match_week"
                )
            ),
        ],
        [
            "Condición Bayer",
            _safe_text(
                match_context.get(
                    "bayer_condition",
                    ""
                )
            ),
        ],
        [
            "Resultado Bayer",
            _safe_text(
                match_context.get(
                    "bayer_result",
                    ""
                )
            ),
        ],
        [
            "Marcador",
            (
                _fmt_int(
                    match_context.get(
                        "home_goals"
                    )
                )
                + "-"
                + _fmt_int(
                    match_context.get(
                        "away_goals"
                    )
                )
            ),
        ],
    ]

    context_table = Table(
        context_rows,
        colWidths=[
            48 * mm,
            132 * mm,
        ],
    )

    context_table.setStyle(
        _table_style(
            header_background="#F3F5F8",
            font_size=7.5,
        )
    )

    story.append(
        context_table
    )

    story.append(
        Spacer(
            1,
            4 * mm,
        )
    )


    # Goles
    story.append(
        Paragraph(
            "Secuencia de goles - OpenLigaDB",
            styles["heading"],
        )
    )

    if goals_openliga.empty:

        story.append(
            Paragraph(
                "El partido no contiene objetos de gol.",
                styles["body"],
            )
        )

    else:

        goals_rows = [
            [
                "Min.",
                "Goleador",
                "Marcador",
                "Penalti",
                "Autogol",
            ]
        ]

        ordered_goals = (
            goals_openliga
            .sort_values(
                [
                    "match_minute",
                    "goal_id",
                ],
                na_position="last",
            )
        )

        for goal in ordered_goals.itertuples(
            index=False
        ):

            goals_rows.append(
                [
                    _fmt_int(
                        getattr(
                            goal,
                            "match_minute"
                        )
                    ),
                    str(
                        getattr(
                            goal,
                            "goal_getter_name"
                        )
                    ),
                    (
                        _fmt_int(
                            getattr(
                                goal,
                                "score_team1"
                            )
                        )
                        + "-"
                        + _fmt_int(
                            getattr(
                                goal,
                                "score_team2"
                            )
                        )
                    ),
                    (
                        "Sí"
                        if bool(
                            getattr(
                                goal,
                                "is_penalty"
                            )
                        )
                        else "No"
                    ),
                    (
                        "Sí"
                        if bool(
                            getattr(
                                goal,
                                "is_own_goal"
                            )
                        )
                        else "No"
                    ),
                ]
            )

        goals_table = Table(
            goals_rows,
            colWidths=[
                18 * mm,
                70 * mm,
                32 * mm,
                30 * mm,
                30 * mm,
            ],
        )

        goals_table.setStyle(
            _table_style(
                font_size=7.5
            )
        )

        story.append(
            goals_table
        )


    story.append(
        PageBreak()
    )


    # Jugador
    story.append(
        Paragraph(
            "Comparación individual",
            styles["heading"],
        )
    )

    player_name = str(
        player_match.get(
            "player_name",
            "-"
        )
    )

    match_metric = float(
        player_match[
            metric_column
        ]
    )

    season_metric = float(
        player_season[
            metric_column
        ]
    )

    player_rows = [
        [
            "Jugador",
            player_name,
        ],
        [
            "Posición partido",
            str(
                player_match.get(
                    "position_name",
                    "-"
                )
            ),
        ],
        [
            "Posición temporada",
            str(
                player_season.get(
                    "primary_position_name",
                    "-"
                )
            ),
        ],
        [
            "Minutos partido",
            _fmt_number(
                player_match.get(
                    "minutes_played"
                ),
                1,
            ),
        ],
        [
            "Minutos temporada",
            _fmt_number(
                player_season.get(
                    "minutes"
                ),
                0,
            ),
        ],
        [
            "xG partido",
            _fmt_number(
                player_match.get(
                    "xg"
                ),
                2,
            ),
        ],
        [
            "xA partido",
            _fmt_number(
                player_match.get(
                    "xa"
                ),
                2,
            ),
        ],
        [
            metric_label + " - partido",
            _fmt_number(
                match_metric,
                2,
            ),
        ],
        [
            metric_label + " - temporada",
            _fmt_number(
                season_metric,
                2,
            ),
        ],
        [
            "Diferencia partido-temporada",
            _fmt_number(
                match_metric
                - season_metric,
                2,
            ),
        ],
    ]

    player_table = Table(
        player_rows,
        colWidths=[
            72 * mm,
            108 * mm,
        ],
    )

    player_table.setStyle(
        _table_style(
            header_background="#F3F5F8",
            font_size=7.5,
        )
    )

    story.append(
        player_table
    )

    story.append(
        Paragraph(
            (
                "Comparación descriptiva. "
                f"Umbral del partido: {int(minimum_minutes)} minutos. "
                "La referencia estacional se utiliza únicamente "
                "para jugadores elegibles con al menos 450 minutos."
            ),
            styles["small"],
        )
    )

    story.append(
        Spacer(
            1,
            5 * mm,
        )
    )


    # Gráfico partido vs temporada
    story.append(
        KeepTogether(
            [
                Paragraph(
                    (
                        f"{_safe_text(player_name)} - "
                        f"{_safe_text(metric_label)}"
                    ),
                    styles["heading"],
                ),
                _summary_bar_chart(
                    labels=[
                        "Partido",
                        "Temporada",
                    ],
                    values=[
                        match_metric,
                        season_metric,
                    ],
                    width=360,
                    height=170,
                ),
            ]
        )
    )


    story.append(
        PageBreak()
    )


    # Ranking
    story.append(
        Paragraph(
            (
                "Ranking del partido - "
                + _safe_text(
                    metric_label
                )
            ),
            styles["heading"],
        )
    )

    ranking = (
        eligible_players
        .sort_values(
            metric_column,
            ascending=False,
        )
        .copy()
    )

    ranking_rows = [
        [
            "#",
            "Jugador",
            "Posición",
            "Min.",
            metric_label,
            "xG",
            "xA",
            "Prog.",
            "Pres.",
        ]
    ]

    for position, row in enumerate(
        ranking.itertuples(
            index=False
        ),
        start=1,
    ):

        ranking_rows.append(
            [
                str(position),
                str(
                    getattr(
                        row,
                        "player_name"
                    )
                ),
                str(
                    getattr(
                        row,
                        "position_name"
                    )
                ),
                _fmt_number(
                    getattr(
                        row,
                        "minutes_played"
                    ),
                    1,
                ),
                _fmt_number(
                    getattr(
                        row,
                        metric_column
                    ),
                    2,
                ),
                _fmt_number(
                    getattr(
                        row,
                        "xg"
                    ),
                    2,
                ),
                _fmt_number(
                    getattr(
                        row,
                        "xa"
                    ),
                    2,
                ),
                _fmt_int(
                    getattr(
                        row,
                        "progressive_actions"
                    )
                ),
                _fmt_int(
                    getattr(
                        row,
                        "pressures"
                    )
                ),
            ]
        )

    ranking_table = LongTable(
        ranking_rows,
        repeatRows=1,
        colWidths=[
            10 * mm,
            43 * mm,
            45 * mm,
            18 * mm,
            31 * mm,
            14 * mm,
            14 * mm,
            17 * mm,
            17 * mm,
        ],
    )

    ranking_table.setStyle(
        _table_style(
            font_size=6.5
        )
    )

    story.append(
        ranking_table
    )

    story.append(
        Spacer(
            1,
            5 * mm,
        )
    )


    story.append(
        Paragraph(
            (
                "Trazabilidad OpenLigaDB: "
                f"statsbomb_match_id="
                f"{_fmt_int(match_context.get('statsbomb_match_id'))}; "
                f"openliga_match_id="
                f"{_fmt_int(match_context.get('openliga_match_id'))}; "
                f"resultOrderID="
                f"{_fmt_int(match_context.get('result_order_id'))}; "
                f"source_used="
                f"{_safe_text(openligadb_metadata.get('source_used', '-'))}."
            ),
            styles["small"],
        )
    )


    return _build_document_bytes(
        story,
        title=(
            "Informe Partido/Jugador - "
            "Bayer Leverkusen 2023/24"
        ),
        pagesize=landscape(
            A4
        ),
    )
