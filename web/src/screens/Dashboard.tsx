import { ArrowRight, BookCopy, Check, ChevronDown, Flame, Lock, Phone, Sparkles, Target, X } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { CallMode, Profile, SessionReport } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { SkillRadar } from "@/charts/SkillRadar";
import { duration, formatInt, longDate } from "@/lib/format";
import { LEVEL_DESCRIPTION, cefrOf, nextSubLevel } from "@/lib/levels";
import { MODE_LABEL, SKILL_ORDER } from "@/lib/labels";
import { ButtonLink } from "@/ui/Button";
import { Card, CardHead } from "@/ui/Card";
import { GradePill, LevelBadge, ProgressBar } from "@/ui/badges";
import { SkillRow } from "@/ui/SkillRow";
import { ErrorState, Loading } from "@/ui/states";

const CALL_MODES: CallMode[] = ["free", "roleplay", "debate", "review"];

function firstSentence(text: string): string {
  const m = text.match(/^.*?[.!?](\s|$)/);
  return (m ? m[0] : text).trim();
}

export function Dashboard() {
  const { data: profile, error, loading, reload } = useProfile();
  const last = useApi(() => api.getSessions({ limit: 5 }), []);
  if (loading && !profile) return <Loading />;
  if (error || !profile) return <ErrorState error={error ?? new Error("Profil introuvable.")} onRetry={reload} />;
  if (!profile.placementDone) return <Navigate to="/bienvenue" replace />;
  const lastCall = last.data?.find((s) => s.mode !== "exam") ?? null;
  const today = new Date().toISOString();

  return (
    <>
      <header>
        <p className="eyebrow">{longDate(today)}</p>
        <h1>¡Hola, {profile.name}!</h1>
      </header>

      <div className="grid gap-6 lg:grid-cols-[1.42fr_1fr]">
        <CallHero profile={profile} />
        <LevelCard profile={profile} />
        <Card aria-labelledby="skills-title">
          <CardHead
            title={<span id="skills-title">Tes 6 compétences</span>}
            aside={<span className="text-[13px] text-ink-3">notes sur 20 · pointillés : 12, niveau maîtrisé</span>}
          />
          {/* La disposition suit la largeur de la carte, pas celle de l'écran : radar au-dessus de la liste si la carte est étroite. */}
          <div className="@container">
            <div className="grid items-center gap-2 @[560px]:grid-cols-[minmax(0,1fr)_auto]">
              <SkillRadar skills={profile.skills} />
              <ul className="m-0 list-none p-0 @[560px]:min-w-[250px]">
                {SKILL_ORDER.map((id) => {
                  const s = profile.skills.find((x) => x.skill === id);
                  return s ? <SkillRow key={id} score={s} target={profile.globalLevel} /> : null;
                })}
              </ul>
            </div>
          </div>
        </Card>
        <div className="flex flex-col gap-6">
          <MissionCard profile={profile} />
          <Card aria-labelledby="rev-title">
            <CardHead title={<span id="rev-title">Révisions à faire</span>} icon={<BookCopy className="size-5 text-accent" aria-hidden="true" />} />
            <div className="flex flex-wrap items-end justify-between gap-3">
              <p className="m-0 flex items-baseline gap-2">
                <span className="font-display text-5xl leading-none font-extrabold num">{profile.dueReviews}</span>
                <span className="text-ink-2">
                  élément{profile.dueReviews > 1 ? "s" : ""} dû{profile.dueReviews > 1 ? "s" : ""} aujourd'hui
                </span>
              </p>
              <ButtonLink to="/revisions" variant="success">
                Réviser
              </ButtonLink>
            </div>
          </Card>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <LastCallCard session={lastCall} loading={last.loading} />
        <NextExamCard profile={profile} />
      </div>
    </>
  );
}

function CallHero({ profile }: { profile: Profile }) {
  const [mode, setMode] = useState<CallMode>("free");
  const navigate = useNavigate();
  const call = () => navigate(mode === "roleplay" ? "/scenarios" : `/appel?mode=${mode}`);
  return (
    <section aria-labelledby="hero-title" className="relative overflow-hidden rounded-card bg-hero p-8 text-on-hero max-md:p-6">
      <svg aria-hidden="true" viewBox="0 0 200 200" className="pointer-events-none absolute -right-6 -bottom-10 size-72 text-hero-2 max-md:size-52">
        <path fill="currentColor" d="M100 200C92 160 90 110 100 40c10 70 8 120 0 160Z" />
        <path fill="currentColor" d="M96 200C70 170 40 140 26 96c30 24 56 56 70 104Z" />
        <path fill="currentColor" d="M104 200c26-30 56-60 70-104-30 24-56 56-70 104Z" />
        <path fill="currentColor" d="M92 200C62 196 28 186 4 164c30 0 60 12 88 36Z" />
        <path fill="currentColor" d="M108 200c30-4 64-14 88-36-30 0-60 12-88 36Z" />
      </svg>
      <p id="hero-title" className="eyebrow relative !text-on-hero-2">
        Profe est disponible
      </p>
      <p className="relative mt-4 mb-7 max-w-[460px] font-display text-[26px] leading-tight font-bold max-md:text-[22px]" lang="es">
        « ¿Qué onda, {profile.name}? ¿Platicamos un rato? »
      </p>
      <div className="relative flex flex-wrap items-end gap-4">
        <button
          type="button"
          onClick={call}
          className="inline-flex min-h-[60px] items-center justify-center gap-3 rounded-full bg-accent px-8 font-display text-[22px] font-bold text-on-accent shadow-key transition-colors hover:bg-accent-strong max-md:w-full"
        >
          <Phone className="size-5" aria-hidden="true" />
          Appeler Profe
          <ArrowRight className="size-5" aria-hidden="true" />
        </button>
        <label className="flex flex-col gap-1.5 text-sm font-semibold max-md:w-full">
          Mode de l'appel
          <span className="relative">
            <select
              value={mode}
              onChange={(e) => setMode(e.target.value as CallMode)}
              className="min-h-12 w-[220px] appearance-none rounded-[14px] border border-line bg-surface px-4 pr-10 font-semibold text-ink max-md:w-full"
            >
              {CALL_MODES.map((m) => (
                <option key={m} value={m}>
                  {MODE_LABEL[m]}
                </option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2" aria-hidden="true" />
          </span>
        </label>
      </div>
      <p className="relative mt-6 mb-0 text-sm text-on-hero-2">
        Appelle aujourd'hui pour garder ta série de {profile.streakDays} jour{profile.streakDays > 1 ? "s" : ""}.
      </p>
    </section>
  );
}

function LevelCard({ profile }: { profile: Profile }) {
  const next = nextSubLevel(profile.globalLevel);
  return (
    <Card aria-label="Niveau global" className="flex flex-col gap-6">
      <div className="flex items-center gap-4">
        <LevelBadge level={profile.globalLevel} size="xl" />
        <div>
          <h2>Niveau global</h2>
          <p className="m-0 text-sm text-ink-2">{LEVEL_DESCRIPTION[cefrOf(profile.globalLevel)]}</p>
        </div>
      </div>
      <div>
        <div className="mb-1.5 flex justify-between text-[13px] text-ink-2">
          <span>Vers {next}</span>
          <span className="num">{Math.round(profile.progressToNext * 100)} %</span>
        </div>
        <ProgressBar value={profile.progressToNext} label={`Progression vers ${next}`} />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <Stat icon={<Flame className="size-5 text-accent" aria-hidden="true" />} value={String(profile.streakDays)} label="jours d'affilée" />
        <Stat icon={<Sparkles className="size-5 text-accent" aria-hidden="true" />} value={formatInt(profile.xp)} label="points d'XP" />
      </div>
    </Card>
  );
}

function Stat({ icon, value, label }: { icon: React.ReactNode; value: string; label: string }) {
  return (
    <div className="flex items-center gap-3 rounded-[14px] bg-bg px-4 py-3">
      {icon}
      <p className="m-0 flex flex-col leading-tight">
        <span className="font-display text-[22px] font-bold num">{value}</span>
        <span className="text-[13px] text-ink-2">{label}</span>
      </p>
    </div>
  );
}

function MissionCard({ profile }: { profile: Profile }) {
  const m = profile.dailyMission;
  return (
    <Card aria-labelledby="mission-title">
      <CardHead
        className="mb-2"
        title={<span id="mission-title">Mission du jour</span>}
        icon={<Target className="size-5 text-accent" aria-hidden="true" />}
        aside={m ? <span className={m.done ? "text-sm font-semibold text-success" : "text-sm text-ink-2"}>{m.done ? "Réussie" : "À faire"}</span> : null}
      />
      <p className="mt-0 mb-4 text-ink">{m ? m.text : "Pas de mission aujourd'hui : appelle Profe quand tu veux."}</p>
      {m ? <ProgressBar value={m.done ? 1 : 0} tone="highlight" label="Avancement de la mission" /> : null}
    </Card>
  );
}

function LastCallCard({ session, loading }: { session: SessionReport | null; loading: boolean }) {
  return (
    <Card aria-labelledby="last-title">
      <CardHead
        title={<span id="last-title">Dernier appel</span>}
        aside={session ? <Link to={`/bilan/${encodeURIComponent(session.sessionId)}`}>Voir le bilan</Link> : null}
      />
      {session ? (
        <div className="flex flex-wrap items-center gap-5">
          <GradePill grade={session.grade20} size="xl" />
          <div className="min-w-[220px] flex-1">
            <p className="m-0 flex flex-wrap items-center gap-2 font-semibold">
              {MODE_LABEL[session.mode]} · niveau visé <LevelBadge level={session.targetLevel} />
            </p>
            <p className="m-0 text-sm text-ink-2">
              {longDate(session.date)} · {duration(session.durationSec)} · +{session.xpGained} XP
            </p>
            <p className="mt-2 mb-0 text-sm text-ink-2">« {firstSentence(session.teacherCommentFr)} »</p>
          </div>
        </div>
      ) : (
        <p className="m-0 text-ink-2">{loading ? "Chargement…" : "Pas encore d'appel : lance le premier !"}</p>
      )}
    </Card>
  );
}

function NextExamCard({ profile }: { profile: Profile }) {
  const exam = profile.nextExam;
  return (
    <Card aria-labelledby="exam-title">
      <CardHead
        title={
          <span id="exam-title" className="flex items-center gap-2">
            Prochain examen <LevelBadge level={exam.targetLevel} />
          </span>
        }
        aside={
          exam.unlocked ? (
            <ButtonLink to="/examen?type=level_up" variant="primary" size="sm">
              Passer l'examen
            </ButtonLink>
          ) : (
            <span className="inline-flex h-8 items-center gap-1.5 rounded-full bg-line px-3 text-sm text-ink-2">
              <Lock className="size-4" aria-hidden="true" />
              Verrouillé
            </span>
          )
        }
      />
      <ul className="m-0 flex list-none flex-col gap-2.5 p-0">
        {exam.conditions.map((c) => (
          <li key={c.label} className="flex items-start gap-3">
            <span
              className={
                c.met
                  ? "mt-0.5 flex size-6 flex-none items-center justify-center rounded-full bg-success-soft text-success"
                  : "mt-0.5 flex size-6 flex-none items-center justify-center rounded-full bg-line text-ink-3"
              }
            >
              {c.met ? <Check className="size-3.5" aria-hidden="true" /> : <X className="size-3.5" aria-hidden="true" />}
              <span className="sr-only">{c.met ? "rempli :" : "pas encore :"}</span>
            </span>
            <span className={c.met ? "text-ink" : "text-ink-2"}>{c.label}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
