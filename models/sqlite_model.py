"""Acceso productivo read-only a la base SQLite del proyecto."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Any, Iterator, Sequence

import pandas as pd
import streamlit as st

from common.config import SQLITE_PATH


class SQLiteModelError(RuntimeError):
    """Error base de la capa de acceso SQLite."""


class SQLiteDatabaseNotFoundError(SQLiteModelError):
    """La base SQLite productiva no existe en la ruta esperada."""


class SQLiteConnectionError(SQLiteModelError):
    """No se ha podido abrir la base SQLite productiva."""


class SQLiteQueryError(SQLiteModelError):
    """Una consulta SQLite encapsulada no ha podido ejecutarse."""


def _validate_database_path() -> Path:
    """Devuelve la ruta SQLite después de comprobar su existencia."""
    path = SQLITE_PATH.resolve()

    if not path.is_file():
        raise SQLiteDatabaseNotFoundError(
            f"No se encuentra la base SQLite productiva: {path}"
        )

    return path


def _database_version_token() -> tuple[int, int]:
    """Firma física utilizada para invalidar resultados cacheados."""
    path = _validate_database_path()
    stat = path.stat()

    return (
        stat.st_size,
        stat.st_mtime_ns,
    )


@contextmanager
def _readonly_connection() -> Iterator[sqlite3.Connection]:
    """Abre una conexión SQLite temporal en modo de solo lectura."""
    path = _validate_database_path()

    database_uri = f"file:{path.as_posix()}?mode=ro"

    connection: sqlite3.Connection | None = None

    try:
        connection = sqlite3.connect(
            database_uri,
            uri=True,
        )

        connection.execute("PRAGMA query_only = ON")

    except sqlite3.Error as exc:
        if connection is not None:
            connection.close()

        raise SQLiteConnectionError(
            f"No se ha podido acceder a SQLite en modo read-only: {exc}"
        ) from exc

    try:
        yield connection

    finally:
        connection.close()


def _execute_dataframe(
    query: str,
    params: Sequence[Any] = (),
) -> pd.DataFrame:
    """Ejecuta una consulta SELECT y devuelve su resultado como DataFrame."""
    try:
        with _readonly_connection() as connection:
            cursor = connection.execute(
                query,
                tuple(params),
            )

            rows = cursor.fetchall()

            columns = (
                [description[0] for description in cursor.description]
                if cursor.description is not None
                else []
            )

    except SQLiteModelError:
        raise

    except sqlite3.Error as exc:
        raise SQLiteQueryError(
            f"Error al ejecutar una consulta SQLite: {exc}"
        ) from exc

    return pd.DataFrame.from_records(
        rows,
        columns=columns,
    )


@st.cache_data(show_spinner=False)
def _execute_dataframe_cached(
    query: str,
    params: tuple[Any, ...],
    version_token: tuple[int, int],
) -> pd.DataFrame:
    """Ejecuta y cachea una consulta vinculada a la versión física de SQLite."""
    del version_token

    return _execute_dataframe(
        query=query,
        params=params,
    )


def _read_cached(
    query: str,
    params: Sequence[Any] = (),
) -> pd.DataFrame:
    """Wrapper interno para las consultas cacheadas."""
    return _execute_dataframe_cached(
        query=query,
        params=tuple(params),
        version_token=_database_version_token(),
    )


def load_project_metadata() -> pd.DataFrame:
    """Carga los metadatos documentales del proyecto."""
    query = """
        SELECT
            metadata_key,
            metadata_value,
            description
        FROM project_metadata
        ORDER BY rowid
    """

    return _read_cached(query)


def load_matches() -> pd.DataFrame:
    """Carga el índice de los 34 partidos StatsBomb del Bayer."""
    query = """
        SELECT
            statsbomb_match_id,
            openliga_match_id,
            match_week,
            match_date,
            kick_off,
            home_team_id,
            home_team_name,
            away_team_id,
            away_team_name,
            home_score,
            away_score,
            bayer_condition,
            opponent_id,
            opponent_name,
            bayer_goals,
            opponent_goals,
            bayer_result,
            bayer_points
        FROM matches_statsbomb
        ORDER BY
            match_week,
            statsbomb_match_id
    """

    return _read_cached(query)


def load_team_match_kpis() -> pd.DataFrame:
    """Carga la capa team-match validada para los 34 partidos."""
    query = """
        SELECT *
        FROM team_match_kpis
        ORDER BY
            match_week,
            statsbomb_match_id,
            team_id
    """

    return _read_cached(query)


def load_player_season_kpis() -> pd.DataFrame:
    """Carga la capa estacional validada de jugadores del Bayer."""
    query = """
        SELECT *
        FROM player_season_kpis
        ORDER BY
            player_name,
            player_id
    """

    return _read_cached(query)


def load_player_match_kpis(
    statsbomb_match_id: int,
) -> pd.DataFrame:
    """Carga la capa jugador-partido de un partido concreto."""
    query = """
        SELECT *
        FROM player_match_kpis
        WHERE statsbomb_match_id = ?
        ORDER BY
            team_id,
            is_starter DESC,
            minutes_played DESC,
            player_name
    """

    return _read_cached(
        query=query,
        params=(int(statsbomb_match_id),),
    )


def validate_database_access() -> dict[str, Any]:
    """Realiza un smoke test read-only de la SQLite productiva."""
    path = _validate_database_path()

    try:
        with _readonly_connection() as connection:
            query_only = connection.execute(
                "PRAGMA query_only"
            ).fetchone()[0]

            quick_check = connection.execute(
                "PRAGMA quick_check"
            ).fetchone()[0]

            counts = {}

            for table_name in (
                "matches_statsbomb",
                "team_match_kpis",
                "player_match_kpis",
                "player_season_kpis",
            ):
                counts[table_name] = connection.execute(
                    f"SELECT COUNT(*) FROM {table_name}"
                ).fetchone()[0]

    except SQLiteModelError:
        raise

    except sqlite3.Error as exc:
        raise SQLiteQueryError(
            f"No se ha podido validar la base SQLite: {exc}"
        ) from exc

    return {
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "query_only": int(query_only),
        "quick_check": str(quick_check),
        "row_counts": counts,
    }


def clear_sqlite_cache() -> None:
    """Limpia exclusivamente la caché de consultas de este modelo."""
    _execute_dataframe_cached.clear()
