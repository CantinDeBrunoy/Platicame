// useCall avec la voix (connexion simulée) : coupure en plein appel, échec après création de la
// séance, micro ouvert avant la séance, minuteur de raccrochage.
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi, type MockInstance } from "vitest";
import { api } from "@/api/client";
import type { RtviHandlers, RtviOptions } from "./rtvi";
import { CUT_OFF_NOTICE, useCall } from "./useCall";

const h = vi.hoisted(() => ({
  instances: [] as { handlers: RtviHandlers; close: (reason?: string) => void; sendClient: (event: unknown) => void; opts: RtviOptions | null }[],
  connect: { fail: null as Error | null },
  micError: null as Error | null,
  micStop: null as (() => void) | null,
}));

vi.mock("./rtvi", () => {
  const CONNECTION_LOST = "connexion perdue";
  class RtviClosedError extends Error {}
  class RtviConnection {
    close: (reason?: string) => void;
    sendClient = vi.fn();
    opts: RtviOptions | null = null;
    private closed = false;
    constructor(public handlers: RtviHandlers) {
      this.close = vi.fn((reason: string = "raccroché") => {
        if (this.closed) return;
        this.closed = true;
        this.handlers.onClosed?.(reason);
      });
      h.instances.push(this);
    }
    connect(opts: RtviOptions) {
      this.opts = opts;
      return h.connect.fail ? Promise.reject(h.connect.fail) : Promise.resolve();
    }
    setMuted() {}
  }
  return {
    CONNECTION_LOST,
    RtviClosedError,
    RtviConnection,
    openMicrophone: () => {
      if (h.micError) return Promise.reject(h.micError);
      const track = { stop: h.micStop, enabled: true };
      return Promise.resolve({ getTracks: () => [track], getAudioTracks: () => [track] });
    },
  };
});

let startCall: MockInstance<typeof api.startCall>;

beforeEach(() => {
  h.instances.length = 0;
  h.connect.fail = null;
  h.micError = null;
  h.micStop = vi.fn();
  vi.spyOn(api, "voiceAvailable").mockResolvedValue(true);
  startCall = vi.spyOn(api, "startCall");
  startCall.mockResolvedValue({ sessionId: "s-vraie", mode: "free", startedAt: "2026-12-18T10:00:00Z" } as never);
});

afterEach(() => {
  vi.restoreAllMocks();
});

function setup() {
  return renderHook(() => useCall({ request: { kind: "call", mode: "free" } }));
}

describe("useCall avec la voix", () => {
  it("ouvre le micro avant de créer la séance et le transmet à la connexion", async () => {
    const { result } = setup();
    await act(() => result.current.start());
    expect(startCall).toHaveBeenCalledTimes(1);
    expect(h.instances).toHaveLength(1);
    expect(h.instances[0].opts?.mic).toBeDefined();
    expect(result.current.status).toBe("live");
    expect(result.current.source).toBe("voice");
    expect(result.current.sessionId).toBe("s-vraie");
  });

  it("micro refusé : aucune séance créée côté serveur, appel simulé", async () => {
    h.micError = new DOMException("refusé", "NotAllowedError");
    const { result } = setup();
    await act(() => result.current.start());
    expect(startCall).not.toHaveBeenCalled();
    expect(result.current.source).toBe("simulator");
    expect(result.current.sessionId).toMatch(/^sim-/);
    expect(result.current.notice).toMatch(/micro refusé/);
  });

  it("échec de la voix après création de la séance : erreur affichée, pas de simulation sous un autre id", async () => {
    h.connect.fail = new Error("/api/offer : 500");
    const { result } = setup();
    await act(() => result.current.start());
    expect(result.current.status).toBe("error");
    expect(result.current.error).toMatch(/connexion vocale impossible/);
    expect(result.current.source).toBeNull();
    expect(result.current.sessionId).toBeNull();
  });

  it("échec de création de la séance : le micro déjà ouvert est arrêté", async () => {
    startCall.mockRejectedValue(new Error("serveur indisponible"));
    const { result } = setup();
    await act(() => result.current.start());
    expect(result.current.status).toBe("error");
    expect(h.micStop).toHaveBeenCalled();
    expect(h.instances).toHaveLength(0);
  });

  it("coupure en plein appel : statut « ended » avec l'avis de coupure", async () => {
    const { result } = setup();
    await act(() => result.current.start());
    expect(result.current.status).toBe("live");
    act(() => h.instances[0].close("connexion perdue"));
    expect(result.current.status).toBe("ended");
    expect(result.current.endReason).toBe(CUT_OFF_NOTICE);
    expect(result.current.sessionId).toBe("s-vraie");
    expect(result.current.reportReady).toBe(false);
  });

  it("raccrocher : le minuteur de secours est annulé quand le serveur confirme, et au démontage", async () => {
    vi.useFakeTimers();
    try {
      const { result, unmount } = setup();
      await act(() => result.current.start());
      act(() => result.current.hangUp());
      expect(h.instances[0].sendClient).toHaveBeenCalledWith({ type: "hang_up" });
      // Le serveur confirme, avec un bilan prêt.
      act(() => h.instances[0].handlers.onEvent({ type: "call_ended", sessionId: "s-vraie", reportReady: true }));
      expect(result.current.reportReady).toBe(true);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2_000);
      });
      // Le minuteur n'a pas écrasé la confirmation du serveur.
      expect(result.current.reportReady).toBe(true);
      expect(vi.getTimerCount()).toBe(0);

      // Nouveau cas : raccrocher puis quitter l'écran avant le délai, plus aucun minuteur en attente.
      const second = setup();
      await act(() => second.result.current.start());
      act(() => second.result.current.hangUp());
      second.unmount();
      unmount();
      expect(vi.getTimerCount()).toBe(0);
    } finally {
      vi.useRealTimers();
    }
  });
});
