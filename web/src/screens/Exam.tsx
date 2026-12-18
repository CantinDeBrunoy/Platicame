import { Captions, CaptionsOff, Check, Clock, Headphones, Lock, Mic, MicOff, Phone, Timer } from "lucide-react";
import { CallError } from "@/call/ui/CallError";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import type { ExamSectionId, ExamType } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { lastLines } from "@/call/reducer";
import { Bubble } from "@/call/ui/Captions";
import { useCall } from "@/call/useCall";
import { clock } from "@/lib/format";
import { SECTION_LABEL, SECTION_ORDER } from "@/lib/labels";
import { cn } from "@/lib/cn";
import { Button, ButtonLink } from "@/ui/Button";
import { ProfeScene } from "@/ui/Profe";

const SECTION_INFO: Record<ExamSectionId, { fr: string; es: string; desc: string }> = {
  charla: {
    desc: "Faire connaissance : qui tu es, ton quotidien.",
    fr: "Présente-toi et parle de ton quotidien.",
    es: "« Cuéntame un poco de ti, sin prisa. »",
  },
  comprension: {
    desc: "Écouter un message et répondre à des questions.",
    fr: "Écoute le message d'une amie de Medellín, puis réponds à ses questions.",
    es: "« Si no entendiste algo, dime: ¿me lo repites, por favor? »",
  },
  gramatica: {
    desc: "Transformer des phrases à l'oral.",
    fr: "Transforme à l'oral les phrases que Profe te donne.",
    es: "« Tranquila: piensa y luego responde. »",
  },
  rol: { desc: "Jouer une scène de la vie courante.", fr: "Joue la scène : tu appelles un hostal à Cusco.", es: "« ¡Mucha suerte con la reserva! »" },
  opinion: { desc: "Donner ton avis et le défendre.", fr: "Donne ton avis et défends-le avec des exemples.", es: "« ¿Y tú qué opinas? »" },
};

const STATE_EXAM: Record<string, string> = {
  listening: "Profe t'écoute",
  thinking: "Profe réfléchit…",
  speaking: "Profe parle…",
  waiting_patiently: "Prends ton temps",
};

/** Examen de départ ou de passage (maquette 05) : explication, épreuves, puis correction. */
export function ExamScreen() {
  const [params] = useSearchParams();
  const { data: profile } = useProfile();
  const asked = params.get("type");
  const examType: ExamType = asked === "placement" || asked === "level_up" ? asked : profile?.placementDone ? "level_up" : "placement";
  const [started, setStarted] = useState(false);
  return (
    <div data-theme="noche" className="min-h-screen bg-bg text-ink">
      {started ? <ExamLive examType={examType} /> : <ExamIntro examType={examType} onStart={() => setStarted(true)} />}
    </div>
  );
}

function examTitle(t: ExamType) {
  return t === "placement" ? "Examen de départ" : "Examen de passage";
}

function ExamIntro({ examType, onStart }: { examType: ExamType; onStart: () => void }) {
  return (
    <main className="mx-auto flex max-w-[760px] flex-col gap-6 px-6 py-12 max-md:px-4 max-md:py-8">
      <div className="flex items-center gap-5 max-sm:flex-col max-sm:items-start">
        <div className="portrait-rings" data-state="listening">
          <div className="portrait !size-[120px]">
            <ProfeScene />
          </div>
        </div>
        <div>
          <p className="eyebrow">Avant de commencer</p>
          <h1>{examTitle(examType)}</h1>
          <p className="m-0 text-ink-2">
            {examType === "placement"
              ? "Profe te situe sur l'échelle européenne (A1 à C2) pour adapter ses appels."
              : "Profe vérifie si tu as atteint le niveau suivant."}
          </p>
        </div>
      </div>
      <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-3">
        <li className="rounded-card border border-line bg-surface p-4">
          <Timer className="mb-2 size-5 text-accent" aria-hidden="true" />
          <b>Environ 20 minutes</b>
          <p className="m-0 text-sm text-ink-2">5 épreuves de 4 minutes, à la suite.</p>
        </li>
        <li className="rounded-card border border-line bg-surface p-4">
          <Lock className="mb-2 size-5 text-accent" aria-hidden="true" />
          <b>Ni aide ni correction</b>
          <p className="m-0 text-sm text-ink-2">Profe ne corrige pas pendant l'examen : tout est dans le bulletin.</p>
        </li>
        <li className="rounded-card border border-line bg-surface p-4">
          <Headphones className="mb-2 size-5 text-accent" aria-hidden="true" />
          <b>Au calme, avec un casque</b>
          <p className="m-0 text-sm text-ink-2">Un endroit silencieux et un casque micro donnent les meilleurs résultats.</p>
        </li>
      </ul>
      <section aria-labelledby="ep-title" className="rounded-card border border-line bg-surface p-5">
        <h2 id="ep-title" className="mb-3">
          Les 5 épreuves
        </h2>
        <ol className="m-0 flex list-none flex-col gap-2.5 p-0">
          {SECTION_ORDER.map((s, i) => (
            <li key={s} className="flex items-baseline gap-3">
              <span className="flex size-6 flex-none items-center justify-center rounded-full border border-line-strong text-xs font-bold">{i + 1}</span>
              <span>
                <b lang="es">{SECTION_LABEL[s]}</b> <span className="text-ink-2">— {SECTION_INFO[s].desc}</span>
              </span>
            </li>
          ))}
        </ol>
      </section>
      <div className="flex flex-wrap gap-3">
        <Button variant="primary" size="lg" onClick={onStart}>
          Commencer l'examen
        </Button>
        <ButtonLink to="/" size="lg" variant="ghost">
          Plus tard
        </ButtonLink>
      </div>
    </main>
  );
}

function ExamLive({ examType }: { examType: ExamType }) {
  const navigate = useNavigate();
  const { data: profile, error: profileError } = useProfile();
  const call = useCall({ request: { kind: "exam", examType }, learner: profile ? { name: profile.name, level: profile.globalLevel } : null });
  const { start, status, sessionId, source, endReason } = call;
  const goHome = () => navigate("/");
  // Après un échec de démarrage, il n'y a pas d'examen à quitter : le bouton ramène à l'accueil.
  const onHangUp = status === "error" ? goHome : call.hangUp;
  const [showAnyway, setShowAnyway] = useState(false);
  const [lastSection, setLastSection] = useState<ExamSectionId | null>(null);

  const ready = profile !== null || profileError !== null;
  useEffect(() => {
    if (ready) void start();
  }, [ready, start]);
  useEffect(() => {
    if (status === "ended" && sessionId)
      navigate("/appel/fin", { replace: true, state: { sessionId, simulated: source === "simulator", kind: "exam", reason: endReason } });
  }, [status, sessionId, source, endReason, navigate]);

  const section = call.examSection;
  if (section !== lastSection) {
    setLastSection(section);
    setShowAnyway(false);
  }

  const comprehension = section === "comprension";
  const subtitlesVisible = comprehension ? showAnyway : call.subtitles;
  const { teacher, user } = lastLines(call.transcripts);
  const bubbles = [teacher, user].filter((b) => b !== undefined).sort((a, b) => a.turnIndex - b.turnIndex);
  const info = section ? SECTION_INFO[section] : null;

  return (
    <div className="flex min-h-screen flex-col" data-state={call.state}>
      <header className="flex items-center gap-4 border-b border-line px-7 py-3.5 max-md:px-4">
        <div className="mr-auto">
          <h1 className="text-[19px]">{examTitle(examType)}</h1>
          <p className="m-0 text-[13px] text-ink-2 max-md:hidden">Profe te situe : pas d'aide ni de correction pendant l'examen</p>
        </div>
        <span className="inline-flex items-center gap-1.5 font-bold num">
          <Clock className="size-4" aria-hidden="true" />
          {clock(call.elapsedSec)} <span className="font-medium text-ink-2">/ ~20 min</span>
        </span>
      </header>

      {call.error ? (
        <CallError
          className="mx-auto mt-3 w-[min(860px,calc(100%-24px))]"
          title="Impossible de démarrer l'examen"
          message={call.error}
          onRetry={() => void start()}
          onHome={goHome}
        />
      ) : null}
      {call.notice ? (
        <p className="mx-auto mt-3 rounded-xl bg-highlight-soft px-4 py-2 text-sm text-ink" role="status">
          {call.notice}
        </p>
      ) : null}

      <ol className="mx-auto mt-4 flex w-full max-w-[860px] list-none px-6 max-md:px-3" aria-label="Épreuves">
        {SECTION_ORDER.map((s, i) => {
          const done = call.completedSections.includes(s);
          const current = s === section;
          return (
            <li key={s} aria-current={current ? "step" : undefined} className="relative flex flex-1 flex-col items-center gap-2 text-center">
              {i > 0 ? (
                <span aria-hidden="true" className={cn("absolute top-[17px] right-1/2 left-[-50%] h-0.5", done || current ? "bg-success-line" : "bg-line")} />
              ) : null}
              <span
                className={cn(
                  "relative z-10 flex size-9 flex-none items-center justify-center rounded-full border-2 text-sm font-bold num",
                  done
                    ? "border-success bg-success text-on-success"
                    : current
                      ? "border-accent bg-accent text-on-accent"
                      : "border-line-strong bg-bg text-ink-2",
                )}
              >
                {done ? <Check className="size-4" aria-hidden="true" /> : i + 1}
              </span>
              <span className={cn("text-sm font-semibold max-md:sr-only", current ? "text-ink" : "text-ink-2")} lang="es">
                {SECTION_LABEL[s]}
              </span>
              {current && call.examRemainingSec !== null ? (
                <span className="inline-flex items-center gap-1 text-[13px] font-semibold text-accent-strong num max-md:hidden">
                  <Clock className="size-3.5" aria-hidden="true" />
                  {clock(call.examRemainingSec)}
                </span>
              ) : null}
            </li>
          );
        })}
      </ol>

      <main className="relative flex flex-1 flex-col items-center justify-center px-6 py-4 text-center max-md:px-3">
        <ExamLeaves />
        <div className="relative flex w-full max-w-[760px] flex-col items-center gap-3.5 rounded-scene border border-line bg-surface px-8 py-6 shadow-scene max-md:px-4 max-md:py-5">
          <div className="portrait-rings exam-portrait">
            <div className="portrait">
              <ProfeScene />
            </div>
          </div>
          <p className="m-0 flex items-center gap-2 font-semibold text-ink-2" role="status">
            <span className="size-2 rounded-full bg-accent" aria-hidden="true" />
            {status === "live" ? STATE_EXAM[call.state] : "Connexion…"}
            {section ? (
              <span className="md:hidden">
                {" "}
                · {SECTION_LABEL[section]} {call.examRemainingSec !== null ? clock(call.examRemainingSec) : ""}
              </span>
            ) : null}
          </p>
          {info ? (
            <div>
              <p className="m-0 text-lg text-ink">{info.fr}</p>
              <p className="m-0 text-ink-2" lang="es">
                {info.es}
              </p>
            </div>
          ) : null}
          <div className="flex w-full max-w-[640px] flex-col gap-2.5" aria-live="polite">
            {subtitlesVisible ? (
              bubbles.map((b) => <Bubble key={b.turnIndex} entry={b} className="!max-w-full !text-[17px] text-left" />)
            ) : (
              <div className="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-card border border-dashed border-line-strong px-5 py-4 text-left text-sm text-ink-2">
                <CaptionsOff className="size-5 flex-none" aria-hidden="true" />
                <span className="min-w-[180px] flex-1">
                  {comprehension ? "Sous-titres masqués pendant l'épreuve de compréhension." : "Sous-titres masqués."}
                </span>
                {comprehension ? (
                  <Button size="sm" onClick={() => setShowAnyway(true)}>
                    Afficher quand même
                  </Button>
                ) : null}
              </div>
            )}
          </div>
        </div>
      </main>

      <p className="m-0 flex items-center justify-center gap-2 border-b border-line pb-4 text-[13px] text-ink-2">
        <Lock className="size-4" aria-hidden="true" />
        Pas de panneau de corrections ni d'aide en français pendant l'examen.
      </p>
      <footer className="flex justify-center gap-7 py-4" aria-label="Contrôles de l'examen">
        <RoundButton label={call.micMuted ? "Réactiver le micro" : "Couper le micro"} pressed={call.micMuted} onClick={call.toggleMute}>
          {call.micMuted ? <MicOff className="size-5" aria-hidden="true" /> : <Mic className="size-5" aria-hidden="true" />}
        </RoundButton>
        <RoundButton
          label="Sous-titres"
          pressed={subtitlesVisible}
          onClick={() => (comprehension ? setShowAnyway((v) => !v) : call.setSubtitles(!call.subtitles))}
        >
          {subtitlesVisible ? <Captions className="size-5" aria-hidden="true" /> : <CaptionsOff className="size-5" aria-hidden="true" />}
        </RoundButton>
        <RoundButton label="Quitter l'examen" danger onClick={onHangUp} disabled={status !== "live" && status !== "error"}>
          <Phone className="size-6 rotate-[135deg]" aria-hidden="true" />
        </RoundButton>
      </footer>
    </div>
  );
}

function RoundButton({
  label,
  pressed,
  danger,
  disabled,
  onClick,
  children,
}: {
  label: string;
  pressed?: boolean;
  danger?: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center gap-2">
      <button
        type="button"
        onClick={onClick}
        disabled={disabled}
        aria-pressed={pressed}
        aria-label={label}
        className={cn(
          "flex h-14 items-center justify-center rounded-full disabled:opacity-55",
          danger ? "w-[72px] bg-danger text-on-danger" : "w-14 bg-raised text-ink",
          pressed && !danger && "bg-line-strong",
        )}
      >
        {children}
      </button>
      <span className="text-[13px] text-ink-2" aria-hidden="true">
        {label}
      </span>
    </div>
  );
}

/** Feuillages discrets dans les coins de l'examen (motif végétal de la direction). */
function ExamLeaves() {
  const leaves = (
    <>
      <path fill="currentColor" d="M0 200C20 150 60 110 120 90 90 130 50 170 0 200Z" />
      <path fill="currentColor" d="M0 200C10 140 10 90 40 30c10 60 0 120-40 170Z" />
      <path fill="currentColor" d="M0 200c40-20 100-30 170-10-60 10-110 10-170 10Z" />
    </>
  );
  return (
    <>
      <svg aria-hidden="true" viewBox="0 0 200 200" className="pointer-events-none absolute bottom-0 left-0 size-56 text-success-soft max-md:hidden">
        {leaves}
      </svg>
      <svg
        aria-hidden="true"
        viewBox="0 0 200 200"
        className="pointer-events-none absolute right-0 bottom-0 size-56 -scale-x-100 text-success-soft max-md:hidden"
      >
        {leaves}
      </svg>
    </>
  );
}
