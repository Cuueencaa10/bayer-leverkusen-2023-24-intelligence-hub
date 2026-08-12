"""Dashboard protegido del análisis de partido y jugador."""

from __future__ import annotations

from pathlib import Path

import math

import altair as alt
import pandas as pd
import streamlit as st

from common.auth import require_authentication
from common.pdf_generator import (
    PDFGenerationError,
    build_match_player_report_pdf,
)
from common.report_actions import render_report_actions
from controllers.match_player_controller import (
    filter_match_players,
    get_player_context,
    load_match_catalog,
    load_match_player_bundle,
)


# ---------------------------------------------------------------------
# 1. Protección
# ---------------------------------------------------------------------

require_authentication()


# ---------------------------------------------------------------------
# 2. Configuración analítica
# ---------------------------------------------------------------------

DEFAULT_MATCH_ID = 3895320
DEFAULT_MINUTES = 30


METRIC_OPTIONS = {
    "Acciones progresivas /90": "progressive_actions_per90",
    "Pases progresivos /90": "progressive_passes_per90",
    "Conducciones progresivas /90": "progressive_carries_per90",
    "Entradas último tercio /90": "final_third_entries_per90",
    "Entradas al área /90": "box_entries_per90",
    "Acciones progresivas bajo presión /90": (
        "progressive_actions_under_pressure_per90"
    ),
    "xG /90": "xg_per90",
    "xA /90": "xa_per90",
    "Goles /90": "goals_per90",
    "Tiros /90": "shots_per90",
    "Pases /90": "passes_per90",
    "Presiones /90": "pressures_per90",
    "Recuperaciones altas /90": "high_recoveries_per90",
    "Counterpress /90": "counterpress_actions_per90",
    "Pérdidas bajo presión /90": "pressure_losses_per90",
    "Entradas exitosas /90": "tackles_successful_per90",
    "Intercepciones exitosas /90": (
        "interceptions_successful_per90"
    ),
    "xGChain /90": "xgchain_per90",
    "xGBuildup /90": "xgbuildup_per90",
}


# ---------------------------------------------------------------------
# 3. Cabecera
# ---------------------------------------------------------------------

st.title(
    "Análisis de partido y jugador"
)

st.caption(
    "Bundesliga 2023/24 · Bayer Leverkusen · "
    "contexto de partido y rendimiento individual"
)


# ---------------------------------------------------------------------
# 4. Catálogo de partidos
# ---------------------------------------------------------------------

try:
    catalog_bundle = (
        load_match_catalog()
    )

except Exception as exc:
    st.error(
        "No se ha podido preparar el catálogo de partidos."
    )

    st.caption(
        f"Tipo de incidencia: {type(exc).__name__}"
    )

    st.stop()


catalog = (
    catalog_bundle[
        "matches"
    ]
)

catalog_metadata = (
    catalog_bundle[
        "openligadb_metadata"
    ]
)


match_ids = (
    catalog[
        "statsbomb_match_id"
    ]
    .astype(int)
    .tolist()
)


match_labels = dict(
    zip(
        catalog[
            "statsbomb_match_id"
        ].astype(int),
        catalog[
            "match_label"
        ].astype(str),
    )
)


if DEFAULT_MATCH_ID in match_ids:
    default_match_index = (
        match_ids.index(
            DEFAULT_MATCH_ID
        )
    )

else:
    default_match_index = 0


selected_match_id = (
    st.selectbox(
        "Partido",
        options=match_ids,
        index=default_match_index,
        format_func=lambda match_id: (
            match_labels[
                int(match_id)
            ]
        ),
        help=(
            "Los 34 partidos corresponden a la cobertura "
            "StatsBomb disponible para el Bayer Leverkusen "
            "en Bundesliga 2023/24."
        ),
    )
)


# ---------------------------------------------------------------------
# 5. Bundle del partido
# ---------------------------------------------------------------------

try:
    match_bundle = (
        load_match_player_bundle(
            int(
                selected_match_id
            )
        )
    )

except Exception as exc:
    st.error(
        "No se han podido preparar los datos "
        "del partido seleccionado."
    )

    st.caption(
        f"Tipo de incidencia: {type(exc).__name__}"
    )

    st.stop()


match_context = (
    match_bundle[
        "match"
    ].iloc[0]
)

players_match = (
    match_bundle[
        "players_match"
    ]
)

players_season = (
    match_bundle[
        "players_season"
    ]
)

goals_openliga = (
    match_bundle[
        "goals_openligadb"
    ]
)

openliga_metadata = (
    match_bundle[
        "openligadb_metadata"
    ]
)


# ---------------------------------------------------------------------
# 6. Fuentes
# ---------------------------------------------------------------------

st.subheader(
    "Fuentes de datos"
)


source_col_1, source_col_2 = (
    st.columns(2)
)


with source_col_1:

    st.info(
        "**Fuente 1 · StatsBomb Open Data**  \n"
        "Rendimiento individual consultado desde "
        "SQLite en modo de solo lectura."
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
            "Contexto y goles servidos desde el "
            "fallback local validado."
        )

    else:

        st.success(
            "**Fuente 2 · OpenLigaDB**  \n"
            "Contexto y goles obtenidos desde "
            "la API oficial en esta sesión."
        )


# ---------------------------------------------------------------------
# 7. Contexto competitivo
# ---------------------------------------------------------------------

st.subheader(
    "Contexto del partido"
)


(
    context_col_1,
    context_col_2,
    context_col_3,
    context_col_4,
) = st.columns(4)


context_col_1.metric(
    "Jornada",
    int(
        match_context[
            "match_week"
        ]
    ),
)


context_col_2.metric(
    "Marcador",
    (
        f"{int(match_context['home_goals'])}"
        "–"
        f"{int(match_context['away_goals'])}"
    ),
)


context_col_3.metric(
    "Condición Bayer",
    str(
        match_context[
            "bayer_condition"
        ]
    ),
)


context_col_4.metric(
    "Resultado Bayer",
    str(
        match_context[
            "bayer_result"
        ]
    ),
)


st.write(
    f"**{match_context['match_label']}**"
)


# ---------------------------------------------------------------------
# 8. Secuencia de goles OpenLigaDB
# ---------------------------------------------------------------------

st.subheader(
    "Secuencia de goles · OpenLigaDB"
)


if goals_openliga.empty:

    st.info(
        "OpenLigaDB no contiene objetos de gol "
        "para este partido."
    )

else:

    goals_table = (
        goals_openliga[
            [
                "match_minute",
                "goal_getter_name",
                "score_team1",
                "score_team2",
                "is_penalty",
                "is_own_goal",
            ]
        ]
        .copy()
        .rename(
            columns={
                "match_minute": "Minuto",
                "goal_getter_name": "Goleador",
                "score_team1": "Local",
                "score_team2": "Visitante",
                "is_penalty": "Penalti",
                "is_own_goal": "Autogol",
            }
        )
    )


    goals_table[
        "Marcador"
    ] = (
        goals_table[
            "Local"
        ]
        .astype("Int64")
        .astype(str)
        + "–"
        + goals_table[
            "Visitante"
        ]
        .astype("Int64")
        .astype(str)
    )


    goals_table = (
        goals_table[
            [
                "Minuto",
                "Goleador",
                "Marcador",
                "Penalti",
                "Autogol",
            ]
        ]
    )


    st.dataframe(
        goals_table,
        width="stretch",
        hide_index=True,
    )


# ---------------------------------------------------------------------
# 9. Controles de comparación
# ---------------------------------------------------------------------

st.subheader(
    "Comparación individual"
)


control_col_1, control_col_2 = (
    st.columns(2)
)


with control_col_1:

    max_minutes = int(
        math.ceil(
            float(
                players_match[
                    "minutes_played"
                ].max()
            )
        )
    )


    minimum_minutes = (
        st.slider(
            "Mínimo de minutos",
            min_value=0,
            max_value=max_minutes,
            value=min(
                DEFAULT_MINUTES,
                max_minutes,
            ),
            step=1,
            help=(
                "El valor inicial de 30 minutos corresponde "
                "al umbral definido para rankings jugador-partido."
            ),
        )
    )


with control_col_2:

    metric_label = (
        st.selectbox(
            "Métrica por 90",
            options=list(
                METRIC_OPTIONS.keys()
            ),
            index=list(
                METRIC_OPTIONS.keys()
            ).index(
                "Acciones progresivas /90"
            ),
        )
    )


selected_metric = (
    METRIC_OPTIONS[
        metric_label
    ]
)


# ---------------------------------------------------------------------
# 10. Filtro de minutos
# ---------------------------------------------------------------------

eligible_players = (
    filter_match_players(
        players_match=players_match,
        minimum_minutes=minimum_minutes,
    )
)


if eligible_players.empty:

    st.warning(
        "Ningún jugador alcanza el mínimo de minutos "
        "seleccionado."
    )

    st.stop()


if (
    "eligible_450_minutes"
    not in players_season.columns
):
    st.error(
        "La capa estacional no contiene el contrato "
        "de elegibilidad a 450 minutos."
    )

    st.stop()


season_eligible_ids = set(
    players_season.loc[
        players_season[
            "eligible_450_minutes"
        ]
        .eq(1),
        "player_id",
    ]
    .astype(int)
    .tolist()
)


comparable_players = (
    eligible_players.loc[
        eligible_players[
            "player_id"
        ]
        .astype(int)
        .isin(
            season_eligible_ids
        )
    ]
    .copy()
    .reset_index(drop=True)
)


st.caption(
    f"{len(eligible_players)} jugador(es) alcanzan "
    f"el umbral de {minimum_minutes} minutos en el partido. "
    f"{len(comparable_players)} cumplen además el mínimo "
    "estacional de 450 minutos y pueden compararse "
    "con su referencia de temporada."
)


if comparable_players.empty:
    st.warning(
        "Ningún jugador que cumple el umbral del partido "
        "alcanza también los 450 minutos de temporada "
        "necesarios para la comparación por 90."
    )

    st.stop()


# ---------------------------------------------------------------------
# 11. Selector de jugador
# ---------------------------------------------------------------------

player_ids = (
    comparable_players[
        "player_id"
    ]
    .astype(int)
    .tolist()
)


player_labels = {
    int(row.player_id): (
        f"{row.player_name} · "
        f"{row.position_name} · "
        f"{row.minutes_played:.1f}'"
    )
    for row in comparable_players.itertuples(
        index=False
    )
}


selected_player_id = (
    st.selectbox(
        "Jugador",
        options=player_ids,
        format_func=lambda player_id: (
            player_labels[
                int(player_id)
            ]
        ),
        key=(
            f"player_select_"
            f"{int(selected_match_id)}_"
            f"{int(minimum_minutes)}"
        ),
    )
)


# ---------------------------------------------------------------------
# 12. Contexto individual
# ---------------------------------------------------------------------

player_context = (
    get_player_context(
        match_bundle,
        int(
            selected_player_id
        ),
    )
)


player_match = (
    player_context[
        "match"
    ].iloc[0]
)

player_season = (
    player_context[
        "season"
    ].iloc[0]
)


match_metric_value = float(
    player_match[
        selected_metric
    ]
)


season_metric_value = float(
    player_season[
        selected_metric
    ]
)


metric_delta = (
    match_metric_value
    - season_metric_value
)


# ---------------------------------------------------------------------
# 13. KPIs jugador
# ---------------------------------------------------------------------

st.markdown(
    f"### {player_match['player_name']}"
)

st.caption(
    f"{player_match['position_name']} en el partido · "
    f"{player_season['primary_position_name']} como "
    "posición principal de temporada"
)


(
    player_col_1,
    player_col_2,
    player_col_3,
    player_col_4,
    player_col_5,
) = st.columns(5)


player_col_1.metric(
    "Minutos",
    f"{float(player_match['minutes_played']):.1f}",
)


player_col_2.metric(
    "Titular",
    (
        "Sí"
        if int(
            player_match[
                "is_starter"
            ]
        ) == 1
        else "No"
    ),
)


player_col_3.metric(
    "xG partido",
    f"{float(player_match['xg']):.2f}",
)


player_col_4.metric(
    "xA partido",
    f"{float(player_match['xa']):.2f}",
)


player_col_5.metric(
    metric_label,
    f"{match_metric_value:.2f}",
    delta=(
        f"{metric_delta:+.2f} "
        "vs temporada /90"
    ),
)


st.caption(
    "La diferencia partido-temporada es descriptiva. "
    "Una observación individual puede estar muy condicionada "
    "por el contexto y los minutos disputados."
)


# ---------------------------------------------------------------------
# 14. Ranking del partido
# ---------------------------------------------------------------------

ranking_data = (
    eligible_players[
        [
            "player_name",
            "position_name",
            "minutes_played",
            selected_metric,
        ]
    ]
    .copy()
    .sort_values(
        selected_metric,
        ascending=False,
    )
)


ranking_chart = (
    alt.Chart(
        ranking_data
    )
    .mark_bar()
    .encode(
        x=alt.X(
            f"{selected_metric}:Q",
            title=metric_label,
        ),
        y=alt.Y(
            "player_name:N",
            title=None,
            sort="-x",
        ),
        tooltip=[
            alt.Tooltip(
                "player_name:N",
                title="Jugador",
            ),
            alt.Tooltip(
                "position_name:N",
                title="Posición",
            ),
            alt.Tooltip(
                "minutes_played:Q",
                title="Minutos",
                format=".1f",
            ),
            alt.Tooltip(
                f"{selected_metric}:Q",
                title=metric_label,
                format=".2f",
            ),
        ],
    )
    .properties(
        title=(
            f"Ranking del partido · {metric_label}"
        ),
        height=max(
            320,
            28 * len(
                ranking_data
            ),
        ),
    )
)


# ---------------------------------------------------------------------
# 15. Comparación jugador: partido vs temporada
# ---------------------------------------------------------------------

comparison_data = pd.DataFrame(
    {
        "contexto": [
            "Partido",
            "Temporada",
        ],
        "valor": [
            match_metric_value,
            season_metric_value,
        ],
    }
)


comparison_chart = (
    alt.Chart(
        comparison_data
    )
    .mark_bar()
    .encode(
        x=alt.X(
            "contexto:N",
            title=None,
        ),
        y=alt.Y(
            "valor:Q",
            title=metric_label,
        ),
        tooltip=[
            alt.Tooltip(
                "contexto:N",
                title="Contexto",
            ),
            alt.Tooltip(
                "valor:Q",
                title=metric_label,
                format=".2f",
            ),
        ],
    )
    .properties(
        title=(
            f"{player_match['player_name']} · "
            "partido vs temporada"
        ),
        height=320,
    )
)


st.subheader(
    "Visualización del rendimiento"
)


chart_col_1, chart_col_2 = (
    st.columns(
        [
            1.6,
            1.0,
        ]
    )
)


with chart_col_1:

    st.altair_chart(
        ranking_chart,
        width="stretch",
    )


with chart_col_2:

    st.altair_chart(
        comparison_chart,
        width="stretch",
    )


# ---------------------------------------------------------------------
# 16. Contexto de temporada del jugador
# ---------------------------------------------------------------------

st.subheader(
    "Contexto de temporada del jugador"
)


(
    season_col_1,
    season_col_2,
    season_col_3,
    season_col_4,
) = st.columns(4)


season_col_1.metric(
    "Partidos",
    int(
        player_season[
            "matches_played"
        ]
    ),
)


season_col_2.metric(
    "Titularidades",
    int(
        player_season[
            "starts"
        ]
    ),
)


season_col_3.metric(
    "Minutos",
    f"{float(player_season['minutes']):.0f}",
)


season_col_4.metric(
    f"{metric_label} · temporada",
    f"{season_metric_value:.2f}",
)


# ---------------------------------------------------------------------
# 17. Tabla de jugadores
# ---------------------------------------------------------------------

st.subheader(
    "Rendimiento de jugadores en el partido"
)


players_table = (
    eligible_players[
        [
            "player_name",
            "position_name",
            "is_starter",
            "minutes_played",
            selected_metric,
            "xg",
            "xa",
            "progressive_actions",
            "pressures",
        ]
    ]
    .copy()
    .rename(
        columns={
            "player_name": "Jugador",
            "position_name": "Posición",
            "is_starter": "Titular",
            "minutes_played": "Minutos",
            selected_metric: metric_label,
            "xg": "xG",
            "xa": "xA",
            "progressive_actions": "Acciones progresivas",
            "pressures": "Presiones",
        }
    )
)


players_table[
    "Titular"
] = (
    players_table[
        "Titular"
    ]
    .map(
        {
            1: "Sí",
            0: "No",
        }
    )
)


players_table = (
    players_table
    .sort_values(
        metric_label,
        ascending=False,
    )
    .reset_index(
        drop=True
    )
)


st.dataframe(
    players_table,
    width="stretch",
    hide_index=True,
    column_config={
        "Minutos": (
            st.column_config.NumberColumn(
                format="%.1f",
            )
        ),
        metric_label: (
            st.column_config.NumberColumn(
                format="%.2f",
            )
        ),
        "xG": (
            st.column_config.NumberColumn(
                format="%.2f",
            )
        ),
        "xA": (
            st.column_config.NumberColumn(
                format="%.2f",
            )
        ),
    },
)


# ---------------------------------------------------------------------
# 18. Informe de la selección actual
# ---------------------------------------------------------------------

st.subheader(
    "Informe"
)


try:
    match_player_pdf_bytes = (
        build_match_player_report_pdf(
            match_context=(
                match_context.to_dict()
            ),
            goals_openliga=goals_openliga,
            eligible_players=eligible_players,
            player_match=(
                player_match.to_dict()
            ),
            player_season=(
                player_season.to_dict()
            ),
            metric_label=metric_label,
            metric_column=selected_metric,
            minimum_minutes=minimum_minutes,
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
    match_player_file_name = (
        "bayer_leverkusen_2023_24_"
        f"j{int(match_context['match_week']):02d}_"
        f"player_{int(selected_player_id)}_"
        f"{selected_metric}_"
        f"min{int(minimum_minutes):02d}.pdf"
    )

    render_report_actions(
        pdf_bytes=match_player_pdf_bytes,
        file_name=match_player_file_name,
        key_prefix=(
            "match_player_report_"
            f"{int(selected_match_id)}_"
            f"{int(selected_player_id)}_"
            f"{selected_metric}_"
            f"{int(minimum_minutes)}"
        ),
    )


# ---------------------------------------------------------------------
# 19. Trazabilidad
# ---------------------------------------------------------------------

with st.expander(
    "Trazabilidad de las dos fuentes",
    expanded=False,
):

    trace_tab_1, trace_tab_2 = (
        st.tabs(
            [
                "StatsBomb / SQLite",
                "OpenLigaDB",
            ]
        )
    )


    with trace_tab_1:

        statsbomb_trace = (
            players_match[
                [
                    "player_id",
                    "player_name",
                    "position_name",
                    "minutes_played",
                    "xg",
                    "xa",
                    "progressive_actions",
                    "pressures",
                    selected_metric,
                ]
            ]
            .copy()
        )


        st.dataframe(
            statsbomb_trace,
            width="stretch",
            hide_index=True,
        )


    with trace_tab_2:

        openliga_context = pd.DataFrame(
            [
                {
                    "statsbomb_match_id": int(
                        match_context[
                            "statsbomb_match_id"
                        ]
                    ),
                    "openliga_match_id": int(
                        match_context[
                            "openliga_match_id"
                        ]
                    ),
                    "match_week": int(
                        match_context[
                            "match_week"
                        ]
                    ),
                    "home_goals": int(
                        match_context[
                            "home_goals"
                        ]
                    ),
                    "away_goals": int(
                        match_context[
                            "away_goals"
                        ]
                    ),
                    "result_order_id": int(
                        match_context[
                            "result_order_id"
                        ]
                    ),
                    "source_used": (
                        openliga_metadata[
                            "source_used"
                        ]
                    ),
                }
            ]
        )


        st.dataframe(
            openliga_context,
            width="stretch",
            hide_index=True,
        )


        if not goals_openliga.empty:

            st.caption(
                "Objetos de gol OpenLigaDB"
            )

            st.dataframe(
                goals_openliga,
                width="stretch",
                hide_index=True,
            )


        st.caption(
            "El marcador final corresponde a "
            "resultOrderID = 2."
        )
