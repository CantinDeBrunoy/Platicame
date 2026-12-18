import { ChevronDown, Download, Target, ArrowRight, Check } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { Period, ReportCard, SessionMode, SessionReport, SkillId } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { DEMO_SESSION_DETAIL } from "@/api/mocks/data";
import { duration, longDate, parseDate, shortDate } from "@/lib/format";
import { SKILL_WEIGHTS, formatGrade, gradeBand, mean, weightedAverage } from "@/lib/grades";
import { MASTERY_THRESHOLD, skillLevel } from "@/lib/levels";
import { MODE_LABEL, SKILL_ABBR, SKILL_LABEL, SKILL_ORDER, SKILL_SHORT } from "@/lib/labels";
import { cn } from "@/lib/cn";
import { Button } from "@/ui/Button";
import { GradePill, LevelBadge, TrendIcon } from "@/ui/badges";
import { Segmented, Tabs, TabsContent, TabsList, TabsTrigger } from "@/ui/Tabs";
import { ErrorState, Loading } from "@/ui/states";

type Tab = "notes" | "progression" | "bulletins" | "examens";
const TABS: { id: Tab; label: string }[] = [
  { id: "notes", label: "Notes" },
  { id: "progression", label: "Progression" },
  { id: "bulletins", label: "Bulletins" },
  { id: "examens", label: "Examens" },
];

/** Carnet de notes (maquette 04) : notes, progression, bulletins, examens. */
export function Gradebook() {
  const { tab } = useParams();
  const navigate = useNavigate();
  const current: Tab = TABS.some((t) => t.id === tab) ? (tab as Tab) : "notes";
  const sessions = useApi(() => api.getSessions({ limit: 200 }), []);

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Ton suivi</p>
          <h1>Carnet de notes</h1>
        </div>
        <Button onClick={() => window.print()}>
          <Download className="size-4" aria-hidden="true" />
          {current === "bulletins" ? "Exporter le bulletin" : "Exporter"}
        </Button>
      </header>
      <Tabs value={current} onValueChange={(v) => navigate(v === "notes" ? "/carnet" : `/carnet/${v}`, { replace: true })}>
        <TabsList aria-label="Sections du carnet">
          {TABS.map((t) => (
            <TabsTrigger key={t.id} value={t.id}>
              {t.label}
            </TabsTrigger>
          ))}
        </TabsList>
        <div className="mt-6">
          <TabsContent value="notes">
            {sessions.loading ? (
              <Loading />
            ) : sessions.error ? (
              <ErrorState error={sessions.error} onRetry={sessions.reload} />
            ) : (
              <NotesTab sessions={sessions.data ?? []} />
            )}
          </TabsContent>
          <TabsContent value="progression">{sessions.loading ? <Loading /> : <ProgressionTab sessions={sessions.data ?? []} />}</TabsContent>
          <TabsContent value="bulletins">
            <BulletinsTab />
          </TabsContent>
          <TabsContent value="examens">
            <ExamsTab />
          </TabsContent>
        </div>
      </Tabs>
    </>
  );
}

// ---------------------------------------------------------------------------
// Onglet Notes
// ---------------------------------------------------------------------------

type Sort = "date-desc" | "date-asc" | "grade-desc" | "grade-asc";
const SORT_LABEL: Record<Sort, string> = {
  "date-desc": "Date (récent d'abord)",
  "date-asc": "Date (ancien d'abord)",
  "grade-desc": "Note (meilleure d'abord)",
  "grade-asc": "Note (plus basse d'abord)",
};

function monthKey(iso: string) {
  const d = parseDate(iso);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}
function monthLabel(key: string) {
  const [y, m] = key.split("-").map(Number);
  const s = new Date(y, m - 1, 1).toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function Select<V extends string>({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: V;
  onChange: (v: V) => void;
  options: { value: V; label: string }[];
}) {
  return (
    <label className="flex flex-col gap-1.5 text-sm font-medium max-sm:w-full">
      {label}
      <span className="relative">
        <select
          value={value}
          onChange={(e) => onChange(e.target.value as V)}
          className="min-h-11 w-full min-w-[180px] appearance-none rounded-[14px] border border-line bg-raised py-2 pr-10 pl-3.5 text-[15px] max-sm:min-w-0"
        >
          {options.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
        <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2" aria-hidden="true" />
      </span>
    </label>
  );
}

function sessionLink(s: SessionReport) {
  return s.mode === "exam" ? `/examen/bulletin/${encodeURIComponent(s.sessionId)}` : `/bilan/${encodeURIComponent(s.sessionId)}`;
}

export function NotesTab({ sessions }: { sessions: SessionReport[] }) {
  const [mode, setMode] = useState<SessionMode | "all">("all");
  const months = useMemo(() => [...new Set(sessions.map((s) => monthKey(s.date)))].sort().reverse(), [sessions]);
  const [month, setMonth] = useState<string>("all");
  const [sort, setSort] = useState<Sort>("date-desc");

  const rows = useMemo(() => {
    const filtered = sessions.filter((s) => (mode === "all" || s.mode === mode) && (month === "all" || monthKey(s.date) === month));
    const by = {
      "date-desc": (a: SessionReport, b: SessionReport) => parseDate(b.date).getTime() - parseDate(a.date).getTime(),
      "date-asc": (a: SessionReport, b: SessionReport) => parseDate(a.date).getTime() - parseDate(b.date).getTime(),
      "grade-desc": (a: SessionReport, b: SessionReport) => b.grade20 - a.grade20,
      "grade-asc": (a: SessionReport, b: SessionReport) => a.grade20 - b.grade20,
    }[sort];
    return [...filtered].sort(by);
  }, [sessions, mode, month, sort]);

  const total = rows.reduce((a, s) => a + s.durationSec, 0);
  const avg = (skill?: SkillId) =>
    mean(rows.map((s) => (skill ? s.skills.find((x) => x.skill === skill)?.grade20 : s.grade20)).filter((v): v is number => v !== undefined));

  const modes: (SessionMode | "all")[] = ["all", "free", "roleplay", "debate", "review", "exam"];
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end gap-3">
        <Select
          label="Mode"
          value={mode}
          onChange={setMode}
          options={modes.map((m) => ({ value: m, label: m === "all" ? "Tous les modes" : MODE_LABEL[m] }))}
        />
        <Select
          label="Période"
          value={month}
          onChange={setMonth}
          options={[{ value: "all", label: "Toutes les périodes" }, ...months.map((m) => ({ value: m, label: monthLabel(m) }))]}
        />
        <Select
          label="Trier par"
          value={sort}
          onChange={setSort}
          options={(Object.keys(SORT_LABEL) as Sort[]).map((s) => ({ value: s, label: SORT_LABEL[s] }))}
        />
        <p className="m-0 self-center text-sm text-ink-2 sm:ml-auto" aria-live="polite">
          {rows.length} séance{rows.length > 1 ? "s" : ""} · {duration(total)} de conversation
        </p>
      </div>

      {rows.length === 0 ? (
        <p className="rounded-card border border-line bg-surface p-6 text-ink-2">Aucune séance pour ces filtres.</p>
      ) : (
        <div className="overflow-x-auto rounded-card border border-line bg-surface">
          <table className="w-full min-w-[920px] border-collapse text-left">
            <caption className="sr-only">Notes de chaque séance, sur 20</caption>
            <thead>
              <tr className="border-b border-line text-xs font-semibold tracking-[0.06em] text-ink-2 uppercase">
                <th scope="col" className="px-3.5 py-3.5">
                  Date
                </th>
                <th scope="col" className="px-3.5">
                  Mode
                </th>
                <th scope="col" className="px-3.5">
                  Durée
                </th>
                <th scope="col" className="px-2 text-center">
                  Note
                </th>
                {SKILL_ORDER.map((id) => (
                  <th key={id} scope="col" className="px-2 text-center">
                    <abbr title={SKILL_LABEL[id]} className="no-underline">
                      {SKILL_ABBR[id]}
                    </abbr>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => (
                <tr key={s.sessionId} className={cn("border-b border-line", s.mode === "exam" && "bg-accent-soft/40")}>
                  <th scope="row" className="px-3.5 py-3 font-semibold whitespace-nowrap">
                    {shortDate(s.date)}
                  </th>
                  <td className="px-3.5 py-3">
                    <Link
                      to={sessionLink(s)}
                      className={cn("font-semibold no-underline hover:underline", s.mode === "exam" ? "text-[var(--level-c2-ink)]" : "text-ink")}
                    >
                      {s.mode === "exam" ? "Examen de départ" : MODE_LABEL[s.mode]}
                    </Link>
                    {DEMO_SESSION_DETAIL[s.sessionId] || s.mode === "exam" ? (
                      <span className="block text-[13px] text-ink-2">{s.mode === "exam" ? `Résultat ${s.targetLevel}` : DEMO_SESSION_DETAIL[s.sessionId]}</span>
                    ) : null}
                  </td>
                  <td className="px-3.5 py-3 whitespace-nowrap text-ink-2">{duration(s.durationSec)}</td>
                  <td className="px-2 py-3 text-center">
                    <GradePill grade={s.grade20} />
                  </td>
                  {SKILL_ORDER.map((id) => {
                    const g = s.skills.find((x) => x.skill === id)?.grade20;
                    return (
                      <td key={id} className="px-2 py-3 text-center">
                        {g !== undefined ? <GradePill grade={g} /> : "—"}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="font-bold">
                <th scope="row" className="px-3.5 py-3.5">
                  Moyenne
                </th>
                <td className="px-3.5">
                  {rows.length} séance{rows.length > 1 ? "s" : ""}
                </td>
                <td className="px-3.5 whitespace-nowrap">{duration(total)}</td>
                <td className="px-2 text-center">{avg() !== null ? <GradePill grade={avg() as number} /> : "—"}</td>
                {SKILL_ORDER.map((id) => {
                  const a = avg(id);
                  return (
                    <td key={id} className="px-2 text-center">
                      {a !== null ? <GradePill grade={a} /> : "—"}
                    </td>
                  );
                })}
              </tr>
            </tfoot>
          </table>
        </div>
      )}
      <GradeLegend />
    </div>
  );
}

export function GradeLegend() {
  return (
    <div className="flex flex-col gap-2">
      <p className="m-0 flex flex-wrap gap-2" aria-label="Légende des couleurs de notes">
        <span className="g g-low">&lt; 8</span>
        <span className="g g-mid">8 – 11,9</span>
        <span className="g g-ok">12 – 15,9</span>
        <span className="g g-top">≥ 16 ★</span>
      </p>
      <p className="m-0 text-[13px] text-ink-2">
        12 = niveau visé maîtrisé · 16 = au-dessus · moyenne pondérée : compréhension, aisance, grammaire 20 % ; vocabulaire, interaction 15 % ; prononciation
        10 %
      </p>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Onglet Progression
// ---------------------------------------------------------------------------

const LINE_COLORS: Record<SkillId, string> = {
  listening: "var(--level-a1-solid)",
  fluency: "var(--accent)",
  grammar: "var(--level-b2-solid)",
  vocabulary: "var(--success)",
  pronunciation: "var(--highlight)",
  interaction: "var(--level-c2-solid)",
};

function ProgressionTab({ sessions }: { sessions: SessionReport[] }) {
  const { data: profile } = useProfile();
  const chrono = [...sessions].sort((a, b) => parseDate(a.date).getTime() - parseDate(b.date).getTime());
  // Moyenne glissante (3 dernières séances) par compétence.
  const data = chrono.map((s, i) => {
    const window = chrono.slice(Math.max(0, i - 2), i + 1);
    const row: Record<string, string | number> = { date: shortDate(s.date) };
    for (const id of SKILL_ORDER) {
      const v = mean(window.map((w) => w.skills.find((x) => x.skill === id)?.grade20).filter((g): g is number => g !== undefined));
      if (v !== null) row[id] = Math.round(v * 10) / 10;
    }
    return row;
  });
  const general = weightedAverage(profile?.skills ?? []);
  return (
    <div className="flex flex-col gap-6">
      <section className="rounded-card border border-line bg-surface p-[22px]" aria-labelledby="prog-title">
        <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="prog-title">Moyennes par compétence</h2>
          <span className="text-[13px] text-ink-3">moyenne glissante sur 3 séances · trait pointillé : 12, niveau maîtrisé</span>
        </div>
        {data.length < 2 ? (
          <p className="text-ink-2">Il faut au moins deux séances pour tracer une courbe.</p>
        ) : (
          <div className="h-[340px]" role="img" aria-label="Courbes des moyennes par compétence au fil des séances">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: -18 }}>
                <CartesianGrid stroke="var(--line)" vertical={false} />
                <XAxis dataKey="date" tick={{ fill: "var(--ink-2)", fontSize: 12 }} stroke="var(--line)" />
                <YAxis domain={[6, 20]} ticks={[8, 12, 16, 20]} tick={{ fill: "var(--ink-2)", fontSize: 12 }} stroke="var(--line)" />
                <ReferenceLine y={MASTERY_THRESHOLD} stroke="var(--success)" strokeDasharray="4 4" />
                <Tooltip
                  contentStyle={{ background: "var(--raised)", border: "1px solid var(--line)", borderRadius: 12, color: "var(--ink)" }}
                  formatter={(v, name) => [formatGrade(Number(v)), SKILL_SHORT[name as SkillId] ?? String(name)]}
                />
                <Legend formatter={(name: string) => <span className="text-ink-2">{SKILL_SHORT[name as SkillId]}</span>} />
                {SKILL_ORDER.map((id) => (
                  <Line key={id} type="monotone" dataKey={id} stroke={LINE_COLORS[id]} strokeWidth={2} dot={{ r: 3 }} isAnimationActive={false} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </section>
      <section className="rounded-card border border-line bg-surface p-[22px]" aria-labelledby="cefr-title">
        <h2 id="cefr-title" className="mb-4">
          Évolution du niveau CECR
        </h2>
        {profile ? (
          <div className="flex flex-col gap-4">
            <p className="m-0 flex flex-wrap items-center gap-3">
              Niveau global : <LevelBadge level={profile.globalLevel} /> <span className="text-ink-2">(il ne change que par un examen de passage)</span>
              {general !== null ? (
                <>
                  · moyenne pondérée actuelle <GradePill grade={general} />
                </>
              ) : null}
            </p>
            <ul className="m-0 grid list-none gap-2 p-0 sm:grid-cols-2 lg:grid-cols-3">
              {SKILL_ORDER.map((id) => {
                const s = profile.skills.find((x) => x.skill === id);
                if (!s) return null;
                return (
                  <li key={id} className="flex items-center gap-2.5 rounded-[14px] bg-bg px-3.5 py-2.5">
                    <span className="flex-1">{SKILL_LABEL[id]}</span>
                    <LevelBadge level={skillLevel(s.grade20, profile.globalLevel)} />
                    <TrendIcon trend={s.trend} />
                  </li>
                );
              })}
            </ul>
          </div>
        ) : null}
      </section>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Onglet Bulletins
// ---------------------------------------------------------------------------

function BulletinsTab() {
  const [period, setPeriod] = useState<Period>("week");
  const cards = useApi(() => api.getReportCards(period), [period]);
  const [selected, setSelected] = useState<string | null>(null);
  const list = cards.data ?? [];
  const current =
    list.find((c) => c.id === selected) ??
    list.find((c) => c.averageGrade20 !== null && c.sessionsCount > 0 && c.endDate < new Date().toISOString().slice(0, 10)) ??
    list[0];

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[260px_1fr]">
      <div className="flex flex-col gap-3">
        <Segmented
          label="Période des bulletins"
          value={period}
          onChange={(p) => {
            setPeriod(p);
            setSelected(null);
          }}
          options={[
            { value: "week", label: "Semaine" },
            { value: "month", label: "Mois" },
          ]}
        />
        {cards.loading ? <Loading /> : null}
        {cards.error ? <ErrorState error={cards.error} onRetry={cards.reload} /> : null}
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {list.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => setSelected(c.id)}
                aria-current={current?.id === c.id ? "true" : undefined}
                className={cn(
                  "w-full rounded-[16px] border px-4 py-3 text-left",
                  current?.id === c.id ? "border-line-strong bg-raised" : "border-line bg-surface hover:border-line-strong",
                )}
              >
                <span className="block">{c.label}</span>
                <span className="text-[13px] text-ink-2">
                  {c.sessionsCount} séance{c.sessionsCount > 1 ? "s" : ""}
                  {c.averageGrade20 !== null ? ` · moyenne ${formatGrade(c.averageGrade20)}` : ""}
                </span>
              </button>
            </li>
          ))}
        </ul>
        {!cards.loading && list.length === 0 ? (
          <p className="text-sm text-ink-2">Aucun bulletin pour l'instant : il est prêt à la fin de chaque période.</p>
        ) : null}
      </div>
      {current ? <ReportCardSheet card={current} /> : null}
    </div>
  );
}

export function ReportCardSheet({ card }: { card: ReportCard }) {
  const { data: profile } = useProfile();
  const level = profile?.globalLevel ?? "B1.1";
  const range = `du ${parseDate(card.startDate).getDate()} au ${longDate(card.endDate, true).replace(/^\S+ /, "")}`;
  return (
    <article className="rounded-card border border-line bg-raised p-10 max-md:p-5" aria-labelledby="rc-title">
      <header className="flex flex-wrap items-start justify-between gap-4 border-b-2 border-ink pb-6">
        <div>
          <p className="eyebrow">{card.period === "week" ? "Bulletin hebdomadaire" : "Bulletin mensuel"}</p>
          <h2 id="rc-title" className="text-[30px] max-md:text-[24px]">
            {card.label}
          </h2>
          <p className="m-0 mt-1 flex flex-wrap items-center gap-1.5 text-ink-2">
            {profile?.name ? `${profile.name} · ` : ""}
            {range} · niveau <LevelBadge level={level} />
          </p>
        </div>
        <div className="text-right">
          <p className="eyebrow mb-1.5">Moyenne générale</p>
          {card.averageGrade20 !== null ? <GradePill grade={card.averageGrade20} size="lg" /> : <span className="text-ink-2">—</span>}
        </div>
      </header>
      <dl className="my-6 flex flex-wrap gap-8">
        <div>
          <dd className="m-0 font-display text-2xl font-bold num">{card.sessionsCount}</dd>
          <dt className="text-[13px] text-ink-2">séances</dt>
        </div>
        <div>
          <dd className="m-0 font-display text-2xl font-bold num">{duration(card.totalMinutes * 60)}</dd>
          <dt className="text-[13px] text-ink-2">de conversation</dt>
        </div>
      </dl>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[520px] border-collapse text-left">
          <caption className="sr-only">Moyenne par compétence</caption>
          <thead>
            <tr className="border-b-2 border-ink text-xs font-semibold tracking-[0.06em] text-ink-2 uppercase">
              <th scope="col" className="px-2.5 py-3">
                Compétence
              </th>
              <th scope="col" className="px-2.5 text-center">
                Coef.
              </th>
              <th scope="col" className="px-2.5 text-center">
                Moyenne
              </th>
              <th scope="col" className="px-2.5 text-center">
                Niveau
              </th>
              <th scope="col" className="px-2.5 text-center">
                Évolution
              </th>
            </tr>
          </thead>
          <tbody>
            {SKILL_ORDER.map((id) => {
              const s = card.skills.find((x) => x.skill === id);
              if (!s) return null;
              return (
                <tr key={id} className="border-b border-line">
                  <th scope="row" className="px-2.5 py-3 font-medium">
                    {SKILL_LABEL[id]}
                  </th>
                  <td className="px-2.5 text-center num">{Math.round(SKILL_WEIGHTS[id] * 100)} %</td>
                  <td className="px-2.5 text-center">
                    <GradePill grade={s.grade20} />
                  </td>
                  <td className="px-2.5 text-center">
                    <LevelBadge level={skillLevel(s.grade20, level)} />
                  </td>
                  <td className="px-2.5 text-center">
                    <TrendIcon trend={s.trend} />
                  </td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-ink">
              <th scope="row" className="px-2.5 py-3.5 font-bold">
                Moyenne générale
              </th>
              <td className="px-2.5 text-center font-bold">100 %</td>
              <td className="px-2.5 text-center">{card.averageGrade20 !== null ? <GradePill grade={card.averageGrade20} /> : "—"}</td>
              <td className="px-2.5 text-center">
                <LevelBadge level={level} />
              </td>
              <td />
            </tr>
          </tfoot>
        </table>
      </div>
      <section className="mt-6 rounded-card bg-bg p-5" aria-labelledby="ap-title">
        <p id="ap-title" className="eyebrow mb-1.5">
          Appréciation générale de Profe
        </p>
        <p className="m-0 text-[16px] leading-[1.7]">{card.appreciationFr}</p>
      </section>
      <div className="mt-6 grid gap-6 sm:grid-cols-2">
        <section aria-labelledby="st-title">
          <p id="st-title" className="eyebrow mb-3">
            Points forts
          </p>
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {card.strengthsFr.map((t) => (
              <li key={t} className="flex gap-2.5">
                <Check className="mt-1 size-4 flex-none text-success" aria-hidden="true" />
                {t}
              </li>
            ))}
          </ul>
        </section>
        <section aria-labelledby="wk-title">
          <p id="wk-title" className="eyebrow mb-3">
            Axes de travail
          </p>
          <ul className="m-0 flex list-none flex-col gap-3 p-0">
            {card.weaknessesFr.map((t) => (
              <li key={t} className="flex gap-2.5">
                <ArrowRight className="mt-1 size-4 flex-none text-accent" aria-hidden="true" />
                {t}
              </li>
            ))}
          </ul>
        </section>
      </div>
      <div className="mt-6 flex gap-3 rounded-[16px] border border-dashed border-line-strong p-4">
        <Target className="mt-1 size-5 flex-none text-accent" aria-hidden="true" />
        <p className="m-0">
          <b>
            Objectif de {card.period === "week" ? "la semaine" : "du mois"} prochain{card.period === "week" ? "e" : ""}
          </b>
          <br />
          <span className="text-ink-2">{card.objectiveFr}</span>
        </p>
      </div>
    </article>
  );
}

// ---------------------------------------------------------------------------
// Onglet Examens
// ---------------------------------------------------------------------------

function ExamsTab() {
  const exams = useApi(() => api.getExams(), []);
  if (exams.loading) return <Loading />;
  if (exams.error) return <ErrorState error={exams.error} onRetry={exams.reload} />;
  const list = exams.data ?? [];
  if (list.length === 0) return <p className="text-ink-2">Pas encore d'examen. L'examen de départ te situe : il dure une vingtaine de minutes.</p>;
  return (
    <ul className="m-0 grid list-none gap-4 p-0 md:grid-cols-2">
      {list.map((e) => (
        <li key={e.sessionId}>
          <Link
            to={`/examen/bulletin/${encodeURIComponent(e.sessionId)}`}
            className="flex items-center gap-4 rounded-card border border-line bg-surface p-5 text-ink no-underline hover:border-line-strong"
          >
            <LevelBadge level={e.resultLevel} size="xl" />
            <span className="flex-1">
              <b className="block">{e.examType === "placement" ? "Examen de départ" : "Examen de passage"}</b>
              <span className="text-sm text-ink-2">
                {longDate(e.date, true)} · {duration(e.durationSec)}
              </span>
            </span>
            <span className={cn("g", `g-${gradeBand(e.grade20)}`)}>{formatGrade(e.grade20)}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
