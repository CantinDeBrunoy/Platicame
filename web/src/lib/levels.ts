import type { CefrLevel, SubLevel } from "@/api/types";

export const LEVELS: CefrLevel[] = ["A1", "A2", "B1", "B2", "C1", "C2"];

/** Niveau CECR d'un sous-niveau : « B1.1 » → « B1 ». */
export function cefrOf(level: SubLevel | CefrLevel): CefrLevel {
  return level.slice(0, 2) as CefrLevel;
}

/** Niveau immédiatement inférieur (A1 reste A1). */
export function levelBelow(level: CefrLevel): CefrLevel {
  const i = LEVELS.indexOf(level);
  return LEVELS[Math.max(0, i - 1)];
}

/** Sous-niveau suivant : B1.1 → B1.2 → B2.1 ; C2.2 reste C2.2. */
export function nextSubLevel(level: SubLevel): SubLevel {
  const cefr = cefrOf(level);
  if (level.endsWith(".1")) return `${cefr}.2`;
  const i = LEVELS.indexOf(cefr);
  return i >= LEVELS.length - 1 ? level : `${LEVELS[i + 1]}.1`;
}

/** Seuil de maîtrise : 12/20 = niveau visé atteint. */
export const MASTERY_THRESHOLD = 12;

/**
 * Règle unique du niveau d'une compétence (design/README.md) : le niveau visé si la note
 * est d'au moins 12/20, sinon le niveau inférieur. Apprenant B1 : 12,0 → B1, 11,9 → A2.
 */
export function skillLevel(grade20: number, target: SubLevel | CefrLevel): CefrLevel {
  const cefr = cefrOf(target);
  return grade20 >= MASTERY_THRESHOLD ? cefr : levelBelow(cefr);
}

/** Description courte d'un niveau CECR, en français. */
export const LEVEL_DESCRIPTION: Record<CefrLevel, string> = {
  A1: "Découverte — tu te présentes et tu demandes l'essentiel",
  A2: "Survie — tu te débrouilles dans le quotidien",
  B1: "Seuil — tu racontes, tu donnes ton avis",
  B2: "Avancé — tu argumentes avec aisance",
  C1: "Autonome — tu nuances et tu t'adaptes au registre",
  C2: "Maîtrise — tu parles comme un natif cultivé",
};
