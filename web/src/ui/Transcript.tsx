import type { ErrorItem, TranscriptLine } from "@/api/types";
import { highlightErrors } from "@/lib/highlight";

/** Transcription annotée : fautes surlignées, survol ou focus = correction. */
export function Transcript({ lines, errors, limit }: { lines: TranscriptLine[]; errors: ErrorItem[]; limit?: number }) {
  const shown = limit ? lines.slice(0, limit) : lines;
  return (
    <ol className="m-0 list-none p-0">
      {shown.map((line, i) => {
        const lineErrors = errors.filter((e) => line.errorIds.includes(e.id));
        return (
          <li key={i} className="grid grid-cols-[84px_1fr] gap-3 border-b border-dashed border-line py-2.5 last:border-b-0 max-md:grid-cols-1 max-md:gap-0.5">
            <span
              className={
                line.speaker === "teacher"
                  ? "pt-0.5 text-xs font-bold tracking-[0.08em] text-accent-strong"
                  : "pt-0.5 text-xs font-bold tracking-[0.08em] text-success-strong"
              }
            >
              {line.speaker === "teacher" ? "PROFE" : "TOI"}
            </span>
            <p className="m-0" lang="es">
              {highlightErrors(line.text, lineErrors).map((part, j) => {
                const err = lineErrors.find((e) => e.id === part.errorId);
                if (!err) return <span key={j}>{part.text}</span>;
                return (
                  <button key={j} type="button" className="tip tip-btn err" aria-describedby={`tip-${err.id}`}>
                    {part.text}
                    <span role="tooltip" id={`tip-${err.id}`} className="tip-box" lang="fr">
                      <b lang="es">{err.correction}</b> — {err.explanationFr}
                    </span>
                  </button>
                );
              })}
            </p>
          </li>
        );
      })}
    </ol>
  );
}
