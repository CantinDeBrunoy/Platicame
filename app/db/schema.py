"""Schéma SQLite de Platícame et migrations simples.

Principe des migrations : `MIGRATIONS[i]` fait passer la base de la version `i` à la version
`i + 1`. La version courante est stockée dans `PRAGMA user_version`. Pour faire évoluer le
schéma, on AJOUTE un script à la fin de la liste ; on ne modifie jamais un script déjà publié.

Choix : les rapports (SessionReport, ExamReport, bulletins) sont stockés en JSON tels que
l'API les sert, avec à côté quelques colonnes « de recherche » (date, mode, note…) pour filtrer
et trier sans relire le JSON.
"""

import sqlite3

_V1 = """
-- Profil de l'apprenant : une seule ligne (id = 1).
CREATE TABLE profile (
    id                  INTEGER PRIMARY KEY CHECK (id = 1),
    name                TEXT    NOT NULL DEFAULT '',
    accent              TEXT    NOT NULL DEFAULT 'neutral',
    voice               TEXT    NOT NULL DEFAULT '',
    goal                TEXT    NOT NULL DEFAULT 'culture',
    daily_minutes       INTEGER NOT NULL DEFAULT 20,
    global_level        TEXT    NOT NULL DEFAULT 'A1.1',
    progress_to_next    REAL    NOT NULL DEFAULT 0,
    daily_mission_json  TEXT,               -- Mission en JSON, ou NULL
    onboarded           INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT    NOT NULL,
    updated_at          TEXT    NOT NULL
);

-- Paramètres : une ligne par clé, valeur en JSON.
CREATE TABLE settings (
    key         TEXT PRIMARY KEY,
    value_json  TEXT NOT NULL
);

-- Sessions (appels et examens). report_json reste NULL tant que le bilan n'est pas prêt.
CREATE TABLE sessions (
    id              TEXT PRIMARY KEY,
    date            TEXT    NOT NULL,       -- ISO 8601 (UTC) du début de la session
    mode            TEXT    NOT NULL,       -- free | roleplay | debate | review | exam
    status          TEXT    NOT NULL DEFAULT 'started',  -- started | ended | reported
    duration_sec    INTEGER NOT NULL DEFAULT 0,
    target_level    TEXT,
    grade20         REAL,
    xp_gained       INTEGER NOT NULL DEFAULT 0,
    exam_type       TEXT,                   -- placement | level_up pour un examen
    scenario_id     TEXT,
    skill_id        TEXT,                   -- id d'une compétence du parcours (skills_tree)
    review_ids_json TEXT,                   -- liste d'ids de révisions ciblées, en JSON
    report_json     TEXT,                   -- SessionReport en JSON
    created_at      TEXT    NOT NULL,
    updated_at      TEXT    NOT NULL
);
CREATE INDEX idx_sessions_date ON sessions (date);
CREATE INDEX idx_sessions_mode ON sessions (mode);

-- Erreurs : une ligne par ErrorItem.
-- occurrences = nombre de fois où la même erreur (même catégorie, même phrase fautive
-- normalisée) a été commise jusqu'à celle-ci incluse.
CREATE TABLE errors (
    id              TEXT PRIMARY KEY,
    session_id      TEXT    NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    category        TEXT    NOT NULL,
    original        TEXT    NOT NULL,
    correction      TEXT    NOT NULL,
    explanation_fr  TEXT    NOT NULL,
    severity        INTEGER NOT NULL CHECK (severity IN (1, 2, 3)),
    turn_index      INTEGER NOT NULL,
    normalized      TEXT    NOT NULL,
    occurrences     INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT    NOT NULL
);
CREATE INDEX idx_errors_session ON errors (session_id);
CREATE INDEX idx_errors_category ON errors (category);
CREATE INDEX idx_errors_normalized ON errors (category, normalized);

-- Vocabulaire rencontré (un mot n'apparaît qu'une fois).
CREATE TABLE vocab (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    word            TEXT NOT NULL UNIQUE,
    translation_fr  TEXT NOT NULL,
    example         TEXT NOT NULL,
    audio_url       TEXT,
    session_id      TEXT REFERENCES sessions (id) ON DELETE SET NULL,
    created_at      TEXT NOT NULL
);

-- Cartes de révision espacée. La logique (card_state, due_at) appartient à T06.
CREATE TABLE reviews (
    id                  TEXT PRIMARY KEY,
    kind                TEXT NOT NULL CHECK (kind IN ('error', 'vocab')),
    error_id            TEXT REFERENCES errors (id) ON DELETE CASCADE,
    vocab_id            INTEGER REFERENCES vocab (id) ON DELETE CASCADE,
    front               TEXT NOT NULL,
    back                TEXT NOT NULL,
    hint_fr             TEXT,
    card_state          TEXT NOT NULL DEFAULT '{}',   -- état de révision espacée en JSON
    due_at              TEXT NOT NULL,
    last_reviewed_at    TEXT,
    last_knew           INTEGER,
    created_at          TEXT NOT NULL
);
CREATE INDEX idx_reviews_due ON reviews (due_at);

-- Examens : ExamReport en JSON (la session correspondante est dans sessions).
CREATE TABLE exams (
    id              TEXT PRIMARY KEY REFERENCES sessions (id) ON DELETE CASCADE,
    exam_type       TEXT NOT NULL,
    date            TEXT NOT NULL,
    result_level    TEXT,
    passed          INTEGER,
    grade20         REAL,
    report_json     TEXT NOT NULL
);

-- Souvenirs du tuteur : un texte court par session (généré par l'évaluateur).
CREATE TABLE memories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT REFERENCES sessions (id) ON DELETE CASCADE,
    text        TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

-- Scénarios de jeu de rôle (catalogue), objet Scenario complet en JSON.
CREATE TABLE scenarios (
    id          TEXT PRIMARY KEY,
    country     TEXT NOT NULL,
    city        TEXT NOT NULL,
    min_level   TEXT NOT NULL,
    position    INTEGER NOT NULL DEFAULT 0,
    data_json   TEXT NOT NULL
);

-- Parcours de compétences : une ligne par compétence d'un niveau.
CREATE TABLE skills_tree (
    id              TEXT PRIMARY KEY,
    level           TEXT NOT NULL,          -- A1 … C2
    position        INTEGER NOT NULL DEFAULT 0,
    title           TEXT NOT NULL,          -- en français
    description_fr  TEXT NOT NULL DEFAULT '',
    structures      TEXT NOT NULL DEFAULT '',  -- structures clés en espagnol (pour le tuteur)
    state           TEXT NOT NULL DEFAULT 'locked',  -- locked | in_progress | validated
    mastery         REAL NOT NULL DEFAULT 0 CHECK (mastery >= 0 AND mastery <= 1)
);
CREATE INDEX idx_skills_tree_level ON skills_tree (level, position);

-- Bulletins de période (semaine, mois), ReportCard en JSON. Calculés ailleurs (T04).
CREATE TABLE report_cards (
    id          TEXT PRIMARY KEY,
    period      TEXT NOT NULL CHECK (period IN ('week', 'month')),
    start_date  TEXT NOT NULL,
    end_date    TEXT NOT NULL,
    data_json   TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE INDEX idx_report_cards_period ON report_cards (period, start_date);
"""

# v2 : l'id d'une erreur n'est unique qu'au sein de sa session (le correcteur numérote « e1 »,
# « e2 »… à chaque appel). Clé primaire (session_id, id) ; les révisions pointent vers une
# erreur par ce couple. Reconstruction des deux tables (méthode recommandée par SQLite).
_V2 = """
CREATE TABLE errors_v2 (
    id              TEXT    NOT NULL,
    session_id      TEXT    NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    category        TEXT    NOT NULL,
    original        TEXT    NOT NULL,
    correction      TEXT    NOT NULL,
    explanation_fr  TEXT    NOT NULL,
    severity        INTEGER NOT NULL CHECK (severity IN (1, 2, 3)),
    turn_index      INTEGER NOT NULL,
    normalized      TEXT    NOT NULL,
    occurrences     INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT    NOT NULL,
    PRIMARY KEY (session_id, id)
);
INSERT INTO errors_v2 (id, session_id, category, original, correction, explanation_fr, severity,
                       turn_index, normalized, occurrences, created_at)
    SELECT id, session_id, category, original, correction, explanation_fr, severity,
           turn_index, normalized, occurrences, created_at
    FROM errors;

CREATE TABLE reviews_v2 (
    id                  TEXT PRIMARY KEY,
    kind                TEXT NOT NULL CHECK (kind IN ('error', 'vocab')),
    error_session_id    TEXT,
    error_id            TEXT,
    vocab_id            INTEGER REFERENCES vocab (id) ON DELETE CASCADE,
    front               TEXT NOT NULL,
    back                TEXT NOT NULL,
    hint_fr             TEXT,
    card_state          TEXT NOT NULL DEFAULT '{}',   -- état de révision espacée en JSON
    due_at              TEXT NOT NULL,
    last_reviewed_at    TEXT,
    last_knew           INTEGER,
    created_at          TEXT NOT NULL,
    CHECK ((error_id IS NULL) = (error_session_id IS NULL)),
    FOREIGN KEY (error_session_id, error_id) REFERENCES errors (session_id, id)
        ON DELETE CASCADE
);
INSERT INTO reviews_v2 (id, kind, error_session_id, error_id, vocab_id, front, back, hint_fr,
                        card_state, due_at, last_reviewed_at, last_knew, created_at)
    SELECT r.id, r.kind, e.session_id, CASE WHEN e.id IS NULL THEN NULL ELSE r.error_id END,
           r.vocab_id, r.front, r.back, r.hint_fr, r.card_state, r.due_at,
           r.last_reviewed_at, r.last_knew, r.created_at
    FROM reviews r LEFT JOIN errors e ON e.id = r.error_id;

DROP TABLE reviews;
DROP TABLE errors;
ALTER TABLE errors_v2 RENAME TO errors;
ALTER TABLE reviews_v2 RENAME TO reviews;
CREATE INDEX idx_errors_category ON errors (category);
CREATE INDEX idx_errors_normalized ON errors (category, normalized);
CREATE INDEX idx_reviews_due ON reviews (due_at);
CREATE INDEX idx_reviews_error ON reviews (error_session_id, error_id);
"""

# V3 (T13) : avancement dans le programme d'apprentissage (app/curriculum/).
_V3 = """
-- Appels du programme déjà notés, dans l'ordre (historique utilisé par plan_next_call).
CREATE TABLE curriculum_calls (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    at                  TEXT    NOT NULL,              -- ISO 8601, UTC
    kind                TEXT    NOT NULL
                        CHECK (kind IN ('lesson', 'roleplay', 'mission', 'unit_review', 'free')),
    unit_id             TEXT    NOT NULL,              -- id d'unité ('' : conversation libre)
    roleplay_id         TEXT,                          -- jeu de rôle, scène ou mission joué
    grade20             REAL    NOT NULL CHECK (grade20 BETWEEN 0 AND 20),
    mission_done        INTEGER CHECK (mission_done IN (0, 1)),
    chosen              INTEGER NOT NULL DEFAULT 0 CHECK (chosen IN (0, 1)),
    session_id          TEXT                           -- sessions.id, si l'appel est enregistré
);
CREATE INDEX idx_curriculum_calls_unit ON curriculum_calls (unit_id);

-- Unités validées (mission réussie) ou acquises (examen de départ), avec leur carte FSRS.
CREATE TABLE curriculum_units (
    unit_id             TEXT PRIMARY KEY,
    acquired            INTEGER NOT NULL DEFAULT 0 CHECK (acquired IN (0, 1)),
    validated_at        TEXT,
    card_state          TEXT,                          -- UnitCard en JSON, NULL si acquise
    due_at              TEXT,                          -- échéance de la révision d'unité
    updated_at          TEXT NOT NULL
);
"""

MIGRATIONS: list[str] = [_V1, _V2, _V3]
SCHEMA_VERSION = len(MIGRATIONS)


def current_version(conn: sqlite3.Connection) -> int:
    """Renvoie la version du schéma de la base (0 pour une base vide)."""
    return conn.execute("PRAGMA user_version").fetchone()[0]


def migrate(conn: sqlite3.Connection) -> int:
    """Applique les migrations manquantes et renvoie la version finale du schéma."""
    version = current_version(conn)
    if version > SCHEMA_VERSION:
        raise RuntimeError(
            f"Base en version {version}, plus récente que le code (version {SCHEMA_VERSION})."
        )
    if version == SCHEMA_VERSION:
        return version
    # Les reconstructions de tables (DROP puis RENAME) exigent des clés étrangères désactivées,
    # sinon DROP TABLE déclencherait les ON DELETE CASCADE. Le PRAGMA est sans effet dans une
    # transaction : on le règle avant, et on vérifie l'intégrité avant de valider.
    foreign_keys = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    conn.commit()
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        for index in range(version, SCHEMA_VERSION):
            # executescript valide la transaction en cours ; BEGIN/COMMIT explicites rendent
            # chaque migration atomique avec la mise à jour de user_version.
            script = f"BEGIN;\n{MIGRATIONS[index]}\nPRAGMA user_version = {index + 1};\n"
            conn.executescript(script)
            problems = conn.execute("PRAGMA foreign_key_check").fetchall()
            if problems:
                conn.rollback()
                raise RuntimeError(f"Migration {index + 1} : clés étrangères cassées {problems}")
            conn.commit()
    except BaseException:
        # Un script qui échoue en cours de route laisse sa transaction ouverte : on l'annule
        # (la base reste à l'ancienne version), sinon le PRAGMA du `finally` serait sans effet.
        conn.rollback()
        raise
    finally:
        conn.execute(f"PRAGMA foreign_keys = {'ON' if foreign_keys else 'OFF'}")
    return current_version(conn)
