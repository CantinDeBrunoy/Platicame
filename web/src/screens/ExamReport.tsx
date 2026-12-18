import { ArrowLeft, ArrowRight, Check, Download, Phone } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { ExamReport, ExamSectionId } from "@/api/types";
import { duration, longDate } from "@/lib/format";
import { formatGrade } from "@/lib/grades";
import { LEVEL_DESCRIPTION, MASTERY_THRESHOLD, cefrOf, skillLevel } from "@/lib/levels";
import { SECTION_LABEL, SKILL_LABEL, SKILL_ORDER } from "@/lib/labels";
import { Button, ButtonLink } from "@/ui/Button";
import { Card, CardHead } from "@/ui/Card";
import { GradePill, LevelBadge } from "@/ui/badges";
import { ErrorState, Loading } from "@/ui/states";

const SECTION_SUB: Record<ExamSectionId, string> = {
  charla: "Conversation libre",
  comprension: "Compréhension orale",
  gramatica: "Transformations à l'oral",
  rol: "Jeu de rôle",
  opinion: "Donner son avis",
};

/** Bulletin d'examen (maquette 05) : aussi ouvert depuis l'onglet « Examens » du carnet. */
export function ExamReportScreen() {
  const { id = "" } = useParams();
  const exam = useApi(() => api.getExam(id), [id]);
  if (exam.loading) return <Loading label="Chargement du bulletin…" />;
  if (exam.error || !exam.data) return <ErrorState error={exam.error ?? new Error("Examen introuvable.")} onRetry={exam.reload} />;
  return <ExamReportView exam={exam.data} />;
}

export function ExamReportView({ exam }: { exam: ExamReport }) {
  const passedCount = exam.sections.filter((s) => s.grade20 >= 10).length;
  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-2">
          <Link to="/carnet/examens" className="inline-flex items-center gap-1.5 text-sm font-medium no-underline">
            <ArrowLeft className="size-4" aria-hidden="true" />
            Carnet de notes · Examens
          </Link>
          <h1>Bulletin d'examen</h1>
          <p className="m-0 text-ink-2">
            {exam.examType === "placement" ? "Examen de départ" : "Examen de passage"} · {longDate(exam.date, true).toLowerCase()}
          </p>
        </div>
        <Button onClick={() => window.print()}>
          <Download className="size-4" aria-hidden="true" />
          Exporter
        </Button>
      </header>

      <div className="grid gap-6 lg:grid-cols-[1fr_1.4fr]">
        <section aria-labelledby="lvl-title" className="rounded-card bg-inverse p-6 text-on-inverse">
          <p id="lvl-title" className="eyebrow !text-on-inverse-2">
            Niveau obtenu
          </p>
          <div className="my-4 flex flex-wrap items-center gap-3">
            <LevelBadge level={exam.resultLevel} size="xxl" />
            {exam.passed !== undefined ? (
              <span className="rounded-full bg-on-inverse/10 px-3 py-1 text-sm font-semibold">
                {exam.passed ? "Examen réussi" : "Pas encore : on retente bientôt"}
              </span>
            ) : null}
          </div>
          <p className="m-0 max-w-[380px] text-on-inverse">{LEVEL_DESCRIPTION[cefrOf(exam.resultLevel)]}.</p>
          <dl className="mt-5 grid grid-cols-3 gap-4 border-t border-inverse-line pt-4">
            <div>
              <dt className="sr-only">Note globale</dt>
              <dd className="m-0 font-display text-[22px] font-bold num">
                {formatGrade(exam.grade20)}
                <small className="text-[13px] font-medium text-on-inverse-2">/20</small>
              </dd>
              <dd className="m-0 text-[13px] text-on-inverse-2" aria-hidden="true">
                note globale
              </dd>
            </div>
            <div>
              <dt className="sr-only">Durée</dt>
              <dd className="m-0 font-display text-[22px] font-bold num">{duration(exam.durationSec)}</dd>
              <dd className="m-0 text-[13px] text-on-inverse-2" aria-hidden="true">
                durée
              </dd>
            </div>
            <div>
              <dt className="sr-only">Épreuves passées</dt>
              <dd className="m-0 font-display text-[22px] font-bold num">
                {passedCount} / {exam.sections.length}
              </dd>
              <dd className="m-0 text-[13px] text-on-inverse-2" aria-hidden="true">
                épreuves passées
              </dd>
            </div>
          </dl>
        </section>
        <Card aria-labelledby="c-title">
          <p id="c-title" className="eyebrow mb-3">
            Commentaire de Profe
          </p>
          <p className="m-0 text-[16px] leading-[1.7]">{exam.teacherCommentFr}</p>
        </Card>
      </div>

      <Card aria-labelledby="lvls-title">
        <CardHead title={<span id="lvls-title">Niveau par compétence</span>} />
        <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2 lg:grid-cols-3">
          {SKILL_ORDER.map((id) => {
            const s = exam.skills.find((x) => x.skill === id);
            if (!s) return null;
            return (
              <li key={id} className="flex items-center gap-3 rounded-[16px] bg-bg px-4 py-3">
                <span className="flex-1">{SKILL_LABEL[id]}</span>
                <LevelBadge level={skillLevel(s.grade20, exam.resultLevel)} />
                <GradePill grade={s.grade20} />
              </li>
            );
          })}
        </ul>
        <p className="mt-3 mb-0 text-[13px] text-ink-3">
          Le niveau affiché est {cefrOf(exam.resultLevel)} à partir de {MASTERY_THRESHOLD}/20, le niveau inférieur en dessous.
        </p>
      </Card>

      <Card aria-labelledby="sec-title">
        <CardHead title={<span id="sec-title">Notes par épreuve</span>} />
        <ol className="m-0 list-none p-0">
          {exam.sections.map((s, i) => (
            <li
              key={s.id}
              className="grid grid-cols-[44px_190px_70px_1fr] items-center gap-3 border-b border-line py-3.5 last:border-b-0 max-md:grid-cols-[44px_1fr_auto]"
            >
              <span className="flex size-9 items-center justify-center rounded-full bg-bg font-bold">{i + 1}</span>
              <span>
                <b lang="es">{SECTION_LABEL[s.id]}</b>
                <br />
                <span className="text-[13px] font-semibold text-ink-2">{SECTION_SUB[s.id]}</span>
              </span>
              <GradePill grade={s.grade20} />
              <p className="m-0 text-ink-2 max-md:col-span-3">{s.commentFr}</p>
            </li>
          ))}
        </ol>
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card aria-labelledby="pf-title">
          <CardHead title={<span id="pf-title">Points forts</span>} />
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {exam.strengthsFr.map((t) => (
              <li key={t} className="flex gap-2.5">
                <Check className="mt-1 size-4 flex-none text-success" aria-hidden="true" />
                {t}
              </li>
            ))}
          </ul>
        </Card>
        <Card aria-labelledby="pt-title">
          <CardHead title={<span id="pt-title">Points à travailler</span>} />
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {exam.weaknessesFr.map((t) => (
              <li key={t} className="flex gap-2.5">
                <ArrowRight className="mt-1 size-4 flex-none text-accent" aria-hidden="true" />
                {t}
              </li>
            ))}
          </ul>
        </Card>
        <Card aria-labelledby="plan-title" className="flex flex-col">
          <CardHead title={<span id="plan-title">Plan de travail</span>} />
          <ol className="m-0 flex list-none flex-col gap-3 p-0">
            {exam.studyPlanFr.map((t, i) => (
              <li key={t} className="flex gap-3">
                <span className="flex size-6 flex-none items-center justify-center rounded-full bg-highlight-soft text-xs font-bold">{i + 1}</span>
                {t}
              </li>
            ))}
          </ol>
          <ButtonLink to="/appel?mode=free" variant="primary" className="mt-5 self-start">
            <Phone className="size-4" aria-hidden="true" />
            Commencer par un appel
          </ButtonLink>
        </Card>
      </div>
    </>
  );
}
