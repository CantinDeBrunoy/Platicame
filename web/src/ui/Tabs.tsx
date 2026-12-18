import * as T from "@radix-ui/react-tabs";
import type { ComponentProps } from "react";
import { cn } from "@/lib/cn";

// Onglets accessibles (Radix, style shadcn/ui) : soulignés comme dans la maquette du carnet.
export const Tabs = T.Root;

export function TabsList({ className, ...props }: ComponentProps<typeof T.List>) {
  return (
    <T.List className={cn("flex gap-1 overflow-x-auto overflow-y-hidden shadow-[inset_0_-1px_0_var(--line)] [scrollbar-width:none]", className)} {...props} />
  );
}

export function TabsTrigger({ className, ...props }: ComponentProps<typeof T.Trigger>) {
  return (
    <T.Trigger
      className={cn(
        "min-h-11 border-b-2 border-transparent px-4 font-medium whitespace-nowrap text-ink-2 hover:text-ink",
        "data-[state=active]:border-accent-strong data-[state=active]:text-accent-strong",
        className,
      )}
      {...props}
    />
  );
}

export const TabsContent = T.Content;

/** Interrupteur segmenté (Semaine / Mois). */
export function Segmented<V extends string>({
  value,
  onChange,
  options,
  label,
}: {
  value: V;
  onChange: (v: V) => void;
  options: { value: V; label: string }[];
  label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex rounded-[14px] bg-line p-1">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={cn("min-h-10 flex-1 rounded-[11px] px-4 font-medium text-ink-2", value === o.value && "bg-raised text-ink shadow-chip")}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
