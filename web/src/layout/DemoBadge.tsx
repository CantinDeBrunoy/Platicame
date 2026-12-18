import { FlaskConical } from "lucide-react";
import { useDataSource } from "@/api/hooks";
import { cn } from "@/lib/cn";

/** Signale discrètement le mode démo (données simulées, backend absent). */
export function DemoBadge({ compact }: { compact?: boolean }) {
  const source = useDataSource();
  if (source !== "demo") return null;
  return (
    <p
      className={cn(
        "flex items-center gap-2 rounded-xl border border-dashed border-line-strong px-3 py-2 text-[13px] text-ink-2",
        compact && "mb-3 justify-center py-1.5 text-xs",
      )}
      title="Le backend ne répond pas : l'application affiche des données d'exemple."
    >
      <FlaskConical className="size-4 flex-none text-info" aria-hidden="true" />
      Mode démo · données simulées
    </p>
  );
}
