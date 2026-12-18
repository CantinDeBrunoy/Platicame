import { ArrowLeft, ArrowDown, ArrowRight, ArrowUp, CalendarDays, Check, Clock, Phone, Play, Plus, X } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, isSimulated } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { ErrorItem, SessionReport, SkillScore, VocabItem } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { duration, longDate, timeOfDay } from "@/lib/format";
import { formatDelta, gradeBand } from "@/lib/grades";
import { MASTERY_THRESHOLD } from "@/lib/levels";
import { MODE_LABEL, SKILL_LABEL, SKILL_ORDER } from "@/lib/labels";
import { speak } from "@/lib/speech";
import { cn } from "@/lib/cn";
import { Button } from "@/ui/Button";
import { Card, CardHead } from "@/ui/Card";
import { CategoryChip, GradePill, LevelBadge } from "@/ui/badges";
import { ErrorState, Loading } from "@/ui/states";
import { Transcript } from "@/ui/Transcript";

const TRANSCRIPT_PREVIEW = 8;

/** Bilan d'un appel (maquette 03). */
export function CallReport() {
  const { id = "" } = useParams();
  const report = useApi(() => api.getSession(id), [id]);
  const { data: profile } = useProfile();

  if (report.loading) return <Loading label="Chargement du bilan…" />;
  if (report.error || !report.data) return <ErrorState error={report.error ?? new Error("Bilan introuvable.")} onRetry={report.reload} />;
  const r = report.data;
  const averages = profile?.skills ?? [];
  const avgGrade = averages.length ? averages.reduce((a, s) => a + s.grade20, 0) / averages.length : null;

  return (
    <>
      <header className="flex flex-col gap-2">
        <Link to="/carnet" className="inline-flex items-center gap-1.5 text-sm font-medium no-underline">
          <ArrowLeft className="size-4" aria-hidden="true" />
          Carnet de notes
        </Link>
        <h1>Bilan de l'appel</h1>
        <p className="m-0 flex flex-wrap items-center gap-x-4 gap-y-1 text-ink-2">
          <span className="inline-flex items-center gap-1.5">
            <CalendarDays className="size-4" aria-hidden="true" />
            {longDate(r.date, true)}, {timeOfDay(r.date)}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Phone className="size-4" aria-hidden="true" />
            {MODE_LABEL[r.mode]}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Clock className="size-4" aria-hidden="true" />
            {duration(r.durationSec)}
          </span>
          <span className="inline-flex items-center gap-2">
            Niveau visé <LevelBadge level={r.targetLevel} />
          </span>
        </p>
        {isSimulated(r.sessionId) ? (
          <p className="m-0 mt-1 rounded-xl border border-dashed border-line-strong px-3 py-2 text-sm text-ink-2" role="note">
            Appel simulé (voix indisponible) : ce bilan est un exemple.
          </p>
        ) : null}
      </header>

      <div className="grid gap-6 lg:grid-cols-[1fr_1.3fr_0.78fr]">
        <Card aria-labelledby="grade-title">
          <p id="grade-title" className="eyebrow mb-3">
            Note de l'appel
          </p>
          <GradePill grade={r.grade20} size="xl" />
          <p className="mt-3 mb-0 text-[13px] text-ink-2">
            {r.grade20 >= MASTERY_THRESHOLD
              ? `Au-dessus de 12 : le niveau ${r.targetLevel} est maîtrisé sur cet appel.`
              : `Sous 12 : le niveau ${r.targetLevel} n'est pas encore maîtrisé sur cet appel.`}
            {avgGrade !== null ? (
              <>
                {" "}
                Ta moyenne actuelle est de <b>{avgGrade.toFixed(1).replace(".", ",")}</b>.
              </>
            ) : null}
          </p>
        </Card>
        <Card aria-labelledby="comment-title">
          <p id="comment-title" className="eyebrow mb-3">
            Appréciation de Profe
          </p>
          <p className="m-0 text-[16px] leading-[1.75]">{r.teacherCommentFr}</p>
          <p className="mt-3 mb-0 text-sm text-ink-2">— Profe, après l'appel</p>
        </Card>
        <Card aria-labelledby="xp-title">
          <p id="xp-title" className="eyebrow mb-2">
            Points gagnés
          </p>
          <p className="m-0 font-display text-[40px] font-extrabold text-accent num">+{r.xpGained} XP</p>
          {r.mission ? (
            <div className={cn("mt-3 flex gap-2.5 rounded-[14px] p-3.5", r.mission.done ? "bg-success-soft text-success-strong" : "bg-line text-ink-2")}>
              {r.mission.done ? <Check className="mt-0.5 size-4 flex-none" aria-hidden="true" /> : <X className="mt-0.5 size-4 flex-none" aria-hidden="true" />}
              <p className="m-0 text-sm">
                <b>{r.mission.done ? "Mission réussie" : "Mission pas encore réussie"}</b>
                <br />
                {r.mission.text}
              </p>
            </div>
          ) : null}
        </Card>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-2">
        <SkillBars skills={r.skills} averages={averages} />
        <TopErrors report={r} />
      </div>

      {r.newVocab.length ? <VocabCard vocab={r.newVocab} /> : null}

      <TranscriptCard report={r} />
    </>
  );
}

function SkillBars({ skills, averages }: { skills: SkillScore[]; averages: SkillScore[] }) {
  return (
    <Card aria-labelledby="bars-title">
      <CardHead title={<span id="bars-title">Notes par compétence</span>} />
      <ul className="m-0 flex list-none flex-col gap-3 p-0">
        {SKILL_ORDER.map((id) => {
          const s = skills.find((x) => x.skill === id);
          if (!s) return null;
          const avg = averages.find((x) => x.skill === id)?.grade20;
          const delta = avg !== undefined ? s.grade20 - avg : null;
          const Arrow = delta === null || Math.abs(delta) < 0.25 ? ArrowRight : delta > 0 ? ArrowUp : ArrowDown;
          const tone = delta === null || Math.abs(delta) < 0.25 ? "tr-flat" : delta > 0 ? "tr-up" : "tr-down";
          return (
            <li key={id} className="grid grid-cols-[162px_1fr_auto_64px] items-center gap-3 max-sm:grid-cols-[1fr_auto_56px]">
              <span>{SKILL_LABEL[id]}</span>
              <span className="relative h-2 rounded-full bg-track max-sm:col-span-3 max-sm:row-start-2" aria-hidden="true">
                <span className={cn("block h-full rounded-full", `fill-${gradeBand(s.grade20)}`)} style={{ width: `${(s.grade20 / 20) * 100}%` }} />
                {avg !== undefined ? <span className="absolute -top-1.5 h-5 w-0.5 rounded bg-ink" style={{ left: `${(avg / 20) * 100}%` }} /> : null}
              </span>
              <GradePill grade={s.grade20} />
              <span className={cn("inline-flex items-center gap-0.5 text-[13px] font-semibold", tone)}>
                <Arrow className="size-[15px]" aria-hidden="true" />
                {delta !== null ? formatDelta(delta) : "—"}
                {delta !== null ? <span className="sr-only"> par rapport à ta moyenne</span> : null}
              </span>
            </li>
          );
        })}
      </ul>
      <p className="mt-4 mb-0 flex flex-wrap gap-x-4 text-[13px] text-ink-2">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-3.5 w-0.5 bg-ink" aria-hidden="true" /> ta moyenne actuelle
        </span>
        <span>Écart à droite : par rapport à cette moyenne</span>
      </p>
    </Card>
  );
}

function TopErrors({ report }: { report: SessionReport }) {
  const [added, setAdded] = useState<Set<string>>(new Set());
  const [showAll, setShowAll] = useState(false);
  const counts = (e: ErrorItem) => report.allErrors.filter((x) => x.category === e.category).length;
  const list = showAll && report.allErrors.length ? report.allErrors : report.topErrors;
  return (
    <Card aria-labelledby="errors-title">
      <CardHead
        title={<span id="errors-title">{showAll ? "Toutes les erreurs" : "Top 3 des erreurs"}</span>}
        aside={
          report.allErrors.length > report.topErrors.length ? (
            <button type="button" className="text-sm font-semibold text-accent-strong underline underline-offset-[3px]" onClick={() => setShowAll((v) => !v)}>
              {showAll ? "Revenir au top 3" : `Voir les ${report.allErrors.length} erreurs`}
            </button>
          ) : null
        }
      />
      {list.length === 0 ? <p className="m-0 text-ink-2">Aucune erreur relevée : bravo !</p> : null}
      <ul className="m-0 flex list-none flex-col gap-3 p-0">
        {list.map((e) => {
          const n = counts(e);
          const isAdded = added.has(e.id);
          return (
            <li key={e.id} className="rounded-[18px] border border-line bg-raised p-4">
              <div className="mb-2 flex flex-wrap items-center gap-2">
                <CategoryChip category={e.category} />
                {n > 0 ? <span className="text-[13px] text-ink-3">{n} fois</span> : null}
                <Button size="sm" className="ml-auto" aria-pressed={isAdded} disabled={isAdded} onClick={() => setAdded((s) => new Set(s).add(e.id))}>
                  {isAdded ? <Check className="size-4" aria-hidden="true" /> : <Plus className="size-4" aria-hidden="true" />}
                  {isAdded ? "Dans tes révisions" : "Ajouter aux révisions"}
                </Button>
              </div>
              <p className="m-0" lang="es">
                <span className="err">{e.original}</span> → <span className="fix">{e.correction}</span>
              </p>
              <p className="mt-1 mb-0 text-sm text-ink-2">{e.explanationFr}</p>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

function VocabCard({ vocab }: { vocab: VocabItem[] }) {
  return (
    <Card aria-labelledby="vocab-title">
      <CardHead
        title={<span id="vocab-title">Vocabulaire nouveau</span>}
        aside={<span className="text-[13px] text-ink-3">{vocab.length} mots · ajoutés à tes révisions</span>}
      />
      <ul className="m-0 grid list-none gap-3 p-0 md:grid-cols-2">
        {vocab.map((v) => (
          <li key={v.word} className="flex items-center gap-4 rounded-[18px] bg-bg p-3.5">
            <button
              type="button"
              onClick={() => speak(v.word, v.audioUrl)}
              className="flex size-11 flex-none items-center justify-center rounded-full bg-accent text-on-accent"
              aria-label={`Écouter « ${v.word} »`}
            >
              <Play className="size-4 fill-current" aria-hidden="true" />
            </button>
            <p className="m-0">
              <b lang="es">{v.word}</b> <span className="text-sm text-ink-2">— {v.translationFr}</span>
              <br />
              <span className="text-sm" lang="es">
                {v.example}
              </span>
            </p>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function TranscriptCard({ report }: { report: SessionReport }) {
  const [all, setAll] = useState(false);
  if (report.transcript.length === 0) return null;
  const more = report.transcript.length > TRANSCRIPT_PREVIEW;
  return (
    <Card aria-labelledby="tr-title">
      <CardHead
        title={<span id="tr-title">Transcription</span>}
        aside={<span className="text-[13px] text-ink-3">survole une erreur pour voir la correction</span>}
      />
      <Transcript lines={report.transcript} errors={report.allErrors} limit={all ? undefined : TRANSCRIPT_PREVIEW} />
      {more ? (
        <button type="button" className="mt-3 text-sm font-semibold text-accent-strong underline underline-offset-[3px]" onClick={() => setAll((v) => !v)}>
          {all ? "Réduire la transcription" : `Afficher toute la transcription (${report.transcript.length} répliques)`}
        </button>
      ) : null}
    </Card>
  );
}
