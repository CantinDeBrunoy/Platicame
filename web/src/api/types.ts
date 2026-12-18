// Types du contrat d'API (prompts/01_gpt_interface.md), miroir de app/shared/types.py et
// app/db/models.py. Clés JSON en camelCase ; les champs `?` sont absents du JSON quand
// ils n'ont pas de valeur. Le backend refuse tout champ inconnu (422).

export type CefrLevel = "A1" | "A2" | "B1" | "B2" | "C1" | "C2";
export type SubLevel = `${CefrLevel}.${1 | 2}`;
export type SkillId = "listening" | "fluency" | "grammar" | "vocabulary" | "pronunciation" | "interaction";
export type Trend = "up" | "down" | "flat";
export type SessionMode = "free" | "roleplay" | "debate" | "review" | "exam";
export type CallMode = Exclude<SessionMode, "exam">;
export type ExamType = "placement" | "level_up";
export type ExamSectionId = "charla" | "comprension" | "gramatica" | "rol" | "opinion";
export type Speaker = "user" | "teacher";
export type TeacherState = "listening" | "thinking" | "speaking" | "waiting_patiently";

export interface SkillScore {
  skill: SkillId;
  grade20: number;
  level: CefrLevel;
  trend: Trend;
}

export interface Mission {
  text: string;
  done: boolean;
}

export interface ExamCondition {
  label: string;
  met: boolean;
}

export interface Profile {
  name: string;
  globalLevel: SubLevel;
  progressToNext: number; // 0..1
  skills: SkillScore[];
  streakDays: number;
  xp: number;
  placementDone: boolean;
  dueReviews: number;
  dailyMission: Mission | null;
  nextExam: { targetLevel: CefrLevel; unlocked: boolean; conditions: ExamCondition[] };
}

export interface ErrorItem {
  id: string;
  original: string;
  correction: string;
  explanationFr: string;
  category: string;
  severity: 1 | 2 | 3;
  turnIndex: number;
}

export interface VocabItem {
  word: string;
  translationFr: string;
  example: string;
  audioUrl?: string;
}

export interface TranscriptLine {
  speaker: Speaker;
  text: string;
  errorIds: string[];
}

export interface SessionReport {
  sessionId: string;
  date: string;
  mode: SessionMode;
  durationSec: number;
  targetLevel: SubLevel;
  grade20: number;
  skills: SkillScore[];
  teacherCommentFr: string;
  topErrors: ErrorItem[];
  allErrors: ErrorItem[];
  newVocab: VocabItem[];
  transcript: TranscriptLine[];
  xpGained: number;
  mission?: Mission;
}

export interface ExamSectionResult {
  id: ExamSectionId;
  grade20: number;
  commentFr: string;
}

export interface ExamReport extends SessionReport {
  examType: ExamType;
  resultLevel: SubLevel;
  passed?: boolean;
  sections: ExamSectionResult[];
  strengthsFr: string[];
  weaknessesFr: string[];
  studyPlanFr: string[];
}

// ---- Événements temps réel (serveur → interface) ----

export type LiveEvent =
  | { type: "state"; value: TeacherState }
  | { type: "transcript"; speaker: Speaker; text: string; final: boolean; turnIndex: number }
  | { type: "correction"; error: ErrorItem }
  | { type: "exam_section"; section: ExamSectionId; remainingSec: number }
  | { type: "latency"; ms: number }
  | { type: "call_ended"; sessionId: string; reportReady: boolean };

// ---- Événements envoyés par l'interface ----

export type ClientEvent = { type: "help_request" } | { type: "toggle_subtitles"; value: boolean } | { type: "hang_up" };

// ---- Types complémentaires ----

export type AccentId = "neutral" | "mexico" | "colombia" | "argentina" | "chile" | "peru" | "mixed";
export type GoalId = "travel" | "work" | "studies" | "culture" | "dele";
export type CorrectionMode = "none" | "recast" | "explicit";

export interface OnboardingRequest {
  name: string;
  accent: AccentId;
  voice: string;
  goal: GoalId;
  dailyMinutes: 10 | 20 | 30;
}

export interface OnboardingResponse {
  name: string;
  accent: AccentId;
  voice: string;
  goal: GoalId;
  dailyMinutes: number;
}

export interface AppSettings {
  voice: string;
  accent: AccentId;
  speechRate: number; // 0.5 à 1.5
  patienceSec: number; // 0.5 à 3.0
  correctionMode: CorrectionMode;
  llmModel: string | null;
  inputDeviceId: string | null;
  outputDeviceId: string | null;
  showLatency: boolean;
}

export type AppSettingsUpdate = Partial<AppSettings>;

export interface Voice {
  id: string;
  name: string;
  accent: AccentId;
  gender: "female" | "male";
  engine: string;
  sampleUrl?: string;
}

export interface ModelInfo {
  name: string;
  sizeBytes?: number;
  parameterSize?: string;
  family?: string;
}

export interface CallStartRequest {
  mode: CallMode;
  scenarioId?: string | null;
  skillId?: string | null;
  reviewIds?: string[] | null;
}

export interface ExamStartRequest {
  examType: ExamType;
}

export interface SessionStarted {
  sessionId: string;
}

export type Period = "week" | "month";

export interface ReportCard {
  id: string;
  period: Period;
  startDate: string;
  endDate: string;
  label: string;
  sessionsCount: number;
  totalMinutes: number;
  averageGrade20: number | null;
  skills: SkillScore[];
  appreciationFr: string;
  objectiveFr: string;
  strengthsFr: string[];
  weaknessesFr: string[];
}

export type SkillNodeState = "locked" | "in_progress" | "validated";

export interface SkillNode {
  id: string;
  title: string;
  descriptionFr: string;
  structures: string;
  state: SkillNodeState;
  mastery: number;
}

export interface SkillsTreeLevel {
  level: CefrLevel;
  skills: SkillNode[];
}

export interface ReviewItem {
  id: string;
  kind: "error" | "vocab";
  front: string;
  back: string;
  hintFr?: string;
  category?: string;
  dueAt: string;
  sessionId?: string;
}

export interface ReviewAnswerRequest {
  knew: boolean;
}

export interface ReviewAnswerResponse {
  id: string;
  knew: boolean;
  nextDueAt: string;
}

export interface Character {
  name: string;
  accent: string;
  personalityFr: string;
  descriptionEs: string;
  caracterEs: string;
  voice: string;
}

export interface Scenario {
  id: string;
  title: string;
  country: string;
  city: string;
  minLevel: CefrLevel;
  durationMin: number;
  descriptionFr: string;
  character: Character;
  situationEs: string;
  goalEs: string;
  complicationsEs: string;
}
