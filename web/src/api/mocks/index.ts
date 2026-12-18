// Faux backend du mode démo : mêmes méthodes que le vrai client, état gardé en mémoire.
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
} from "@/api/types";
import {
  DEMO_EXAM,
  DEMO_MODELS,
  DEMO_PROFILE,
  DEMO_REPORT_CARDS,
  DEMO_REVIEWS,
  DEMO_SCENARIOS,
  DEMO_SESSIONS_WITH_EXAM,
  DEMO_SETTINGS,
  DEMO_SKILLS_TREE,
  DEMO_VOICES,
  REPORT_16,
  demoSessionReport,
} from "./data";

const clone = <T>(v: T): T => structuredClone(v);

/** État modifiable du mode démo (réinitialisable pour les tests). */
const state = {
  profile: clone(DEMO_PROFILE),
  settings: clone(DEMO_SETTINGS),
  reviews: clone(DEMO_REVIEWS),
  started: new Map<string, SessionMode>(),
  counter: 0,
};

export function resetMocks(): void {
  state.profile = clone(DEMO_PROFILE);
  state.settings = clone(DEMO_SETTINGS);
  state.reviews = clone(DEMO_REVIEWS);
  state.started.clear();
  state.counter = 0;
}

export class MockNotFound extends Error {}

export const mockApi = {
  getProfile(): Profile {
    return clone({ ...state.profile, dueReviews: state.reviews.length });
  },
  putOnboarding(body: OnboardingRequest): OnboardingResponse {
    state.profile.name = body.name;
    state.settings.accent = body.accent;
    if (body.voice) state.settings.voice = body.voice;
    return { ...body };
  },
  getSessions(limit = 50, offset = 0, mode?: SessionMode): SessionReport[] {
    const all = DEMO_SESSIONS_WITH_EXAM.filter((s) => !mode || s.mode === mode);
    return clone(all.slice(offset, offset + limit));
  },
  getSession(id: string): SessionReport {
    const found = demoSessionReport(id);
    if (found) return clone(found);
    // Appel simulé de cette visite : le bilan d'exemple, daté de maintenant.
    const mode = state.started.get(id);
    if (mode) return { ...clone(REPORT_16), sessionId: id, mode, date: new Date().toISOString() };
    throw new MockNotFound("Session inconnue.");
  },
  getExams(): ExamReport[] {
    return [clone(DEMO_EXAM)];
  },
  getExam(id: string): ExamReport {
    if (id === DEMO_EXAM.sessionId) return clone(DEMO_EXAM);
    if (state.started.get(id) === "exam") return { ...clone(DEMO_EXAM), sessionId: id, date: new Date().toISOString() };
    throw new MockNotFound("Examen inconnu.");
  },
  getReportCards(period?: Period): ReportCard[] {
    return clone(DEMO_REPORT_CARDS.filter((c) => !period || c.period === period));
  },
  getSkillsTree(): SkillsTreeLevel[] {
    return clone(DEMO_SKILLS_TREE);
  },
  getDueReviews(): ReviewItem[] {
    return clone(state.reviews);
  },
  answerReview(id: string, knew: boolean): ReviewAnswerResponse {
    const i = state.reviews.findIndex((r) => r.id === id);
    if (i < 0) throw new MockNotFound("Révision inconnue.");
    state.reviews.splice(i, 1);
    const next = new Date(Date.now() + (knew ? 4 : 1) * 86_400_000);
    return { id, knew, nextDueAt: next.toISOString() };
  },
  getScenarios(): Scenario[] {
    return clone(DEMO_SCENARIOS);
  },
  getSettings(): AppSettings {
    return clone(state.settings);
  },
  putSettings(body: AppSettingsUpdate): AppSettings {
    state.settings = { ...state.settings, ...body };
    return clone(state.settings);
  },
  getVoices(): Voice[] {
    return clone(DEMO_VOICES);
  },
  getModels(): ModelInfo[] {
    return clone(DEMO_MODELS);
  },
  startCall(body: CallStartRequest): SessionStarted {
    state.counter += 1;
    const sessionId = `demo-call-${Date.now()}-${state.counter}`;
    state.started.set(sessionId, body.mode);
    return { sessionId };
  },
  startExam(_body: ExamStartRequest): SessionStarted {
    state.counter += 1;
    const sessionId = `demo-exam-${Date.now()}-${state.counter}`;
    state.started.set(sessionId, "exam");
    return { sessionId };
  },
  /** Déclare une session (simulée) pour que son bilan d'exemple soit servi. */
  registerSimulated(sessionId: string, mode: SessionMode): void {
    state.started.set(sessionId, mode);
  },
};
