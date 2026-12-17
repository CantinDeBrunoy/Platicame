"""Ouverture de la base SQLite : création du fichier, migrations, catalogue par défaut.

L'initialisation (migrations + catalogue) n'a lieu qu'une fois par fichier et par processus :
au démarrage de l'API (lifespan), ou à la première ouverture si personne ne l'a faite avant.
Les ouvertures suivantes se contentent d'ouvrir la connexion.
"""

import sqlite3
import threading
from pathlib import Path

from app.db.catalog import ensure_catalog
from app.db.schema import migrate

MEMORY = ":memory:"

_initialized: set[str] = set()
_init_lock = threading.Lock()


def _open(path: Path | str, check_same_thread: bool) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path), check_same_thread=check_same_thread)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _setup(conn: sqlite3.Connection) -> None:
    migrate(conn)
    ensure_catalog(conn)


def _key(path: Path) -> str:
    return str(path.resolve())


def initialize(db_path: Path | str) -> None:
    """Crée la base au besoin (dossier compris), applique les migrations et insère le
    catalogue (scénarios, parcours) si les tables sont vides. Sans effet si c'est déjà fait
    dans ce processus et que le fichier existe toujours."""
    if str(db_path) == MEMORY:
        return  # chaque connexion :memory: est une base distincte : voir connect()
    path = Path(db_path)
    with _init_lock:
        if _key(path) in _initialized and path.exists():
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = _open(path, check_same_thread=True)
        try:
            _setup(conn)
        finally:
            conn.close()
        _initialized.add(_key(path))


def connect(db_path: Path | str, *, check_same_thread: bool = False) -> sqlite3.Connection:
    """Ouvre la base, en l'initialisant d'abord si ce n'est pas encore fait (voir initialize).

    `check_same_thread=False` par défaut : FastAPI peut ouvrir la connexion dans un thread
    (dépendance) et l'utiliser dans un autre (route), jamais en même temps.
    """
    if str(db_path) == MEMORY:
        conn = _open(MEMORY, check_same_thread)
        _setup(conn)
        return conn
    initialize(db_path)
    return _open(db_path, check_same_thread)


def forget_initialized() -> None:
    """Oublie quelles bases ont été initialisées (pour les tests)."""
    with _init_lock:
        _initialized.clear()
