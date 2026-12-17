"""Données de démonstration : une apprenante francophone de niveau B1, en espagnol d'Amérique
latine, avec un examen de départ, une dizaine d'appels, des erreurs, du vocabulaire, des
révisions, des souvenirs et des bulletins.

Utilisé par scripts/seed_demo.py et par les tests. Les notes sont fabriquées pour être
plausibles ; elles ne suivent pas forcément les règles exactes de T04.
"""

import sqlite3
from datetime import datetime, timedelta

from app.db import repository as repo
from app.db.models import AppSettingsUpdate, OnboardingRequest, ReportCard
from app.shared.types import (
    ErrorCategory,
    ErrorItem,
    ExamReport,
    ExamSectionResult,
    Mission,
    SessionReport,
    SkillId,
    SkillScore,
    TranscriptLine,
    VocabItem,
)

LEARNER_NAME = "Camille"

# Pondération du plan (docs/PLAN.md), utilisée ici seulement pour fabriquer des notes cohérentes.
_WEIGHTS: dict[SkillId, float] = {
    "grammar": 0.20,
    "fluency": 0.20,
    "listening": 0.20,
    "vocabulary": 0.15,
    "interaction": 0.15,
    "pronunciation": 0.10,
}

# (catégorie, phrase fautive, correction, explication, gravité)
_ERRORS: list[tuple[ErrorCategory, str, str, str, int]] = [
    (ErrorCategory.SER_ESTAR, "Soy cansada hoy.", "Estoy cansada hoy.",
     "État passager → « estar ».", 2),
    (ErrorCategory.PRETERITO_IMPERFECTO, "Cuando fui niña, vivía en Lyon.",
     "Cuando era niña, vivía en Lyon.",
     "Description dans le passé (cadre, âge) → imparfait « era ».", 2),
    (ErrorCategory.POR_PARA, "Trabajo por ganar dinero.", "Trabajo para ganar dinero.",
     "But → « para » + infinitif.", 2),
    (ErrorCategory.GALICISMO, "Hice una demanda de trabajo.", "Hice una solicitud de empleo.",
     "« demanda » = plainte ; une candidature se dit « solicitud ».", 2),
    (ErrorCategory.SUBJUNTIVO, "Espero que vienes a la fiesta.", "Espero que vengas a la fiesta.",
     "« esperar que » exprime un souhait → subjonctif.", 3),
    (ErrorCategory.GUSTAR, "Yo gusto mucho las arepas.", "Me gustan mucho las arepas.",
     "« gustar » se construit comme « plaire » : me gustan + pluriel.", 2),
    (ErrorCategory.CONCORDANCIA, "La problema es grande.", "El problema es grande.",
     "« problema » est masculin.", 1),
    (ErrorCategory.FALSOS_AMIGOS, "Estoy muy constipada.", "Estoy muy resfriada.",
     "« constipada » = enrhumée en Espagne, mais prête à confusion ; en Amérique latine, "
     "« resfriada ».", 1),
    (ErrorCategory.PREPOSICIONES, "Pienso de mi familia.", "Pienso en mi familia.",
     "« pensar en » = penser à quelqu'un.", 2),
    (ErrorCategory.VARIANTE_ESPANA, "Vamos a coger el autobús.", "Vamos a tomar el camión.",
     "Pas une faute : au Mexique, on dit « tomar el camión » (« coger » est vulgaire).", 1),
    (ErrorCategory.CONJUGACION, "Ayer yo hació la cena.", "Ayer yo hice la cena.",
     "Passé simple irrégulier : hacer → hice.", 2),
    (ErrorCategory.USO_FRANCES, "Es très bien.", "Está muy bien.",
     "Mot français glissé dans la phrase.", 1),
]

_VOCAB: list[tuple[str, str, str]] = [
    ("chamba", "boulot (Mexique, familier)", "Tengo mucha chamba esta semana."),
    ("ahorita", "tout de suite / dans un moment", "Ahorita te llamo, ¿sí?"),
    ("parce", "pote (Colombie)", "¿Qué más, parce? ¿Todo bien?"),
    ("chévere", "génial", "La película estuvo chévere."),
    ("trancón", "embouteillage (Colombie)", "Llegué tarde por el trancón."),
    ("departamento", "appartement", "Busco un departamento cerca del trabajo."),
    ("agotado", "épuisé", "Después del viaje quedé agotado."),
    ("me di cuenta de que", "je me suis rendu compte que",
     "Me di cuenta de que había olvidado las llaves."),
    ("platicar", "bavarder (Mexique)", "Me encanta platicar con mis vecinos."),
    ("al tiro", "tout de suite (Chili)", "Voy al tiro, espérame."),
    ("bacán", "super (Chili, Pérou)", "El concierto estuvo bacán."),
    ("la cuadra", "le pâté de maisons", "La panadería está a dos cuadras."),
]

_MEMORIES = [
    "Trabaja en logística en Lyon. Quiere usar el español en su trabajo con proveedores de "
    "Colombia.",
    "Tiene un gato que se llama Tortilla. Le encanta cocinar comida mexicana.",
    "Viajó a Oaxaca hace dos años y quiere volver para el Día de Muertos.",
    "Está preparando una entrevista en español para el mes de febrero.",
    "Corre los domingos por la mañana a orillas del Ródano.",
]

# (mode, scénario éventuel, mission, commentaire du prof)
_CALLS: list[tuple[str, str | None, str | None, str]] = [
    ("free", None, None,
     "Premier appel détendu : tu oses parler, c'est l'essentiel. Attention à ser/estar."),
    ("roleplay", "taqueria-cdmx", "Commande sans utiliser de mot français",
     "Commande réussie chez Don Chuy ! Ton vocabulaire de la nourriture progresse."),
    ("free", None, None,
     "Bonne aisance sur ton travail. Les passés restent fragiles : relis l'imparfait."),
    ("debate", None, "Utilise 2 fois « creo que / no creo que »",
     "Tu défends bien ton avis sur le télétravail. Le subjonctif après « no creo que » arrive."),
    ("review", None, None,
     "Révision efficace : ser/estar est presque acquis. Continue comme ça."),
    ("roleplay", "taxi-bogota", None,
     "Très bonne interaction avec Don Álvaro, tu as su négocier le trajet."),
    ("free", None, "Raconte un souvenir avec 3 verbes à l'imparfait",
     "Ton récit de voyage à Oaxaca était vivant. Encore quelques confusions por/para."),
    ("roleplay", "alquiler-buenos-aires", None,
     "Le voseo de Valeria ne t'a pas déstabilisée, bravo. Travaille les prépositions."),
    ("debate", None, None,
     "Argumentation plus riche, avec des connecteurs variés. Tu progresses nettement."),
    ("free", None, "Utilise 3 fois le subjonctif",
     "Appel fluide et naturel. Le subjonctif apparaît, même s'il n'est pas encore régulier."),
]

_TRANSCRIPT_TEACHER = [
    "¡Hola, {name}! ¿Cómo estás? ¿Qué tal tu semana?",
    "¡Qué bueno! Cuéntame más, ¿qué pasó después?",
    "Ah, ya veo. ¿Y tú qué opinas de eso?",
    "Me encanta escucharte. Bueno, ya casi terminamos. ¡Hasta la próxima!",
]


def _skills(base: float, level: str, rng_offset: int) -> list[SkillScore]:
    """Notes par compétence autour de `base`, avec de petites variations déterministes."""
    variations = {
        "listening": 0.5, "fluency": -0.5, "grammar": -1.0,
        "vocabulary": 0.5, "pronunciation": 1.0, "interaction": 0.5,
    }
    scores = []
    for skill, delta in variations.items():
        wobble = ((rng_offset * 7 + len(skill)) % 3 - 1) * 0.5
        grade = min(20.0, max(0.0, base + delta + wobble))
        trend = "up" if rng_offset % 3 == 0 else "flat" if rng_offset % 3 == 1 else "down"
        scores.append(SkillScore(skill=skill, grade20=grade, level=level, trend=trend))
    return scores


def _weighted(skills: list[SkillScore]) -> float:
    return round(sum(_WEIGHTS[s.skill] * s.grade20 for s in skills) * 2) / 2


def _errors_for(session_id: str, index: int) -> list[ErrorItem]:
    count = 2 + index % 3
    items = []
    for k in range(count):
        category, original, correction, explanation, severity = _ERRORS[
            (index * 2 + k) % len(_ERRORS)
        ]
        items.append(
            ErrorItem(
                id=f"{session_id}-e{k + 1}",
                original=original,
                correction=correction,
                explanation_fr=explanation,
                category=category,
                severity=severity,
                turn_index=2 * k + 1,
            )
        )
    # L'erreur ser/estar revient régulièrement (erreur récurrente).
    if index % 3 == 0 and all(e.category != ErrorCategory.SER_ESTAR for e in items):
        category, original, correction, explanation, severity = _ERRORS[0]
        items.append(
            ErrorItem(
                id=f"{session_id}-e{count + 1}",
                original=original,
                correction=correction,
                explanation_fr=explanation,
                category=category,
                severity=severity,
                turn_index=2 * count + 1,
            )
        )
    return items


def _transcript(errors: list[ErrorItem]) -> list[TranscriptLine]:
    lines: list[TranscriptLine] = []
    for turn in range(2 * len(errors) + 2):
        if turn % 2 == 0:
            text = _TRANSCRIPT_TEACHER[min(turn // 2, len(_TRANSCRIPT_TEACHER) - 1)]
            lines.append(
                TranscriptLine(speaker="teacher", text=text.format(name=LEARNER_NAME),
                               error_ids=[])
            )
        else:
            matching = [e for e in errors if e.turn_index == turn]
            text = matching[0].original if matching else "Sí, claro, me parece muy bien."
            lines.append(
                TranscriptLine(speaker="user", text=text, error_ids=[e.id for e in matching])
            )
    return lines


def _placement(now: datetime) -> ExamReport:
    moment = now - timedelta(days=24, hours=3)
    session_id = "s_demo_placement"
    errors = _errors_for(session_id, 1)
    skills = [
        SkillScore(skill="listening", grade20=12.5, level="B1", trend="flat"),
        SkillScore(skill="fluency", grade20=11.0, level="B1", trend="flat"),
        SkillScore(skill="grammar", grade20=10.0, level="A2", trend="flat"),
        SkillScore(skill="vocabulary", grade20=12.0, level="B1", trend="flat"),
        SkillScore(skill="pronunciation", grade20=13.0, level="B1", trend="flat"),
        SkillScore(skill="interaction", grade20=12.0, level="B1", trend="flat"),
    ]
    return ExamReport(
        session_id=session_id,
        date=repo.to_iso(moment),
        mode="exam",
        duration_sec=1210,
        target_level="B1.1",
        grade20=_weighted(skills),
        skills=skills,
        teacher_comment_fr=(
            "Camille comprend bien l'espagnol parlé et ose s'exprimer. La grammaire des temps "
            "du passé et le subjonctif sont encore fragiles : niveau B1.1 pour démarrer."
        ),
        top_errors=errors[:3],
        all_errors=errors,
        new_vocab=[],
        transcript=_transcript(errors),
        xp_gained=100,
        exam_type="placement",
        result_level="B1.1",
        sections=[
            ExamSectionResult(id="charla", grade20=12.5,
                              comment_fr="Présentation fluide, vocabulaire du travail correct."),
            ExamSectionResult(id="comprension", grade20=13.0,
                              comment_fr="Bonne compréhension globale, détails parfois manqués."),
            ExamSectionResult(id="gramatica", grade20=9.5,
                              comment_fr="Prétérit et imparfait confondus ; subjonctif absent."),
            ExamSectionResult(id="rol", grade20=12.0,
                              comment_fr="Jeu de rôle réussi, quelques galicismes."),
            ExamSectionResult(id="opinion", grade20=11.0,
                              comment_fr="Avis clair mais peu nuancé, connecteurs simples."),
        ],
        strengths_fr=["Compréhension orale", "Prononciation claire", "Ose prendre la parole"],
        weaknesses_fr=["Prétérit / imparfait", "Subjonctif", "Galicismes"],
        study_plan_fr=[
            "Raconter des souvenirs en mêlant prétérit et imparfait.",
            "Introduire le subjonctif après « espero que », « no creo que ».",
            "Repérer les faux amis et galicismes fréquents.",
        ],
    )


def seed_demo(conn: sqlite3.Connection, *, now: datetime | None = None) -> dict[str, int]:
    """Remplit une base (déjà migrée) avec les données de démonstration.

    À appeler sur une base vide de données utilisateur. Renvoie un petit résumé des volumes.
    """
    moment = now or repo.utcnow()
    repo.save_onboarding(
        conn,
        OnboardingRequest(
            name=LEARNER_NAME, accent="neutral", voice="es-LA-neutral-1", goal="work",
            daily_minutes=20,
        ),
        now=moment,
    )
    repo.update_settings(
        conn, AppSettingsUpdate(speech_rate=0.95, patience_sec=1.8, correction_mode="recast")
    )

    placement = _placement(moment)
    repo.save_exam_report(conn, placement, now=moment)

    # Dix appels sur trois semaines ; les quatre derniers jours consécutifs (série en cours).
    days_ago = [21, 19, 16, 13, 11, 9, 3, 2, 1, 0]
    session_errors: list[tuple[str, ErrorItem]] = []  # (session, erreur)
    for index, ((mode, scenario_id, mission_text, comment), ago) in enumerate(
        zip(_CALLS, days_ago, strict=True)
    ):
        start = moment - timedelta(days=ago, hours=(index * 5) % 9 + 1)
        session_id = f"s_demo_call_{index + 1:02d}"
        skills = _skills(11.5 + index * 0.3, "B1", index)
        errors = _errors_for(session_id, index)
        session_errors.extend((session_id, e) for e in errors)
        vocab = [
            VocabItem(word=w, translation_fr=t, example=e)
            for w, t, e in (_VOCAB[(index + k) % len(_VOCAB)] for k in range(2))
        ]
        report = SessionReport(
            session_id=session_id,
            date=repo.to_iso(start),
            mode=mode,
            duration_sec=420 + (index * 97) % 600,
            target_level="B1.1",
            grade20=_weighted(skills),
            skills=skills,
            teacher_comment_fr=comment,
            top_errors=sorted(errors, key=lambda e: -e.severity)[:3],
            all_errors=errors,
            new_vocab=vocab,
            transcript=_transcript(errors),
            xp_gained=40 + index * 5,
            mission=Mission(text=mission_text, done=index % 2 == 1) if mission_text else None,
        )
        repo.create_session(
            conn, mode, scenario_id=scenario_id, session_id=session_id, target_level="B1.1",
            now=start,
        )
        repo.save_session_report(conn, report, now=start)
        repo.add_memory(conn, _MEMORIES[index % len(_MEMORIES)], session_id=session_id, now=start)

    repo.set_profile_level(conn, "B1.1", 0.45, now=moment)
    repo.set_daily_mission(conn, Mission(text="Utilise 3 fois le subjonctif", done=False))

    # Parcours : A1 et A2 validés, B1 en cours.
    for level in repo.get_skills_tree(conn):
        for position, node in enumerate(level.skills):
            if level.level in ("A1", "A2"):
                repo.update_skill_node(conn, node.id, "validated", 1.0)
            elif level.level == "B1":
                mastery = [0.8, 0.55, 0.3, 0.15][position % 4]
                state = "validated" if mastery >= 0.8 else "in_progress"
                repo.update_skill_node(
                    conn, node.id, state, 1.0 if state == "validated" else mastery
                )

    # Révisions : une carte par erreur distincte, une par mot ; certaines dues aujourd'hui.
    seen: set[str] = set()
    reviews = 0
    for k, (error_session_id, error) in enumerate(session_errors):
        if error.original in seen or error.category == ErrorCategory.VARIANTE_ESPANA:
            continue
        seen.add(error.original)
        due = moment - timedelta(hours=1) if k % 2 == 0 else moment + timedelta(days=k % 5 + 1)
        repo.create_review(
            conn, "error", error.original, error.correction, hint_fr=error.explanation_fr,
            error_id=error.id, error_session_id=error_session_id,
            card_state={"reps": k % 4, "interval_days": k % 4 * 2},
            due_at=due, now=moment - timedelta(days=10),
        )
        reviews += 1
    for k, (word, translation, example) in enumerate(_VOCAB):
        vocab_id = repo.get_vocab_id(conn, word)
        if vocab_id is None:
            continue
        due = moment - timedelta(hours=2) if k % 3 == 0 else moment + timedelta(days=k % 6 + 1)
        repo.create_review(
            conn, "vocab", word, translation, hint_fr=example, vocab_id=vocab_id,
            card_state={"reps": k % 3, "interval_days": k % 3 * 3}, due_at=due,
            now=moment - timedelta(days=10),
        )
        reviews += 1

    _seed_report_cards(conn, moment)
    return {"sessions": len(_CALLS) + 1, "exams": 1, "reviews": reviews}


def _seed_report_cards(conn: sqlite3.Connection, moment: datetime) -> None:
    """Deux bulletins hebdomadaires et un bulletin mensuel (valeurs de démonstration)."""
    today = moment.date()
    monday = today - timedelta(days=today.weekday())
    cards = [
        ReportCard(
            id=f"week-{monday - timedelta(days=7)}",
            period="week",
            start_date=str(monday - timedelta(days=7)),
            end_date=str(monday - timedelta(days=1)),
            label=f"Semaine du {(monday - timedelta(days=7)).strftime('%d/%m')}",
            sessions_count=3,
            total_minutes=34,
            average_grade20=12.5,
            skills=_skills(12.5, "B1", 4),
            appreciation_fr=(
                "Semaine régulière avec trois appels. Ser/estar est en net progrès ; les "
                "temps du passé restent à consolider. Belle énergie dans les jeux de rôle."
            ),
            objective_fr="Raconter un souvenir en utilisant correctement l'imparfait.",
            strengths_fr=["Régularité", "Interaction"],
            weaknesses_fr=["Prétérit / imparfait", "Por / para"],
        ),
        ReportCard(
            id=f"week-{monday - timedelta(days=14)}",
            period="week",
            start_date=str(monday - timedelta(days=14)),
            end_date=str(monday - timedelta(days=8)),
            label=f"Semaine du {(monday - timedelta(days=14)).strftime('%d/%m')}",
            sessions_count=2,
            total_minutes=21,
            average_grade20=11.5,
            skills=_skills(11.5, "B1", 1),
            appreciation_fr=(
                "Deux appels cette semaine : c'est un bon début, mais vise un appel par jour. "
                "Ta compréhension est solide ; la grammaire demande encore de l'attention."
            ),
            objective_fr="Faire au moins quatre appels la semaine prochaine.",
            strengths_fr=["Compréhension orale"],
            weaknesses_fr=["Ser / estar", "Galicismes"],
        ),
        ReportCard(
            id=f"month-{today.replace(day=1) - timedelta(days=1):%Y-%m}",
            period="month",
            start_date=str((today.replace(day=1) - timedelta(days=1)).replace(day=1)),
            end_date=str(today.replace(day=1) - timedelta(days=1)),
            label="Mois précédent",
            sessions_count=4,
            total_minutes=45,
            average_grade20=12.0,
            skills=_skills(12.0, "B1", 2),
            appreciation_fr=(
                "Un premier mois prometteur après l'examen de départ. Camille parle avec plus "
                "d'assurance et commet moins de galicismes. Le subjonctif est l'objectif du "
                "mois prochain."
            ),
            objective_fr="Employer le subjonctif après les expressions de souhait et de doute.",
            strengths_fr=["Aisance", "Prononciation"],
            weaknesses_fr=["Subjonctif", "Prépositions"],
        ),
    ]
    for card in cards:
        repo.save_report_card(conn, card, now=moment)
