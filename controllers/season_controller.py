"""Controlador del análisis de temporada del Bayer Leverkusen."""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

from models.openligadb_model import load_openligadb_bayer
from models.sqlite_model import (
    load_matches,
    load_team_match_kpis,
)


BAYER_TEAM_ID = 904


class SeasonControllerError(RuntimeError):
    """Error de preparación del análisis de temporada."""


def load_season_bundle() -> dict[str, Any]:
    """Integra el contexto de temporada de StatsBomb y OpenLigaDB."""

    matches_statsbomb = load_matches()

    team_match = (
        load_team_match_kpis()
    )

    openliga_bundle = (
        load_openligadb_bayer()
    )

    openliga_matches = (
        openliga_bundle["matches"]
    )

    bayer_team_match = (
        team_match.loc[
            team_match["team_id"].eq(
                BAYER_TEAM_ID
            )
        ]
        .copy()
        .reset_index(drop=True)
    )

    if len(bayer_team_match) != 34:
        raise SeasonControllerError(
            "Se esperaban 34 registros team-match "
            f"del Bayer y se han obtenido {len(bayer_team_match)}."
        )

    contexto_statsbomb = (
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
        .copy()
    )

    kpis_bayer = (
        bayer_team_match
        .drop(
            columns=[
                "match_week",
            ],
            errors="ignore",
        )
    )

    season = (
        contexto_statsbomb
        .merge(
            kpis_bayer,
            on="statsbomb_match_id",
            how="inner",
            validate="one_to_one",
        )
    )

    contexto_openliga = (
        openliga_matches[
            [
                "statsbomb_match_id",
                "openliga_match_id",
                "match_date_time",
                "match_date_time_utc",
                "match_is_finished",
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

    season = (
        season
        .merge(
            contexto_openliga,
            on=[
                "statsbomb_match_id",
                "openliga_match_id",
            ],
            how="inner",
            validate="one_to_one",
        )
    )

    if len(season) != 34:
        raise SeasonControllerError(
            "La integración de temporada debe conservar "
            f"34 partidos y contiene {len(season)}."
        )

    local_mask = (
        season["bayer_condition"]
        .eq("Local")
    )

    visitante_mask = (
        season["bayer_condition"]
        .eq("Visitante")
    )

    marcador_local_ok = (
        season.loc[
            local_mask,
            "home_goals",
        ]
        .eq(
            season.loc[
                local_mask,
                "bayer_goals",
            ]
        )
        .all()
        and
        season.loc[
            local_mask,
            "away_goals",
        ]
        .eq(
            season.loc[
                local_mask,
                "opponent_goals",
            ]
        )
        .all()
    )

    marcador_visitante_ok = (
        season.loc[
            visitante_mask,
            "home_goals",
        ]
        .eq(
            season.loc[
                visitante_mask,
                "opponent_goals",
            ]
        )
        .all()
        and
        season.loc[
            visitante_mask,
            "away_goals",
        ]
        .eq(
            season.loc[
                visitante_mask,
                "bayer_goals",
            ]
        )
        .all()
    )

    if not (
        marcador_local_ok
        and marcador_visitante_ok
    ):
        raise SeasonControllerError(
            "Los marcadores StatsBomb y OpenLigaDB "
            "no son consistentes."
        )

    if not season[
        "result_order_id"
    ].eq(2).all():
        raise SeasonControllerError(
            "Existen registros OpenLigaDB que no utilizan "
            "resultOrderID = 2."
        )

    season["match_date"] = pd.to_datetime(
        season["match_date"],
        errors="raise",
    )

    season["match_label"] = (
        season.apply(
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

    season = (
        season
        .sort_values(
            [
                "match_week",
                "statsbomb_match_id",
            ]
        )
        .reset_index(drop=True)
    )

    return {
        "matches": season,
        "openligadb_metadata": (
            openliga_bundle["metadata"]
        ),
    }


def get_season_filter_options(
    season_matches: pd.DataFrame,
) -> dict[str, Any]:
    """Devuelve las opciones disponibles para los filtros de temporada."""

    return {
        "match_week_min": int(
            season_matches[
                "match_week"
            ].min()
        ),
        "match_week_max": int(
            season_matches[
                "match_week"
            ].max()
        ),
        "opponents": sorted(
            season_matches[
                "opponent_name"
            ]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        ),
        "conditions": sorted(
            season_matches[
                "bayer_condition"
            ]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        ),
        "results": sorted(
            season_matches[
                "bayer_result"
            ]
            .dropna()
            .astype(str)
            .unique()
            .tolist()
        ),
    }


def filter_season_matches(
    season_matches: pd.DataFrame,
    match_week_min: int,
    match_week_max: int,
    opponents: Iterable[str] | None = None,
    conditions: Iterable[str] | None = None,
    results: Iterable[str] | None = None,
) -> pd.DataFrame:
    """Aplica los filtros funcionales de la página de temporada."""

    match_week_min = int(
        match_week_min
    )

    match_week_max = int(
        match_week_max
    )

    if match_week_min > match_week_max:
        raise ValueError(
            "La jornada mínima no puede ser superior "
            "a la jornada máxima."
        )

    filtered = (
        season_matches.loc[
            season_matches[
                "match_week"
            ].between(
                match_week_min,
                match_week_max,
                inclusive="both",
            )
        ]
        .copy()
    )

    if opponents:
        filtered = (
            filtered.loc[
                filtered[
                    "opponent_name"
                ].isin(
                    list(opponents)
                )
            ]
        )

    if conditions:
        filtered = (
            filtered.loc[
                filtered[
                    "bayer_condition"
                ].isin(
                    list(conditions)
                )
            ]
        )

    if results:
        filtered = (
            filtered.loc[
                filtered[
                    "bayer_result"
                ].isin(
                    list(results)
                )
            ]
        )

    return (
        filtered
        .sort_values(
            [
                "match_week",
                "statsbomb_match_id",
            ]
        )
        .reset_index(drop=True)
    )


def summarize_season_matches(
    season_matches: pd.DataFrame,
) -> dict[str, Any]:
    """Resume los principales indicadores del rango seleccionado."""

    if season_matches.empty:
        return {
            "matches": 0,
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "points": 0,
            "goals_for": 0,
            "goals_against": 0,
            "xg": 0.0,
            "xg_against": 0.0,
            "xpoints": 0.0,
            "goals_minus_xg": 0.0,
            "points_minus_xpoints": 0.0,
            "average_field_tilt_pct": None,
            "average_ppda": None,
        }

    matches = len(
        season_matches
    )

    wins = int(
        season_matches[
            "bayer_result"
        ]
        .eq("Victoria")
        .sum()
    )

    draws = int(
        season_matches[
            "bayer_result"
        ]
        .eq("Empate")
        .sum()
    )

    losses = (
        matches
        - wins
        - draws
    )

    goals_for = int(
        season_matches[
            "bayer_goals"
        ].sum()
    )

    goals_against = int(
        season_matches[
            "opponent_goals"
        ].sum()
    )

    points = int(
        season_matches[
            "bayer_points"
        ].sum()
    )

    xg = float(
        season_matches[
            "xg"
        ].sum()
    )

    xg_against = float(
        season_matches[
            "xg_against"
        ].sum()
    )

    xpoints = float(
        season_matches[
            "xpoints"
        ].sum()
    )

    return {
        "matches": matches,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "points": points,
        "goals_for": goals_for,
        "goals_against": goals_against,
        "xg": xg,
        "xg_against": xg_against,
        "xpoints": xpoints,
        "goals_minus_xg": (
            goals_for
            - xg
        ),
        "points_minus_xpoints": (
            points
            - xpoints
        ),
        "average_field_tilt_pct": float(
            season_matches[
                "field_tilt_pct"
            ].mean()
        ),
        "average_ppda": float(
            season_matches[
                "ppda"
            ].mean()
        ),
    }
