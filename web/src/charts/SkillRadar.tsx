import { PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer } from "recharts";
import type { SkillScore } from "@/api/types";
import { MASTERY_THRESHOLD } from "@/lib/levels";
import { SKILL_LABEL, SKILL_ORDER, SKILL_SHORT } from "@/lib/labels";
import { formatGrade } from "@/lib/grades";

/** Radar des 6 compétences : polygone terracotta, hexagone pointillé agave au seuil 12/20. */
export function SkillRadar({ skills, height = 270 }: { skills: SkillScore[]; height?: number }) {
  const data = SKILL_ORDER.map((id) => ({
    skill: SKILL_SHORT[id],
    grade: skills.find((s) => s.skill === id)?.grade20 ?? 0,
    threshold: MASTERY_THRESHOLD,
  }));
  const summary = SKILL_ORDER.map((id) => {
    const s = skills.find((x) => x.skill === id);
    return `${SKILL_LABEL[id]} ${s ? formatGrade(s.grade20) : "—"}`;
  }).join(", ");
  return (
    <figure className="m-0 [&_svg]:overflow-visible" style={{ height }} aria-label={`Radar des compétences sur 20 : ${summary}`}>
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={data} outerRadius="76%" margin={{ top: 12, right: 36, bottom: 12, left: 36 }}>
          <PolarGrid stroke="var(--line)" />
          <PolarAngleAxis dataKey="skill" tick={{ fill: "var(--ink-2)", fontSize: 11 }} />
          <PolarRadiusAxis domain={[0, 20]} tick={false} axisLine={false} />
          <Radar dataKey="threshold" stroke="var(--success)" strokeDasharray="4 4" fill="none" isAnimationActive={false} />
          <Radar
            dataKey="grade"
            stroke="var(--accent)"
            strokeWidth={2}
            fill="var(--accent)"
            fillOpacity={0.18}
            dot={{ r: 3, fill: "var(--accent)", strokeWidth: 0 }}
            isAnimationActive={false}
          />
        </RadarChart>
      </ResponsiveContainer>
    </figure>
  );
}
