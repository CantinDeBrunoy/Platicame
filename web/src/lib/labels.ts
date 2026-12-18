import type { AccentId, CorrectionMode, ExamSectionId, GoalId, SessionMode, SkillId, TeacherState } from "@/api/types";

export const SKILL_ORDER: SkillId[] = ["listening", "fluency", "grammar", "vocabulary", "pronunciation", "interaction"];

export const SKILL_LABEL: Record<SkillId, string> = {
  listening: "Compréhension orale",
  fluency: "Aisance à l'oral",
  grammar: "Grammaire",
  vocabulary: "Vocabulaire",
  pronunciation: "Prononciation",
  interaction: "Interaction",
};

/** Libellés courts (radar, en-têtes de tableau). */
export const SKILL_SHORT: Record<SkillId, string> = {
  listening: "Compréhension",
  fluency: "Aisance",
  grammar: "Grammaire",
  vocabulary: "Vocabulaire",
  pronunciation: "Prononciation",
  interaction: "Interaction",
};

export const SKILL_ABBR: Record<SkillId, string> = {
  listening: "Compr.",
  fluency: "Aisance",
  grammar: "Gramm.",
  vocabulary: "Vocab.",
  pronunciation: "Pronon.",
  interaction: "Interac.",
};

export const MODE_LABEL: Record<SessionMode, string> = {
  free: "Conversation libre",
  roleplay: "Jeu de rôle",
  debate: "Débat",
  review: "Révision ciblée",
  exam: "Examen",
};

export const ACCENT_LABEL: Record<AccentId, string> = {
  neutral: "Latino neutre",
  mexico: "Mexique",
  colombia: "Colombie",
  argentina: "Argentine (voseo)",
  chile: "Chili",
  peru: "Pérou",
  mixed: "Varier les accents",
};

export const GOAL_LABEL: Record<GoalId, string> = {
  travel: "Voyage",
  work: "Travail",
  studies: "Études",
  culture: "Culture",
  dele: "Examen DELE",
};

export const CORRECTION_LABEL: Record<CorrectionMode, string> = {
  none: "Aucune",
  recast: "Reformulations",
  explicit: "Explicites",
};

export const SECTION_ORDER: ExamSectionId[] = ["charla", "comprension", "gramatica", "rol", "opinion"];

export const SECTION_LABEL: Record<ExamSectionId, string> = {
  charla: "Charla",
  comprension: "Comprensión",
  gramatica: "Gramática",
  rol: "Juego de rol",
  opinion: "Opinión",
};

export const STATE_LABEL: Record<TeacherState, string> = {
  listening: "Profe t'écoute",
  thinking: "Profe réfléchit…",
  speaking: "Profe parle",
  waiting_patiently: "Prends ton temps",
};

/** Catégories d'erreurs (ErrorCategory, prompts/05_corrector.md) → libellé lisible. */
export const CATEGORY_LABEL: Record<string, string> = {
  ser_estar: "ser / estar",
  por_para: "por / para",
  preterito_imperfecto: "pretérito / imperfecto",
  preterito_perfecto: "pretérito",
  subjuntivo: "subjuntivo",
  condicional: "condicional",
  conjugacion: "conjugaison",
  concordancia: "accord",
  articulos: "articles",
  preposiciones: "prépositions",
  pronombres: "pronoms",
  gustar: "gustar",
  imperativo: "impératif",
  orden_palabras: "ordre des mots",
  falsos_amigos: "faux amis",
  galicismo: "gallicisme",
  lexico_impreciso: "lexique",
  registro: "registre",
  uso_frances: "tournure française",
  variante_espana: "variante d'Espagne",
  otro: "autre",
};

export function categoryLabel(category: string | undefined): string {
  if (!category) return "";
  return CATEGORY_LABEL[category] ?? category.replace(/_/g, " ");
}
