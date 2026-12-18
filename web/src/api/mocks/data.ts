// Données simulées du mode démo : Camille, apprenante francophone de niveau B1.1, en
// espagnol d'Amérique latine. Mêmes chiffres que les maquettes de design/.
import type {
  AppSettings,
  ErrorItem,
  ExamReport,
  ModelInfo,
  Profile,
  ReportCard,
  ReviewItem,
  Scenario,
  SessionMode,
  SessionReport,
  SkillId,
  SkillScore,
  SkillsTreeLevel,
  Trend,
  Voice,
} from "@/api/types";
import { skillLevel } from "@/lib/levels";

const ORDER: SkillId[] = ["listening", "fluency", "grammar", "vocabulary", "pronunciation", "interaction"];

/** Fabrique les 6 SkillScore à partir des notes (ordre : compr., aisance, gramm., vocab., pronon., interac.). */
function scores(grades: number[], trends: Trend[] = ["up", "up", "flat", "up", "flat", "up"]): SkillScore[] {
  return ORDER.map((skill, i) => ({ skill, grade20: grades[i], level: skillLevel(grades[i], "B1.1"), trend: trends[i] }));
}

export const DEMO_PROFILE: Profile = {
  name: "Camille",
  globalLevel: "B1.1",
  progressToNext: 0.62,
  skills: scores([13.5, 11.2, 10.4, 12.8, 12.1, 14.2], ["up", "up", "flat", "up", "down", "up"]),
  streakDays: 9,
  xp: 2340,
  placementDone: true,
  dueReviews: 14,
  dailyMission: { text: "Utilise 3 fois le subjonctif pendant un appel (ojalá…, quiero que…, es importante que…).", done: false },
  nextExam: {
    targetLevel: "B2",
    unlocked: false,
    conditions: [
      { label: "Examen de départ passé", met: true },
      { label: "Moyenne d'au moins 14/20 sur les 5 derniers appels — 12,2 actuellement", met: false },
      { label: "Compétences du niveau B1 validées — 1 sur 4", met: false },
    ],
  },
};

// ---------------------------------------------------------------------------
// Le dernier appel (bilan complet, maquette 03)
// ---------------------------------------------------------------------------

const ERRORS_16: ErrorItem[] = [
  {
    id: "e16-1",
    original: "He visitado",
    correction: "Visité",
    explanationFr: "Action terminée et datée : en Amérique latine, passé simple (pretérito).",
    category: "preterito_perfecto",
    severity: 2,
    turnIndex: 3,
  },
  {
    id: "e16-2",
    original: "soy muy cansada",
    correction: "estoy muy cansada",
    explanationFr: "Fatigue, humeur, état passager : estar.",
    category: "ser_estar",
    severity: 2,
    turnIndex: 5,
  },
  {
    id: "e16-3",
    original: "vienen",
    correction: "vinieran",
    explanationFr: "Après querer que au passé : subjonctif imparfait.",
    category: "subjuntivo",
    severity: 3,
    turnIndex: 7,
  },
  {
    id: "e16-4",
    original: "Soy muy cansada",
    correction: "Estoy muy cansada",
    explanationFr: "La fatigue est un état passager : estar.",
    category: "ser_estar",
    severity: 2,
    turnIndex: 9,
  },
  {
    id: "e16-5",
    original: "la mole",
    correction: "el mole",
    explanationFr: "« Mole » est masculin : el mole negro.",
    category: "concordancia",
    severity: 1,
    turnIndex: 11,
  },
  {
    id: "e16-6",
    original: "he ido al mercado ayer",
    correction: "fui al mercado ayer",
    explanationFr: "Avec « ayer », moment terminé : en Amérique latine, passé simple (pretérito).",
    category: "preterito_perfecto",
    severity: 2,
    turnIndex: 13,
  },
  {
    id: "e16-7",
    original: "pienso de volver",
    correction: "pienso volver",
    explanationFr: "Pensar + infinitif = avoir l'intention de : pas de préposition (pensar en = penser à quelqu'un ou à quelque chose).",
    category: "preposiciones",
    severity: 2,
    turnIndex: 13,
  },
];

export const REPORT_16: SessionReport = {
  sessionId: "s-2026-12-16",
  date: "2026-12-16T19:05:00",
  mode: "free",
  durationSec: 760,
  targetLevel: "B1.1",
  grade20: 13.4,
  skills: scores([14.0, 13.0, 11.0, 14.0, 12.0, 16.5], ["up", "up", "up", "up", "flat", "up"]),
  teacherCommentFr:
    "Bel appel, Camille : tu racontes ton voyage avec aisance et tu relances bien la conversation. Les états passagers te jouent encore des tours (ser / estar), et le passé composé revient par réflexe français. Continue à oser le subjonctif : il commence à venir.",
  topErrors: [ERRORS_16[1], ERRORS_16[0], ERRORS_16[2]],
  allErrors: ERRORS_16,
  newVocab: [
    { word: "padre", translationFr: "génial, super (Mexique)", example: "¡Qué padre tu viaje a Oaxaca!" },
    { word: "platicar", translationFr: "discuter, bavarder", example: "¿Platicamos mañana un rato?" },
    { word: "agarrar un camión", translationFr: "prendre le bus (Mexique)", example: "Agarramos un camión desde el centro." },
    { word: "los chapulines", translationFr: "sauterelles grillées", example: "Probé chapulines con limón y chile." },
  ],
  transcript: [
    { speaker: "teacher", text: "¡Hola, Camille! ¿Cómo estás? ¿Qué tal tu fin de semana?", errorIds: [] },
    { speaker: "user", text: "Hola, Profe. Bien, gracias. Fui a Oaxaca con mis amigos.", errorIds: [] },
    { speaker: "teacher", text: "¡Qué padre! ¿Y qué hicieron allá?", errorIds: [] },
    { speaker: "user", text: "He visitado Monte Albán el sábado y después comimos en el mercado.", errorIds: ["e16-1"] },
    { speaker: "teacher", text: "¡Ah, visitaste Monte Albán! ¿Y qué comieron? ¿Probaste los chapulines?", errorIds: [] },
    { speaker: "user", text: "Sí, ¡son muy ricos! Pero soy muy cansada ahora.", errorIds: ["e16-2"] },
    { speaker: "teacher", text: "Me imagino que estás cansada, ¡fue un viaje largo! ¿Cómo llegaron a Monte Albán?", errorIds: [] },
    { speaker: "user", text: "Agarramos un camión desde el centro. Quería que mis amigos vienen conmigo temprano, pero no querían.", errorIds: ["e16-3"] },
    { speaker: "teacher", text: "Querías que vinieran temprano… ¡y ellos querían dormir! ¿Cómo te sientes hoy?", errorIds: [] },
    { speaker: "user", text: "Soy muy cansada ahora, pero fue increíble.", errorIds: ["e16-4"] },
    { speaker: "teacher", text: "¡Ah, estás cansada! Me imagino. ¿Qué fue lo que más te gustó, la comida o el centro histórico?", errorIds: [] },
    { speaker: "user", text: "Me gustó mucho la comida, sobre todo la mole negro.", errorIds: ["e16-5"] },
    { speaker: "teacher", text: "¡El mole negro es una maravilla! ¿Y piensas volver a Oaxaca algún día?", errorIds: [] },
    { speaker: "user", text: "Sí, pienso de volver en marzo. Y he ido al mercado ayer para comprar chocolate.", errorIds: ["e16-7", "e16-6"] },
    { speaker: "teacher", text: "Ah, piensas volver en marzo. ¡Buena idea! ¿Con quién te gustaría ir?", errorIds: [] },
    { speaker: "user", text: "Con mi hermana. Ojalá que ella tenga vacaciones.", errorIds: [] },
    { speaker: "teacher", text: "¡Muy bien ese «ojalá que tenga»! Perfecto. Bueno, Camille, ¡platicamos mañana!", errorIds: [] },
  ],
  xpGained: 120,
  mission: { text: "Raconte un souvenir au passé (pretérito).", done: true },
};

// ---------------------------------------------------------------------------
// Carnet de notes (maquette 04) : résumés, du plus récent au plus ancien
// ---------------------------------------------------------------------------

interface Row {
  id: string;
  date: string;
  mode: SessionMode;
  dur: number;
  grade: number;
  g: number[];
  detail?: string;
}

const ROWS: Row[] = [
  { id: "s-2026-12-16", date: "2026-12-16T19:05:00", mode: "free", dur: 760, grade: 13.4, g: [14.0, 13.0, 11.0, 14.0, 12.0, 16.5] },
  {
    id: "s-2026-12-15",
    date: "2026-12-15T18:40:00",
    mode: "roleplay",
    dur: 905,
    grade: 12.3,
    g: [13.0, 11.5, 10.0, 13.5, 12.5, 14.0],
    detail: "Taquería à Mexico",
  },
  { id: "s-2026-12-14", date: "2026-12-14T12:10:00", mode: "review", dur: 190, grade: 11.6, g: [12.0, 10.0, 12.5, 11.0, 12.0, 12.0], detail: "ser / estar" },
  { id: "s-2026-12-13", date: "2026-12-13T17:30:00", mode: "debate", dur: 860, grade: 11.5, g: [12.5, 10.5, 9.5, 12.0, 11.5, 13.5], detail: "Le télétravail" },
  { id: "s-2026-12-12", date: "2026-12-12T10:15:00", mode: "free", dur: 615, grade: 12.0, g: [13.5, 11.0, 10.5, 12.5, 12.0, 13.0] },
  { id: "s-2026-12-11", date: "2026-12-11T19:50:00", mode: "roleplay", dur: 710, grade: 10.3, g: [11.0, 9.0, 8.5, 11.0, 11.5, 12.0], detail: "Taxi à Bogotá" },
  { id: "s-2026-12-10", date: "2026-12-10T20:20:00", mode: "free", dur: 570, grade: 11.2, g: [14.0, 10.0, 7.5, 12.0, 12.5, 12.5] },
];

/** Sous-titre d'une ligne du carnet (scénario, thème…), absent du contrat : propre au mode démo. */
export const DEMO_SESSION_DETAIL: Record<string, string> = Object.fromEntries(ROWS.filter((r) => r.detail).map((r) => [r.id, r.detail as string]));

function summary(r: Row): SessionReport {
  if (r.id === REPORT_16.sessionId) return { ...REPORT_16, transcript: [], allErrors: [] };
  return {
    sessionId: r.id,
    date: r.date,
    mode: r.mode,
    durationSec: r.dur,
    targetLevel: "B1.1",
    grade20: r.grade,
    skills: scores(r.g),
    teacherCommentFr:
      r.grade >= 12
        ? "Appel solide : tu tiens la conversation et tu relances. Reste attentive aux temps du passé."
        : "Appel courageux : l'aisance est là, mais la grammaire freine encore. On retravaille ça ensemble.",
    topErrors: ERRORS_16.slice(0, 2).map((e) => ({ ...e, id: `${r.id}-${e.id}` })),
    allErrors: [],
    newVocab: REPORT_16.newVocab.slice(0, 2),
    transcript: [],
    xpGained: Math.round(r.dur / 7),
  };
}

export const DEMO_SESSIONS: SessionReport[] = ROWS.map(summary);

/** Bilan complet d'une session de démo (les anciennes reprennent la transcription du 16). */
export function demoSessionReport(id: string): SessionReport | null {
  if (id === REPORT_16.sessionId) return REPORT_16;
  const row = ROWS.find((r) => r.id === id);
  if (!row) return null;
  return { ...summary(row), transcript: REPORT_16.transcript.slice(0, 8), allErrors: ERRORS_16.slice(0, 3) };
}

// ---------------------------------------------------------------------------
// Examen de départ (maquette 05)
// ---------------------------------------------------------------------------

export const DEMO_EXAM: ExamReport = {
  sessionId: "x-2026-12-08",
  date: "2026-12-08T18:00:00",
  mode: "exam",
  durationSec: 1260,
  targetLevel: "B1.1",
  grade20: 12.1,
  skills: scores([13.0, 11.5, 11.0, 12.5, 12.0, 13.0]),
  teacherCommentFr:
    "Tu as un vrai B1 à l'oral : tu comprends l'essentiel, même avec un accent colombien, et tu tiens une conversation sans te décourager. Ce qui te retient encore au niveau B1.1, c'est l'aisance et la grammaire du passé et du subjonctif. Avec des appels réguliers, le B1.2 est à portée de main d'ici quelques semaines.",
  topErrors: ERRORS_16.slice(0, 3),
  allErrors: ERRORS_16.slice(0, 3),
  newVocab: [],
  transcript: [],
  xpGained: 200,
  examType: "placement",
  resultLevel: "B1.1",
  sections: [
    { id: "charla", grade20: 13.5, commentFr: "Se présente avec aisance, phrases variées ; quelques hésitations sur les temps du passé." },
    { id: "comprension", grade20: 13.0, commentFr: "Comprend l'essentiel ; manque parfois les détails chiffrés (heures, prix)." },
    { id: "gramatica", grade20: 10.0, commentFr: "Présent et passé simple corrects ; subjonctif et ser / estar encore fragiles." },
    { id: "rol", grade20: 12.5, commentFr: "Tâche réussie ; registre parfois trop familier avec la réceptionniste." },
    { id: "opinion", grade20: 11.5, commentFr: "Défend un avis clair, mais avec peu de connecteurs (sin embargo, por eso)." },
  ],
  strengthsFr: ["Bonne compréhension globale, même à vitesse naturelle", "Ose parler et relance l'échange", "Prononciation claire, r roulé en progrès"],
  weaknessesFr: [
    "Ser / estar et les états passagers",
    "Passé composé au lieu du passé simple (pretérito) pour un moment daté",
    "Subjonctif après les verbes de volonté",
  ],
  studyPlanFr: [
    "Trois appels libres par semaine, 15 minutes",
    "Révision ciblée ser / estar deux fois cette semaine",
    "Jeu de rôle « Taxi à Bogotá » pour le registre",
    "Mission : raconter un souvenir au passé",
  ],
};

/** Sous-titres des épreuves, propres au mode démo (pas dans le contrat). */
export const DEMO_SECTION_DETAIL: Record<string, string> = {
  charla: "Conversation libre",
  comprension: "Message vocal de Medellín",
  gramatica: "Transformations à l'oral",
  rol: "Réserver une chambre à Cusco",
  opinion: "Le télétravail",
};

export const DEMO_SESSIONS_WITH_EXAM: SessionReport[] = [...DEMO_SESSIONS, { ...DEMO_EXAM, transcript: [], allErrors: [] }];

// ---------------------------------------------------------------------------
// Bulletins de période (maquette 04-bulletin)
// ---------------------------------------------------------------------------

export const DEMO_REPORT_CARDS: ReportCard[] = [
  {
    id: "w-2026-12-14",
    period: "week",
    startDate: "2026-12-14",
    endDate: "2026-12-20",
    label: "Semaine du 14 décembre",
    sessionsCount: 3,
    totalMinutes: 31,
    averageGrade20: 12.4,
    skills: scores([13.0, 11.5, 11.2, 12.8, 12.2, 14.2]),
    appreciationFr:
      "Semaine en cours : trois appels déjà, avec une nette progression en interaction. La grammaire remonte doucement ; garde le rythme jusqu'à dimanche.",
    objectiveFr: "Passer la barre des 12/20 en aisance avec deux appels libres d'ici dimanche.",
    strengthsFr: ["Relances naturelles et questions ouvertes", "Vocabulaire mexicain bien réemployé"],
    weaknessesFr: ["Ser / estar avec cansado, contento", "Pensar + infinitif sans préposition, soñar con"],
  },
  {
    id: "w-2026-12-07",
    period: "week",
    startDate: "2026-12-07",
    endDate: "2026-12-13",
    label: "Semaine du 7 décembre",
    sessionsCount: 5,
    totalMinutes: 67,
    averageGrade20: 11.4,
    skills: [
      { skill: "listening", grade20: 12.8, level: "B1", trend: "up" },
      { skill: "fluency", grade20: 10.4, level: "A2", trend: "up" },
      { skill: "grammar", grade20: 9.4, level: "A2", trend: "flat" },
      { skill: "vocabulary", grade20: 12.0, level: "B1", trend: "up" },
      { skill: "pronunciation", grade20: 11.9, level: "A2", trend: "flat" },
      { skill: "interaction", grade20: 12.8, level: "B1", trend: "up" },
    ],
    appreciationFr:
      "Première semaine solide après l'examen de départ : tu comprends bien et tu oses parler, même quand la phrase est difficile. La grammaire freine encore l'aisance (concordance des temps, ser / estar). Des progrès nets entre lundi et dimanche : continue comme ça.",
    objectiveFr: "Atteindre 12/20 en grammaire, avec deux appels « révision ciblée » sur ser / estar.",
    strengthsFr: [
      "Compréhension des accents mexicain et colombien",
      "Relance naturellement la conversation par des questions",
      "Vocabulaire du voyage et de la nourriture bien installé",
    ],
    weaknessesFr: ["Ser / estar avec les états passagers", "Passé simple plutôt que passé composé pour un moment daté", "Subjonctif après querer que, ojalá"],
  },
  {
    id: "m-2026-12",
    period: "month",
    startDate: "2026-12-01",
    endDate: "2026-12-31",
    label: "Décembre 2026",
    sessionsCount: 8,
    totalMinutes: 98,
    averageGrade20: 11.8,
    skills: scores([12.9, 10.8, 10.1, 12.3, 12.0, 13.3]),
    appreciationFr:
      "Un mois de démarrage très régulier : neuf jours d'affilée, un examen de départ réussi au niveau B1.1 et des appels de plus en plus longs. Le cap du B1.2 passe par la grammaire du passé.",
    objectiveFr: "Une moyenne de 12/20 en grammaire sur les cinq derniers appels avant la fin du mois.",
    strengthsFr: ["Régularité des appels", "Compréhension orale", "Interaction"],
    weaknessesFr: ["Grammaire du passé", "Aisance sur les sujets abstraits"],
  },
];

// ---------------------------------------------------------------------------
// Parcours (catalogue du backend, app/db/catalog.py)
// ---------------------------------------------------------------------------

type Node = [string, string, string, string];
const TREE: [SkillsTreeLevel["level"], Node[]][] = [
  [
    "A1",
    [
      ["a1-presentarse", "Se présenter", "Dire qui on est, d'où on vient, ce qu'on fait.", "me llamo, soy de, trabajo en, tengo … años"],
      ["a1-pedir", "Commander et demander", "Commander à manger, demander un prix.", "quisiera, ¿cuánto cuesta?, me da…, por favor"],
      ["a1-rutina", "Raconter sa journée", "Décrire ses habitudes au présent.", "presente regular e irregular, verbos reflexivos, a las …"],
    ],
  ],
  [
    "A2",
    [
      ["a2-pasado", "Raconter un week-end", "Raconter des faits passés simples.", "pretérito indefinido: fui, hice, comí, ayer, el fin de semana pasado"],
      ["a2-describir", "Décrire avant", "Décrire comment c'était avant.", "pretérito imperfecto: era, tenía, había, cuando era niño"],
      ["a2-planes", "Parler de ses projets", "Parler du futur proche et des projets.", "ir a + infinitivo, pensar + infinitivo, el próximo …"],
      ["a2-gustos", "Exprimer ses goûts", "Dire ce qu'on aime et ce qu'on préfère.", "me gusta(n), me encanta(n), prefiero, a mí también / tampoco"],
    ],
  ],
  [
    "B1",
    [
      [
        "b1-recuerdo",
        "Raconter un souvenir",
        "Raconter une anecdote en mêlant les passés.",
        "indefinido + imperfecto, de repente, mientras, me di cuenta de que",
      ],
      ["b1-opinion", "Donner son opinion", "Donner et justifier son avis, nuancer.", "creo que / no creo que + subjuntivo, me parece que, en mi opinión"],
      ["b1-hipotesis", "Exprimer une hypothèse simple", "Parler de situations possibles.", "si + presente, futuro; si tuviera…, condicional simple"],
      ["b1-consejos", "Donner des conseils", "Conseiller et recommander.", "te recomiendo que + subjuntivo, deberías, ¿por qué no…?"],
    ],
  ],
  [
    "B2",
    [
      ["b2-argumentar", "Argumenter", "Défendre un point de vue et réfuter.", "aunque + subjuntivo, sin embargo, por un lado… por otro, es verdad que… pero"],
      ["b2-hipotesis-pasado", "Regretter et imaginer", "Hypothèses sur le passé.", "si hubiera + participio, habría + participio, ojalá hubiera"],
      ["b2-estilo-indirecto", "Rapporter des paroles", "Raconter ce qu'on t'a dit.", "me dijo que…, me preguntó si…, concordancia de tiempos"],
    ],
  ],
  [
    "C1",
    [
      ["c1-matizar", "Nuancer finement", "Exprimer des nuances et des degrés.", "no es que + subjuntivo, por mucho que, a no ser que, en cierta medida"],
      [
        "c1-registro",
        "Changer de registre",
        "Passer du familier au formel selon le contexte.",
        "usted / tú / vos, fórmulas de cortesía, coloquialismos regionales",
      ],
      [
        "c1-exponer",
        "Faire un exposé",
        "Présenter un sujet complexe de façon structurée.",
        "conectores del discurso: en primer lugar, cabe destacar, en resumidas cuentas",
      ],
    ],
  ],
  [
    "C2",
    [
      [
        "c2-humor",
        "Jouer avec la langue",
        "Comprendre et faire de l'humour, des jeux de mots.",
        "dobles sentidos, refranes, expresiones idiomáticas latinoamericanas",
      ],
      ["c2-debate", "Débattre comme un natif", "Débattre avec précision et aisance.", "concesión, ironía, reformulación, matices léxicos"],
    ],
  ],
];

const MASTERY: Record<string, number> = { "b1-recuerdo": 1, "b1-opinion": 0.55, "b1-hipotesis": 0.3, "b1-consejos": 0.15 };

export const DEMO_SKILLS_TREE: SkillsTreeLevel[] = TREE.map(([level, nodes]) => ({
  level,
  skills: nodes.map(([id, title, descriptionFr, structures]) => {
    const done = level === "A1" || level === "A2";
    const mastery = done ? 1 : (MASTERY[id] ?? 0);
    const state = mastery >= 1 ? "validated" : level === "B1" ? "in_progress" : "locked";
    return { id, title, descriptionFr, structures, state, mastery };
  }),
}));

// ---------------------------------------------------------------------------
// Révisions dues (14 éléments)
// ---------------------------------------------------------------------------

const DUE = "2026-12-17T08:00:00";
export const DEMO_REVIEWS: ReviewItem[] = [
  {
    id: "r-1",
    kind: "error",
    front: "Soy muy cansada ahora.",
    back: "Estoy muy cansada ahora.",
    hintFr: "Fatigue = état passager : estar.",
    category: "ser_estar",
    dueAt: DUE,
    sessionId: "s-2026-12-16",
  },
  {
    id: "r-2",
    kind: "error",
    front: "He visitado Monte Albán el sábado.",
    back: "Visité Monte Albán el sábado.",
    hintFr: "Moment daté et terminé : passé simple.",
    category: "preterito_perfecto",
    dueAt: DUE,
    sessionId: "s-2026-12-16",
  },
  { id: "r-3", kind: "vocab", front: "platicar", back: "discuter, bavarder", hintFr: "¿Platicamos mañana un rato?", dueAt: DUE, sessionId: "s-2026-12-16" },
  {
    id: "r-4",
    kind: "error",
    front: "Quería que mis amigos vienen.",
    back: "Quería que mis amigos vinieran.",
    hintFr: "Querer que au passé → subjonctif imparfait.",
    category: "subjuntivo",
    dueAt: DUE,
  },
  { id: "r-5", kind: "vocab", front: "agarrar un camión", back: "prendre le bus (Mexique)", hintFr: "Agarramos un camión desde el centro.", dueAt: DUE },
  {
    id: "r-6",
    kind: "error",
    front: "Pienso de volver en marzo.",
    back: "Pienso volver en marzo.",
    hintFr: "Pensar + infinitif = avoir l'intention de.",
    category: "preposiciones",
    dueAt: DUE,
  },
  { id: "r-7", kind: "vocab", front: "chévere", back: "génial (Colombie, Venezuela)", hintFr: "¡Qué chévere tu plan!", dueAt: DUE },
  {
    id: "r-8",
    kind: "error",
    front: "Yo gusto mucho las arepas.",
    back: "Me gustan mucho las arepas.",
    hintFr: "Gustar se construit comme « plaire ».",
    category: "gustar",
    dueAt: DUE,
  },
  { id: "r-9", kind: "vocab", front: "ahorita", back: "tout de suite / dans un moment", hintFr: "Ahorita te llamo, ¿sí?", dueAt: DUE },
  {
    id: "r-10",
    kind: "error",
    front: "Hice una demanda de trabajo.",
    back: "Hice una solicitud de empleo.",
    hintFr: "« Demanda » = plainte en justice.",
    category: "galicismo",
    dueAt: DUE,
  },
  { id: "r-11", kind: "vocab", front: "el trancón", back: "l'embouteillage (Colombie)", hintFr: "Llegué tarde por el trancón.", dueAt: DUE },
  {
    id: "r-12",
    kind: "error",
    front: "Espero que vienes a la fiesta.",
    back: "Espero que vengas a la fiesta.",
    hintFr: "Esperar que + subjonctif.",
    category: "subjuntivo",
    dueAt: DUE,
  },
  { id: "r-13", kind: "vocab", front: "el departamento", back: "l'appartement", hintFr: "Busco un departamento cerca del trabajo.", dueAt: DUE },
  {
    id: "r-14",
    kind: "error",
    front: "Trabajo por ganar dinero.",
    back: "Trabajo para ganar dinero.",
    hintFr: "But → para + infinitif.",
    category: "por_para",
    dueAt: DUE,
  },
];

// ---------------------------------------------------------------------------
// Scénarios (catalogue du backend)
// ---------------------------------------------------------------------------

function sc(
  id: string,
  title: string,
  country: string,
  city: string,
  minLevel: Scenario["minLevel"],
  durationMin: number,
  descriptionFr: string,
  name: string,
  accent: string,
  personalityFr: string,
  voice: string,
  situationEs: string,
  goalEs: string,
  complicationsEs: string,
): Scenario {
  return {
    id,
    title,
    country,
    city,
    minLevel,
    durationMin,
    descriptionFr,
    character: { name, accent, personalityFr, descriptionEs: "", caracterEs: "", voice },
    situationEs,
    goalEs,
    complicationsEs,
  };
}

export const DEMO_SCENARIOS: Scenario[] = [
  sc(
    "taqueria-cdmx",
    "Commander dans une taquería",
    "Mexique",
    "Ciudad de México",
    "A2",
    8,
    "Tu commandes des tacos al pastor dans une taquería de la colonia Roma.",
    "Don Chuy",
    "chilango (Ciudad de México)",
    "Taquero blagueur, rapide, plein d'expressions mexicaines.",
    "es-MX-male-1",
    "Es la hora de la comida y el puesto está lleno. El cliente quiere pedir.",
    "Pedir cinco tacos con salsas a su gusto, preguntar el precio y pagar.",
    "Se acabó el pastor; solo queda suadero y campechano. No hay cambio.",
  ),
  sc(
    "taxi-bogota",
    "Prendre un taxi à Bogotá",
    "Colombie",
    "Bogotá",
    "A2",
    8,
    "Tu prends un taxi de l'aéroport El Dorado jusqu'à La Candelaria.",
    "Don Álvaro",
    "rolo (Bogotá)",
    "Chauffeur poli et bavard, qui aime parler de sa ville.",
    "es-CO-male-1",
    "El pasajero sube al taxi en el aeropuerto con su maleta.",
    "Dar la dirección, negociar la ruta por el trancón y pedir un recibo.",
    "Hay trancón en la calle 26; el taxímetro no funciona bien.",
  ),
  sc(
    "alquiler-buenos-aires",
    "Louer un appartement à Buenos Aires",
    "Argentine",
    "Buenos Aires",
    "B1",
    12,
    "Tu visites un deux-pièces à Palermo et tu négocies le contrat.",
    "Valeria",
    "porteño (voseo)",
    "Agente immobilière directe, parle vite, utilise le voseo.",
    "es-AR-female-1",
    "Visita de un departamento de dos ambientes en Palermo Soho.",
    "Preguntar por el precio, las expensas, la garantía y negociar la fecha.",
    "Piden garantía propietaria en Buenos Aires; el precio está en dólares.",
  ),
  sc(
    "entrevista-santiago",
    "Entretien d'embauche à Santiago",
    "Chili",
    "Santiago",
    "B1",
    15,
    "Tu passes un entretien pour un poste dans une entreprise de logistique.",
    "Francisca Rojas",
    "chileno (Santiago)",
    "Recruteuse exigeante mais bienveillante, quelques chilenismes.",
    "es-CL-female-1",
    "Entrevista de trabajo para un puesto de coordinador de logística.",
    "Presentar su experiencia, explicar por qué quiere el puesto y negociar.",
    "Le piden un ejemplo concreto de un conflicto resuelto; el sueldo es bajo.",
  ),
  sc(
    "mercado-lima",
    "Faire le marché à Lima",
    "Pérou",
    "Lima",
    "A1",
    6,
    "Tu achètes des fruits et des légumes au marché de Surquillo.",
    "Doña Rosa",
    "limeño",
    "Marchande chaleureuse qui appelle tout le monde « casero ».",
    "es-PE-female-1",
    "Mañana de sábado en el mercado. El cliente quiere preparar un ceviche.",
    "Comprar limones, cebolla roja, ají y pescado, y preguntar los precios.",
    "No hay pescado fresco hoy; Doña Rosa le ofrece probar lúcuma y chirimoya.",
  ),
  sc(
    "medico-guadalajara",
    "Chez le médecin à Guadalajara",
    "Mexique",
    "Guadalajara",
    "B1",
    10,
    "Tu expliques tes symptômes à une médecin après un repas trop épicé.",
    "Dra. Hernández",
    "tapatío (Jalisco)",
    "Médecin calme et précise, pose beaucoup de questions.",
    "es-MX-female-1",
    "Consulta médica: el paciente tiene dolor de estómago desde ayer.",
    "Describir los síntomas, decir desde cuándo y entender el tratamiento.",
    "La doctora pregunta por alergias y medicamentos; la receta es complicada.",
  ),
  sc(
    "negociacion-medellin",
    "Négocier avec un fournisseur à Medellín",
    "Colombie",
    "Medellín",
    "B2",
    15,
    "Tu négocies les délais et le prix d'une commande de café.",
    "Andrés Restrepo",
    "paisa (Antioquia)",
    "Commercial charmeur et têtu, très « paisa ».",
    "es-CO-male-1",
    "Videollamada para cerrar un pedido de café de especialidad para Francia.",
    "Conseguir un descuento por volumen y un plazo de entrega garantizado.",
    "La cosecha se retrasó por las lluvias; el precio internacional subió.",
  ),
  sc(
    "hostal-cusco",
    "Réserver une excursion à Cusco",
    "Pérou",
    "Cusco",
    "A2",
    8,
    "Tu organises une excursion vers la Vallée sacrée depuis ton hostal.",
    "Wilmer",
    "cusqueño (andino)",
    "Réceptionniste serviable, parle lentement et clairement.",
    "es-PE-male-1",
    "El viajero quiere visitar el Valle Sagrado mañana.",
    "Reservar una excursión, preguntar el horario, el precio y qué llevar.",
    "El tour en grupo está lleno; solo queda uno privado, más caro.",
  ),
];

// ---------------------------------------------------------------------------
// Paramètres, voix, modèles
// ---------------------------------------------------------------------------

export const DEMO_SETTINGS: AppSettings = {
  voice: "es-MX-female-1",
  accent: "neutral",
  speechRate: 1.0,
  patienceSec: 1.2,
  correctionMode: "recast",
  llmModel: null,
  inputDeviceId: null,
  outputDeviceId: null,
  showLatency: true,
};

export const DEMO_VOICES: Voice[] = [
  { id: "es-MX-female-1", name: "Lupita", accent: "mexico", gender: "female", engine: "kokoro" },
  { id: "es-MX-male-1", name: "Diego", accent: "mexico", gender: "male", engine: "kokoro" },
  { id: "es-CO-female-1", name: "Catalina", accent: "colombia", gender: "female", engine: "piper" },
  { id: "es-CO-male-1", name: "Andrés", accent: "colombia", gender: "male", engine: "piper" },
  { id: "es-AR-female-1", name: "Valeria", accent: "argentina", gender: "female", engine: "piper" },
  { id: "es-CL-female-1", name: "Francisca", accent: "chile", gender: "female", engine: "piper" },
  { id: "es-PE-female-1", name: "Rosa", accent: "peru", gender: "female", engine: "piper" },
  { id: "es-PE-male-1", name: "Wilmer", accent: "peru", gender: "male", engine: "piper" },
  { id: "es-LA-neutral-1", name: "Sofía", accent: "neutral", gender: "female", engine: "kokoro" },
];

export const DEMO_MODELS: ModelInfo[] = [
  { name: "qwen3:14b", sizeBytes: 9_300_000_000, parameterSize: "14.8B", family: "qwen3" },
  { name: "gemma3:12b", sizeBytes: 8_100_000_000, parameterSize: "12.2B", family: "gemma3" },
  { name: "llama3.1:8b", sizeBytes: 4_900_000_000, parameterSize: "8.0B", family: "llama" },
];
