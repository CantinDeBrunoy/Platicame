import { ArrowLeft, ArrowRight, Check, Headphones, Mic, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import type { AccentId, GoalId, OnboardingRequest } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { Wordmark } from "@/layout/Wordmark";
import { ACCENT_LABEL, GOAL_LABEL } from "@/lib/labels";
import { speak } from "@/lib/speech";
import { cn } from "@/lib/cn";
import { Button } from "@/ui/Button";
import { ProfeScene } from "@/ui/Profe";
import { SelectField } from "@/ui/controls";

const ACCENTS = Object.keys(ACCENT_LABEL) as AccentId[];
const GOALS = Object.keys(GOAL_LABEL) as GoalId[];
const STEPS = ["Bienvenue", "Tes choix", "Test du micro"];

/** Onboarding (écran 1, premier lancement) : bienvenue, choix, test micro, puis examen. */
export function Onboarding() {
  const navigate = useNavigate();
  const profile = useProfile();
  const voices = useApi(() => api.getVoices(), []);
  const [step, setStep] = useState(0);
  const [form, setForm] = useState<OnboardingRequest>({ name: "", accent: "neutral", voice: "", goal: "travel", dailyMinutes: 20 });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [headset, setHeadset] = useState(false);
  const voice = form.voice || voices.data?.[0]?.id || "";

  const finish = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.putOnboarding({ ...form, name: form.name.trim(), voice });
      profile.reload();
      navigate("/examen?type=placement");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center bg-bg px-4 py-8">
      <Wordmark className="mb-6" />
      <ol className="mb-6 flex gap-2" aria-label="Étapes">
        {STEPS.map((label, i) => (
          <li key={label} aria-current={i === step ? "step" : undefined} className="flex items-center gap-2 text-sm">
            <span
              className={cn(
                "flex size-7 items-center justify-center rounded-full border font-bold",
                i < step
                  ? "border-success bg-success text-on-success"
                  : i === step
                    ? "border-accent bg-accent text-on-accent"
                    : "border-line-strong text-ink-2",
              )}
            >
              {i < step ? <Check className="size-4" aria-hidden="true" /> : i + 1}
            </span>
            <span className={cn("max-sm:sr-only", i === step ? "font-semibold" : "text-ink-2")}>{label}</span>
            {i < STEPS.length - 1 ? <span className="mx-1 h-px w-8 bg-line-strong" aria-hidden="true" /> : null}
          </li>
        ))}
      </ol>

      <main className="w-full max-w-[720px] rounded-card border border-line bg-surface p-8 max-md:p-5">
        {step === 0 ? (
          <section aria-labelledby="w-title" className="flex flex-col gap-6">
            <div className="flex items-center gap-5 max-sm:flex-col max-sm:text-center" data-state="listening">
              <div className="portrait-rings">
                <div className="portrait !size-[120px]">
                  <ProfeScene />
                </div>
              </div>
              <div>
                <h1 id="w-title">Bienvenue !</h1>
                <p className="m-0 text-lg" lang="es">
                  « ¡Hola! Soy Profe. Vamos a platicar mucho, tú y yo. »
                </p>
                <p className="m-0 mt-1 text-ink-2">Ton prof d'espagnol d'Amérique latine, en appel vocal, 100 % sur ton ordinateur.</p>
              </div>
            </div>
            <ol className="m-0 grid list-none gap-3 p-0 sm:grid-cols-3">
              {[
                ["Tu passes un examen de départ", "Une vingtaine de minutes, à l'oral."],
                ["Profe te situe", "Un niveau par compétence, de A1 à C2."],
                ["On progresse ensemble par appels", "Des conversations, des notes et un bulletin."],
              ].map(([t, d], i) => (
                <li key={t} className="rounded-[18px] bg-bg p-4">
                  <span className="mb-2 flex size-7 items-center justify-center rounded-full bg-highlight-soft font-bold">{i + 1}</span>
                  <b>{t}</b>
                  <p className="m-0 text-sm text-ink-2">{d}</p>
                </li>
              ))}
            </ol>
            <Button variant="primary" size="lg" className="self-end" onClick={() => setStep(1)}>
              Commencer
              <ArrowRight className="size-5" aria-hidden="true" />
            </Button>
          </section>
        ) : null}

        {step === 1 ? (
          <form
            aria-labelledby="c-title"
            className="flex flex-col gap-5"
            onSubmit={(e) => {
              e.preventDefault();
              if (form.name.trim()) setStep(2);
            }}
          >
            <h1 id="c-title">Faisons connaissance</h1>
            <label className="flex flex-col gap-1.5 font-semibold">
              Ton prénom
              <input
                required
                maxLength={60}
                autoComplete="given-name"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="min-h-11 rounded-[14px] border border-line bg-raised px-3.5 font-normal"
              />
            </label>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="accent" className="font-semibold">
                Accent préféré
              </label>
              <SelectField id="accent" value={form.accent} onChange={(v) => setForm({ ...form, accent: v as AccentId })}>
                {ACCENTS.map((a) => (
                  <option key={a} value={a}>
                    {ACCENT_LABEL[a]}
                    {a === "neutral" ? " (par défaut)" : ""}
                  </option>
                ))}
              </SelectField>
            </div>
            <fieldset className="m-0 flex flex-col gap-2 border-0 p-0">
              <legend className="mb-1.5 font-semibold">Voix du prof</legend>
              <div className="grid gap-2 sm:grid-cols-3">
                {(voices.data ?? []).map((v) => (
                  <label
                    key={v.id}
                    className={cn(
                      "flex items-center gap-2 rounded-[14px] border p-2.5",
                      voice === v.id ? "border-accent bg-accent-soft" : "border-line bg-raised",
                    )}
                  >
                    <input
                      type="radio"
                      name="voice"
                      checked={voice === v.id}
                      onChange={() => setForm({ ...form, voice: v.id })}
                      className="size-4 accent-[var(--accent)]"
                    />
                    <span className="flex-1 text-sm">
                      <b>{v.name}</b>
                      <br />
                      <span className="text-ink-2">{ACCENT_LABEL[v.accent]}</span>
                    </span>
                    <button
                      type="button"
                      aria-label={`Écouter ${v.name}`}
                      className="flex size-9 items-center justify-center rounded-full bg-accent text-on-accent"
                      onClick={() => speak(`¡Hola! Me llamo ${v.name}. ¿Platicamos?`, v.sampleUrl)}
                    >
                      <Play className="size-3.5 fill-current" aria-hidden="true" />
                    </button>
                  </label>
                ))}
              </div>
            </fieldset>
            <fieldset className="m-0 border-0 p-0">
              <legend className="mb-1.5 font-semibold">Ton objectif</legend>
              <div className="flex flex-wrap gap-2">
                {GOALS.map((g) => (
                  <label
                    key={g}
                    className={cn(
                      "inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full border px-4",
                      form.goal === g ? "border-accent bg-accent-soft font-semibold text-accent-strong" : "border-line bg-raised",
                    )}
                  >
                    <input type="radio" name="goal" className="sr-only" checked={form.goal === g} onChange={() => setForm({ ...form, goal: g })} />
                    {GOAL_LABEL[g]}
                  </label>
                ))}
              </div>
            </fieldset>
            <fieldset className="m-0 border-0 p-0">
              <legend className="mb-1.5 font-semibold">Temps visé par jour</legend>
              <div className="flex gap-2">
                {([10, 20, 30] as const).map((m) => (
                  <label
                    key={m}
                    className={cn(
                      "inline-flex min-h-11 cursor-pointer items-center rounded-full border px-5",
                      form.dailyMinutes === m ? "border-accent bg-accent-soft font-semibold text-accent-strong" : "border-line bg-raised",
                    )}
                  >
                    <input
                      type="radio"
                      name="minutes"
                      className="sr-only"
                      checked={form.dailyMinutes === m}
                      onChange={() => setForm({ ...form, dailyMinutes: m })}
                    />
                    {m} min
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="flex justify-between gap-3">
              <Button variant="ghost" onClick={() => setStep(0)}>
                <ArrowLeft className="size-4" aria-hidden="true" />
                Retour
              </Button>
              <Button type="submit" variant="primary" disabled={!form.name.trim()}>
                Continuer
                <ArrowRight className="size-4" aria-hidden="true" />
              </Button>
            </div>
          </form>
        ) : null}

        {step === 2 ? (
          <section aria-labelledby="m-title" className="flex flex-col gap-5">
            <h1 id="m-title">Test du micro</h1>
            <p className="m-0 text-ink-2">
              Dis quelque chose, par exemple <span lang="es">« Hola, me llamo {form.name.trim() || "Camille"} »</span> : la barre doit bouger.
            </p>
            <MicMeter />
            <label className="flex items-center gap-3 rounded-[14px] bg-bg p-3.5">
              <input type="checkbox" checked={headset} onChange={(e) => setHeadset(e.target.checked)} className="size-5 accent-[var(--accent)]" />
              <Headphones className="size-5 text-accent" aria-hidden="true" />
              <span>J'utilise un casque (recommandé : Profe ne s'entend pas lui-même et tu peux parler sans attendre).</span>
            </label>
            {error ? (
              <p className="m-0 text-mark-ink" role="alert">
                {error}
              </p>
            ) : null}
            <div className="flex flex-wrap justify-between gap-3">
              <Button variant="ghost" onClick={() => setStep(1)}>
                <ArrowLeft className="size-4" aria-hidden="true" />
                Retour
              </Button>
              <Button variant="primary" size="lg" onClick={() => void finish()} disabled={busy}>
                Passer mon examen de départ
              </Button>
            </div>
          </section>
        ) : null}
      </main>
    </div>
  );
}

/** Vu-mètre en direct (Web Audio), micro coupé à la sortie de l'étape. */
function MicMeter() {
  const [level, setLevel] = useState(0);
  const [state, setState] = useState<"idle" | "on" | "denied">("idle");
  const stop = useRef<() => void>(() => undefined);

  const start = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      const ctx = new AudioContext();
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      ctx.createMediaStreamSource(stream).connect(analyser);
      const buf = new Uint8Array(analyser.fftSize);
      let raf = 0;
      const loop = () => {
        analyser.getByteTimeDomainData(buf);
        let sum = 0;
        for (const v of buf) sum += ((v - 128) / 128) ** 2;
        setLevel(Math.min(1, Math.sqrt(sum / buf.length) * 4));
        raf = requestAnimationFrame(loop);
      };
      loop();
      stop.current = () => {
        cancelAnimationFrame(raf);
        stream.getTracks().forEach((t) => t.stop());
        void ctx.close();
      };
      setState("on");
    } catch {
      setState("denied");
    }
  };
  useEffect(() => () => stop.current(), []);

  const bars = 24;
  return (
    <div className="flex flex-col gap-3 rounded-[18px] border border-line bg-raised p-5">
      <div
        className="flex h-16 items-end gap-1"
        role="meter"
        aria-label="Niveau du micro"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.round(level * 100)}
      >
        {Array.from({ length: bars }, (_, i) => {
          const on = level * bars > i;
          return (
            <span
              key={i}
              className={cn("flex-1 rounded-sm transition-[height]", on ? (i > bars * 0.8 ? "bg-accent" : "bg-success") : "bg-line")}
              style={{ height: `${20 + (i / bars) * 80}%` }}
            />
          );
        })}
      </div>
      {state === "idle" ? (
        <Button variant="success" className="self-start" onClick={() => void start()}>
          <Mic className="size-4" aria-hidden="true" />
          Activer le micro
        </Button>
      ) : state === "on" ? (
        <p className="m-0 text-sm font-semibold text-success">{level > 0.15 ? "On t'entend bien !" : "Micro actif : parle pour tester."}</p>
      ) : (
        <p className="m-0 text-sm text-mark-ink" role="alert">
          Micro refusé ou absent. Autorise-le dans ton navigateur ; tu pourras quand même passer l'examen en mode simulé.
        </p>
      )}
    </div>
  );
}
