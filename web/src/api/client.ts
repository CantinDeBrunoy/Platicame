// Client d'API de Platícame : centralise tous les appels REST du contrat.
// Source des données : le vrai backend (via le proxy Vite /api), ou le mode démo (données
// simulées de src/api/mocks/) quand VITE_USE_MOCKS=true ou que le backend ne répond pas.
import { MockNotFound, mockApi } from "./mocks";
import type {
  AppSettings,
  AppSettingsUpdate,
  CallStartRequest,
  ExamReport,
  ExamStartRequest,
  ModelInfo,
  OnboardingRequest,
  OnboardingResponse,
  Period,
  Profile,
  ReportCard,
  ReviewAnswerResponse,
  ReviewItem,
  Scenario,
  SessionMode,
  SessionReport,
  SessionStarted,
  SkillsTreeLevel,
  Voice,
} from "./types";

export type DataSource = "backend" | "demo";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const HEALTH_TIMEOUT_MS = 2500;
/** En mode démo, on resonde le backend à ce rythme : il peut avoir été démarré entre-temps. */
export const REPROBE_MS = 15_000;

// ---- Source des données (observable, pour le bandeau « mode démo ») ----

let source: DataSource | null = null;
let probing: Promise<DataSource> | null = null;
let reprobe: ReturnType<typeof setInterval> | null = null;
const listeners = new Set<() => void>();

function setSource(next: DataSource): void {
  // Tant qu'on est en démo (et pas par choix), on resonde périodiquement ; en mode backend, on arrête.
  if (next === "demo" && !forcedMocks() && !reprobe) reprobe = setInterval(() => void detectSource(true), REPROBE_MS);
  if (next === "backend" && reprobe) {
    clearInterval(reprobe);
    reprobe = null;
  }
  if (source === next) return;
  source = next;
  listeners.forEach((l) => l());
}

export function subscribeSource(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function currentSource(): DataSource | null {
  return source;
}

function forcedMocks(): boolean {
  return import.meta.env.VITE_USE_MOCKS === "true";
}

async function backendAlive(): Promise<boolean> {
  try {
    const res = await fetch("/api/health", { signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS) });
    if (!res.ok) return false;
    const body = (await res.json()) as { status?: string };
    return body.status === "ok";
  } catch {
    return false;
  }
}

/** Détermine (une fois) si le backend répond ; sinon, mode démo. */
export function detectSource(force = false): Promise<DataSource> {
  if (forcedMocks()) {
    setSource("demo");
    return Promise.resolve("demo");
  }
  if (!force && source) return Promise.resolve(source);
  if (!force && probing) return probing;
  probing = backendAlive().then((alive) => {
    const s: DataSource = alive ? "backend" : "demo";
    setSource(s);
    probing = null;
    return s;
  });
  return probing;
}

/** Pour les tests : oublie la source détectée. */
export function resetSource(): void {
  source = null;
  probing = null;
  if (reprobe) clearInterval(reprobe);
  reprobe = null;
}

// ---- Requêtes ----

async function readError(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    return JSON.stringify(body.detail ?? body);
  } catch {
    return res.statusText || `Erreur ${res.status}`;
  }
}

async function request<T>(method: string, path: string, body: unknown, mock: () => T): Promise<T> {
  const runMock = (): T => {
    try {
      return mock();
    } catch (err) {
      if (err instanceof MockNotFound) throw new ApiError(404, err.message);
      throw err;
    }
  };
  if ((await detectSource()) === "demo") return runMock();
  // En mode backend, une écriture qui échoue ne doit jamais retomber sur les données simulées :
  // l'utilisateur croirait son action enregistrée.
  const write = method !== "GET";

  let res: Response;
  try {
    res = await fetch(path, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    // Réseau coupé : le backend s'est arrêté ? On bascule en démo s'il ne répond plus.
    if ((await detectSource(true)) === "demo" && !write) return runMock();
    throw new ApiError(0, "Le serveur ne répond pas.");
  }
  if (!res.ok) {
    if (res.status >= 500 && (await detectSource(true)) === "demo" && !write) return runMock();
    throw new ApiError(res.status, await readError(res));
  }
  return (await res.json()) as T;
}

/** Session jouée par le simulateur d'appel : son bilan d'exemple vient toujours des mocks. */
export function isSimulated(id: string): boolean {
  return id.startsWith("sim-");
}

async function local<T>(mock: () => T): Promise<T> {
  try {
    return mock();
  } catch (err) {
    if (err instanceof MockNotFound) throw new ApiError(404, err.message);
    throw err;
  }
}

const qs = (params: Record<string, string | number | undefined>): string => {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined) as [string, string | number][];
  return entries.length ? `?${new URLSearchParams(entries.map(([k, v]) => [k, String(v)]))}` : "";
};

export const api = {
  getProfile: () => request<Profile>("GET", "/api/profile", undefined, () => mockApi.getProfile()),
  putOnboarding: (body: OnboardingRequest) => request<OnboardingResponse>("PUT", "/api/profile/onboarding", body, () => mockApi.putOnboarding(body)),
  getSessions: (opts: { limit?: number; offset?: number; mode?: SessionMode } = {}) =>
    request<SessionReport[]>("GET", `/api/sessions${qs(opts)}`, undefined, () => mockApi.getSessions(opts.limit, opts.offset, opts.mode)),
  getSession: (id: string) =>
    isSimulated(id)
      ? local(() => mockApi.getSession(id))
      : request<SessionReport>("GET", `/api/sessions/${encodeURIComponent(id)}`, undefined, () => mockApi.getSession(id)),
  getExams: () => request<ExamReport[]>("GET", "/api/exams", undefined, () => mockApi.getExams()),
  getExam: (id: string) =>
    isSimulated(id)
      ? local(() => mockApi.getExam(id))
      : request<ExamReport>("GET", `/api/exams/${encodeURIComponent(id)}`, undefined, () => mockApi.getExam(id)),
  getReportCards: (period?: Period) => request<ReportCard[]>("GET", `/api/report-cards${qs({ period })}`, undefined, () => mockApi.getReportCards(period)),
  getSkillsTree: () => request<SkillsTreeLevel[]>("GET", "/api/skills-tree", undefined, () => mockApi.getSkillsTree()),
  getDueReviews: () => request<ReviewItem[]>("GET", "/api/reviews/due", undefined, () => mockApi.getDueReviews()),
  answerReview: (id: string, knew: boolean) =>
    request<ReviewAnswerResponse>("POST", `/api/reviews/${encodeURIComponent(id)}/answer`, { knew }, () => mockApi.answerReview(id, knew)),
  getScenarios: () => request<Scenario[]>("GET", "/api/scenarios", undefined, () => mockApi.getScenarios()),
  getSettings: () => request<AppSettings>("GET", "/api/settings", undefined, () => mockApi.getSettings()),
  putSettings: (body: AppSettingsUpdate) => request<AppSettings>("PUT", "/api/settings", body, () => mockApi.putSettings(body)),
  getVoices: () => request<Voice[]>("GET", "/api/voices", undefined, () => mockApi.getVoices()),
  getModels: () => request<ModelInfo[]>("GET", "/api/models", undefined, () => mockApi.getModels()),
  startCall: (body: CallStartRequest) => request<SessionStarted>("POST", "/api/call/start", body, () => mockApi.startCall(body)),
  startExam: (body: ExamStartRequest) => request<SessionStarted>("POST", "/api/exam/start", body, () => mockApi.startExam(body)),

  /**
   * La voix (POST /api/offer, T05) est-elle servie ? Un GET sur la route renvoie 405 quand
   * elle existe (elle n'accepte que POST et PATCH), 404 sinon.
   */
  async voiceAvailable(): Promise<boolean> {
    if ((await detectSource()) === "demo") return false;
    try {
      const res = await fetch("/api/offer", { method: "GET", signal: AbortSignal.timeout(HEALTH_TIMEOUT_MS) });
      return res.status === 405;
    } catch {
      return false;
    }
  },
};

export type Api = typeof api;
