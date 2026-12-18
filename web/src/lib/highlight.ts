import type { ErrorItem } from "@/api/types";

/** Découpe `text` en morceaux, en surlignant les fautes (`original`) de la ligne. */
export function highlightErrors(text: string, errors: Pick<ErrorItem, "id" | "original">[]): { text: string; errorId?: string }[] {
  const marks: { start: number; end: number; id: string }[] = [];
  const lower = text.toLowerCase();
  for (const e of errors) {
    const needle = e.original.trim().toLowerCase();
    if (!needle) continue;
    const at = lower.indexOf(needle);
    if (at >= 0 && !marks.some((m) => at < m.end && at + needle.length > m.start)) marks.push({ start: at, end: at + needle.length, id: e.id });
  }
  marks.sort((a, b) => a.start - b.start);
  const out: { text: string; errorId?: string }[] = [];
  let pos = 0;
  for (const m of marks) {
    if (m.start > pos) out.push({ text: text.slice(pos, m.start) });
    out.push({ text: text.slice(m.start, m.end), errorId: m.id });
    pos = m.end;
  }
  if (pos < text.length) out.push({ text: text.slice(pos) });
  return out;
}
