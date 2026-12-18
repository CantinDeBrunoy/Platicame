import { CircleHelp, Captions, Clock, PanelRight, Mic, MicOff, Phone, X } from "lucide-react";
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
  const { start, status, sessionId, source } = call;

  // L'appel démarre dès que le profil et les réglages sont là (le clic sur « Appeler Profe »
  // a précédé l'ouverture de l'écran).
  const ready = (profile !== null || profileError !== null) && (settings.data !== null || settings.error !== null);
  useEffect(() => {
    if (ready) void start();
  }, [ready, start]);

  useEffect(() => {
    if (status === "ended" && sessionId) {
      navigate("/appel/fin", { replace: true, state: { sessionId, simulated: source === "simulator", kind: "call" } });
    }
  }, [status, sessionId, source, navigate]);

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
      <header className="flex items-center gap-3.5 px-6 py-3.5 max-md:gap-2.5 max-md:px-3.5 max-md:py-2.5">
        <button className="kb kb-icon" type="button" aria-label="Quitter l'appel" onClick={call.hangUp} disabled={connecting}>
          <X className="size-5" aria-hidden="true" />
        </button>
        <div className="mr-auto flex min-w-0 flex-col">
          <h1 className="text-[19px] leading-tight max-md:text-[17px]">{scenario ? `Appel avec ${scenario.character.name}` : "Appel avec Profe"}</h1>
          <span className="truncate text-[13.5px] font-bold text-ink-2 max-md:hidden">{subtitle}</span>
        </div>
        {showLatency && call.latency !== null ? (
          <span className="inline-flex items-center gap-1.5 text-[12.5px] font-bold text-ink-3 max-md:hidden" title="Latence de la dernière réponse">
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
        <span className="pill" aria-label="Durée de l'appel">
          <Clock className="size-4" aria-hidden="true" />
          <span className="num">{clock(call.elapsedSec)}</span>
        </span>
      </header>

      {call.error ? (
        <p className="mx-6 mb-2 rounded-xl bg-mark-bg px-4 py-2 text-sm font-bold text-mark-ink" role="alert">
          Impossible de démarrer l'appel : {call.error}
        </p>
      ) : null}

      <div className="flex min-h-0 flex-1 gap-5 px-6 pb-4 max-md:flex-col max-md:gap-2.5 max-md:px-2.5 max-md:pb-2">
        <section className="relative min-w-0 flex-1 md:min-h-[560px] max-md:flex max-md:flex-col max-md:gap-2.5" aria-label="Profe en appel">
          <div className="art max-md:!relative max-md:h-[330px] max-md:!rounded-[26px]">
            <ProfeScene />
          </div>
          <span className="st-chip max-md:!top-3.5 max-md:!left-3.5" role="status">
            <span className="st-dot" aria-hidden="true" />
            {connecting ? "Connexion…" : STATE_LABEL[call.state]}
          </span>
          <div className="flex flex-col items-start gap-2.5 md:absolute md:right-6 md:bottom-[22px] md:left-6 max-md:gap-2" aria-live="polite">
            {call.subtitles ? (
              bubbles.map((b) => <Bubble key={b.turnIndex} entry={b} errors={errors} className="max-md:max-w-full max-md:self-stretch" />)
            ) : (
              <p className="bub !text-base !font-bold text-ink-2">Sous-titres masqués</p>
            )}
            {call.state === "waiting_patiently" ? <p className="patience">Pas de pression : Profe attend que tu finisses ta phrase.</p> : null}
          </div>
        </section>

        {showCorrections ? (
          <aside className="flex w-[360px] flex-none flex-col gap-3 max-md:w-auto" aria-label="Corrections">
            <div className="flex items-center gap-2.5 max-md:hidden">
              <h2 className="text-xl">Corrections</h2>
              <span className="count !h-7 !min-w-7 !text-sm !font-black">{call.corrections.length}</span>
            </div>
            {call.corrections.length === 0 ? (
              <p className="text-[13.5px] font-bold text-ink-3 max-md:hidden">Les corrections de Profe arriveront ici, sans t'interrompre.</p>
            ) : null}
            <div className="flex min-h-0 flex-col gap-3 overflow-y-auto pb-1 md:max-h-[calc(100vh-230px)]">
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
            <p className="px-1 text-[13.5px] font-bold text-ink-3 max-md:hidden">
              Profe reformule à l'oral sans t'interrompre ; tout est repris dans le bilan.
            </p>
          </aside>
        ) : null}
      </div>

      <footer className="flex items-center justify-center gap-3.5 px-6 pt-2.5 pb-6 max-md:gap-2 max-md:px-2.5 max-md:pb-4" aria-label="Contrôles de l'appel">
        <div className="flex gap-3 max-md:min-w-0 max-md:flex-1 max-md:gap-2">
          <button className="kb kb-bar" type="button" onClick={call.askHelp} disabled={status !== "live"}>
            <CircleHelp className="size-5" aria-hidden="true" />
            <span className="max-md:hidden">Aide en français</span>
            <span className="md:hidden">Aide</span>
          </button>
          <button className="kb kb-bar" type="button" aria-pressed={call.subtitles} onClick={() => call.setSubtitles(!call.subtitles)}>
            <Captions className="size-5" aria-hidden="true" />
            <span className="max-md:hidden">Sous-titres</span>
            <span className="md:hidden">Texte</span>
          </button>
        </div>
        <button
          className="mic"
          type="button"
          aria-label={call.micMuted ? "Réactiver le micro" : "Couper le micro"}
          aria-pressed={call.micMuted}
          onClick={call.toggleMute}
        >
          <span className="lvl" aria-hidden="true" />
          {call.micMuted ? <MicOff className="size-[30px]" aria-hidden="true" /> : <Mic className="size-[30px]" aria-hidden="true" />}
        </button>
        <div className="flex gap-3 max-md:min-w-0 max-md:flex-1 max-md:gap-2">
          <button className="kb kb-bar" type="button" aria-pressed={showCorrections} onClick={() => setShowCorrections((v) => !v)}>
            <PanelRight className="size-5" aria-hidden="true" />
            <span className="max-md:hidden">Corrections</span>
            <span className="md:hidden">Fautes</span>
          </button>
          <button className="kb kb-hang kb-bar" type="button" onClick={call.hangUp} disabled={connecting}>
            <Phone className="size-5 rotate-[135deg]" aria-hidden="true" />
            <span className="max-md:hidden">Raccrocher</span>
            <span className="md:hidden">Fin</span>
          </button>
        </div>
      </footer>
    </div>
  );
}
