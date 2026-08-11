"""Configuración de rutas y constantes estructurales del proyecto."""

from __future__ import annotations

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"

SQLITE_PATH = (
    DATA_DIR
    / "database"
    / "bayer_leverkusen_2023_24.sqlite"
)

OPENLIGADB_BRIDGE_PATH = (
    DATA_DIR
    / "processed"
    / "indice_partidos_bayer_2023_24.csv"
)

OPENLIGADB_FALLBACK_PATH = (
    DATA_DIR
    / "raw"
    / "openligadb"
    / "bl1_2023.json"
)
