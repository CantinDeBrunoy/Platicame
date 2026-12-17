"""Ouverture de la base SQLite : création du fichier, migrations, catalogue par défaut."""

import sqlite3
from pathlib import Path

from app.db.catalog import ensure_catalog
from app.db.schema import migrate


def connect(db_path: Path | str, *, check_same_thread: bool = False) -> sqlite3.Connection:
    """Ouvre la base (la crée au besoin) et la met à jour.

    - crée le dossier parent si nécessaire ;
    - applique les migrations manquantes ;
    - insère le catalogue par défaut (scénarios, parcours de compétences) si les tables sont
      vides.

    `check_same_thread=False` par défaut : FastAPI peut ouvrir la connexion dans un thread
    (dépendance) et l'utiliser dans un autre (route), jamais en même temps.
    """
    path = Path(db_path)
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    migrate(conn)
    ensure_catalog(conn)
    return conn
