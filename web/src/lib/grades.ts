import type { SkillId, SkillScore } from "@/api/types";

export type GradeBand = "low" | "mid" | "ok" | "top";

/** Bande de couleur d'une note : < 8, 8–11,9, 12–15,9, ≥ 16. */
export function gradeBand(grade20: number): GradeBand {
  if (grade20 < 8) return "low";
  if (grade20 < 12) return "mid";
  if (grade20 < 16) return "ok";
  return "top";
}

/** Note à la française : virgule décimale, une décimale (« 13,4 »). */
export function formatGrade(grade20: number): string {
  return grade20.toFixed(1).replace(".", ",");
}

/** Écart signé à une décimale (« +1,8 », « −0,1 »). */
export function formatDelta(delta: number): string {
  const v = Math.abs(delta).toFixed(1).replace(".", ",");
  return `${delta < 0 ? "−" : "+"}${v}`;
}

/** Coefficients des compétences dans la moyenne générale (plan pédagogique). */
export const SKILL_WEIGHTS: Record<SkillId, number> = {
  listening: 0.2,
  fluency: 0.2,
  grammar: 0.2,
  vocabulary: 0.15,
  pronunciation: 0.1,
  interaction: 0.15,
};

/** Moyenne pondérée des compétences présentes (null s'il n'y en a aucune). */
export function weightedAverage(skills: Pick<SkillScore, "skill" | "grade20">[]): number | null {
  let total = 0;
  let weights = 0;
  for (const s of skills) {
    total += s.grade20 * SKILL_WEIGHTS[s.skill];
    weights += SKILL_WEIGHTS[s.skill];
  }
  return weights === 0 ? null : total / weights;
}

/** Moyenne simple. */
export function mean(values: number[]): number | null {
  return values.length === 0 ? null : values.reduce((a, b) => a + b, 0) / values.length;
}
