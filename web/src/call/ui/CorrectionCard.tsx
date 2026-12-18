import { Check } from "lucide-react";
import type { ErrorItem } from "@/api/types";
import { categoryLabel } from "@/lib/labels";
import { cn } from "@/lib/cn";
import { highlightErrors } from "@/lib/highlight";

/** Carte de correction en relief : erreur surlignée → correction → explication. */
export function CorrectionCard({
  error,
  context,
  when,
  isNew,
  className,
}: {
  error: ErrorItem;
  /** Phrase de l'apprenant où la faute a été faite (sinon, la faute seule). */
  context?: string;
  when?: string;
  isNew?: boolean;
  className?: string;
}) {
  const parts = context ? highlightErrors(context, [error]) : [];
  const inContext = parts.some((p) => p.errorId);
  return (
    <article className={cn("cc", isNew && "new", className)} aria-label={`Correction : ${error.original} devient ${error.correction}`}>
      <div className="flex items-center gap-2 text-[12.5px] font-extrabold text-ink-3">
        <span className="cc-cat">{categoryLabel(error.category)}</span>
        {when ? <span className="ml-auto">{when}</span> : null}
      </div>
      <p className="o text-ink-2" lang="es">
        « {inContext ? parts.map((p, i) => (p.errorId ? <s key={i}>{p.text}</s> : <span key={i}>{p.text}</span>)) : <s>{error.original}</s>} »
      </p>
      <p className="flex items-start gap-2 text-success-strong" lang="es">
        <Check className="mt-1 size-4 flex-none" aria-hidden="true" />
        <span>{inContext ? parts.map((p) => (p.errorId ? error.correction : p.text)).join("") : error.correction}</span>
      </p>
      <p className="x !text-sm !font-semibold text-ink-2 max-md:hidden">{error.explanationFr}</p>
    </article>
  );
}
