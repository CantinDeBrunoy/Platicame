import { LoaderCircle, TriangleAlert } from "lucide-react";
import { Button } from "./Button";

export function Loading({ label = "Chargement…" }: { label?: string }) {
  return (
    <div className="flex min-h-[40vh] items-center justify-center gap-3 text-ink-2" role="status">
      <LoaderCircle className="spin size-5" aria-hidden="true" />
      {label}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  return (
    <div className="flex min-h-[30vh] flex-col items-center justify-center gap-3 text-center" role="alert">
      <TriangleAlert className="size-7 text-accent" aria-hidden="true" />
      <p className="max-w-md text-ink-2">{error.message || "Une erreur est survenue."}</p>
      {onRetry ? <Button onClick={onRetry}>Réessayer</Button> : null}
    </div>
  );
}
