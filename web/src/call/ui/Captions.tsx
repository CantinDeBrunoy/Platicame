import type { ErrorItem } from "@/api/types";
import { highlightErrors } from "@/lib/highlight";
import type { TranscriptEntry } from "@/call/reducer";
import { cn } from "@/lib/cn";

function TeacherText({ entry }: { entry: TranscriptEntry }) {
  if (entry.final) return <>{entry.text}</>;
  const cut = entry.text.lastIndexOf(" ");
  const said = cut >= 0 ? entry.text.slice(0, cut + 1) : "";
  const now = cut >= 0 ? entry.text.slice(cut + 1) : entry.text;
  return (
    <>
      {said}
      <span className="now">{now}</span>
    </>
  );
}

function UserText({ entry, errors }: { entry: TranscriptEntry; errors: ErrorItem[] }) {
  return (
    <>
      {highlightErrors(entry.text, errors).map((part, i) =>
        part.errorId ? (
          <span key={i} className="err">
            {part.text}
          </span>
        ) : (
          <span key={i}>{part.text}</span>
        ),
      )}
      {!entry.final ? <span className="caret" aria-hidden="true" /> : null}
    </>
  );
}

/** Bulle de sous-titre (Profe à gauche en blanc, toi à droite en vert agave). */
export function Bubble({ entry, errors = [], className }: { entry: TranscriptEntry; errors?: ErrorItem[]; className?: string }) {
  const me = entry.speaker === "user";
  return (
    <p className={cn("bub", me && "me", className)} lang="es">
      <small lang="fr">{me ? "Toi" : "Profe"}</small>
      {me ? <UserText entry={entry} errors={errors.filter((e) => e.turnIndex === entry.turnIndex)} /> : <TeacherText entry={entry} />}
    </p>
  );
}
