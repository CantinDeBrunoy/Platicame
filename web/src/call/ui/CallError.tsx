import { House, RotateCcw } from "lucide-react";
import { Button } from "@/ui/Button";
import { cn } from "@/lib/cn";

/**
 * Échec du démarrage (séance ou voix) : le message, et toujours deux issues pour ne pas
 * laisser l'utilisateur bloqué sur un écran sans navigation.
 */
export function CallError({
  title,
  message,
  onRetry,
  onHome,
  className,
}: {
  title: string;
  message: string;
  onRetry: () => void;
  onHome: () => void;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-wrap items-center gap-3 rounded-xl bg-mark-bg px-4 py-3 text-mark-ink", className)} role="alert">
      <p className="m-0 min-w-[220px] flex-1 text-sm font-bold">
        {title} : {message}
      </p>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="primary" onClick={onRetry}>
          <RotateCcw className="size-4" aria-hidden="true" />
          Réessayer
        </Button>
        <Button size="sm" onClick={onHome}>
          <House className="size-4" aria-hidden="true" />
          Retour à l'accueil
        </Button>
      </div>
    </div>
  );
}
