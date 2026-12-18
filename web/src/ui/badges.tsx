import { ArrowDown, ArrowRight, ArrowUp, Star } from "lucide-react";
import type { CefrLevel, SubLevel, Trend } from "@/api/types";
import { formatGrade, gradeBand } from "@/lib/grades";
import { categoryLabel } from "@/lib/labels";
import { cn } from "@/lib/cn";

/** Badge de niveau CECR (même couleur partout). Accepte « B1 » ou « B1.1 ». */
export function LevelBadge({ level, size, className }: { level: CefrLevel | SubLevel; size?: "xl" | "xxl"; className?: string }) {
  const cefr = level.slice(0, 2);
  return (
    <span className={cn("lv", `lv-${cefr}`, size === "xl" && "lv-xl", size === "xxl" && "lv-xxl", className)} aria-label={`Niveau ${level}`}>
      {level}
    </span>
  );
}

/** Pastille de note sur 20, couleur selon la bande (étoile à partir de 16). */
export function GradePill({ grade, size, className }: { grade: number; size?: "lg" | "xl"; className?: string }) {
  const band = gradeBand(grade);
  return (
    <span className={cn("g", `g-${band}`, size === "xl" && "g-xl", size === "lg" && "g-lg", className)} aria-label={`${formatGrade(grade)} sur 20`}>
      {formatGrade(grade)}
      {size ? <small aria-hidden="true">/20</small> : null}
      {band === "top" && !size ? <Star className="size-[13px] fill-current" aria-hidden="true" /> : null}
    </span>
  );
}

const TREND_LABEL: Record<Trend, string> = { up: "en hausse", down: "en baisse", flat: "stable" };

export function TrendIcon({ trend, className }: { trend: Trend; className?: string }) {
  const Icon = trend === "up" ? ArrowUp : trend === "down" ? ArrowDown : ArrowRight;
  return (
    <span className={cn("inline-flex items-center", `tr-${trend}`, className)} title={TREND_LABEL[trend]}>
      <Icon className="size-[15px]" aria-hidden="true" />
      <span className="sr-only">{TREND_LABEL[trend]}</span>
    </span>
  );
}

export function CategoryChip({ category }: { category: string }) {
  return <span className="chip-cat">{categoryLabel(category)}</span>;
}

/** Barre de progression (couleur au choix parmi les jetons). */
export function ProgressBar({
  value,
  tone = "accent",
  label,
  className,
}: {
  value: number;
  tone?: "accent" | "success" | "highlight";
  label: string;
  className?: string;
}) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  const fill = tone === "success" ? "bg-success" : tone === "highlight" ? "bg-highlight" : "bg-accent";
  return (
    <div
      className={cn("h-2 overflow-hidden rounded-full bg-track", className)}
      role="progressbar"
      aria-valuenow={pct}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label}
    >
      <span className={cn("block h-full rounded-full", fill)} style={{ width: `${pct}%` }} />
    </div>
  );
}
