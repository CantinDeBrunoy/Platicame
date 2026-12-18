import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ScriptStep } from "./scripts";
import { useCall, type UseCallOptions } from "./useCall";

const FAST = { teacherWordMs: 10, userWordMs: 10, thinkingMs: 20, gapMs: 10 };

const SCRIPT: ScriptStep[] = [
  { kind: "teacher", text: "Hola Camille, ¿cómo estás?", latencyMs: 190 },
  { kind: "user", text: "Soy cansada hoy" },
  {
    kind: "correction",
    error: { id: "c1", original: "Soy cansada", correction: "Estoy cansada", explanationFr: "État passager : estar.", category: "ser_estar", severity: 2 },
  },
  { kind: "teacher", text: "Ay, descansa un poco", latencyMs: 175 },
  { kind: "wait", ms: 60_000 },
  { kind: "end" },
];

function setup(extra: Partial<UseCallOptions> = {}) {
  vi.stubEnv("VITE_USE_MOCKS", "true");
  vi.useFakeTimers();
  return renderHook(() => useCall({ request: { kind: "call", mode: "free" }, forceSimulator: true, script: SCRIPT, timing: FAST, ...extra }));
}

async function advance(ms: number) {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
  });
}

describe("useCall avec le simulateur", () => {
  it("démarre un appel simulé et reçoit sous-titres, latence et corrections", async () => {
    const { result } = setup();
    expect(result.current.status).toBe("idle");
    await act(() => result.current.start());
    expect(result.current.status).toBe("live");
    expect(result.current.source).toBe("simulator");
    expect(result.current.sessionId).toMatch(/^sim-call-/);
    expect(result.current.notice).toBeNull();

    await advance(1_000);
    expect(result.current.latency).toBe(175);
    expect(result.current.transcripts.map((t) => t.text)).toEqual(["Hola Camille, ¿cómo estás?", "Soy cansada hoy", "Ay, descansa un poco"]);
    expect(result.current.corrections).toHaveLength(1);
    expect(result.current.corrections[0].error).toMatchObject({ correction: "Estoy cansada", turnIndex: 1 });
    expect(result.current.state).toBe("listening");
  });

  it("compte le temps écoulé", async () => {
    const { result } = setup();
    await act(() => result.current.start());
    await advance(5_000);
    expect(result.current.elapsedSec).toBeGreaterThanOrEqual(4);
  });

  it("insère l'aide en français quand on la demande", async () => {
    const { result } = setup();
    await act(() => result.current.start());
    await advance(50);
    act(() => result.current.askHelp());
    await advance(2_000);
    expect(result.current.transcripts.some((t) => t.speaker === "teacher" && t.text.startsWith("Te ayudo en francés"))).toBe(true);
  });

  it("raccroche : l'appel se termine et le bilan est prêt", async () => {
    const { result } = setup();
    await act(() => result.current.start());
    await advance(200);
    act(() => result.current.hangUp());
    expect(result.current.status).toBe("ended");
    expect(result.current.reportReady).toBe(true);
  });

  it("se termine seul à la fin du scénario", async () => {
    const { result } = setup();
    await act(() => result.current.start());
    await advance(70_000);
    expect(result.current.status).toBe("ended");
  });

  it("coupe le micro et masque les sous-titres", async () => {
    const { result } = setup();
    await act(() => result.current.start());
    act(() => result.current.toggleMute());
    act(() => result.current.setSubtitles(false));
    expect(result.current.micMuted).toBe(true);
    expect(result.current.subtitles).toBe(false);
  });

  it("bascule sur le simulateur, avec un avertissement, quand la voix est indisponible", async () => {
    const { result } = setup({ forceSimulator: false });
    await act(() => result.current.start());
    expect(result.current.source).toBe("simulator");
    expect(result.current.notice).toMatch(/Voix indisponible/);
  });

  it("suit les épreuves d'un examen simulé", async () => {
    const exam: ScriptStep[] = [
      { kind: "section", section: "charla", remainingSec: 240 },
      { kind: "teacher", text: "Preséntate" },
      { kind: "section", section: "comprension", remainingSec: 240 },
      { kind: "wait", ms: 10_000 },
      { kind: "end" },
    ];
    const { result } = setup({ request: { kind: "exam", examType: "placement" }, script: exam });
    await act(() => result.current.start());
    expect(result.current.sessionId).toMatch(/^sim-exam-/);
    await advance(500);
    expect(result.current.examSection).toBe("comprension");
    expect(result.current.completedSections).toEqual(["charla"]);
    expect(result.current.examRemainingSec).toBeLessThanOrEqual(240);
  });
});
