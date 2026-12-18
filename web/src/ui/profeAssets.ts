// Images et rythmes de Profe (calques produits par scripts/prepare_profe_images.py) et décor
// de l'appel (scripts/prepare_decor_images.py).
import base360 from "@/assets/profe/base-360.webp";
import base720 from "@/assets/profe/base-720.webp";
import blink360 from "@/assets/profe/blink-360.webp";
import blink720 from "@/assets/profe/blink-720.webp";
import blinkWait360 from "@/assets/profe/blink-wait-360.webp";
import blinkWait720 from "@/assets/profe/blink-wait-720.webp";
import decorDay768 from "@/assets/profe/decor-day-768.webp";
import decorDay1536 from "@/assets/profe/decor-day-1536.webp";
import decorNight768 from "@/assets/profe/decor-night-768.webp";
import decorNight1536 from "@/assets/profe/decor-night-1536.webp";
import deskDay768 from "@/assets/profe/desk-day-768.webp";
import deskDay1536 from "@/assets/profe/desk-day-1536.webp";
import deskNight768 from "@/assets/profe/desk-night-768.webp";
import deskNight1536 from "@/assets/profe/desk-night-1536.webp";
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
  /** Clignement réservé à « attend » : les paupières seules, sans les sourcils de l'écoute. */
  "blink-wait": [blinkWait360, blinkWait720],
} as const;
export type ProfeLayer = keyof typeof LAYERS;

/**
 * Décor (images GPT telles quelles) : le salon de jour pour le thème clair, celui du soir pour le
 * thème « noche » (et donc l'examen). La bande du bureau (desk) est le bas de la même image,
 * transparente au-dessus du bord du bureau : posée par-dessus Profe, elle la fait asseoir derrière.
 */
export type DecorMoment = "day" | "night";
export const DECOR = {
  day: { decor: [decorDay768, decorDay1536], desk: [deskDay768, deskDay1536] },
  night: { decor: [decorNight768, decorNight1536], desk: [deskNight768, deskNight1536] },
} as const;
/** Dimensions des images de 1536 px : le décor, et la bande du bureau (de y = 880 à 1024). */
export const DECOR_IMAGE = { width: 1536, height: 1024, deskHeight: 144 } as const;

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
