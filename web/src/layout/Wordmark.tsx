import { cn } from "@/lib/cn";

/** Feuilles d'agave terracotta : la marque de Platícame. */
export function LeafMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("text-accent", className)} aria-hidden="true" focusable="false">
      <path fill="currentColor" d="M16 29c-1.6-4.2-2.4-9.4-1.6-14.6C15 10 16 6.4 16 3c0 3.4 1 7 1.6 11.4.8 5.2 0 10.4-1.6 14.6Z" />
      <path fill="currentColor" opacity="0.85" d="M15 29C11.6 26.2 7.8 22 6 17.2 4.8 14 4.6 11 5 8.6c1.4 3 3.6 6 6.2 9.4C13.6 21.2 15 25 15 29Z" />
      <path fill="currentColor" opacity="0.85" d="M17 29c3.4-2.8 7.2-7 9-11.8 1.2-3.2 1.4-6.2 1-8.6-1.4 3-3.6 6-6.2 9.4C18.4 21.2 17 25 17 29Z" />
      <path fill="currentColor" opacity="0.7" d="M14.2 29.4C10.4 28.6 5.8 26.6 3 23.6c2.6.2 5.4 1.2 8 2.8 1.4.9 2.5 1.9 3.2 3Z" />
      <path fill="currentColor" opacity="0.7" d="M17.8 29.4c3.8-.8 8.4-2.8 11.2-5.8-2.6.2-5.4 1.2-8 2.8-1.4.9-2.5 1.9-3.2 3Z" />
    </svg>
  );
}

/** Le nom « Platícame », précédé de la marque en feuilles. */
export function Wordmark({ className, withMark = true }: { className?: string; withMark?: boolean }) {
  return (
    <span className={cn("inline-flex items-center gap-2 font-display text-2xl font-bold tracking-[-0.01em] text-ink", className)} aria-label="Platícame">
      {withMark ? <LeafMark className="size-[1.15em] flex-none" /> : null}
      <span aria-hidden="true">Platícame</span>
    </span>
  );
}
