import { Check, Eye, Mic, RotateCcw, X } from "lucide-react";
import { useState } from "react";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { ReviewItem } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { longDate } from "@/lib/format";
import { categoryLabel } from "@/lib/labels";
import { cn } from "@/lib/cn";
import { Button, ButtonLink } from "@/ui/Button";
import { ErrorState, Loading } from "@/ui/states";

/** Révisions (écran 8, sans maquette) : file des éléments dus, en cartes. */
export function Reviews() {
  const due = useApi(() => api.getDueReviews(), []);
  const profile = useProfile();
  const [done, setDone] = useState<{ item: ReviewItem; knew: boolean; next: string }[]>([]);
  const [revealed, setRevealed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (due.loading) return <Loading />;
  if (due.error || !due.data) return <ErrorState error={due.error ?? new Error("Révisions introuvables.")} onRetry={due.reload} />;
  const answered = new Set(done.map((d) => d.item.id));
  const queue = due.data.filter((r) => !answered.has(r.id));
  const card = queue[0];

  const answer = async (knew: boolean) => {
    if (!card) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.answerReview(card.id, knew);
      setDone((d) => [...d, { item: card, knew, next: res.nextDueAt }]);
      setRevealed(false);
      profile.reload();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const oralIds = queue.slice(0, 5).map((r) => r.id);
  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Répétition espacée</p>
          <h1>Révisions</h1>
          <p className="m-0 mt-1 text-ink-2" aria-live="polite">
            {queue.length > 0 ? `${queue.length} élément${queue.length > 1 ? "s" : ""} à revoir aujourd'hui` : "Tout est révisé pour aujourd'hui."}
            {done.length > 0 ? ` · ${done.length} fait${done.length > 1 ? "s" : ""}` : ""}
          </p>
        </div>
        {queue.length > 0 ? (
          <ButtonLink to={`/appel?mode=review&reviews=${oralIds.join(",")}`} variant="success">
            <Mic className="size-4" aria-hidden="true" />
            Réviser à l'oral ({oralIds.length})
          </ButtonLink>
        ) : null}
      </header>

      <div className="grid items-start gap-6 lg:grid-cols-[1fr_320px]">
        {card ? (
          <section aria-labelledby="card-title" className="flip" data-flipped={revealed}>
            <h2 id="card-title" className="sr-only">
              Carte à réviser
            </h2>
            <div className="rounded-card border-2 border-line bg-raised p-8 shadow-key max-md:p-5">
              <div className="mb-5 flex flex-wrap items-center gap-2">
                <span
                  className={cn(
                    "rounded-full px-3 py-1 text-[13px] font-semibold",
                    card.kind === "error" ? "bg-mark-bg text-mark-ink" : "bg-success-soft text-success-strong",
                  )}
                >
                  {card.kind === "error" ? "Erreur à corriger" : "Vocabulaire"}
                </span>
                {card.category ? <span className="chip-cat">{categoryLabel(card.category)}</span> : null}
                <span className="ml-auto text-[13px] text-ink-3">
                  {queue.length} restant{queue.length > 1 ? "s" : ""}
                </span>
              </div>
              <p className="m-0 text-sm text-ink-2">{card.kind === "error" ? "Comment corriger cette phrase ?" : "Que veut dire ce mot ?"}</p>
              <p className="mt-2 mb-0 font-display text-[28px] leading-tight font-bold max-md:text-[22px]" lang="es">
                {card.kind === "error" ? <span className="err">{card.front}</span> : card.front}
              </p>

              {revealed ? (
                <div className="mt-6 rounded-[16px] bg-bg p-5" aria-live="polite">
                  <p className="eyebrow mb-1">Réponse</p>
                  <p className="m-0 text-xl font-semibold text-success-strong" lang={card.kind === "error" ? "es" : "fr"}>
                    {card.back}
                  </p>
                  {card.hintFr ? (
                    <p className="mt-2 mb-0 text-ink-2" lang={card.kind === "vocab" ? "es" : "fr"}>
                      {card.hintFr}
                    </p>
                  ) : null}
                </div>
              ) : null}

              {error ? (
                <p className="mt-4 text-sm text-mark-ink" role="alert">
                  {error}
                </p>
              ) : null}

              <div className="mt-7 flex flex-wrap gap-3">
                {revealed ? (
                  <>
                    <Button variant="success" onClick={() => void answer(true)} disabled={busy}>
                      <Check className="size-4" aria-hidden="true" />
                      Je savais
                    </Button>
                    <Button onClick={() => void answer(false)} disabled={busy}>
                      <X className="size-4" aria-hidden="true" />
                      Je ne savais pas
                    </Button>
                  </>
                ) : (
                  <>
                    <Button variant="primary" onClick={() => setRevealed(true)}>
                      <Eye className="size-4" aria-hidden="true" />
                      Voir la réponse
                    </Button>
                    <ButtonLink to={`/appel?mode=review&reviews=${encodeURIComponent(card.id)}`}>
                      <Mic className="size-4" aria-hidden="true" />
                      Révision express à l'oral · 3 min
                    </ButtonLink>
                  </>
                )}
              </div>
            </div>
          </section>
        ) : (
          <section className="flex flex-col items-start gap-3 rounded-card border border-line bg-surface p-8">
            <h2>¡Muy bien! Rien d'autre à réviser.</h2>
            <p className="m-0 text-ink-2">Les prochaines cartes reviendront au bon moment, juste avant que tu les oublies.</p>
            <Button
              onClick={() => {
                setDone([]);
                due.reload();
              }}
            >
              <RotateCcw className="size-4" aria-hidden="true" />
              Actualiser
            </Button>
          </section>
        )}

        <aside aria-labelledby="queue-title" className="rounded-card border border-line bg-surface p-5">
          <h2 id="queue-title" className="mb-3 text-lg">
            File du jour
          </h2>
          <ol className="m-0 flex list-none flex-col gap-2 p-0">
            {queue.slice(1, 8).map((r) => (
              <li key={r.id} className="flex items-center gap-2 rounded-xl bg-bg px-3 py-2 text-sm">
                <span className={cn("size-2 flex-none rounded-full", r.kind === "error" ? "bg-accent" : "bg-success")} aria-hidden="true" />
                <span className="truncate" lang="es">
                  {r.front}
                </span>
              </li>
            ))}
            {queue.length > 8 ? (
              <li className="px-1 text-[13px] text-ink-3">
                et {queue.length - 8} autre{queue.length - 8 > 1 ? "s" : ""}…
              </li>
            ) : null}
            {queue.length <= 1 ? <li className="text-sm text-ink-2">{queue.length === 1 ? "C'est la dernière carte." : "File vide."}</li> : null}
          </ol>
          {done.length > 0 ? (
            <>
              <h3 className="mt-5 mb-2">Déjà revues</h3>
              <ul className="m-0 flex list-none flex-col gap-1.5 p-0 text-sm">
                {done.slice(-5).map((d) => (
                  <li key={d.item.id} className="flex items-start gap-2">
                    {d.knew ? (
                      <Check className="mt-0.5 size-4 flex-none text-success" aria-hidden="true" />
                    ) : (
                      <RotateCcw className="mt-0.5 size-4 flex-none text-accent" aria-hidden="true" />
                    )}
                    <span>
                      <span lang="es">{d.item.front}</span>
                      <span className="block text-[12.5px] text-ink-3">revient le {longDate(d.next).toLowerCase()}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </>
          ) : null}
        </aside>
      </div>
    </>
  );
}
