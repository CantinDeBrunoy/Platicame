"""Catalogue par défaut : scénarios latino-américains et parcours de compétences A1 → C2.

Ce contenu de référence est inséré à la création de la base (tables vides seulement), pour que
les écrans « Scénarios » et « Parcours » ne soient jamais vides, même sans données de démo.
"""

import sqlite3

from app.db.models import Character, Scenario

SCENARIOS: list[Scenario] = [
    Scenario(
        id="taqueria-cdmx",
        title="Commander dans une taquería",
        country="Mexique",
        city="Ciudad de México",
        min_level="A2",
        duration_min=8,
        description_fr="Tu commandes des tacos al pastor dans une taquería de la colonia Roma.",
        character=Character(
            name="Don Chuy",
            accent="chilango (Ciudad de México)",
            personality_fr="Taquero blagueur, rapide, plein d'expressions mexicaines.",
            description_es="taquero de la colonia Roma, lleva veinte años en el mismo puesto",
            caracter_es="bromista, rápido, usa mucho «güero», «órale» y «¿con todo?»",
            voice="es-MX-male-1",
        ),
        situation_es="Es la hora de la comida y el puesto está lleno. El cliente quiere pedir.",
        goal_es="Pedir cinco tacos con salsas a su gusto, preguntar el precio y pagar.",
        complications_es="Se acabó el pastor; solo queda suadero y campechano. No hay cambio.",
    ),
    Scenario(
        id="taxi-bogota",
        title="Prendre un taxi à Bogotá",
        country="Colombie",
        city="Bogotá",
        min_level="A2",
        duration_min=8,
        description_fr="Tu prends un taxi de l'aéroport El Dorado jusqu'à La Candelaria.",
        character=Character(
            name="Don Álvaro",
            accent="rolo (Bogotá)",
            personality_fr="Chauffeur poli et bavard, qui aime parler de sa ville.",
            description_es="taxista bogotano, muy amable, usa el «usted» con todo el mundo",
            caracter_es="cortés, conversador, curioso por la vida del pasajero",
            voice="es-CO-male-1",
        ),
        situation_es="El pasajero sube al taxi en el aeropuerto con su maleta.",
        goal_es="Dar la dirección, negociar la ruta por el trancón y pedir un recibo.",
        complications_es="Hay trancón en la calle 26; el taxímetro no funciona bien.",
    ),
    Scenario(
        id="alquiler-buenos-aires",
        title="Louer un appartement à Buenos Aires",
        country="Argentine",
        city="Buenos Aires",
        min_level="B1",
        duration_min=12,
        description_fr="Tu visites un deux-pièces à Palermo et tu négocies le contrat.",
        character=Character(
            name="Valeria",
            accent="porteño (voseo)",
            personality_fr="Agente immobilière directe, parle vite, utilise le voseo.",
            description_es="agente inmobiliaria de Palermo, habla rápido y con voseo",
            caracter_es="directa, segura de sí misma, un poco apurada",
            voice="es-AR-female-1",
        ),
        situation_es="Visita de un departamento de dos ambientes en Palermo Soho.",
        goal_es="Preguntar por el precio, las expensas, la garantía y negociar la fecha.",
        complications_es="Piden garantía propietaria en Buenos Aires; el precio está en dólares.",
    ),
    Scenario(
        id="entrevista-santiago",
        title="Entretien d'embauche à Santiago",
        country="Chili",
        city="Santiago",
        min_level="B1",
        duration_min=15,
        description_fr="Tu passes un entretien pour un poste dans une entreprise de logistique.",
        character=Character(
            name="Francisca Rojas",
            accent="chileno (Santiago)",
            personality_fr="Recruteuse exigeante mais bienveillante, quelques chilenismes.",
            description_es="jefa de recursos humanos de una empresa de logística en Providencia",
            caracter_es="profesional, exigente, usa algún «cachai» cuando se relaja",
            voice="es-CL-female-1",
        ),
        situation_es="Entrevista de trabajo para un puesto de coordinador de logística.",
        goal_es="Presentar su experiencia, explicar por qué quiere el puesto y negociar.",
        complications_es=(
            "Le piden un ejemplo concreto de un conflicto resuelto; el sueldo es bajo."
        ),
    ),
    Scenario(
        id="mercado-lima",
        title="Faire le marché à Lima",
        country="Pérou",
        city="Lima",
        min_level="A1",
        duration_min=6,
        description_fr="Tu achètes des fruits et des légumes au marché de Surquillo.",
        character=Character(
            name="Doña Rosa",
            accent="limeño",
            personality_fr="Marchande chaleureuse qui appelle tout le monde « casero ».",
            description_es="vendedora de frutas del mercado de Surquillo",
            caracter_es="cariñosa, paciente, recomienda frutas peruanas que el cliente no conoce",
            voice="es-PE-female-1",
        ),
        situation_es="Mañana de sábado en el mercado. El cliente quiere preparar un ceviche.",
        goal_es="Comprar limones, cebolla roja, ají y pescado, y preguntar los precios.",
        complications_es=(
            "No hay pescado fresco hoy; Doña Rosa le ofrece probar lúcuma y chirimoya."
        ),
    ),
    Scenario(
        id="medico-guadalajara",
        title="Chez le médecin à Guadalajara",
        country="Mexique",
        city="Guadalajara",
        min_level="B1",
        duration_min=10,
        description_fr="Tu expliques tes symptômes à une médecin après un repas trop épicé.",
        character=Character(
            name="Dra. Hernández",
            accent="tapatío (Jalisco)",
            personality_fr="Médecin calme et précise, pose beaucoup de questions.",
            description_es="médica general de un consultorio en Guadalajara",
            caracter_es="tranquila, precisa, hace muchas preguntas de seguimiento",
            voice="es-MX-female-1",
        ),
        situation_es="Consulta médica: el paciente tiene dolor de estómago desde ayer.",
        goal_es="Describir los síntomas, decir desde cuándo y entender el tratamiento.",
        complications_es=(
            "La doctora pregunta por alergias y medicamentos; la receta es complicada."
        ),
    ),
    Scenario(
        id="negociacion-medellin",
        title="Négocier avec un fournisseur à Medellín",
        country="Colombie",
        city="Medellín",
        min_level="B2",
        duration_min=15,
        description_fr="Tu négocies les délais et le prix d'une commande de café.",
        character=Character(
            name="Andrés Restrepo",
            accent="paisa (Antioquia)",
            personality_fr="Commercial charmeur et têtu, très « paisa ».",
            description_es="gerente comercial de una exportadora de café en Medellín",
            caracter_es="encantador pero terco, dice «pues» y «parce» y nunca baja el precio",
            voice="es-CO-male-1",
        ),
        situation_es="Videollamada para cerrar un pedido de café de especialidad para Francia.",
        goal_es="Conseguir un descuento por volumen y un plazo de entrega garantizado.",
        complications_es="La cosecha se retrasó por las lluvias; el precio internacional subió.",
    ),
    Scenario(
        id="hostal-cusco",
        title="Réserver une excursion à Cusco",
        country="Pérou",
        city="Cusco",
        min_level="A2",
        duration_min=8,
        description_fr="Tu organises une excursion vers la Vallée sacrée depuis ton hostal.",
        character=Character(
            name="Wilmer",
            accent="cusqueño (andino)",
            personality_fr="Réceptionniste serviable, parle lentement et clairement.",
            description_es="recepcionista de un hostal en San Blas, Cusco",
            caracter_es="servicial, habla despacio, recomienda tomar mate de coca",
            voice="es-PE-male-1",
        ),
        situation_es="El viajero quiere visitar el Valle Sagrado mañana.",
        goal_es="Reservar una excursión, preguntar el horario, el precio y qué llevar.",
        complications_es="El tour en grupo está lleno; solo queda uno privado, más caro.",
    ),
]

# (niveau, id, titre FR, description FR, structures clés en espagnol)
SKILLS_TREE: list[tuple[str, str, str, str, str]] = [
    ("A1", "a1-presentarse", "Se présenter", "Dire qui on est, d'où on vient, ce qu'on fait.",
     "me llamo, soy de, trabajo en, tengo … años"),
    ("A1", "a1-pedir", "Commander et demander", "Commander à manger, demander un prix.",
     "quisiera, ¿cuánto cuesta?, me da…, por favor"),
    ("A1", "a1-rutina", "Raconter sa journée", "Décrire ses habitudes au présent.",
     "presente regular e irregular, verbos reflexivos, a las …"),
    ("A2", "a2-pasado", "Raconter un week-end", "Raconter des faits passés simples.",
     "pretérito indefinido: fui, hice, comí, ayer, el fin de semana pasado"),
    ("A2", "a2-describir", "Décrire avant", "Décrire comment c'était avant.",
     "pretérito imperfecto: era, tenía, había, cuando era niño"),
    ("A2", "a2-planes", "Parler de ses projets", "Parler du futur proche et des projets.",
     "ir a + infinitivo, pensar + infinitivo, el próximo …"),
    ("A2", "a2-gustos", "Exprimer ses goûts", "Dire ce qu'on aime et ce qu'on préfère.",
     "me gusta(n), me encanta(n), prefiero, a mí también / tampoco"),
    ("B1", "b1-recuerdo", "Raconter un souvenir", "Raconter une anecdote en mêlant les passés.",
     "indefinido + imperfecto, de repente, mientras, me di cuenta de que"),
    ("B1", "b1-opinion", "Donner son opinion", "Donner et justifier son avis, nuancer.",
     "creo que / no creo que + subjuntivo, me parece que, en mi opinión"),
    ("B1", "b1-hipotesis", "Exprimer une hypothèse simple", "Parler de situations possibles.",
     "si + presente, futuro; si tuviera…, condicional simple"),
    ("B1", "b1-consejos", "Donner des conseils", "Conseiller et recommander.",
     "te recomiendo que + subjuntivo, deberías, ¿por qué no…?"),
    ("B2", "b2-argumentar", "Argumenter", "Défendre un point de vue et réfuter.",
     "aunque + subjuntivo, sin embargo, por un lado… por otro, es verdad que… pero"),
    ("B2", "b2-hipotesis-pasado", "Regretter et imaginer", "Hypothèses sur le passé.",
     "si hubiera + participio, habría + participio, ojalá hubiera"),
    ("B2", "b2-estilo-indirecto", "Rapporter des paroles", "Raconter ce qu'on t'a dit.",
     "me dijo que…, me preguntó si…, concordancia de tiempos"),
    ("C1", "c1-matizar", "Nuancer finement", "Exprimer des nuances et des degrés.",
     "no es que + subjuntivo, por mucho que, a no ser que, en cierta medida"),
    ("C1", "c1-registro", "Changer de registre", "Passer du familier au formel selon le contexte.",
     "usted / tú / vos, fórmulas de cortesía, coloquialismos regionales"),
    ("C1", "c1-exponer", "Faire un exposé", "Présenter un sujet complexe de façon structurée.",
     "conectores del discurso: en primer lugar, cabe destacar, en resumidas cuentas"),
    ("C2", "c2-humor", "Jouer avec la langue", "Comprendre et faire de l'humour, des jeux de mots.",
     "dobles sentidos, refranes, expresiones idiomáticas latinoamericanas"),
    ("C2", "c2-debate", "Débattre comme un natif", "Débattre avec précision et aisance.",
     "concesión, ironía, reformulación, matices léxicos"),
]


def ensure_catalog(conn: sqlite3.Connection) -> None:
    """Insère les scénarios et le parcours par défaut dans les tables encore vides."""
    with conn:
        if conn.execute("SELECT COUNT(*) FROM scenarios").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO scenarios (id, country, city, min_level, position, data_json)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (s.id, s.country, s.city, s.min_level, i, s.model_dump_json())
                    for i, s in enumerate(SCENARIOS)
                ],
            )
        if conn.execute("SELECT COUNT(*) FROM skills_tree").fetchone()[0] == 0:
            positions: dict[str, int] = {}
            rows = []
            for level, skill_id, title, description, structures in SKILLS_TREE:
                position = positions.get(level, 0)
                positions[level] = position + 1
                rows.append((skill_id, level, position, title, description, structures))
            conn.executemany(
                "INSERT INTO skills_tree (id, level, position, title, description_fr, structures)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                rows,
            )
