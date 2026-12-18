// Simulateur d'appel : rejoue un scénario en LiveEvent (états, sous-titres mot à mot,
// corrections, latence, épreuves d'examen) avec des minuteurs, sans serveur vocal.
import type { ClientEvent, LiveEvent } from "@/api/types";
import { HELP_TEXT, type ScriptStep } from "./scripts";

export interface SimulatorTiming {
  teacherWordMs: number;
  userWordMs: number;
  thinkingMs: number;
  gapMs: number;
}

export const DEFAULT_TIMING: SimulatorTiming = { teacherWordMs: 300, userWordMs: 380, thinkingMs: 900, gapMs: 700 };

interface Timed {
  delay: number;
  event: LiveEvent | null; // null : simple pause
}

/** Déroule un scénario en événements temporisés (fonction pure, testable). */
export function expandScript(steps: ScriptStep[], sessionId: string, timing: SimulatorTiming, startTurn = 0): Timed[] {
  const out: Timed[] = [];
  let turn = startTurn;
  let lastUserTurn = -1;
  for (const step of steps) {
    switch (step.kind) {
      case "teacher": {
        out.push({ delay: timing.gapMs, event: { type: "state", value: "thinking" } });
        out.push({ delay: timing.thinkingMs, event: { type: "latency", ms: step.latencyMs ?? 200 } });
        out.push({ delay: 0, event: { type: "state", value: "speaking" } });
        const words = step.text.split(" ");
        words.forEach((_, i) => {
          const text = words.slice(0, i + 1).join(" ");
          const final = i === words.length - 1;
          out.push({ delay: timing.teacherWordMs, event: { type: "transcript", speaker: "teacher", text, final, turnIndex: turn } });
        });
        out.push({ delay: timing.teacherWordMs, event: { type: "state", value: "listening" } });
        turn += 1;
        break;
      }
      case "user": {
        const words = step.text.split(" ");
        out.push({ delay: timing.gapMs, event: null });
        words.forEach((_, i) => {
          const text = words.slice(0, i + 1).join(" ");
          out.push({ delay: timing.userWordMs, event: { type: "transcript", speaker: "user", text, final: false, turnIndex: turn } });
          if (step.pauseAfterWord === i + 1) {
            out.push({ delay: 500, event: { type: "state", value: "waiting_patiently" } });
            out.push({ delay: step.pauseMs ?? 2000, event: { type: "state", value: "listening" } });
          }
        });
        out.push({ delay: timing.userWordMs, event: { type: "transcript", speaker: "user", text: step.text, final: true, turnIndex: turn } });
        lastUserTurn = turn;
        turn += 1;
        break;
      }
      case "correction":
        out.push({ delay: step.delayMs ?? 200, event: { type: "correction", error: { ...step.error, turnIndex: lastUserTurn } } });
        break;
      case "section":
        out.push({ delay: 0, event: { type: "exam_section", section: step.section, remainingSec: step.remainingSec } });
        break;
      case "wait":
        out.push({ delay: step.ms, event: null });
        break;
      case "end":
        out.push({ delay: 0, event: { type: "call_ended", sessionId, reportReady: true } });
        break;
    }
  }
  return out;
}

export class CallSimulator {
  private queue: Timed[] = [];
  private timer: ReturnType<typeof setTimeout> | null = null;
  private maxTurn = -1;
  private running = false;

  constructor(
    private readonly script: ScriptStep[],
    private readonly sessionId: string,
    private readonly onEvent: (event: LiveEvent) => void,
    private readonly timing: SimulatorTiming = DEFAULT_TIMING,
  ) {}

  start(): void {
    this.queue = expandScript(this.script, this.sessionId, this.timing);
    this.running = true;
    this.onEvent({ type: "state", value: "listening" });
    this.pump();
  }

  private pump(): void {
    if (!this.running) return;
    const step = this.queue.shift();
    if (!step) {
      this.timer = null;
      return;
    }
    this.timer = setTimeout(() => {
      this.timer = null;
      if (!this.running) return;
      if (step.event?.type === "transcript") this.maxTurn = Math.max(this.maxTurn, step.event.turnIndex);
      if (step.event) this.onEvent(step.event);
      if (step.event?.type === "call_ended") {
        this.running = false;
        return;
      }
      this.pump();
    }, step.delay);
  }

  /** Événements de l'interface : l'aide insère une réplique en tête de file, raccrocher termine. */
  send(event: ClientEvent): void {
    if (!this.running) return;
    if (event.type === "help_request") {
      // L'aide passe après la réplique en cours : au prochain début de tour.
      const at = this.queue.findIndex((t) => t.event === null || t.event.type === "exam_section" || (t.event.type === "state" && t.event.value === "thinking"));
      const insertAt = at < 0 ? this.queue.length : at;
      const rest = this.queue.slice(insertAt);
      const firstRest = rest.find((t) => t.event?.type === "transcript")?.event;
      const helpTurn = firstRest?.type === "transcript" ? firstRest.turnIndex : this.maxTurn + 1;
      const help = expandScript([{ kind: "teacher", text: HELP_TEXT, latencyMs: 160 }], this.sessionId, this.timing, helpTurn);
      // Les répliques prévues après l'aide sont décalées d'un rang pour rester après elle.
      for (const t of rest) {
        if (t.event?.type === "transcript") t.event = { ...t.event, turnIndex: t.event.turnIndex + 1 };
        if (t.event?.type === "correction") t.event = { ...t.event, error: { ...t.event.error, turnIndex: t.event.error.turnIndex + 1 } };
      }
      this.queue.splice(insertAt, 0, ...help);
      if (!this.timer) this.pump();
    } else if (event.type === "hang_up") {
      this.stop();
      this.onEvent({ type: "call_ended", sessionId: this.sessionId, reportReady: true });
    }
  }

  stop(): void {
    this.running = false;
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    this.queue = [];
  }
}
