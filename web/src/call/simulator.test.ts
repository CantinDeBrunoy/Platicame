import { describe, expect, it, vi } from "vitest";
import type { LiveEvent } from "@/api/types";
import { callReducer, initialCallView, lastLines } from "./reducer";
import type { ScriptStep } from "./scripts";
import { HELP_TEXT } from "./scripts";
import { CallSimulator, expandScript } from "./simulator";

const FAST = { teacherWordMs: 10, userWordMs: 10, thinkingMs: 20, gapMs: 10 };

const SCRIPT: ScriptStep[] = [
  { kind: "teacher", text: "Hola Camille", latencyMs: 180 },
  { kind: "user", text: "Soy cansada hoy", pauseAfterWord: 1, pauseMs: 100 },
  {
    kind: "correction",
    error: { id: "c1", original: "Soy cansada", correction: "Estoy cansada", explanationFr: "État passager : estar.", category: "ser_estar", severity: 2 },
  },
  { kind: "teacher", text: "Ay, descansa" },
  { kind: "end" },
];

describe("expandScript", () => {
  const events = expandScript(SCRIPT, "sim-1", FAST)
    .map((t) => t.event)
    .filter((e): e is LiveEvent => e !== null);

  it("fait passer Profe par réfléchit → parle → écoute", () => {
    const states = events.filter((e) => e.type === "state").map((e) => (e.type === "state" ? e.value : ""));
    expect(states.slice(0, 3)).toEqual(["thinking", "speaking", "listening"]);
    expect(states).toContain("waiting_patiently");
  });

  it("envoie les sous-titres mot à mot, puis la phrase finale", () => {
    const teacher = events.filter((e) => e.type === "transcript" && e.speaker === "teacher" && e.turnIndex === 0);
    expect(teacher.map((e) => (e.type === "transcript" ? e.text : ""))).toEqual(["Hola", "Hola Camille"]);
    expect(teacher.at(-1)).toMatchObject({ final: true });
  });

  it("rattache la correction au dernier tour de l'apprenant", () => {
    const correction = events.find((e) => e.type === "correction");
    expect(correction).toMatchObject({ error: { id: "c1", turnIndex: 1 } });
  });

  it("termine par call_ended avec un bilan prêt", () => {
    expect(events.at(-1)).toEqual({ type: "call_ended", sessionId: "sim-1", reportReady: true });
  });
});

describe("CallSimulator", () => {
  it("rejoue le scénario dans le temps", () => {
    vi.useFakeTimers();
    const got: LiveEvent[] = [];
    const sim = new CallSimulator(SCRIPT, "sim-1", (e) => got.push(e), FAST);
    sim.start();
    expect(got).toEqual([{ type: "state", value: "listening" }]);
    vi.advanceTimersByTime(10_000);
    expect(got.at(-1)).toMatchObject({ type: "call_ended" });
    expect(got.some((e) => e.type === "latency" && e.ms === 180)).toBe(true);
  });

  it("insère l'aide en français au prochain tour et décale la suite", () => {
    vi.useFakeTimers();
    const got: LiveEvent[] = [];
    const sim = new CallSimulator(SCRIPT, "sim-1", (e) => got.push(e), FAST);
    sim.start();
    vi.advanceTimersByTime(45); // Profe est en train de parler (tour 0)
    sim.send({ type: "help_request" });
    vi.advanceTimersByTime(10_000);
    const finals = got.filter((e) => e.type === "transcript" && e.final);
    const help = finals.find((e) => e.type === "transcript" && e.text === HELP_TEXT);
    expect(help).toMatchObject({ speaker: "teacher", turnIndex: 1 });
    expect(finals.find((e) => e.type === "transcript" && e.text === "Soy cansada hoy")).toMatchObject({ turnIndex: 2 });
    expect(got.find((e) => e.type === "correction")).toMatchObject({ error: { turnIndex: 2 } });
  });

  it("raccroche à la demande", () => {
    vi.useFakeTimers();
    const got: LiveEvent[] = [];
    const sim = new CallSimulator(SCRIPT, "sim-1", (e) => got.push(e), FAST);
    sim.start();
    sim.send({ type: "hang_up" });
    expect(got.at(-1)).toEqual({ type: "call_ended", sessionId: "sim-1", reportReady: true });
    const count = got.length;
    vi.advanceTimersByTime(10_000);
    expect(got).toHaveLength(count);
  });
});

describe("callReducer", () => {
  it("remplace le sous-titre provisoire d'un même tour", () => {
    let view = initialCallView;
    view = callReducer(view, { type: "event", now: 1, event: { type: "transcript", speaker: "teacher", text: "Hola", final: false, turnIndex: 0 } });
    view = callReducer(view, { type: "event", now: 2, event: { type: "transcript", speaker: "teacher", text: "Hola Camille", final: true, turnIndex: 0 } });
    view = callReducer(view, { type: "event", now: 3, event: { type: "transcript", speaker: "user", text: "Hola", final: false, turnIndex: 1 } });
    expect(view.transcripts).toHaveLength(2);
    const { teacher, user } = lastLines(view.transcripts);
    expect(teacher).toMatchObject({ text: "Hola Camille", final: true });
    expect(user).toMatchObject({ text: "Hola", final: false });
  });

  it("garde l'état, la latence, l'épreuve et la fin d'appel", () => {
    let view = initialCallView;
    view = callReducer(view, { type: "event", now: 1, event: { type: "state", value: "speaking" } });
    view = callReducer(view, { type: "event", now: 1, event: { type: "latency", ms: 210 } });
    view = callReducer(view, { type: "event", now: 1, event: { type: "exam_section", section: "charla", remainingSec: 240 } });
    view = callReducer(view, { type: "event", now: 5, event: { type: "exam_section", section: "comprension", remainingSec: 240 } });
    view = callReducer(view, { type: "event", now: 9, event: { type: "call_ended", sessionId: "s", reportReady: true } });
    expect(view).toMatchObject({ state: "speaking", latency: 210, completedSections: ["charla"], examSection: { section: "comprension" } });
    expect(view.ended).toMatchObject({ reportReady: true });
    expect(callReducer(view, { type: "reset" })).toEqual(initialCallView);
  });
});
