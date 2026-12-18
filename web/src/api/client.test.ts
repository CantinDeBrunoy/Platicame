import { describe, expect, it, vi } from "vitest";
import { jsonResponse } from "@/test/utils";
import { api, ApiError, currentSource, detectSource, isSimulated, REPROBE_MS } from "./client";
import { DEMO_PROFILE } from "./mocks/data";

type Handler = (url: string, init?: RequestInit) => Response | Promise<Response>;

/** Remplace fetch par un faux serveur ; renvoie l'espion pour vérifier les appels. */
function stubFetch(handler: Handler) {
  const spy = vi.fn((input: RequestInfo | URL, init?: RequestInit) => Promise.resolve(handler(String(input), init)));
  vi.stubGlobal("fetch", spy);
  return spy;
}

const healthy: Handler = (url) => (url === "/api/health" ? jsonResponse({ status: "ok" }) : jsonResponse({ detail: "Not Found" }, 404));

describe("détection de la source", () => {
  it("utilise le backend quand /api/health répond", async () => {
    stubFetch(healthy);
    await expect(detectSource()).resolves.toBe("backend");
    expect(currentSource()).toBe("backend");
  });

  it("passe en mode démo quand le backend est absent", async () => {
    stubFetch(() => {
      throw new TypeError("Failed to fetch");
    });
    await expect(detectSource()).resolves.toBe("demo");
  });

  it("passe en mode démo quand VITE_USE_MOCKS=true, sans appeler le réseau", async () => {
    vi.stubEnv("VITE_USE_MOCKS", "true");
    const spy = stubFetch(healthy);
    await expect(detectSource()).resolves.toBe("demo");
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("requêtes REST", () => {
  it("appelle la vraie route et renvoie son JSON", async () => {
    const profile = { ...DEMO_PROFILE, name: "Serveur" };
    const spy = stubFetch((url) => (url === "/api/profile" ? jsonResponse(profile) : healthy(url)));
    await expect(api.getProfile()).resolves.toMatchObject({ name: "Serveur" });
    expect(spy).toHaveBeenCalledWith("/api/profile", expect.objectContaining({ method: "GET" }));
  });

  it("envoie le corps JSON des requêtes PUT", async () => {
    const spy = stubFetch((url, init) => (url === "/api/settings" ? jsonResponse({ ok: true, echo: JSON.parse(String(init?.body)) }) : healthy(url)));
    await api.putSettings({ speechRate: 0.8 });
    const call = spy.mock.calls.find(([u]) => u === "/api/settings");
    expect(call?.[1]).toMatchObject({ method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ speechRate: 0.8 }) });
  });

  it("construit la chaîne de requête", async () => {
    const spy = stubFetch((url) => (url.startsWith("/api/sessions") ? jsonResponse([]) : healthy(url)));
    await api.getSessions({ limit: 5, mode: "free" });
    expect(spy.mock.calls.map(([u]) => u)).toContain("/api/sessions?limit=5&mode=free");
  });

  it("transforme une 404 en ApiError avec le détail du serveur", async () => {
    stubFetch((url) => (url.startsWith("/api/sessions/") ? jsonResponse({ detail: "Séance introuvable" }, 404) : healthy(url)));
    const err = await api.getSession("inconnue").catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 404, message: "Séance introuvable" });
  });

  it("bascule en mode démo si le backend tombe en cours de route", async () => {
    let up = true;
    stubFetch((url) => {
      if (url === "/api/health") return up ? jsonResponse({ status: "ok" }) : jsonResponse({}, 503);
      up = false;
      return jsonResponse({ detail: "boom" }, 500);
    });
    const profile = await api.getProfile();
    expect(profile.name).toBe(DEMO_PROFILE.name);
    expect(currentSource()).toBe("demo");
  });
});

describe("écritures en mode backend", () => {
  it("une écriture qui échoue lève ApiError au lieu de retomber sur les données simulées", async () => {
    let up = true;
    stubFetch((url) => {
      if (url === "/api/health") return up ? jsonResponse({ status: "ok" }) : jsonResponse({}, 503);
      up = false;
      return jsonResponse({ detail: "boom" }, 500);
    });
    await detectSource();
    const err = await api.putSettings({ speechRate: 0.7 }).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 500 });
  });

  it("réseau coupé pendant un POST : ApiError, pas de réponse simulée", async () => {
    stubFetch((url) => {
      if (url === "/api/health") return jsonResponse({ status: "ok" });
      throw new TypeError("Failed to fetch");
    });
    await detectSource();
    await expect(api.answerReview("r1", true)).rejects.toMatchObject({ status: 0 });
  });
});

describe("resondage en mode démo", () => {
  it("resonde le backend toutes les 15 s et repasse en mode backend dès qu'il répond", async () => {
    vi.useFakeTimers();
    let up = false;
    const spy = stubFetch((url) => {
      if (url === "/api/health" && up) return jsonResponse({ status: "ok" });
      throw new TypeError("Failed to fetch");
    });
    await expect(detectSource()).resolves.toBe("demo");
    up = true;
    await vi.advanceTimersByTimeAsync(REPROBE_MS);
    expect(currentSource()).toBe("backend");
    const probes = spy.mock.calls.filter(([u]) => u === "/api/health").length;
    // Une fois en mode backend, plus de sondage périodique.
    await vi.advanceTimersByTimeAsync(REPROBE_MS * 3);
    expect(spy.mock.calls.filter(([u]) => u === "/api/health").length).toBe(probes);
  });

  it("ne resonde pas quand le mode démo est forcé", async () => {
    vi.useFakeTimers();
    vi.stubEnv("VITE_USE_MOCKS", "true");
    const spy = stubFetch(healthy);
    await detectSource();
    await vi.advanceTimersByTimeAsync(REPROBE_MS * 2);
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("mode démo", () => {
  it("sert les données simulées et des 404 cohérentes", async () => {
    vi.stubEnv("VITE_USE_MOCKS", "true");
    await expect(api.getProfile()).resolves.toMatchObject({ name: "Camille", globalLevel: "B1.1" });
    const sessions = await api.getSessions({ mode: "debate" });
    expect(sessions.length).toBeGreaterThan(0);
    expect(sessions.every((s) => s.mode === "debate")).toBe(true);
    await expect(api.getSession("inconnue")).rejects.toMatchObject({ status: 404 });
  });

  it("garde les réglages modifiés pendant la visite", async () => {
    vi.stubEnv("VITE_USE_MOCKS", "true");
    await api.putSettings({ speechRate: 0.7 });
    await expect(api.getSettings()).resolves.toMatchObject({ speechRate: 0.7 });
  });

  it("n'offre pas la voix", async () => {
    vi.stubEnv("VITE_USE_MOCKS", "true");
    await expect(api.voiceAvailable()).resolves.toBe(false);
  });
});

describe("appels simulés", () => {
  it("reconnaît les identifiants du simulateur", () => {
    expect(isSimulated("sim-call-abc")).toBe(true);
    expect(isSimulated("3f2a-…")).toBe(false);
  });

  it("lit leur bilan dans les mocks, même avec le backend", async () => {
    const spy = stubFetch(healthy);
    await detectSource();
    await expect(api.getSession("sim-call-x")).rejects.toMatchObject({ status: 404 });
    expect(spy.mock.calls.map(([u]) => u)).not.toContain("/api/sessions/sim-call-x");
  });

  it("détecte la route vocale par sa réponse 405", async () => {
    stubFetch((url) => (url === "/api/offer" ? new Response(null, { status: 405 }) : healthy(url)));
    await expect(api.voiceAvailable()).resolves.toBe(true);
  });
});
