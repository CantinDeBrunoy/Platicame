// Profe : l'illustration de GPT (proposition 2, choisie telle quelle par l'utilisateur), détourée
// et découpée par scripts/prepare_profe_images.py. Rien n'est redessiné : on superpose des calques
// du visage (yeux, bouche) sur l'image de base, en fondu.
// L'expression suit l'attribut data-state d'un ancêtre (listening, thinking, speaking,
// waiting_patiently). Le décor est l'image de GPT (salon de jour ou du soir, selon le thème),
// dont la bande du bureau passe devant Profe.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  DECOR,
  DECOR_IMAGE,
  LAYERS,
  PROFE_IMAGE,
  TIMING,
  expressionFor,
  type CallState,
  type DecorMoment,
  type ProfeLayer,
} from "./profeAssets";

const rand = ([a, b]: readonly [number, number]) => a + Math.random() * (b - a);

function readState(el: Element | null): CallState {
  const v = el?.getAttribute("data-state");
  return v === "listening" || v === "thinking" || v === "speaking" || v === "waiting_patiently" ? v : null;
}

function prefersReducedMotion() {
  return typeof window !== "undefined" && !!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

/** Suit le data-state de l'ancêtre le plus proche, et la préférence de mouvement réduit. */
function useAncestorState(ref: React.RefObject<HTMLElement | null>) {
  const [state, setState] = useState<CallState>(null);
  const [reduced, setReduced] = useState(prefersReducedMotion);
  useEffect(() => {
    const host = ref.current?.parentElement?.closest("[data-state]") ?? null;
    setState(readState(host));
    if (!host) return;
    const mo = new MutationObserver(() => setState(readState(host)));
    mo.observe(host, { attributes: true, attributeFilter: ["data-state"] });
    return () => mo.disconnect();
  }, [ref]);
  useEffect(() => {
    const mq = window.matchMedia?.("(prefers-reduced-motion: reduce)");
    if (!mq) return;
    const onChange = () => setReduced(mq.matches);
    mq.addEventListener?.("change", onChange);
    return () => mq.removeEventListener?.("change", onChange);
  }, []);
  return { state, reduced };
}

/** Bouche qui parle : alterne ouverte / fermée à un rythme un peu irrégulier, tant que Profe parle. */
function useMouth(active: boolean) {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!active) return;
    let timer: ReturnType<typeof setTimeout>;
    let isOpen = false;
    let phraseEnd = Date.now() + rand(TIMING.phrase);
    const tick = () => {
      if (!isOpen && Date.now() > phraseEnd) {
        // Petite pause, bouche fermée, entre deux groupes de mots.
        phraseEnd = Date.now() + rand(TIMING.pause) + rand(TIMING.phrase);
        timer = setTimeout(tick, rand(TIMING.pause));
        return;
      }
      isOpen = !isOpen;
      setOpen(isOpen);
      timer = setTimeout(tick, rand(isOpen ? TIMING.mouthOpen : TIMING.mouthClosed));
    };
    timer = setTimeout(tick, rand(TIMING.mouthClosed));
    return () => {
      clearTimeout(timer);
      setOpen(false);
    };
  }, [active]);
  return active && open;
}

/**
 * Clignement : environ 120 ms, toutes les 3 à 6 s, à rythme irrégulier. Le minuteur tourne en continu,
 * sans repartir à chaque changement d'état (sinon, des états qui s'enchaînent vite empêcheraient
 * tout clignement) : au moment de cligner, on regarde l'état. Pas de clignement en réflexion ;
 * en parlant, un clignement sur deux environ est sauté.
 */
function useBlink(reduced: boolean, state: CallState) {
  const [closed, setClosed] = useState(false);
  const stateRef = useRef(state);
  useEffect(() => {
    stateRef.current = state;
  }, [state]);
  useEffect(() => {
    if (reduced) return;
    let timer: ReturnType<typeof setTimeout>;
    const schedule = () => {
      timer = setTimeout(() => {
        const now = stateRef.current;
        const skip = now === "thinking" || (now === "speaking" && Math.random() > TIMING.speakingBlinkChance);
        if (skip) return schedule();
        setClosed(true);
        timer = setTimeout(() => {
          setClosed(false);
          schedule();
        }, TIMING.blink);
      }, rand(TIMING.blinkEvery));
    };
    schedule();
    return () => {
      clearTimeout(timer);
      setClosed(false);
    };
  }, [reduced]);
  return !reduced && closed && state !== "thinking";
}

function Layer({ name, on, sizes }: { name: ProfeLayer; on: boolean; sizes: string }) {
  const [small, large] = LAYERS[name];
  return (
    <img
      className={`pf-layer pf-${name}${on ? " is-on" : ""}`}
      src={large}
      srcSet={`${small} 360w, ${large} 720w`}
      sizes={sizes}
      width={PROFE_IMAGE.width}
      height={PROFE_IMAGE.height}
      alt=""
      draggable={false}
      decoding="async"
      data-layer={name}
    />
  );
}

/** Profe elle-même : les calques empilés, dans des enveloppes qui portent les petits mouvements. */
function Figure({ sizes }: { sizes: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const { state, reduced } = useAncestorState(ref);
  const expression = expressionFor(state);
  const speaking = state === "speaking";
  const mouthOpen = useMouth(speaking && !reduced);
  const blinking = useBlink(reduced, state);
  return (
    <div ref={ref} className="pf-figure" data-expression={expression} data-mouth={mouthOpen ? "open" : "closed"} data-blink={blinking ? "closed" : "open"}>
      <div className="pf-tilt">
        <div className="pf-nod">
          <div className="pf-sway">
            <Layer name="base" on sizes={sizes} />
            <Layer name="think" on={expression === "think"} sizes={sizes} />
            <Layer name="wait" on={expression === "wait"} sizes={sizes} />
            <Layer name="talk" on={mouthOpen} sizes={sizes} />
            {/* En « attend », les sourcils changent : son clignement ne reprend que les paupières. */}
            <Layer name="blink" on={blinking && expression !== "wait"} sizes={sizes} />
            <Layer name="blink-wait" on={blinking && expression === "wait"} sizes={sizes} />
          </div>
        </div>
      </div>
    </div>
  );
}

/** Thème du décor : celui du plus proche ancêtre qui porte data-theme (« noche » : le soir). */
function readMoment(el: Element | null): DecorMoment {
  return el?.closest("[data-theme]")?.getAttribute("data-theme") === "noche" ? "night" : "day";
}

/**
 * Le décor de la scène : le salon du thème de l'ancêtre, suivi en direct (le thème change sur
 * <html>, ou sur un écran comme l'examen), et si la scène est une vignette ronde (.portrait).
 * null avant la première mesure : on ne charge aucune image de décor pour rien.
 */
function useDecor(ref: React.RefObject<HTMLElement | null>) {
  const [decor, setDecor] = useState<{ moment: DecorMoment; portrait: boolean } | null>(null);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const portrait = !!el.closest(".portrait");
    const update = () => setDecor({ moment: readMoment(el), portrait });
    update();
    const mo = new MutationObserver(update);
    const host = el.parentElement?.closest("[data-theme]");
    for (const target of new Set([host, document.documentElement])) {
      if (target) mo.observe(target, { attributes: true, attributeFilter: ["data-theme"] });
    }
    return () => mo.disconnect();
  }, [ref]);
  return decor;
}

/** Une image du décor : le salon entier (fond), ou la bande du bureau (premier plan). */
function DecorImage({ part, moment, sizes }: { part: "decor" | "desk"; moment: DecorMoment; sizes: string }) {
  const [small, large] = DECOR[moment][part];
  return (
    <img
      className={`pf-${part}`}
      src={large}
      srcSet={`${small} 768w, ${large} 1536w`}
      sizes={sizes}
      width={DECOR_IMAGE.width}
      height={part === "decor" ? DECOR_IMAGE.height : DECOR_IMAGE.deskHeight}
      alt=""
      draggable={false}
      decoding="async"
      data-part={part}
      data-moment={moment}
    />
  );
}

/**
 * Profe dans son salon : le décor de GPT en fond, Profe, puis la bande du bureau par-dessus.
 * Dans une vignette ronde (.portrait), le CSS cadre Profe sur le visage, et le mur du salon reste
 * derrière elle, à la même échelle (le bureau est alors hors du cadre : pas de bande).
 * L'interface ne change pas : on la place sous un élément qui porte data-state.
 */
export function ProfeScene({ className }: { className?: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const decor = useDecor(ref);
  const moment = decor?.moment;
  const portrait = !!decor?.portrait;
  return (
    <div ref={ref} aria-hidden="true" className={`profe ${className ?? ""}`} data-decor={moment}>
      <div className="pf-stage">
        {moment ? <DecorImage part="decor" moment={moment} sizes={portrait ? "360px" : "(max-width: 767px) 600px, 1100px"} /> : null}
        <Figure sizes={portrait ? "220px" : "(max-width: 767px) 300px, 560px"} />
        {moment && !portrait ? <DecorImage part="desk" moment={moment} sizes="(max-width: 767px) 600px, 1100px" /> : null}
      </div>
    </div>
  );
}
