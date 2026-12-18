// Prononciation d'un mot avec la synthèse vocale du navigateur (voix locales uniquement),
// ou le fichier audio fourni par le backend (VocabItem.audioUrl).

const LATAM = ["es-MX", "es-US", "es-419", "es-CO", "es-AR", "es-CL", "es-PE"];

function pickVoice(): SpeechSynthesisVoice | null {
  const voices = window.speechSynthesis?.getVoices() ?? [];
  const local = voices.filter((v) => v.localService);
  for (const lang of LATAM) {
    const v = local.find((x) => x.lang === lang || x.lang.replace("_", "-") === lang);
    if (v) return v;
  }
  return local.find((v) => v.lang.startsWith("es") && !v.lang.endsWith("ES")) ?? local.find((v) => v.lang.startsWith("es")) ?? null;
}

export function canSpeak(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

export function speak(text: string, audioUrl?: string): void {
  if (audioUrl) {
    void new Audio(audioUrl).play().catch(() => undefined);
    return;
  }
  if (!canSpeak()) return;
  const u = new SpeechSynthesisUtterance(text);
  const voice = pickVoice();
  if (voice) u.voice = voice;
  u.lang = voice?.lang ?? "es-MX";
  u.rate = 0.9;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(u);
}
