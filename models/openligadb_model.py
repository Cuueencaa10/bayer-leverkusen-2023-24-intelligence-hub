"""Cliente productivo de OpenLigaDB con API y fallback local."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import streamlit as st

from common.config import (
    OPENLIGADB_BRIDGE_PATH,
    OPENLIGADB_FALLBACK_PATH,
)


OPENLIGADB_URL_PRODUCTIVA = (
    "https://api.openligadb.de/getmatchdata/bl1/2023"
)

OPENLIGADB_TIMEOUT_PRODUCTIVO = (
    5,
    10,
)

OPENLIGADB_CACHE_TTL_SECONDS = 21_600


class OpenLigaDBError(Exception):
    """Error base de la capa OpenLigaDB."""


class OpenLigaDBTimeoutError(OpenLigaDBError):
    """La API excede el tiempo máximo de espera."""


class OpenLigaDBConnectionError(OpenLigaDBError):
    """No es posible establecer conexión con la API."""


class OpenLigaDBHTTPError(OpenLigaDBError):
    """La API responde con un estado HTTP no válido."""


class OpenLigaDBJSONError(OpenLigaDBError):
    """La respuesta no contiene JSON válido."""


class OpenLigaDBValidationError(OpenLigaDBError):
    """El payload no cumple el contrato mínimo esperado."""


def leer_fallback_openliga(
    ruta_fallback: Path,
) -> list:
    """Lee el JSON local utilizado cuando la API no está disponible."""

    if not ruta_fallback.exists():
        raise FileNotFoundError(
            "No existe el fallback OpenLigaDB: "
            f"{ruta_fallback}"
        )

    try:
        with open(
            ruta_fallback,
            "r",
            encoding="utf-8",
        ) as archivo:
            payload = json.load(
                archivo
            )

    except UnicodeDecodeError:
        with open(
            ruta_fallback,
            "r",
            encoding="utf-8-sig",
        ) as archivo:
            payload = json.load(
                archivo
            )

    except json.JSONDecodeError as exc:
        raise OpenLigaDBJSONError(
            "El fallback OpenLigaDB contiene "
            "un JSON no válido."
        ) from exc

    return payload


def validar_payload_openliga(
    payload: Any,
    ids_requeridos: set[int],
) -> None:
    """Valida el contrato mínimo del payload de OpenLigaDB."""

    if not isinstance(
        payload,
        list,
    ):
        raise OpenLigaDBValidationError(
            "El payload OpenLigaDB no es una lista."
        )

    if len(payload) == 0:
        raise OpenLigaDBValidationError(
            "El payload OpenLigaDB está vacío."
        )

    if not all(
        isinstance(
            partido,
            dict,
        )
        for partido in payload
    ):
        raise OpenLigaDBValidationError(
            "El payload contiene registros "
            "que no son objetos JSON."
        )

    ids_payload = [
        partido.get(
            "matchID"
        )
        for partido in payload
    ]

    if any(
        valor is None
        for valor in ids_payload
    ):
        raise OpenLigaDBValidationError(
            "Existen partidos sin matchID."
        )

    ids_payload_int = [
        int(valor)
        for valor in ids_payload
    ]

    if (
        len(ids_payload_int)
        != len(
            set(
                ids_payload_int
            )
        )
    ):
        raise OpenLigaDBValidationError(
            "Existen matchID duplicados "
            "en el payload."
        )

    ids_ausentes = (
        ids_requeridos
        - set(
            ids_payload_int
        )
    )

    if ids_ausentes:
        raise OpenLigaDBValidationError(
            "El payload no contiene todos los "
            "partidos Bayer requeridos. "
            f"Ausentes: {sorted(ids_ausentes)}"
        )


def solicitar_openliga_api(
    url: str,
    ids_requeridos: set[int],
    timeout=OPENLIGADB_TIMEOUT_PRODUCTIVO,
    session: requests.Session | None = None,
) -> list:
    """Consulta la API y traduce sus errores al contrato del modelo."""

    cliente_http = (
        session
        if session is not None
        else requests
    )

    try:
        respuesta = cliente_http.get(
            url,
            timeout=timeout,
        )

    except requests.exceptions.Timeout as exc:
        raise OpenLigaDBTimeoutError(
            "Timeout al consultar OpenLigaDB."
        ) from exc

    except requests.exceptions.ConnectionError as exc:
        raise OpenLigaDBConnectionError(
            "No se pudo conectar con OpenLigaDB."
        ) from exc

    except requests.exceptions.RequestException as exc:
        raise OpenLigaDBConnectionError(
            "Error de transporte al consultar "
            "OpenLigaDB."
        ) from exc

    try:
        respuesta.raise_for_status()

    except requests.exceptions.HTTPError as exc:
        raise OpenLigaDBHTTPError(
            "OpenLigaDB devolvió un estado HTTP "
            f"no válido: {respuesta.status_code}."
        ) from exc

    try:
        payload = respuesta.json()

    except (
        requests.exceptions.JSONDecodeError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        raise OpenLigaDBJSONError(
            "La API OpenLigaDB no devolvió "
            "JSON válido."
        ) from exc

    validar_payload_openliga(
        payload,
        ids_requeridos,
    )

    return payload


def obtener_payload_openliga(
    ids_requeridos: set[int],
    url: str = OPENLIGADB_URL_PRODUCTIVA,
    ruta_fallback: Path = OPENLIGADB_FALLBACK_PATH,
    timeout=OPENLIGADB_TIMEOUT_PRODUCTIVO,
    session: requests.Session | None = None,
) -> tuple[list, dict]:
    """Obtiene el payload desde API y activa fallback ante error controlado."""

    try:
        payload = solicitar_openliga_api(
            url=url,
            ids_requeridos=ids_requeridos,
            timeout=timeout,
            session=session,
        )

        metadata = {
            "source_used": "api",
            "used_fallback": False,
            "api_ok": True,
            "error_type": None,
            "error_message": None,
        }

        return (
            payload,
            metadata,
        )

    except OpenLigaDBError as exc:
        payload_fallback = (
            leer_fallback_openliga(
                ruta_fallback
            )
        )

        validar_payload_openliga(
            payload_fallback,
            ids_requeridos,
        )

        metadata = {
            "source_used": "fallback",
            "used_fallback": True,
            "api_ok": False,
            "error_type": (
                type(exc).__name__
            ),
            "error_message": str(
                exc
            ),
        }

        return (
            payload_fallback,
            metadata,
        )


def extraer_resultado_final_openliga(
    partido: dict,
) -> dict:
    """Extrae exclusivamente el resultado final resultOrderID=2."""

    resultados = (
        partido.get(
            "matchResults"
        )
        or []
    )

    resultados_finales = [
        resultado
        for resultado in resultados
        if (
            isinstance(
                resultado,
                dict,
            )
            and
            resultado.get(
                "resultOrderID"
            )
            == 2
        )
    ]

    if len(
        resultados_finales
    ) != 1:
        raise OpenLigaDBValidationError(
            "El partido "
            f"{partido.get('matchID')} "
            "no contiene exactamente un "
            "resultado final resultOrderID=2."
        )

    resultado = (
        resultados_finales[
            0
        ]
    )

    points_team1 = (
        resultado.get(
            "pointsTeam1"
        )
    )

    points_team2 = (
        resultado.get(
            "pointsTeam2"
        )
    )

    if (
        points_team1 is None
        or points_team2 is None
    ):
        raise OpenLigaDBValidationError(
            "El resultado final no contiene "
            "marcador completo."
        )

    return resultado


def normalizar_partidos_bayer_openliga(
    payload: list,
    bridge: pd.DataFrame,
) -> pd.DataFrame:
    """Normaliza los 34 partidos Bayer relacionados mediante IDs."""

    lookup = {
        int(
            partido[
                "matchID"
            ]
        ): partido
        for partido in payload
    }

    registros = []

    for fila in bridge.itertuples(
        index=False
    ):
        openliga_match_id = int(
            fila.openliga_match_id
        )

        partido = lookup.get(
            openliga_match_id
        )

        if partido is None:
            raise OpenLigaDBValidationError(
                "No se encuentra el partido "
                f"{openliga_match_id}."
            )

        group = (
            partido.get(
                "group"
            )
            or {}
        )

        team1 = (
            partido.get(
                "team1"
            )
            or {}
        )

        team2 = (
            partido.get(
                "team2"
            )
            or {}
        )

        resultado_final = (
            extraer_resultado_final_openliga(
                partido
            )
        )

        registros.append(
            {
                "statsbomb_match_id": int(
                    fila.statsbomb_match_id
                ),
                "openliga_match_id": (
                    openliga_match_id
                ),
                "match_week": int(
                    group.get(
                        "groupOrderID"
                    )
                ),
                "match_date_time": (
                    partido.get(
                        "matchDateTime"
                    )
                ),
                "match_date_time_utc": (
                    partido.get(
                        "matchDateTimeUTC"
                    )
                ),
                "match_is_finished": bool(
                    partido.get(
                        "matchIsFinished"
                    )
                ),
                "home_team_openliga_id": (
                    team1.get(
                        "teamId"
                    )
                ),
                "home_team_openliga_name": (
                    team1.get(
                        "teamName"
                    )
                ),
                "away_team_openliga_id": (
                    team2.get(
                        "teamId"
                    )
                ),
                "away_team_openliga_name": (
                    team2.get(
                        "teamName"
                    )
                ),
                "home_team_canonical": (
                    fila.local_canonico
                ),
                "away_team_canonical": (
                    fila.visitante_canonico
                ),
                "home_goals": int(
                    resultado_final[
                        "pointsTeam1"
                    ]
                ),
                "away_goals": int(
                    resultado_final[
                        "pointsTeam2"
                    ]
                ),
                "result_name": (
                    resultado_final.get(
                        "resultName"
                    )
                ),
                "result_order_id": int(
                    resultado_final[
                        "resultOrderID"
                    ]
                ),
            }
        )

    return (
        pd.DataFrame(
            registros
        )
        .sort_values(
            [
                "match_week",
                "statsbomb_match_id",
            ]
        )
        .reset_index(
            drop=True
        )
    )


def normalizar_goles_bayer_openliga(
    payload: list,
    bridge: pd.DataFrame,
) -> pd.DataFrame:
    """Normaliza los goles de los 34 partidos vinculados por IDs."""

    lookup = {
        int(
            partido[
                "matchID"
            ]
        ): partido
        for partido in payload
    }

    bridge_lookup = (
        bridge.set_index(
            "openliga_match_id"
        )
    )

    registros = []

    for openliga_match_id in sorted(
        int(valor)
        for valor in bridge[
            "openliga_match_id"
        ]
        .tolist()
    ):
        partido = lookup[
            openliga_match_id
        ]

        statsbomb_match_id = int(
            bridge_lookup.loc[
                openliga_match_id,
                "statsbomb_match_id",
            ]
        )

        for goal in (
            partido.get(
                "goals"
            )
            or []
        ):
            registros.append(
                {
                    "statsbomb_match_id": (
                        statsbomb_match_id
                    ),
                    "openliga_match_id": (
                        openliga_match_id
                    ),
                    "goal_id": (
                        goal.get(
                            "goalID"
                        )
                    ),
                    "scoring_team_id": (
                        goal.get(
                            "scoringTeamId"
                        )
                    ),
                    "goal_getter_id": (
                        goal.get(
                            "goalGetterID"
                        )
                    ),
                    "goal_getter_name": (
                        goal.get(
                            "goalGetterName"
                        )
                    ),
                    "match_minute": (
                        goal.get(
                            "matchMinute"
                        )
                    ),
                    "score_team1": (
                        goal.get(
                            "scoreTeam1"
                        )
                    ),
                    "score_team2": (
                        goal.get(
                            "scoreTeam2"
                        )
                    ),
                    "is_penalty": bool(
                        goal.get(
                            "isPenalty"
                        )
                    ),
                    "is_own_goal": bool(
                        goal.get(
                            "isOwnGoal"
                        )
                    ),
                    "is_overtime": bool(
                        goal.get(
                            "isOvertime"
                        )
                    ),
                    "comment": (
                        goal.get(
                            "comment"
                        )
                    ),
                }
            )

    return (
        pd.DataFrame(
            registros
        )
        .sort_values(
            [
                "statsbomb_match_id",
                "match_minute",
                "goal_id",
            ],
            na_position="last",
        )
        .reset_index(
            drop=True
        )
    )


def cargar_openligadb_bayer(
    bridge: pd.DataFrame,
    url: str = OPENLIGADB_URL_PRODUCTIVA,
    ruta_fallback: Path = OPENLIGADB_FALLBACK_PATH,
    timeout=OPENLIGADB_TIMEOUT_PRODUCTIVO,
    session: requests.Session | None = None,
) -> dict:
    """Ejecuta el contrato API/fallback y devuelve partidos, goles y metadata."""

    ids_requeridos = {
        int(valor)
        for valor in bridge[
            "openliga_match_id"
        ]
        .tolist()
    }

    payload, metadata = (
        obtener_payload_openliga(
            ids_requeridos=ids_requeridos,
            url=url,
            ruta_fallback=ruta_fallback,
            timeout=timeout,
            session=session,
        )
    )

    df_matches = (
        normalizar_partidos_bayer_openliga(
            payload,
            bridge,
        )
    )

    df_goals = (
        normalizar_goles_bayer_openliga(
            payload,
            bridge,
        )
    )

    return {
        "matches": df_matches,
        "goals": df_goals,
        "metadata": metadata,
    }


def _file_version_token(
    path: Path,
) -> tuple[int, int]:
    """Genera una firma física para invalidar caché si cambia un archivo."""

    if not path.is_file():
        raise FileNotFoundError(
            f"No existe el archivo requerido: {path}"
        )

    stat = path.stat()

    return (
        stat.st_size,
        stat.st_mtime_ns,
    )


@st.cache_data(
    show_spinner=False,
)
def _load_openligadb_bridge_cached(
    version_token: tuple[int, int],
) -> pd.DataFrame:
    """Carga y cachea el puente StatsBomb ↔ OpenLigaDB."""

    del version_token

    bridge = pd.read_csv(
        OPENLIGADB_BRIDGE_PATH
    )

    columnas_requeridas = {
        "statsbomb_match_id",
        "openliga_match_id",
        "jornada_statsbomb",
        "local_canonico",
        "visitante_canonico",
        "goles_local_statsbomb",
        "goles_visitante_statsbomb",
    }

    columnas_ausentes = (
        columnas_requeridas
        - set(
            bridge.columns
        )
    )

    if columnas_ausentes:
        raise OpenLigaDBValidationError(
            "El puente StatsBomb ↔ OpenLigaDB "
            "no contiene todas las columnas requeridas. "
            f"Ausentes: {sorted(columnas_ausentes)}"
        )

    if len(
        bridge
    ) != 34:
        raise OpenLigaDBValidationError(
            "El puente StatsBomb ↔ OpenLigaDB "
            "debe contener 34 filas y contiene "
            f"{len(bridge)}."
        )

    if (
        bridge[
            "statsbomb_match_id"
        ]
        .isna()
        .any()
        or
        bridge[
            "openliga_match_id"
        ]
        .isna()
        .any()
    ):
        raise OpenLigaDBValidationError(
            "El puente contiene IDs nulos."
        )

    if (
        bridge[
            "statsbomb_match_id"
        ]
        .duplicated()
        .any()
        or
        bridge[
            "openliga_match_id"
        ]
        .duplicated()
        .any()
    ):
        raise OpenLigaDBValidationError(
            "El puente contiene IDs duplicados."
        )

    return bridge


def load_openligadb_bridge() -> pd.DataFrame:
    """Carga el bridge con invalidación por firma física."""

    return _load_openligadb_bridge_cached(
        version_token=(
            _file_version_token(
                OPENLIGADB_BRIDGE_PATH
            )
        )
    )


@st.cache_data(
    ttl=OPENLIGADB_CACHE_TTL_SECONDS,
    show_spinner=False,
)
def _load_openligadb_bayer_cached(
    url: str,
    timeout: tuple[int, int],
    bridge_version_token: tuple[int, int],
    fallback_version_token: tuple[int, int],
) -> dict:
    """Cachea la integración final de OpenLigaDB."""

    del bridge_version_token
    del fallback_version_token

    bridge = (
        load_openligadb_bridge()
    )

    return cargar_openligadb_bayer(
        bridge=bridge,
        url=url,
        ruta_fallback=OPENLIGADB_FALLBACK_PATH,
        timeout=timeout,
    )


def load_openligadb_bayer(
    url: str = OPENLIGADB_URL_PRODUCTIVA,
    timeout=OPENLIGADB_TIMEOUT_PRODUCTIVO,
) -> dict:
    """Interfaz cacheada utilizada por la aplicación Streamlit."""

    timeout_tuple = tuple(
        int(
            valor
        )
        for valor in timeout
    )

    if len(
        timeout_tuple
    ) != 2:
        raise ValueError(
            "El timeout OpenLigaDB debe contener "
            "dos valores: conexión y lectura."
        )

    return _load_openligadb_bayer_cached(
        url=url,
        timeout=timeout_tuple,
        bridge_version_token=(
            _file_version_token(
                OPENLIGADB_BRIDGE_PATH
            )
        ),
        fallback_version_token=(
            _file_version_token(
                OPENLIGADB_FALLBACK_PATH
            )
        ),
    )


def clear_openligadb_cache() -> None:
    """Limpia exclusivamente las cachés del modelo OpenLigaDB."""

    _load_openligadb_bridge_cached.clear()
    _load_openligadb_bayer_cached.clear()
