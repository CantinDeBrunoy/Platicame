// Mise en forme des dates et durées, en français.

const TZ_OPTS = {} as const;

export function parseDate(iso: string): Date {
  // « AAAA-MM-JJ » seul : date locale (et non minuit UTC).
  if (/^\d{4}-\d{2}-\d{2}$/.test(iso)) {
    const [y, m, d] = iso.split("-").map(Number);
    return new Date(y, m - 1, d);
  }
  return new Date(iso);
}

/** « mer. 16 déc. » */
export function shortDate(iso: string): string {
  return parseDate(iso).toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "short", ...TZ_OPTS });
}

/** « Mercredi 16 décembre » */
export function longDate(iso: string, withYear = false): string {
  const s = parseDate(iso).toLocaleDateString("fr-FR", {
    weekday: "long",
    day: "numeric",
    month: "long",
    ...(withYear ? { year: "numeric" } : {}),
  });
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** « 19 h 05 » */
export function timeOfDay(iso: string): string {
  const d = parseDate(iso);
  return `${d.getHours()} h ${String(d.getMinutes()).padStart(2, "0")}`;
}

/** « 12 min 40 », « 1 h 05 » */
export function duration(sec: number): string {
  const s = Math.max(0, Math.round(sec));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const r = s % 60;
  if (h > 0) return `${h} h ${String(m).padStart(2, "0")}`;
  if (m === 0) return `${r} s`;
  return r === 0 ? `${m} min` : `${m} min ${String(r).padStart(2, "0")}`;
}

/** Minuteur « 07:42 » */
export function clock(sec: number): string {
  const s = Math.max(0, Math.floor(sec));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

/** « 2 340 » (espace fine insécable des milliers) */
export function formatInt(n: number): string {
  return n.toLocaleString("fr-FR").replace(/\u202f|\u00a0/g, "\u202f");
}

/** « à l'instant », « il y a 2 min » */
export function ago(fromMs: number, nowMs: number): string {
  const min = Math.floor((nowMs - fromMs) / 60000);
  if (min < 1) return "à l'instant";
  if (min < 60) return `il y a ${min} min`;
  return `il y a ${Math.floor(min / 60)} h`;
}
