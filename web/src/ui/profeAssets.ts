// Images et rythmes de Profe (calques produits par scripts/prepare_profe_images.py).
import base360 from "@/assets/profe/base-360.webp";
import base720 from "@/assets/profe/base-720.webp";
import blink360 from "@/assets/profe/blink-360.webp";
import blink720 from "@/assets/profe/blink-720.webp";
import talk360 from "@/assets/profe/talk-360.webp";
import talk720 from "@/assets/profe/talk-720.webp";
import think360 from "@/assets/profe/think-360.webp";
import think720 from "@/assets/profe/think-720.webp";
import wait360 from "@/assets/profe/wait-360.webp";
import wait720 from "@/assets/profe/wait-720.webp";

/** Dimensions de l'image de 720 px (toutes les couches ont la même). */
export const PROFE_IMAGE = { width: 720, height: 849 } as const;

export const LAYERS = {
  base: [base360, base720],
  think: [think360, think720],
  wait: [wait360, wait720],
  talk: [talk360, talk720],
  blink: [blink360, blink720],
} as const;
export type ProfeLayer = keyof typeof LAYERS;

/** Expression de fond selon l'état de l'appel. */
export type ProfeExpression = "base" | "think" | "wait";
export type CallState = "listening" | "thinking" | "speaking" | "waiting_patiently" | null;

export function expressionFor(state: CallState): ProfeExpression {
  if (state === "thinking") return "think";
  if (state === "waiting_patiently") return "wait";
  return "base";
}

/** Rythmes (ms). La bouche bat à 6 à 9 fois par seconde, avec de petites pauses entre les groupes de mots. */
export const TIMING = {
  mouthOpen: [50, 80],
  mouthClosed: [45, 75],
  phrase: [900, 2200],
  pause: [180, 360],
  blink: 120,
  blinkEvery: [3000, 6000],
  /** Quand elle parle, elle cligne plus rarement : probabilité de cligner à chaque échéance. */
  speakingBlinkChance: 0.5,
} as const;
