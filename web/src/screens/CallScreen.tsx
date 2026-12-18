import { AudioLines, CircleHelp, Captions, Clock, MicOff, PanelRight, Phone } from "lucide-react";
import { CallError } from "@/call/ui/CallError";
import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { CallMode } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { lastLines } from "@/call/reducer";
import { Bubble } from "@/call/ui/Captions";
import { CorrectionCard } from "@/call/ui/CorrectionCard";
import { useCall, type CallRequest } from "@/call/useCall";
import { ago, clock } from "@/lib/format";
import { MODE_LABEL, STATE_LABEL } from "@/lib/labels";
import { cn } from "@/lib/cn";
import { Wordmark } from "@/layout/Wordmark";
import { ProfeScene } from "@/ui/Profe";

const MODES: CallMode[] = ["free", "roleplay", "debate", "review"];

/** Lit le mode et les paramètres de l'appel dans l'URL (/appel?mode=roleplay&scenario=…). */
function useCallRequest(): CallRequest {
  const [params] = useSearchParams();
  const raw = params.get("mode");
  const mode: CallMode = MODES.includes(raw as CallMode) ? (raw as CallMode) : "free";
  const reviews = params.get("reviews");
  return {
    kind: "call",
    mode,
    scenarioId: params.get("scenario") ?? undefined,
    skillId: params.get("skill") ?? undefined,
    reviewIds: reviews ? reviews.split(",") : undefined,
  };
}

/** Écran d'appel (maquette 01) : plein écran, sans navigation. */
export function CallScreen() {
  const request = useCallRequest();
  const navigate = useNavigate();
  const { data: profile, error: profileError } = useProfile();
  const settings = useApi(() => api.getSettings(), []);
  const scenarios = useApi(() => (request.kind === "call" && request.scenarioId ? api.getScenarios() : Promise.resolve([])), []);
  const [showCorrections, setShowCorrections] = useState(true);

  const call = useCall({
    request,
    learner: profile ? { name: profile.name, level: profile.globalLevel } : null,
    inputDeviceId: settings.data?.inputDeviceId,
    outputDeviceId: settings.data?.outputDeviceId,
  });
  const { start, status, sessionId, source, endReason } = call;
  const goHome = () => navigate("/");
  // Après un échec de démarrage, il n'y a pas d'appel à raccrocher : raccrocher ramène à l'accueil.
  const onHangUp = status === "error" ? goHome : call.hangUp;

  // L'appel démarre dès que le profil et les réglages sont là (le clic sur « Appeler Profe »
  // a précédé l'ouverture de l'écran).
  const ready = (profile !== null || profileError !== null) && (settings.data !== null || settings.error !== null);
  useEffect(() => {
    if (ready) void start();
  }, [ready, start]);

  useEffect(() => {
    if (status === "ended" && sessionId) {
      navigate("/appel/fin", { replace: true, state: { sessionId, simulated: source === "simulator", kind: "call", reason: endReason } });
    }
  }, [status, sessionId, source, endReason, navigate]);

  const { teacher, user } = lastLines(call.transcripts);
  const bubbles = [teacher, user].filter((b) => b !== undefined).sort((a, b) => a.turnIndex - b.turnIndex);
  const errors = useMemo(() => call.corrections.map((c) => c.error), [call.corrections]);
  const lineOf = (turnIndex: number) => call.transcripts.find((t) => t.turnIndex === turnIndex)?.text;
  const scenario = scenarios.data?.find((s) => request.kind === "call" && s.id === request.scenarioId);
  const subtitle = [
    request.kind === "call" ? MODE_LABEL[request.mode] : "Examen",
    scenario ? `${scenario.character.name}, ${scenario.city}` : null,
    profile ? `niveau visé ${profile.globalLevel}` : null,
  ]
    .filter(Boolean)
    .join(" · ");
  const showLatency = settings.data?.showLatency ?? true;
  const connecting = status === "idle" || status === "connecting";

  return (
    <div className="pc" data-state={call.state}>
      <header className="flex items-center gap-3.5 px-7 py-4 max-md:gap-2.5 max-md:px-3.5 max-md:py-2.5">
        <Wordmark className="text-[28px] max-md:hidden" />
        <span className="mx-3 h-11 w-px bg-line max-md:hidden" aria-hidden="true" />
        <div className="mr-auto flex min-w-0 flex-col">
          <h1 className="flex items-center gap-2.5 text-[24px] leading-tight max-md:text-[19px]">
            <span className="size-2.5 flex-none rounded-full bg-accent" aria-hidden="true" />
            {scenario ? `Appel avec ${scenario.character.name}` : "Appel avec Profe"}
          </h1>
          <span className="truncate pl-5 text-[14px] font-medium text-ink-2 max-md:hidden">{subtitle}</span>
        </div>
        {showLatency && call.latency !== null ? (
          <span className="inline-flex items-center gap-1.5 text-[12.5px] font-semibold text-ink-3 max-md:hidden" title="Latence de la dernière réponse">
            <span className="size-2 rounded-full bg-success" aria-hidden="true" />
            <span className="num">{Math.round(call.latency)} ms</span>
          </span>
        ) : null}
        {call.notice ? (
          <span
            className="pill !h-8 !border-0 !bg-highlight-soft !text-[13px] whitespace-nowrap text-ink-2 max-md:!h-3 max-md:!w-3 max-md:!min-w-0 max-md:!p-0 max-md:!bg-highlight"
            title={call.notice}
            role="status"
          >
            <span className="sr-only">{call.notice}</span>
            <span aria-hidden="true" className="max-md:hidden">
              Appel simulé
            </span>
          </span>
        ) : null}
        <span className="pill !h-11 !px-4 !text-[17px] max-md:!h-9 max-md:!text-[15px]" aria-label="Durée de l'appel">
          <Clock className="size-[18px]" aria-hidden="true" />
          <span className="num">{clock(call.elapsedSec)}</span>
        </span>
      </header>

      {call.error ? (
        <CallError className="mx-6 mb-2" title="Impossible de démarrer l'appel" message={call.error} onRetry={() => void start()} onHome={goHome} />
      ) : null}

      <div className="flex min-h-0 flex-1 gap-5 px-6 pb-4 max-md:flex-col max-md:gap-2.5 max-md:px-2.5 max-md:pb-2">
        <section className="relative min-w-0 flex-1 md:min-h-[560px] max-md:flex max-md:flex-col max-md:gap-2.5" aria-label="Profe en appel">
          <div className="art max-md:!relative max-md:h-[var(--profe-art-h-mobile)] max-md:!rounded-[26px]">
            <ProfeScene />
          </div>
          <span className="st-chip max-md:!top-[calc(var(--profe-art-h-mobile)_-_40px)] max-md:!left-3 max-md:!h-8 max-md:!px-3 max-md:!text-[13px]" role="status">
            {call.state === "speaking" ? (
              <AudioLines className="size-5 text-success-line" aria-hidden="true" />
            ) : (
              <span className="st-dot" aria-hidden="true" />
            )}
            {connecting ? "Connexion…" : STATE_LABEL[call.state]}
          </span>
          <div className="flex flex-col items-start gap-2.5 md:absolute md:right-6 md:bottom-[22px] md:left-6 max-md:gap-2" aria-live="polite">
            {call.subtitles ? (
              bubbles.map((b) => <Bubble key={b.turnIndex} entry={b} errors={errors} className="max-md:max-w-full max-md:self-stretch" />)
            ) : (
              <p className="bub !text-base !font-semibold text-ink-2">Sous-titres masqués</p>
            )}
            {call.state === "waiting_patiently" ? <p className="patience">Pas de pression : Profe attend que tu finisses ta phrase.</p> : null}
          </div>
        </section>

        {showCorrections ? (
          <aside
            className="flex w-[400px] flex-none flex-col gap-3 rounded-scene border border-line bg-surface p-5 shadow-key max-md:w-auto max-md:border-0 max-md:bg-transparent max-md:p-0 max-md:shadow-none"
            aria-label="Corrections"
          >
            <div className="flex items-center gap-3 pb-1 max-md:hidden">
              <h2 className="text-[30px]">Corrections</h2>
              <span className="count !h-9 !min-w-9 !text-base !font-extrabold">{call.corrections.length}</span>
            </div>
            {call.corrections.length === 0 ? (
              <p className="text-[14px] font-medium text-ink-3 max-md:hidden">Les corrections de Profe arriveront ici, sans t'interrompre.</p>
            ) : null}
            <div className="flex min-h-0 flex-col gap-3 overflow-y-auto pb-1 md:max-h-[calc(100vh-300px)]">
              {call.corrections.map((c, i) => (
                <CorrectionCard
                  key={c.error.id}
                  error={c.error}
                  context={lineOf(c.error.turnIndex)}
                  when={ago(c.receivedAt, call.now)}
                  isNew={i === 0}
                  className={cn(i > 0 && "max-md:hidden")}
                />
              ))}
            </div>
            <p className="mt-auto px-1 text-[13.5px] font-medium text-ink-3 max-md:hidden">
              Profe reformule à l'oral sans t'interrompre ; tout est repris dans le bilan.
            </p>
          </aside>
        ) : null}
      </div>

      <footer className="flex items-stretch gap-5 px-6 pt-1 pb-6 max-md:gap-2 max-md:px-2.5 max-md:pb-4" aria-label="Contrôles de l'appel">
        <div className="ctl min-w-0 flex-1">
          <button
            className="kb kb-bar mic-key"
            type="button"
            aria-label={call.micMuted ? "Réactiver le micro" : "Couper le micro"}
            aria-pressed={call.micMuted}
            onClick={call.toggleMute}
          >
            {call.micMuted ? <MicOff className="size-6" aria-hidden="true" /> : <AudioLines className="size-6 text-success" aria-hidden="true" />}
            <span aria-hidden="true" className={cn("max-md:hidden", !call.micMuted && "text-success")}>
              {call.micMuted ? "Micro coupé" : "Micro ouvert"}
            </span>
            <span aria-hidden="true" className={cn("md:hidden", !call.micMuted && "text-success")}>
              {call.micMuted ? "Coupé" : "Micro"}
            </span>
          </button>
          <button className="kb kb-bar" type="button" onClick={call.askHelp} disabled={status !== "live"}>
            <CircleHelp className="size-6" aria-hidden="true" />
            <span className="max-md:hidden">Aide en français</span>
            <span className="md:hidden">Aide</span>
          </button>
          <button className="kb kb-bar" type="button" aria-pressed={call.subtitles} onClick={() => call.setSubtitles(!call.subtitles)}>
            <Captions className="size-6" aria-hidden="true" />
            <span className="max-md:hidden">Sous-titres</span>
            <span className="md:hidden">Texte</span>
          </button>
          <button className="kb kb-bar" type="button" aria-pressed={showCorrections} onClick={() => setShowCorrections((v) => !v)}>
            <PanelRight className="size-6" aria-hidden="true" />
            <span className="max-md:hidden">Corrections</span>
            <span className="md:hidden">Fautes</span>
          </button>
        </div>
        <button className="kb kb-hang kb-bar w-[400px] flex-none max-md:w-[76px]" type="button" onClick={onHangUp} disabled={connecting}>
          <Phone className="size-7 rotate-[135deg] max-md:size-5" aria-hidden="true" />
          <span className="max-md:hidden">Raccrocher</span>
          <span className="md:hidden">Fin</span>
        </button>
      </footer>
    </div>
  );
}
