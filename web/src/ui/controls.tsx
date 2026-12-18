import * as RSlider from "@radix-ui/react-slider";
import * as RSwitch from "@radix-ui/react-switch";
import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";

/** Curseur (Radix, style shadcn/ui), étiqueté et accessible au clavier. */
export function Slider({
  label,
  value,
  min,
  max,
  step,
  format,
  onChange,
  onCommit,
}: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  format: (v: number) => string;
  onChange: (v: number) => void;
  onCommit: (v: number) => void;
}) {
  return (
    <div className="flex items-center gap-4">
      <RSlider.Root
        className="relative flex h-6 flex-1 touch-none items-center select-none"
        value={[value]}
        min={min}
        max={max}
        step={step}
        onValueChange={([v]) => onChange(v)}
        onValueCommit={([v]) => onCommit(v)}
      >
        <RSlider.Track className="relative h-2 grow rounded-full bg-track">
          <RSlider.Range className="absolute h-full rounded-full bg-accent" />
        </RSlider.Track>
        <RSlider.Thumb aria-label={label} aria-valuetext={format(value)} className="block size-6 rounded-full border-2 border-accent bg-raised shadow-chip" />
      </RSlider.Root>
      <span className="w-16 text-right font-semibold num">{format(value)}</span>
    </div>
  );
}

export function Switch({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <RSwitch.Root
      checked={checked}
      onCheckedChange={onChange}
      aria-label={label}
      className="relative h-7 w-12 flex-none rounded-full bg-line-strong data-[state=checked]:bg-success"
    >
      <RSwitch.Thumb className="block size-6 translate-x-0.5 rounded-full bg-raised shadow-chip transition-transform data-[state=checked]:translate-x-[22px]" />
    </RSwitch.Root>
  );
}

export function SelectField({ id, value, onChange, children }: { id: string; value: string; onChange: (v: string) => void; children: ReactNode }) {
  return (
    <span className="relative block">
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="min-h-11 w-full appearance-none rounded-[14px] border border-line bg-raised py-2 pr-10 pl-3.5 text-[15px]"
      >
        {children}
      </select>
      <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2" aria-hidden="true" />
    </span>
  );
}

/** Ligne de réglage : libellé et aide à gauche, contrôle à droite. */
export function Field({ label, htmlFor, hint, children }: { label: string; htmlFor?: string; hint?: string; children: ReactNode }) {
  return (
    <div className="grid items-center gap-3 border-b border-line py-4 last:border-b-0 md:grid-cols-[1fr_minmax(0,360px)]">
      <div>
        {htmlFor ? (
          <label htmlFor={htmlFor} className="font-semibold">
            {label}
          </label>
        ) : (
          <p className="m-0 font-semibold">{label}</p>
        )}
        {hint ? <p className="m-0 text-sm text-ink-2">{hint}</p> : null}
      </div>
      <div>{children}</div>
    </div>
  );
}
