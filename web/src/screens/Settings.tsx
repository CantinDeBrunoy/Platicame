import { Download, Play, RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/api/client";
import { useApi, useDataSource } from "@/api/hooks";
import type { AccentId, AppSettings, AppSettingsUpdate, CorrectionMode } from "@/api/types";
import { useProfile } from "@/app/profileCtx";
import { ACCENT_LABEL, CORRECTION_LABEL } from "@/lib/labels";
import { speak } from "@/lib/speech";
import { readThemePref, saveThemePref, type ThemePref } from "@/lib/themePref";
import { cn } from "@/lib/cn";
import { Button } from "@/ui/Button";
import { Card, CardHead } from "@/ui/Card";
import { Field, SelectField, Slider, Switch } from "@/ui/controls";
import { ErrorState, Loading } from "@/ui/states";

const ACCENTS = Object.keys(ACCENT_LABEL) as AccentId[];
const CORRECTIONS: { id: CorrectionMode; hint: string }[] = [
  { id: "none", hint: "Profe ne corrige pas pendant l'appel ; tout est dans le bilan." },
  { id: "recast", hint: "Profe reprend ta phrase correctement, sans s'arrêter." },
  { id: "explicit", hint: "Profe signale la faute et l'explique brièvement." },
];
const fmt1 = (v: number) => v.toFixed(1).replace(".", ",");

/** Paramètres (écran 10, sans maquette). Chaque changement est enregistré aussitôt. */
export function SettingsScreen() {
  const loaded = useApi(() => api.getSettings(), []);
  const voices = useApi(() => api.getVoices(), []);
  const models = useApi(() => api.getModels(), []);
  const source = useDataSource();
  const { data: profile } = useProfile();
  const navigate = useNavigate();
  const [s, setS] = useState<AppSettings | null>(null);
  const [saved, setSaved] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [theme, setTheme] = useState<ThemePref>(readThemePref());
  const [devices, setDevices] = useState<MediaDeviceInfo[]>([]);
  const [confirmReset, setConfirmReset] = useState(false);

  if (loaded.data && !s) setS(loaded.data);

  const refreshDevices = () => {
    void navigator.mediaDevices?.enumerateDevices().then(setDevices, () => setDevices([]));
  };
  useEffect(refreshDevices, []);

  if (loaded.loading || !s) return loaded.error ? <ErrorState error={loaded.error} onRetry={loaded.reload} /> : <Loading />;

  const save = async (patch: AppSettingsUpdate) => {
    setS((cur) => (cur ? { ...cur, ...patch } : cur));
    setSaved("saving");
    try {
      setS(await api.putSettings(patch));
      setSaved("saved");
    } catch {
      setSaved("error");
    }
  };

  const askMic = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((t) => t.stop());
    } catch {
      /* refus : les noms restent masqués */
    }
    refreshDevices();
  };

  const exportData = async () => {
    const [p, sessions, exams, settings] = await Promise.all([api.getProfile(), api.getSessions({ limit: 200 }), api.getExams(), api.getSettings()]);
    const blob = new Blob([JSON.stringify({ exportedAt: new Date().toISOString(), profile: p, sessions, exams, settings }, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `platicame-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const inputs = devices.filter((d) => d.kind === "audioinput");
  const outputs = devices.filter((d) => d.kind === "audiooutput");
  const named = devices.some((d) => d.label);
  const voice = voices.data?.find((v) => v.id === s.voice);

  return (
    <>
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Réglages</p>
          <h1>Paramètres</h1>
        </div>
        <p className="m-0 text-sm text-ink-2" role="status" aria-live="polite">
          {saved === "saving"
            ? "Enregistrement…"
            : saved === "saved"
              ? source === "demo"
                ? "Enregistré (mode démo, en mémoire)"
                : "Enregistré"
              : saved === "error"
                ? "Échec de l'enregistrement"
                : ""}
        </p>
      </header>

      <Card aria-labelledby="prof-title">
        <CardHead title={<span id="prof-title">Le prof</span>} />
        <Field
          label="Voix"
          htmlFor="voice"
          hint={voice ? `${voice.gender === "female" ? "Voix féminine" : "Voix masculine"} · ${ACCENT_LABEL[voice.accent]} · ${voice.engine}` : undefined}
        >
          <div className="flex gap-2">
            <div className="flex-1">
              <SelectField id="voice" value={s.voice} onChange={(v) => void save({ voice: v })}>
                {(voices.data ?? []).map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name} — {ACCENT_LABEL[v.accent]}
                  </option>
                ))}
              </SelectField>
            </div>
            <Button
              aria-label="Écouter un extrait de la voix"
              className="!px-3"
              onClick={() => speak("¡Hola! Soy tu profe. ¿Platicamos un rato?", voice?.sampleUrl)}
            >
              <Play className="size-4 fill-current" aria-hidden="true" />
            </Button>
          </div>
        </Field>
        <Field label="Accent" htmlFor="accent" hint="Toujours d'Amérique latine.">
          <SelectField id="accent" value={s.accent} onChange={(v) => void save({ accent: v as AccentId })}>
            {ACCENTS.map((a) => (
              <option key={a} value={a}>
                {ACCENT_LABEL[a]}
              </option>
            ))}
          </SelectField>
        </Field>
        <Field label="Vitesse de parole" hint="1,0 = débit naturel.">
          <Slider
            label="Vitesse de parole"
            value={s.speechRate}
            min={0.5}
            max={1.5}
            step={0.1}
            format={(v) => `× ${fmt1(v)}`}
            onChange={(v) => setS({ ...s, speechRate: v })}
            onCommit={(v) => void save({ speechRate: v })}
          />
        </Field>
        <Field label="Patience" hint="Silence toléré avant que Profe reprenne la parole.">
          <Slider
            label="Patience"
            value={s.patienceSec}
            min={0.5}
            max={3}
            step={0.1}
            format={(v) => `${fmt1(v)} s`}
            onChange={(v) => setS({ ...s, patienceSec: v })}
            onCommit={(v) => void save({ patienceSec: v })}
          />
        </Field>
        <Field label="Correction à l'oral">
          <div role="radiogroup" aria-label="Correction à l'oral" className="flex flex-col gap-2">
            {CORRECTIONS.map((c) => (
              <label
                key={c.id}
                className={cn(
                  "flex cursor-pointer gap-3 rounded-[14px] border p-3",
                  s.correctionMode === c.id ? "border-accent bg-accent-soft" : "border-line bg-raised",
                )}
              >
                <input
                  type="radio"
                  name="correction"
                  className="mt-1 size-4 accent-[var(--accent)]"
                  checked={s.correctionMode === c.id}
                  onChange={() => void save({ correctionMode: c.id })}
                />
                <span>
                  <b>{CORRECTION_LABEL[c.id]}</b>
                  <br />
                  <span className="text-sm text-ink-2">{c.hint}</span>
                </span>
              </label>
            ))}
          </div>
        </Field>
      </Card>

      <Card aria-labelledby="tech-title">
        <CardHead title={<span id="tech-title">Technique</span>} />
        <Field
          label="Modèle de langage"
          htmlFor="model"
          hint={models.data && models.data.length === 0 ? "Ollama ne répond pas : liste vide." : "Modèles installés dans Ollama."}
        >
          <SelectField id="model" value={s.llmModel ?? ""} onChange={(v) => void save({ llmModel: v || null })}>
            <option value="">Modèle par défaut</option>
            {(models.data ?? []).map((m) => (
              <option key={m.name} value={m.name}>
                {m.name}
                {m.parameterSize ? ` · ${m.parameterSize}` : ""}
              </option>
            ))}
          </SelectField>
        </Field>
        <Field label="Micro" htmlFor="mic" hint={named ? undefined : "Autorise le micro pour voir le nom des appareils."}>
          <div className="flex flex-col gap-2">
            <SelectField id="mic" value={s.inputDeviceId ?? ""} onChange={(v) => void save({ inputDeviceId: v || null })}>
              <option value="">Micro par défaut</option>
              {inputs
                .filter((d) => d.deviceId && d.deviceId !== "default")
                .map((d, i) => (
                  <option key={d.deviceId} value={d.deviceId}>
                    {d.label || `Micro ${i + 1}`}
                  </option>
                ))}
            </SelectField>
            {!named ? (
              <Button size="sm" className="self-start" onClick={() => void askMic()}>
                Autoriser le micro
              </Button>
            ) : null}
          </div>
        </Field>
        <Field label="Sortie audio" htmlFor="out">
          <SelectField id="out" value={s.outputDeviceId ?? ""} onChange={(v) => void save({ outputDeviceId: v || null })}>
            <option value="">Sortie par défaut</option>
            {outputs
              .filter((d) => d.deviceId && d.deviceId !== "default")
              .map((d, i) => (
                <option key={d.deviceId} value={d.deviceId}>
                  {d.label || `Sortie ${i + 1}`}
                </option>
              ))}
          </SelectField>
        </Field>
        <Field label="Afficher la latence" hint="Pendant l'appel, en haut à droite.">
          <Switch label="Afficher la latence" checked={s.showLatency} onChange={(v) => void save({ showLatency: v })} />
        </Field>
      </Card>

      <Card aria-labelledby="look-title">
        <CardHead title={<span id="look-title">Apparence</span>} />
        <Field label="Thème" hint="Gardé dans ce navigateur.">
          <div role="radiogroup" aria-label="Thème" className="flex rounded-[14px] bg-line p-1">
            {(
              [
                ["sable", "Clair"],
                ["noche", "Sombre"],
                ["system", "Système"],
              ] as [ThemePref, string][]
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                role="radio"
                aria-checked={theme === id}
                onClick={() => {
                  setTheme(id);
                  saveThemePref(id);
                }}
                className={cn("min-h-10 flex-1 rounded-[11px] px-3 font-medium text-ink-2", theme === id && "bg-raised text-ink shadow-chip")}
              >
                {label}
              </button>
            ))}
          </div>
        </Field>
      </Card>

      <Card aria-labelledby="data-title">
        <CardHead title={<span id="data-title">Données</span>} />
        <Field label="Exporter mes données" hint="Profil, séances, examens et réglages, dans un fichier JSON.">
          <Button onClick={() => void exportData()}>
            <Download className="size-4" aria-hidden="true" />
            Exporter
          </Button>
        </Field>
        <Field label="Réinitialiser mon niveau" hint={`Repasser l'examen de départ${profile ? ` (niveau actuel ${profile.globalLevel})` : ""}.`}>
          {confirmReset ? (
            <div className="flex flex-wrap items-center gap-2" role="alertdialog" aria-label="Confirmer la réinitialisation">
              <span className="text-sm">Repasser l'examen maintenant ?</span>
              <Button variant="primary" size="sm" onClick={() => navigate("/examen?type=placement")}>
                Oui, repasser l'examen
              </Button>
              <Button size="sm" onClick={() => setConfirmReset(false)}>
                Annuler
              </Button>
            </div>
          ) : (
            <Button onClick={() => setConfirmReset(true)}>
              <RotateCcw className="size-4" aria-hidden="true" />
              Réinitialiser
            </Button>
          )}
        </Field>
      </Card>
    </>
  );
}
