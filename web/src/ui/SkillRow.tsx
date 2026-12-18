import type { SkillScore, SubLevel } from "@/api/types";
import { skillLevel } from "@/lib/levels";
import { SKILL_LABEL } from "@/lib/labels";
import { GradePill, LevelBadge, TrendIcon } from "./badges";

/** Ligne « compétence · niveau · note · tendance » ; le niveau suit la règle des 12/20. */
export function SkillRow({ score, target }: { score: SkillScore; target: SubLevel }) {
  return (
    <li className="flex items-center gap-2.5 border-b border-line py-2.5 last:border-b-0">
      <span className="flex-1 whitespace-nowrap">{SKILL_LABEL[score.skill]}</span>
      <LevelBadge level={skillLevel(score.grade20, target)} />
      <GradePill grade={score.grade20} />
      <TrendIcon trend={score.trend} className="w-6 justify-center" />
    </li>
  );
}
