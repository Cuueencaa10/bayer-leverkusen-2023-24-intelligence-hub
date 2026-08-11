"""Controlador del análisis de partido y jugador."""

from __future__ import annotations

from typing import Any

import pandas as pd

from models.openligadb_model import load_openligadb_bayer
from models.sqlite_model import (
    load_matches,
    load_player_match_kpis,
    load_player_season_kpis,
)


BAYER_TEAM_ID = 904


class MatchPlayerControllerError(RuntimeError):
    """Error de preparación del análisis de partido/jugador."""


def load_match_catalog() -> dict[str, Any]:
    """Construye el catálogo de los 34 partidos con ambas fuentes."""

    matches_statsbomb = (
        load_matches()
    )

    openliga_bundle = (
        load_openligadb_bayer()
    )

    openliga_matches = (
        openliga_bundle[
            "matches"
        ]
    )

    catalog = (
        matches_statsbomb[
            [
                "statsbomb_match_id",
                "openliga_match_id",
                "match_week",
                "match_date",
                "home_team_name",
                "away_team_name",
                "bayer_condition",
                "opponent_name",
                "bayer_goals",
                "opponent_goals",
                "bayer_result",
                "bayer_points",
            ]
        ]
        .merge(
            openliga_matches[
                [
                    "statsbomb_match_id",
                    "openliga_match_id",
                    "match_date_time",
                    "match_is_finished",
                    "home_goals",
                    "away_goals",
                    "result_order_id",
                ]
            ],
            on=[
                "statsbomb_match_id",
                "openliga_match_id",
            ],
            how="inner",
            validate="one_to_one",
        )
    )

    if len(catalog) != 34:
        raise MatchPlayerControllerError(
            "El catálogo de partidos debe contener "
            f"34 filas y contiene {len(catalog)}."
        )

    if not catalog[
        "result_order_id"
    ].eq(2).all():
        raise MatchPlayerControllerError(
            "El catálogo contiene resultados "
            "que no son resultOrderID = 2."
        )

    catalog["match_date"] = pd.to_datetime(
        catalog["match_date"],
        errors="raise",
    )

    catalog["match_label"] = (
        catalog.apply(
            lambda row: (
                f"J{int(row['match_week']):02d} · "
                f"{row['home_team_name']} "
                f"{int(row['home_goals'])}"
                "–"
                f"{int(row['away_goals'])} "
                f"{row['away_team_name']}"
            ),
            axis=1,
        )
    )

    catalog = (
        catalog
        .sort_values(
            [
                "match_week",
                "statsbomb_match_id",
            ]
        )
        .reset_index(drop=True)
    )

    return {
        "matches": catalog,
        "openligadb_metadata": (
            openliga_bundle[
                "metadata"
            ]
        ),
    }


def load_match_player_bundle(
    statsbomb_match_id: int,
) -> dict[str, Any]:
    """Carga el contexto completo de un partido y sus jugadores."""

    statsbomb_match_id = int(
        statsbomb_match_id
    )

    catalog_bundle = (
        load_match_catalog()
    )

    catalog = (
        catalog_bundle[
            "matches"
        ]
    )

    match_context = (
        catalog.loc[
            catalog[
                "statsbomb_match_id"
            ]
            .eq(
                statsbomb_match_id
            )
        ]
        .copy()
    )

    if len(match_context) != 1:
        raise MatchPlayerControllerError(
            "El partido solicitado no existe "
            "o no es único en el catálogo."
        )

    player_match_all = (
        load_player_match_kpis(
            statsbomb_match_id
        )
    )

    bayer_players = (
        player_match_all.loc[
            player_match_all[
                "team_id"
            ]
            .eq(
                BAYER_TEAM_ID
            )
        ]
        .copy()
        .sort_values(
            [
                "is_starter",
                "minutes_played",
                "player_name",
            ],
            ascending=[
                False,
                False,
                True,
            ],
        )
        .reset_index(drop=True)
    )

    if bayer_players.empty:
        raise MatchPlayerControllerError(
            "No existen jugadores del Bayer "
            "para el partido solicitado."
        )

    player_season = (
        load_player_season_kpis()
    )

    if not player_season[
        "team_id"
    ].eq(
        BAYER_TEAM_ID
    ).all():
        raise MatchPlayerControllerError(
            "La capa player-season contiene "
            "equipos distintos del Bayer."
        )

    openliga_bundle = (
        load_openligadb_bayer()
    )

    goals = (
        openliga_bundle[
            "goals"
        ]
        .loc[
            lambda df: df[
                "statsbomb_match_id"
            ]
            .eq(
                statsbomb_match_id
            )
        ]
        .copy()
        .reset_index(drop=True)
    )

    return {
        "match": (
            match_context
            .reset_index(drop=True)
        ),
        "players_match": bayer_players,
        "players_season": (
            player_season
            .copy()
            .reset_index(drop=True)
        ),
        "goals_openligadb": goals,
        "openligadb_metadata": (
            openliga_bundle[
                "metadata"
            ]
        ),
    }


def filter_match_players(
    players_match: pd.DataFrame,
    minimum_minutes: float = 0.0,
) -> pd.DataFrame:
    """Filtra jugadores por minutos disputados en el partido."""

    minimum_minutes = float(
        minimum_minutes
    )

    if minimum_minutes < 0:
        raise ValueError(
            "El mínimo de minutos no puede ser negativo."
        )

    return (
        players_match.loc[
            players_match[
                "minutes_played"
            ]
            .ge(
                minimum_minutes
            )
        ]
        .copy()
        .reset_index(drop=True)
    )


def get_player_context(
    bundle: dict[str, Any],
    player_id: int,
) -> dict[str, pd.DataFrame]:
    """Obtiene las filas match y season de un jugador seleccionado."""

    player_id = int(
        player_id
    )

    player_match = (
        bundle[
            "players_match"
        ]
        .loc[
            lambda df: df[
                "player_id"
            ]
            .eq(
                player_id
            )
        ]
        .copy()
        .reset_index(drop=True)
    )

    if len(player_match) != 1:
        raise MatchPlayerControllerError(
            "El jugador solicitado no pertenece "
            "de forma única al partido."
        )

    player_season = (
        bundle[
            "players_season"
        ]
        .loc[
            lambda df: df[
                "player_id"
            ]
            .eq(
                player_id
            )
        ]
        .copy()
        .reset_index(drop=True)
    )

    if len(player_season) != 1:
        raise MatchPlayerControllerError(
            "No existe una fila estacional única "
            "para el jugador solicitado."
        )

    return {
        "match": player_match,
        "season": player_season,
    }
