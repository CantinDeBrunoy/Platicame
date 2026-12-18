import { ChevronDown, Clock, MapPin, Phone } from "lucide-react";
import { useMemo, useState } from "react";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { Scenario } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { LEVELS, cefrOf } from "@/lib/levels";
import { cn } from "@/lib/cn";
import { ButtonLink } from "@/ui/Button";
import { LevelBadge } from "@/ui/badges";
import { ErrorState, Loading } from "@/ui/states";

/** Scénarios et personnages (écran 9, sans maquette) : jeux de rôle en Amérique latine. */
export function Scenarios() {
  const list = useApi(() => api.getScenarios(), []);
  const { data: profile } = useProfile();
  const [country, setCountry] = useState("all");
  const [mineOnly, setMineOnly] = useState(false);
  const countries = useMemo(() => [...new Set((list.data ?? []).map((s) => s.country))].sort(), [list.data]);
  if (list.loading) return <Loading />;
  if (list.error || !list.data) return <ErrorState error={list.error ?? new Error("Scénarios introuvables.")} onRetry={list.reload} />;
  const myIdx = profile ? LEVELS.indexOf(cefrOf(profile.globalLevel)) : 5;
  const shown = list.data.filter((s) => (country === "all" || s.country === country) && (!mineOnly || LEVELS.indexOf(s.minLevel) <= myIdx));

  return (
    <>
      <header>
        <p className="eyebrow">Jeux de rôle</p>
        <h1>Scénarios et personnages</h1>
        <p className="m-0 mt-1 max-w-[680px] text-ink-2">
          Des situations de la vie réelle, de Mexico à Buenos Aires. Chaque personnage a son accent et son caractère : Profe s'efface et joue le rôle.
        </p>
      </header>
      <div className="flex flex-wrap items-end gap-4">
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          Pays
          <span className="relative">
            <select
              value={country}
              onChange={(e) => setCountry(e.target.value)}
              className="min-h-11 min-w-[200px] appearance-none rounded-[14px] border border-line bg-raised py-2 pr-10 pl-3.5 text-[15px]"
            >
              <option value="all">Tous les pays</option>
              {countries.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2" aria-hidden="true" />
          </span>
        </label>
        <label className="flex min-h-11 items-center gap-2.5 text-[15px]">
          <input type="checkbox" checked={mineOnly} onChange={(e) => setMineOnly(e.target.checked)} className="size-5 accent-[var(--accent)]" />
          Seulement ceux de mon niveau {profile ? `(${cefrOf(profile.globalLevel)} et moins)` : ""}
        </label>
        <p className="m-0 ml-auto text-sm text-ink-2" aria-live="polite">
          {shown.length} scénario{shown.length > 1 ? "s" : ""}
        </p>
      </div>
      <ul className="m-0 grid list-none gap-5 p-0 md:grid-cols-2 xl:grid-cols-3">
        {shown.map((s) => (
          <ScenarioCard key={s.id} s={s} above={LEVELS.indexOf(s.minLevel) > myIdx} />
        ))}
      </ul>
    </>
  );
}

function initials(name: string) {
  return name
    .replace(/^(Don|Doña|Dra\.|Dr\.)\s+/, "")
    .split(/\s+/)
    .map((w) => w.charAt(0))
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

function ScenarioCard({ s, above }: { s: Scenario; above: boolean }) {
  return (
    <li className="flex flex-col gap-4 rounded-card border border-line bg-surface p-[22px]">
      <div className="flex items-center gap-2 text-sm text-ink-2">
        <MapPin className="size-4 text-accent" aria-hidden="true" />
        {s.city}, {s.country}
        <span className="ml-auto inline-flex items-center gap-1">
          <Clock className="size-4" aria-hidden="true" />~{s.durationMin} min
        </span>
      </div>
      <div className="flex items-start gap-2">
        <h2 className="flex-1 text-lg">{s.title}</h2>
        <LevelBadge level={s.minLevel} />
      </div>
      <p className="m-0 text-ink-2">{s.descriptionFr}</p>
      <div className="flex items-center gap-3 rounded-[16px] bg-bg p-3.5">
        <span
          className="flex size-12 flex-none items-center justify-center rounded-full bg-accent-soft font-display text-lg font-bold text-accent-strong"
          aria-hidden="true"
        >
          {initials(s.character.name)}
        </span>
        <p className="m-0 text-sm">
          <b>{s.character.name}</b> · <span className="text-ink-2">accent {s.character.accent}</span>
          <br />
          <span className="text-ink-2">{s.character.personalityFr}</span>
        </p>
      </div>
      <details className="group text-sm">
        <summary className="cursor-pointer list-none font-semibold text-accent-strong marker:hidden">
          <span className="inline-flex items-center gap-1">
            La situation <ChevronDown className="size-4 transition-transform group-open:rotate-180" aria-hidden="true" />
          </span>
        </summary>
        <dl className="mt-2 flex flex-col gap-2" lang="es">
          <div>
            <dt className="font-semibold" lang="fr">
              Situation
            </dt>
            <dd className="m-0 text-ink-2">{s.situationEs}</dd>
          </div>
          <div>
            <dt className="font-semibold" lang="fr">
              Ta mission
            </dt>
            <dd className="m-0 text-ink-2">{s.goalEs}</dd>
          </div>
        </dl>
      </details>
      <div className="mt-auto flex flex-col gap-1.5">
        <ButtonLink to={`/appel?mode=roleplay&scenario=${encodeURIComponent(s.id)}`} variant={above ? "outline" : "primary"} className={cn("w-full")}>
          <Phone className="size-4" aria-hidden="true" />
          Appeler {s.character.name}
        </ButtonLink>
        {above ? <p className="m-0 text-center text-[13px] text-ink-3">Au-dessus de ton niveau : ça va piquer, mais c'est permis.</p> : null}
      </div>
    </li>
  );
}
