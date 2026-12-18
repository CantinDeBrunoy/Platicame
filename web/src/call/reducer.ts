// État d'un appel, construit à partir des LiveEvent du serveur (ou du simulateur).
import type { ErrorItem, ExamSectionId, LiveEvent, Speaker, TeacherState } from "@/api/types";

export interface TranscriptEntry {
  turnIndex: number;
  speaker: Speaker;
  text: string;
  final: boolean;
}

export interface ReceivedCorrection {
  error: ErrorItem;
  receivedAt: number; // horodatage local (ms), pour « il y a 2 min »
}

export interface CallView {
  state: TeacherState;
  transcripts: TranscriptEntry[]; // triés par turnIndex
  corrections: ReceivedCorrection[]; // la plus récente en premier
  examSection: { section: ExamSectionId; remainingSec: number; receivedAt: number } | null;
  completedSections: ExamSectionId[];
  latency: number | null;
  ended: { sessionId: string; reportReady: boolean } | null;
}

export const initialCallView: CallView = {
  state: "listening",
  transcripts: [],
  corrections: [],
  examSection: null,
  completedSections: [],
  latency: null,
  ended: null,
};

export type CallAction = { type: "event"; event: LiveEvent; now: number } | { type: "reset" };

export function callReducer(view: CallView, action: CallAction): CallView {
  if (action.type === "reset") return initialCallView;
  const ev = action.event;
  switch (ev.type) {
    case "state":
      return { ...view, state: ev.value };
    case "transcript": {
      const entry: TranscriptEntry = { turnIndex: ev.turnIndex, speaker: ev.speaker, text: ev.text, final: ev.final };
      const others = view.transcripts.filter((t) => t.turnIndex !== ev.turnIndex);
      const transcripts = [...others, entry].sort((a, b) => a.turnIndex - b.turnIndex);
      return { ...view, transcripts };
    }
    case "correction": {
      if (view.corrections.some((c) => c.error.id === ev.error.id)) return view;
      return { ...view, corrections: [{ error: ev.error, receivedAt: action.now }, ...view.corrections] };
    }
    case "exam_section": {
      const prev = view.examSection?.section;
      const completed = prev && prev !== ev.section && !view.completedSections.includes(prev) ? [...view.completedSections, prev] : view.completedSections;
      return { ...view, examSection: { section: ev.section, remainingSec: ev.remainingSec, receivedAt: action.now }, completedSections: completed };
    }
    case "latency":
      return { ...view, latency: ev.ms };
    case "call_ended":
      return { ...view, ended: { sessionId: ev.sessionId, reportReady: ev.reportReady } };
    default:
      return view;
  }
}

/** Dernière réplique de chaque interlocuteur (pour les bulles de sous-titres). */
export function lastLines(transcripts: TranscriptEntry[]): { teacher?: TranscriptEntry; user?: TranscriptEntry } {
  let teacher: TranscriptEntry | undefined;
  let user: TranscriptEntry | undefined;
  for (const t of transcripts) {
    if (t.speaker === "teacher") teacher = t;
    else user = t;
  }
  return { teacher, user };
}
