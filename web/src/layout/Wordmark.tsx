import { cn } from "@/lib/cn";

/** Le nom « Platícame » en toutes lettres, le « í » en terracotta. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={cn("font-display text-2xl font-extrabold tracking-[-0.02em] text-ink", className)} aria-label="Platícame">
      <span aria-hidden="true">
        Plat<b className="font-extrabold text-accent">í</b>came
      </span>
    </span>
  );
}
