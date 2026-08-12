"""Dashboard protegido del análisis de temporada."""

from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from common.auth import require_authentication
from common.pdf_generator import (
    PDFGenerationError,
    build_season_report_pdf,
)
from common.report_actions import render_report_actions
from controllers.season_controller import (
    filter_season_matches,
    get_season_filter_options,
    load_season_bundle,
    summarize_season_matches,
)


# ---------------------------------------------------------------------
# 1. Protección de acceso
# ---------------------------------------------------------------------

require_authentication()


# ---------------------------------------------------------------------
# 2. Cabecera
# ---------------------------------------------------------------------

st.title("Análisis de temporada")

st.caption(
    "Bundesliga 2023/24 · Bayer Leverkusen · "
    "rendimiento real frente a rendimiento esperado"
)


# ---------------------------------------------------------------------
# 3. Carga mediante controlador
# ---------------------------------------------------------------------

try:
    season_bundle = (
        load_season_bundle()
    )

except Exception as exc:
    st.error(
        "No se han podido preparar los datos necesarios "
        "para el análisis de temporada."
    )

    st.caption(
        f"Tipo de incidencia: {type(exc).__name__}"
    )

    st.stop()


season_matches = (
    season_bundle[
        "matches"
    ]
)

openliga_metadata = (
    season_bundle[
        "openligadb_metadata"
    ]
)

filter_options = (
    get_season_filter_options(
        season_matches
    )
)


# ---------------------------------------------------------------------
# 4. Visibilidad explícita de las dos fuentes
# ---------------------------------------------------------------------

st.subheader("Fuentes de datos")

source_col_1, source_col_2 = (
    st.columns(2)
)


with source_col_1:
    st.info(
        "**Fuente 1 · StatsBomb Open Data**  \n"
        "Métricas de rendimiento consultadas desde la base "
        "SQLite productiva en modo de solo lectura."
    )

    statsbomb_logo_path = (
        Path(__file__).resolve().parents[1]
        / "assets"
        / "statsbomb_logo.png"
    )

    st.image(
        str(statsbomb_logo_path),
        width=180,
    )


with source_col_2:

    if openliga_metadata[
        "used_fallback"
    ]:
        st.warning(
            "**Fuente 2 · OpenLigaDB**  \n"
            "La API no estaba disponible y la aplicación está "
            "utilizando el fallback local validado."
        )

    else:
        st.success(
            "**Fuente 2 · OpenLigaDB**  \n"
            "Contexto competitivo y resultados obtenidos desde "
            "la API oficial en esta sesión."
        )


# ---------------------------------------------------------------------
# 5. Filtros
# ---------------------------------------------------------------------

with st.expander(
    "Filtros del análisis",
    expanded=True,
):

    filter_col_1, filter_col_2 = (
        st.columns(2)
    )


    with filter_col_1:

        match_week_range = (
            st.slider(
                "Rango de jornadas",
                min_value=(
                    filter_options[
                        "match_week_min"
                    ]
                ),
                max_value=(
                    filter_options[
                        "match_week_max"
                    ]
                ),
                value=(
                    filter_options[
                        "match_week_min"
                    ],
                    filter_options[
                        "match_week_max"
                    ],
                ),
                step=1,
            )
        )


        opponents = (
            st.multiselect(
                "Rivales",
                options=(
                    filter_options[
                        "opponents"
                    ]
                ),
                default=[],
                placeholder=(
                    "Todos los rivales"
                ),
                help=(
                    "Sin selección se incluyen "
                    "todos los rivales."
                ),
            )
        )


    with filter_col_2:

        conditions = (
            st.multiselect(
                "Condición",
                options=(
                    filter_options[
                        "conditions"
                    ]
                ),
                default=[],
                placeholder=(
                    "Local y visitante"
                ),
                help=(
                    "Sin selección se incluyen "
                    "ambas condiciones."
                ),
            )
        )


        results = (
            st.multiselect(
                "Resultado",
                options=(
                    filter_options[
                        "results"
                    ]
                ),
                default=[],
                placeholder=(
                    "Todos los resultados"
                ),
                help=(
                    "Sin selección se incluyen "
                    "todos los resultados."
                ),
            )
        )


# ---------------------------------------------------------------------
# 6. Aplicación de filtros
# ---------------------------------------------------------------------

filtered_matches = (
    filter_season_matches(
        season_matches=season_matches,
        match_week_min=(
            match_week_range[0]
        ),
        match_week_max=(
            match_week_range[1]
        ),
        opponents=opponents,
        conditions=conditions,
        results=results,
    )
)


if filtered_matches.empty:
    st.warning(
        "La combinación actual de filtros no devuelve partidos. "
        "Modifica al menos uno de los criterios para continuar."
    )

    st.stop()


summary = (
    summarize_season_matches(
        filtered_matches
    )
)


xg_difference = (
    summary["xg"]
    - summary["xg_against"]
)


# ---------------------------------------------------------------------
# 7. KPIs
# ---------------------------------------------------------------------

st.subheader(
    "Resumen del periodo seleccionado"
)

st.caption(
    f"{summary['matches']} partido(s) incluidos en el análisis."
)


(
    metric_col_1,
    metric_col_2,
    metric_col_3,
    metric_col_4,
    metric_col_5,
) = st.columns(5)


metric_col_1.metric(
    "Puntos",
    f"{summary['points']}",
    delta=(
        f"{summary['points_minus_xpoints']:+.1f} "
        "vs xPoints"
    ),
)


metric_col_2.metric(
    "Goles",
    f"{summary['goals_for']}",
    delta=(
        f"{summary['goals_minus_xg']:+.1f} "
        "vs xG"
    ),
)


metric_col_3.metric(
    "Balance xG",
    f"{xg_difference:+.1f}",
    help=(
        "xG a favor menos xG en contra."
    ),
)


metric_col_4.metric(
    "Field Tilt",
    (
        f"{summary['average_field_tilt_pct']:.1f} %"
    ),
)


metric_col_5.metric(
    "PPDA",
    f"{summary['average_ppda']:.2f}",
    help=(
        "Menor PPDA implica, en términos descriptivos, "
        "mayor frecuencia de acciones defensivas por pase rival "
        "en la zona definida por el proyecto."
    ),
)


# ---------------------------------------------------------------------
# 8. Lectura descriptiva
# ---------------------------------------------------------------------

if (
    summary[
        "points_minus_xpoints"
    ] > 0
    and
    summary[
        "goals_minus_xg"
    ] > 0
    and
    xg_difference > 0
):
    interpretation = (
        "El rendimiento subyacente del periodo fue favorable "
        f"(balance xG {xg_difference:+.1f}) y, además, "
        "los resultados superaron la expectativa: "
        f"{summary['points_minus_xpoints']:+.1f} puntos "
        "frente a xPoints y "
        f"{summary['goals_minus_xg']:+.1f} goles frente a xG."
    )


elif xg_difference > 0:
    interpretation = (
        "El balance de ocasiones esperado fue favorable "
        f"({xg_difference:+.1f} xG), aunque la diferencia "
        "entre resultado real y expectativa no fue positiva "
        "en todos los indicadores del filtro seleccionado."
    )


else:
    interpretation = (
        "En el filtro seleccionado, el balance xG no fue favorable. "
        "Conviene interpretar los resultados reales junto con "
        "el contexto y el tamaño de la muestra."
    )


st.info(
    "**Lectura del filtro:** "
    + interpretation
)


st.caption(
    "Lectura descriptiva basada en los indicadores del proyecto; "
    "no implica una relación causal."
)


# ---------------------------------------------------------------------
# 9. Preparación de datos para gráficos
# ---------------------------------------------------------------------

chart_data = (
    filtered_matches[
        [
            "match_week",
            "bayer_points",
            "xpoints",
            "bayer_goals",
            "xg",
        ]
    ]
    .sort_values(
        "match_week"
    )
    .copy()
)


chart_data[
    "Puntos reales"
] = (
    chart_data[
        "bayer_points"
    ]
    .cumsum()
)


chart_data[
    "xPoints"
] = (
    chart_data[
        "xpoints"
    ]
    .cumsum()
)


chart_data[
    "Goles reales"
] = (
    chart_data[
        "bayer_goals"
    ]
    .cumsum()
)


chart_data[
    "xG"
] = (
    chart_data[
        "xg"
    ]
    .cumsum()
)


# ---------------------------------------------------------------------
# 10. Gráfico puntos vs xPoints
# ---------------------------------------------------------------------

points_long = (
    chart_data.melt(
        id_vars=[
            "match_week"
        ],
        value_vars=[
            "Puntos reales",
            "xPoints",
        ],
        var_name="serie",
        value_name="valor",
    )
)


points_chart = (
    alt.Chart(
        points_long
    )
    .mark_line(
        point=True
    )
    .encode(
        x=alt.X(
            "match_week:Q",
            title="Jornada",
        ),
        y=alt.Y(
            "valor:Q",
            title="Puntos acumulados",
        ),
        color=alt.Color(
            "serie:N",
            title=None,
        ),
        tooltip=[
            alt.Tooltip(
                "match_week:Q",
                title="Jornada",
                format=".0f",
            ),
            alt.Tooltip(
                "serie:N",
                title="Serie",
            ),
            alt.Tooltip(
                "valor:Q",
                title="Valor",
                format=".2f",
            ),
        ],
    )
    .properties(
        title=(
            "Puntos reales vs xPoints"
        ),
        height=360,
    )
)


# ---------------------------------------------------------------------
# 11. Gráfico goles vs xG
# ---------------------------------------------------------------------

goals_long = (
    chart_data.melt(
        id_vars=[
            "match_week"
        ],
        value_vars=[
            "Goles reales",
            "xG",
        ],
        var_name="serie",
        value_name="valor",
    )
)


goals_chart = (
    alt.Chart(
        goals_long
    )
    .mark_line(
        point=True
    )
    .encode(
        x=alt.X(
            "match_week:Q",
            title="Jornada",
        ),
        y=alt.Y(
            "valor:Q",
            title="Goles acumulados",
        ),
        color=alt.Color(
            "serie:N",
            title=None,
        ),
        tooltip=[
            alt.Tooltip(
                "match_week:Q",
                title="Jornada",
                format=".0f",
            ),
            alt.Tooltip(
                "serie:N",
                title="Serie",
            ),
            alt.Tooltip(
                "valor:Q",
                title="Valor",
                format=".2f",
            ),
        ],
    )
    .properties(
        title=(
            "Goles reales vs xG"
        ),
        height=360,
    )
)


# ---------------------------------------------------------------------
# 12. Renderizado de gráficos
# ---------------------------------------------------------------------

st.subheader(
    "Evolución real frente a expectativa"
)

st.caption(
    "Los acumulados se recalculan únicamente sobre los partidos "
    "incluidos por los filtros activos."
)


chart_col_1, chart_col_2 = (
    st.columns(2)
)


with chart_col_1:
    st.altair_chart(
        points_chart,
        width="stretch",
    )


with chart_col_2:
    st.altair_chart(
        goals_chart,
        width="stretch",
    )


# ---------------------------------------------------------------------
# 13. Tabla integrada
# ---------------------------------------------------------------------

st.subheader(
    "Detalle de partidos"
)


match_table = (
    filtered_matches[
        [
            "match_week",
            "match_date",
            "match_label",
            "bayer_condition",
            "bayer_result",
            "bayer_points",
            "xg",
            "xg_against",
            "xpoints",
            "field_tilt_pct",
            "ppda",
        ]
    ]
    .copy()
)


match_table = (
    match_table.rename(
        columns={
            "match_week": "Jornada",
            "match_date": "Fecha",
            "match_label": "Partido",
            "bayer_condition": "Condición",
            "bayer_result": "Resultado",
            "bayer_points": "Puntos",
            "xg": "xG StatsBomb",
            "xg_against": "xGA StatsBomb",
            "xpoints": "xPoints",
            "field_tilt_pct": "Field Tilt (%)",
            "ppda": "PPDA",
        }
    )
)


st.dataframe(
    match_table,
    width="stretch",
    hide_index=True,
    column_config={
        "Fecha": (
            st.column_config.DateColumn(
                format="DD/MM/YYYY",
            )
        ),
        "xG StatsBomb": (
            st.column_config.NumberColumn(
                format="%.2f",
            )
        ),
        "xGA StatsBomb": (
            st.column_config.NumberColumn(
                format="%.2f",
            )
        ),
        "xPoints": (
            st.column_config.NumberColumn(
                format="%.2f",
            )
        ),
        "Field Tilt (%)": (
            st.column_config.NumberColumn(
                format="%.1f",
            )
        ),
        "PPDA": (
            st.column_config.NumberColumn(
                format="%.2f",
            )
        ),
    },
)


# ---------------------------------------------------------------------
# 14. Informe de la selección actual
# ---------------------------------------------------------------------

st.subheader(
    "Informe"
)


report_filters = {
    "Jornadas": (
        f"{int(match_week_range[0])}"
        "–"
        f"{int(match_week_range[1])}"
    ),
    "Rivales": (
        list(opponents)
        if opponents
        else []
    ),
    "Condición": (
        list(conditions)
        if conditions
        else []
    ),
    "Resultado": (
        list(results)
        if results
        else []
    ),
}


try:
    season_pdf_bytes = (
        build_season_report_pdf(
            season_matches=filtered_matches,
            summary=summary,
            filters=report_filters,
            interpretation=interpretation,
            openligadb_metadata=openliga_metadata,
        )
    )

except PDFGenerationError as exc:
    st.error(
        "No se ha podido generar el informe PDF "
        "para la selección actual."
    )

    st.caption(
        f"Tipo de incidencia: {type(exc).__name__}"
    )

else:
    season_file_name = (
        "bayer_leverkusen_2023_24_"
        f"temporada_j"
        f"{int(match_week_range[0]):02d}_"
        f"j{int(match_week_range[1]):02d}.pdf"
    )

    render_report_actions(
        pdf_bytes=season_pdf_bytes,
        file_name=season_file_name,
        key_prefix="season_report",
    )


# ---------------------------------------------------------------------
# 15. Trazabilidad independiente de las dos fuentes
# ---------------------------------------------------------------------

with st.expander(
    "Trazabilidad de las dos fuentes",
    expanded=False,
):

    source_tab_1, source_tab_2 = (
        st.tabs(
            [
                "StatsBomb / SQLite",
                "OpenLigaDB",
            ]
        )
    )


    with source_tab_1:

        statsbomb_table = (
            filtered_matches[
                [
                    "match_week",
                    "opponent_name",
                    "xg",
                    "xg_against",
                    "xpoints",
                    "field_tilt_pct",
                    "ppda",
                ]
            ]
            .copy()
        )


        st.dataframe(
            statsbomb_table,
            width="stretch",
            hide_index=True,
        )


    with source_tab_2:

        openliga_table = (
            filtered_matches[
                [
                    "match_week",
                    "home_team_openliga_name",
                    "away_team_openliga_name",
                    "home_goals",
                    "away_goals",
                    "result_name",
                    "result_order_id",
                ]
            ]
            .copy()
        )


        st.dataframe(
            openliga_table,
            width="stretch",
            hide_index=True,
        )


        st.caption(
            "Origen utilizado en esta sesión: "
            f"{openliga_metadata['source_used']}. "
            "El marcador final corresponde a resultOrderID = 2."
        )
