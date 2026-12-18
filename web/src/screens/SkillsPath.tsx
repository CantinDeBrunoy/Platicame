import { Check, Lock, Phone, X } from "lucide-react";
import { useState } from "react";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { SkillNode, SkillsTreeLevel } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { LEVEL_DESCRIPTION, cefrOf } from "@/lib/levels";
import { cn } from "@/lib/cn";
import { ButtonLink } from "@/ui/Button";
import { LevelBadge, ProgressBar } from "@/ui/badges";
import { ErrorState, Loading } from "@/ui/states";

const STATE_LABEL: Record<SkillNode["state"], string> = { locked: "Verrouillée", in_progress: "En cours", validated: "Validée" };

/** Parcours de compétences A1 → C2 (écran 7, sans maquette : même style). */
export function SkillsPath() {
  const tree = useApi(() => api.getSkillsTree(), []);
  const { data: profile } = useProfile();
  const [open, setOpen] = useState<SkillNode | null>(null);
  if (tree.loading) return <Loading />;
  if (tree.error || !tree.data) return <ErrorState error={tree.error ?? new Error("Parcours introuvable.")} onRetry={tree.reload} />;
  const current = profile ? cefrOf(profile.globalLevel) : null;

  return (
    <>
      <header>
        <p className="eyebrow">De A1 à C2</p>
        <h1>Parcours de compétences</h1>
        <p className="m-0 mt-1 max-w-[680px] text-ink-2">
          Chaque niveau regroupe des savoir-faire concrets. Travaille-les en appel : Profe valide une compétence quand tu la maîtrises.
        </p>
      </header>
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_340px]">
        <ol className="m-0 flex list-none flex-col gap-5 p-0">
          {tree.data.map((lvl) => (
            <LevelBlock key={lvl.level} lvl={lvl} current={lvl.level === current} onOpen={setOpen} selected={open?.id} nextExam={profile?.nextExam} />
          ))}
        </ol>
        <div className="lg:sticky lg:top-8">
          {open ? (
            <SkillDetail node={open} onClose={() => setOpen(null)} />
          ) : (
            <p className="rounded-card border border-dashed border-line-strong p-5 text-ink-2">
              Choisis une compétence pour voir son détail et la travailler en appel.
            </p>
          )}
        </div>
      </div>
    </>
  );
}

function LevelBlock({
  lvl,
  current,
  onOpen,
  selected,
  nextExam,
}: {
  lvl: SkillsTreeLevel;
  current: boolean;
  onOpen: (n: SkillNode) => void;
  selected?: string;
  nextExam?: { targetLevel: string; unlocked: boolean };
}) {
  const validated = lvl.skills.filter((s) => s.state === "validated").length;
  const allLocked = lvl.skills.every((s) => s.state === "locked");
  return (
    <li className={cn("rounded-card border bg-surface p-[22px]", current ? "border-accent" : "border-line", allLocked && "opacity-80")}>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <LevelBadge level={lvl.level} />
        <h2 className="text-lg">{LEVEL_DESCRIPTION[lvl.level].split(" — ")[0]}</h2>
        <span className="text-sm text-ink-2">{LEVEL_DESCRIPTION[lvl.level].split(" — ")[1]}</span>
        <span className="ml-auto text-sm text-ink-2 num">
          {validated} / {lvl.skills.length} validée{validated > 1 ? "s" : ""}
        </span>
        {current ? <span className="rounded-full bg-accent-soft px-2.5 py-0.5 text-[13px] font-semibold text-accent-strong">Ton niveau</span> : null}
      </div>
      <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2">
        {lvl.skills.map((s) => (
          <li key={s.id}>
            <button
              type="button"
              onClick={() => onOpen(s)}
              aria-pressed={selected === s.id}
              className={cn(
                "flex w-full flex-col gap-2 rounded-[16px] border bg-raised p-4 text-left",
                selected === s.id ? "border-accent" : "border-line hover:border-line-strong",
                s.state === "locked" && "bg-bg",
              )}
            >
              <span className="flex items-center gap-2">
                <StateIcon state={s.state} />
                <b className={cn("flex-1", s.state === "locked" && "text-ink-2")}>{s.title}</b>
                <span className="sr-only">{STATE_LABEL[s.state]}</span>
              </span>
              {s.state === "in_progress" ? (
                <span className="flex items-center gap-2 text-[13px] text-ink-2">
                  <ProgressBar value={s.mastery} tone="success" label={`Maîtrise de « ${s.title} »`} className="flex-1" />
                  <span className="num">{Math.round(s.mastery * 100)} %</span>
                </span>
              ) : (
                <span className="text-[13px] text-ink-2">{s.descriptionFr}</span>
              )}
            </button>
          </li>
        ))}
      </ul>
      {current && nextExam ? (
        <div className="mt-4 flex flex-wrap items-center gap-3 rounded-[16px] border border-dashed border-line-strong p-4">
          {nextExam.unlocked ? <Check className="size-5 text-success" aria-hidden="true" /> : <Lock className="size-5 text-ink-3" aria-hidden="true" />}
          <span className="flex-1">
            <b>Examen de passage vers {nextExam.targetLevel}</b>
            <br />
            <span className="text-sm text-ink-2">
              {nextExam.unlocked ? "Toutes les conditions sont remplies." : "Verrouillé tant que les conditions ne sont pas remplies (voir l'accueil)."}
            </span>
          </span>
          {nextExam.unlocked ? (
            <ButtonLink to="/examen?type=level_up" variant="primary" size="sm">
              Passer l'examen
            </ButtonLink>
          ) : null}
        </div>
      ) : null}
    </li>
  );
}

function StateIcon({ state }: { state: SkillNode["state"] }) {
  if (state === "validated")
    return (
      <span className="flex size-6 items-center justify-center rounded-full bg-success text-on-success" aria-hidden="true">
        <Check className="size-3.5" />
      </span>
    );
  if (state === "locked")
    return (
      <span className="flex size-6 items-center justify-center rounded-full bg-line text-ink-3" aria-hidden="true">
        <Lock className="size-3.5" />
      </span>
    );
  return <span className="size-6 rounded-full border-[3px] border-success" aria-hidden="true" />;
}

function SkillDetail({ node, onClose }: { node: SkillNode; onClose: () => void }) {
  return (
    <section aria-labelledby="sd-title" className="rounded-card border border-line bg-raised p-6">
      <div className="mb-2 flex items-start gap-2">
        <h2 id="sd-title" className="flex-1">
          {node.title}
        </h2>
        <button type="button" onClick={onClose} aria-label="Fermer le détail" className="flex size-9 items-center justify-center rounded-full hover:bg-bg">
          <X className="size-4" aria-hidden="true" />
        </button>
      </div>
      <p className="m-0 text-sm font-semibold text-ink-2">{STATE_LABEL[node.state]}</p>
      <p className="mt-3 mb-0">{node.descriptionFr}</p>
      <p className="eyebrow mt-5 mb-1.5">Structures clés</p>
      <p className="m-0 rounded-[14px] bg-bg p-3.5" lang="es">
        {node.structures}
      </p>
      {node.state !== "locked" ? (
        <>
          <p className="eyebrow mt-5 mb-1.5">Maîtrise</p>
          <ProgressBar value={node.mastery} tone="success" label={`Maîtrise de « ${node.title} »`} />
        </>
      ) : null}
      <ButtonLink to={`/appel?mode=free&skill=${encodeURIComponent(node.id)}`} variant="primary" className="mt-6 w-full">
        <Phone className="size-4" aria-hidden="true" />
        Travailler cette compétence en appel
      </ButtonLink>
      {node.state === "locked" ? <p className="mt-2 mb-0 text-center text-[13px] text-ink-3">Tu peux t'y essayer même avant de l'atteindre.</p> : null}
    </section>
  );
}
