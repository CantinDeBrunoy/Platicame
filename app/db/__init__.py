"""Accès à la base SQLite : profil, sessions, erreurs, vocabulaire, révisions (T02).

- `app.db.connection.connect` ouvre la base (création et migrations automatiques) ;
- `app.db.repository` regroupe les fonctions de lecture et d'écriture ;
- `app.db.models` définit les types d'API absents des types partagés.
"""

from app.db.connection import connect

__all__ = ["connect"]
