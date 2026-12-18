// Hook d'appel : encapsule la connexion vocale (WebRTC + RTVI vers POST /api/offer) et, si
// la voix n'est pas disponible, le simulateur scripté. Expose l'état de Profe, les
// sous-titres, les corrections, l'épreuve d'examen, la latence et les commandes.
import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { api } from "@/api/client";
import { mockApi } from "@/api/mocks";
import type { CallMode, ClientEvent, ExamSectionId, ExamType, LiveEvent, SubLevel } from "@/api/types";
import { callReducer, initialCallView, type ReceivedCorrection, type TranscriptEntry } from "./reducer";
import { CONNECTION_LOST, RtviClosedError, RtviConnection, openMicrophone } from "./rtvi";
import { CALL_SCRIPT, EXAM_SCRIPT, type ScriptStep } from "./scripts";
import { CallSimulator, DEFAULT_TIMING, type SimulatorTiming } from "./simulator";

export type CallStatus = "idle" | "connecting" | "live" | "ended" | "error";
export type CallSource = "voice" | "simulator";

export type CallRequest = { kind: "call"; mode: CallMode; scenarioId?: string; skillId?: string; reviewIds?: string[] } | { kind: "exam"; examType: ExamType };

export interface UseCallOptions {
  request: CallRequest;
  learner?: { name: string; level: SubLevel } | null;
  inputDeviceId?: string | null;
  outputDeviceId?: string | null;
  /** Toujours utiliser le simulateur (tests, démonstration). */
  forceSimulator?: boolean;
  script?: ScriptStep[];
  timing?: SimulatorTiming;
}

export interface UseCall {
  status: CallStatus;
  source: CallSource | null;
  notice: string | null;
  /** Raison d'une fin d'appel subie (coupure), à montrer sur l'écran de fin. */
  endReason: string | null;
  error: string | null;
  sessionId: string | null;
  state: (typeof initialCallView)["state"];
  transcripts: TranscriptEntry[];
  corrections: ReceivedCorrection[];
  examSection: ExamSectionId | null;
  examRemainingSec: number | null;
  completedSections: ExamSectionId[];
  latency: number | null;
  elapsedSec: number;
  /** Horloge locale (ms), rafraîchie chaque seconde pendant l'appel. */
  now: number;
  reportReady: boolean;
  micMuted: boolean;
  subtitles: boolean;
  start: () => Promise<void>;
  hangUp: () => void;
  askHelp: () => void;
  toggleMute: () => void;
  setSubtitles: (value: boolean) => void;
}

const HANGUP_GRACE_MS = 1500;
export const CUT_OFF_NOTICE = "La communication a été coupée.";

function simulatedId(kind: CallRequest["kind"]): string {
  return `sim-${kind}-${Date.now().toString(36)}`;
}

function stopStream(stream: MediaStream): void {
  stream.getTracks().forEach((t) => t.stop());
}

export function useCall(opts: UseCallOptions): UseCall {
  const [view, dispatch] = useReducer(callReducer, initialCallView);
  const [status, setStatus] = useState<CallStatus>("idle");
  const [source, setSource] = useState<CallSource | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [endReason, setEndReason] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [micMuted, setMicMuted] = useState(false);
  const [subtitles, setSubtitlesState] = useState(true);

  const conn = useRef<RtviConnection | null>(null);
  const sim = useRef<CallSimulator | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);
  const hangupTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  // Génération courante : un démontage (ou le double montage du mode strict) l'incrémente,
  // et un démarrage encore en cours s'arrête s'il appartient à une génération périmée.
  const gen = useRef(0);
  const starting = useRef(false);
  const optsRef = useRef(opts);
  useEffect(() => {
    optsRef.current = opts;
  });

  const onEvent = useCallback((event: LiveEvent) => dispatch({ type: "event", event, now: Date.now() }), []);

  const send = useCallback((event: ClientEvent) => {
    if (conn.current) conn.current.sendClient(event);
    else sim.current?.send(event);
  }, []);

  const startSimulator = useCallback(
    (id: string) => {
      const o = optsRef.current;
      const script = o.script ?? (o.request.kind === "exam" ? EXAM_SCRIPT : CALL_SCRIPT);
      mockApi.registerSimulated(id, o.request.kind === "exam" ? "exam" : o.request.mode);
      const s = new CallSimulator(script, id, onEvent, o.timing ?? DEFAULT_TIMING);
      sim.current = s;
      setSessionId(id);
      setSource("simulator");
      setStatus("live");
      setStartedAt(Date.now());
      s.start();
    },
    [onEvent],
  );

  const startInner = useCallback(
    async (o: UseCallOptions, stale: () => boolean) => {
      const voice = !o.forceSimulator && (await api.voiceAvailable());
      if (stale()) return;
      if (!voice) {
        setNotice(o.forceSimulator ? null : "Voix indisponible : appel simulé pour la démonstration.");
        startSimulator(simulatedId(o.request.kind));
        return;
      }
      // Le micro d'abord : sans micro, aucune séance n'est créée côté serveur.
      let mic: MediaStream;
      try {
        mic = await openMicrophone(o.inputDeviceId);
      } catch (e) {
        if (stale()) return;
        const reason = e instanceof DOMException && e.name === "NotAllowedError" ? "micro refusé" : "micro indisponible";
        setNotice(`Voix indisponible (${reason}) : appel simulé pour la démonstration.`);
        startSimulator(simulatedId(o.request.kind));
        return;
      }
      if (stale()) {
        stopStream(mic);
        return;
      }
      let id: string;
      try {
        const started =
          o.request.kind === "exam"
            ? await api.startExam({ examType: o.request.examType })
            : await api.startCall({
                mode: o.request.mode,
                scenarioId: o.request.scenarioId ?? null,
                skillId: o.request.skillId ?? null,
                reviewIds: o.request.reviewIds ?? null,
              });
        id = started.sessionId;
      } catch (e) {
        stopStream(mic);
        if (stale()) return;
        setStatus("error");
        setError(e instanceof Error ? e.message : String(e));
        return;
      }
      if (stale()) {
        stopStream(mic);
        return;
      }
      let live = false;
      const c: RtviConnection = new RtviConnection({
        onEvent,
        onRemoteStream: (stream) => {
          const el = audio.current ?? new Audio();
          audio.current = el;
          el.autoplay = true;
          el.srcObject = stream;
          const sinkId = optsRef.current.outputDeviceId;
          const withSink = el as HTMLAudioElement & { setSinkId?: (id: string) => Promise<void> };
          if (sinkId && withSink.setSinkId) void withSink.setSinkId(sinkId).catch(() => undefined);
          void el.play().catch(() => undefined);
        },
        onClosed: (reason) => {
          if (conn.current !== c) return;
          conn.current = null;
          // Coupure subie en plein appel : fin d'appel avec un avis, puis écran de fin.
          if (reason === CONNECTION_LOST && live && !stale()) {
            setEndReason(CUT_OFF_NOTICE);
            dispatch({ type: "event", event: { type: "call_ended", sessionId: id, reportReady: false }, now: Date.now() });
          }
        },
      });
      conn.current = c;
      try {
        const requestData: Record<string, unknown> = {
          sessionId: id,
          // Le serveur vocal (T05) a un mode « skill » pour travailler une compétence du parcours.
          mode: o.request.kind === "exam" ? "exam" : o.request.skillId && o.request.mode === "free" ? "skill" : o.request.mode,
          ...(o.request.kind === "exam" ? { examType: o.request.examType } : {}),
          ...(o.learner ? { name: o.learner.name, level: o.learner.level } : {}),
        };
        await c.connect({ requestData, mic });
        if (stale()) {
          c.close("abandon");
          return;
        }
        live = true;
        setSessionId(id);
        setSource("voice");
        setStatus("live");
        setStartedAt(Date.now());
      } catch (e) {
        c.close("échec");
        if (conn.current === c) conn.current = null;
        if (stale()) return;
        // Une vraie séance existe déjà : pas de bascule sur le simulateur sous un autre id, on affiche l'erreur.
        const detail = e instanceof RtviClosedError ? "la communication a été coupée pendant l'ouverture" : e instanceof Error ? e.message : String(e);
        setStatus("error");
        setError(`connexion vocale impossible (${detail}).`);
      }
    },
    [onEvent, startSimulator],
  );

  const start = useCallback(async () => {
    const o = optsRef.current;
    if (conn.current || sim.current || starting.current) return;
    starting.current = true;
    const myGen = gen.current;
    const stale = () => gen.current !== myGen;
    dispatch({ type: "reset" });
    setError(null);
    setEndReason(null);
    setStatus("connecting");
    try {
      await startInner(o, stale);
    } finally {
      if (!stale()) starting.current = false;
    }
  }, [startInner]);

  const endLocally = useCallback(
    (reportReady: boolean) => dispatch({ type: "event", event: { type: "call_ended", sessionId: sessionId ?? "", reportReady }, now: Date.now() }),
    [sessionId],
  );

  const hangUp = useCallback(() => {
    if (sim.current) {
      sim.current.send({ type: "hang_up" });
      return;
    }
    const c = conn.current;
    if (!c) {
      if (sessionId) endLocally(source === "simulator");
      return;
    }
    c.sendClient({ type: "hang_up" });
    // Si le serveur ne confirme pas, on termine quand même (minuteur annulé si call_ended arrive ou au démontage).
    if (hangupTimer.current) clearTimeout(hangupTimer.current);
    hangupTimer.current = setTimeout(() => {
      hangupTimer.current = null;
      endLocally(false);
    }, HANGUP_GRACE_MS);
  }, [sessionId, source, endLocally]);

  const askHelp = useCallback(() => send({ type: "help_request" }), [send]);

  const toggleMute = useCallback(() => {
    setMicMuted((m) => {
      conn.current?.setMuted(!m);
      return !m;
    });
  }, []);

  const setSubtitles = useCallback(
    (value: boolean) => {
      setSubtitlesState(value);
      send({ type: "toggle_subtitles", value });
    },
    [send],
  );

  // Fin d'appel : on libère la connexion (le statut « ended » est dérivé de view.ended).
  const ended = view.ended !== null;
  useEffect(() => {
    if (!ended) return;
    if (hangupTimer.current) clearTimeout(hangupTimer.current);
    hangupTimer.current = null;
    sim.current?.stop();
    sim.current = null;
    conn.current?.close();
    conn.current = null;
  }, [ended]);
  const effectiveStatus: CallStatus = ended ? "ended" : status;

  // Horloge : une fois par seconde pendant l'appel.
  useEffect(() => {
    if (effectiveStatus !== "live") return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [effectiveStatus]);

  // Démontage : on raccroche proprement et on rend possible un nouveau démarrage.
  useEffect(
    () => () => {
      gen.current += 1;
      starting.current = false;
      if (hangupTimer.current) clearTimeout(hangupTimer.current);
      hangupTimer.current = null;
      sim.current?.stop();
      sim.current = null;
      conn.current?.close();
      conn.current = null;
      audio.current?.pause();
    },
    [],
  );

  const exam = view.examSection;
  const examRemainingSec = exam ? Math.max(0, exam.remainingSec - Math.floor(Math.max(0, now - exam.receivedAt) / 1000)) : null;

  return {
    status: effectiveStatus,
    source,
    notice,
    endReason,
    error,
    sessionId: sessionId ?? view.ended?.sessionId ?? null,
    state: view.state,
    transcripts: view.transcripts,
    corrections: view.corrections,
    examSection: exam?.section ?? null,
    examRemainingSec,
    completedSections: view.completedSections,
    latency: view.latency,
    elapsedSec: startedAt ? Math.max(0, Math.floor((now - startedAt) / 1000)) : 0,
    now,
    reportReady: view.ended?.reportReady ?? false,
    micMuted,
    subtitles,
    start,
    hangUp,
    askHelp,
    toggleMute,
    setSubtitles,
  };
}
