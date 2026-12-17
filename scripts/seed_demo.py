"""Remplit une base de démonstration Platícame (apprenante B1, une dizaine d'appels, un examen).

Usage (depuis la racine du dépôt) :
    python scripts/seed_demo.py              # base de Settings.db_path, refuse si déjà remplie
    python scripts/seed_demo.py --reset      # supprime la base existante puis la remplit
    python scripts/seed_demo.py --db data/demo.db
"""

import argparse
import sys
from pathlib import Path

# Permet de lancer le script sans installer le paquet.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402
from app.db.connection import connect  # noqa: E402
from app.db.demo import seed_demo  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée : crée la base et y insère les données de démonstration."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, default=None, help="chemin de la base SQLite")
    parser.add_argument("--reset", action="store_true", help="supprime la base avant de seeder")
    args = parser.parse_args(argv)

    db_path: Path = args.db or get_settings().db_path
    if args.reset and db_path.exists():
        db_path.unlink()
    conn = connect(db_path)
    try:
        if conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] > 0:
            print(f"{db_path} contient déjà des sessions : relance avec --reset pour la refaire.")
            return 1
        summary = seed_demo(conn)
    finally:
        conn.close()
    print(f"Base de démonstration créée : {db_path} ({summary})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
