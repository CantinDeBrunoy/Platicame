// Profe : l'illustration de GPT (proposition 2, choisie telle quelle par l'utilisateur), détourée
// et découpée par scripts/prepare_profe_images.py. Rien n'est redessiné : on superpose des calques
// du visage (yeux, bouche) sur l'image de base, en fondu.
// L'expression suit l'attribut data-state d'un ancêtre (listening, thinking, speaking,
// waiting_patiently) ; le décor du salon reste en SVG, avec les jetons --profe-*.
import { useEffect, useRef, useState } from "react";
import { LAYERS, PROFE_IMAGE, TIMING, expressionFor, type CallState, type ProfeLayer } from "./profeAssets";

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
            <Layer name="blink" on={blinking} sizes={sizes} />
          </div>
        </div>
      </div>
    </div>
  );
}

/** Le salon : bibliothèque, fenêtre sur la ville, plante suspendue, plante au sol. */
function Room() {
  return (
    <g>
      <rect className="pf-wall" width="800" height="600" />
      <rect className="pf-wall-2" x="0" y="0" width="250" height="600" />
      <rect className="pf-floor" x="0" y="500" width="800" height="100" />

      {/* Fenêtre et ville */}
      <g>
        <rect className="pf-sky" x="566" y="-10" width="250" height="470" />
        <circle className="pf-sun" cx="716" cy="90" r="30" />
        <path className="pf-city" d="M600 330 V250 h40 v-30 h12 v-26 a20 20 0 0 1 40 0 v26 h12 v30 h30 v80 Z" />
        <path className="pf-city" d="M666 168 l6 -18 l6 18 Z" />
        <path className="pf-hill" d="M566 330 Q620 280 680 300 T816 290 V460 H566 Z" />
        <circle className="pf-plant-2" cx="590" cy="310" r="26" />
        <circle className="pf-plant-2" cx="780" cy="300" r="30" />
        <rect className="pf-frame" x="556" y="-10" width="16" height="480" />
        <rect className="pf-frame" x="556" y="452" width="260" height="18" rx="4" />
        <rect className="pf-frame" x="680" y="-10" width="10" height="470" />
      </g>

      {/* Bibliothèque */}
      <g>
        <rect className="pf-shelf" x="0" y="96" width="230" height="16" rx="4" />
        <rect className="pf-shelf" x="0" y="232" width="230" height="16" rx="4" />
        <rect className="pf-shelf" x="0" y="368" width="230" height="16" rx="4" />
        <rect className="pf-shelf" x="214" y="40" width="18" height="470" rx="4" />
        <rect className="pf-b1" x="14" y="30" width="24" height="66" rx="4" />
        <rect className="pf-b3" x="42" y="40" width="20" height="56" rx="4" />
        <rect className="pf-b2" x="66" y="26" width="26" height="70" rx="4" />
        <rect className="pf-b4" x="96" y="44" width="18" height="52" rx="4" />
        <rect className="pf-b1" x="118" y="34" width="22" height="62" rx="4" />
        <rect className="pf-b2" x="10" y="168" width="22" height="64" rx="4" />
        <rect className="pf-b1" x="36" y="176" width="26" height="56" rx="4" />
        <rect className="pf-b3" x="66" y="162" width="20" height="70" rx="4" />
        <rect className="pf-b4" x="90" y="180" width="24" height="52" rx="4" />
        <path className="pf-pot" d="M140 232 h50 l-6 -34 h-38 Z" />
        <path
          className="pf-plant"
          d="M164 198 C150 170 130 160 124 144 C148 150 162 168 166 196 Z M166 196 C172 166 188 152 208 148 C196 166 180 180 170 200 Z"
        />
        <rect className="pf-b4" x="14" y="306" width="22" height="62" rx="4" />
        <rect className="pf-b3" x="40" y="316" width="26" height="52" rx="4" />
        <rect className="pf-b2" x="70" y="300" width="22" height="68" rx="4" />
        <rect className="pf-b1" x="96" y="312" width="18" height="56" rx="4" />
        <rect className="pf-b2" x="118" y="322" width="70" height="20" rx="4" />
        <rect className="pf-b1" x="122" y="344" width="64" height="24" rx="4" />
      </g>

      {/* Plante suspendue, devant la fenêtre (le milieu de la pièce est à Profe) */}
      <g transform="translate(330 0)">
        <path className="pf-line" d="M290 0 V70" />
        <path className="pf-pot" d="M266 70 h48 l-8 34 h-32 Z" />
        <path
          className="pf-plant-2"
          d="M270 100 C262 140 270 180 262 220 C278 190 276 150 284 104 Z M306 100 C314 130 312 170 322 196 C326 164 318 128 312 100 Z M290 104 C288 150 296 200 288 260 C304 214 300 160 296 104 Z"
        />
        <ellipse className="pf-plant" cx="266" cy="170" rx="9" ry="14" />
        <ellipse className="pf-plant" cx="290" cy="232" rx="9" ry="14" />
        <ellipse className="pf-plant" cx="318" cy="180" rx="8" ry="13" />
      </g>

      {/* Grande plante */}
      <g>
        <path className="pf-pot" d="M650 600 L640 520 H740 L730 600 Z" />
        <path
          className="pf-plant"
          d="M690 520 C660 470 610 450 584 400 C640 410 680 450 694 516 Z M694 516 C700 450 740 410 790 396 C770 450 730 480 700 522 Z M692 518 C680 440 690 380 720 330 C726 400 712 460 698 520 Z M690 520 C640 500 600 500 566 470 C620 466 664 486 692 520 Z"
        />
      </g>
    </g>
  );
}

/** Le bureau, au premier plan : Profe est assise derrière, il cache le bas du buste. */
function Desk() {
  return (
    <g>
      <rect className="pf-desk" x="-10" y="536" width="820" height="80" />
      <rect className="pf-desk-top" x="-10" y="524" width="820" height="18" rx="5" />
      {/* Deux livres et une tasse */}
      <rect className="pf-b2" x="96" y="500" width="112" height="13" rx="3" />
      <rect className="pf-b3" x="104" y="511" width="100" height="15" rx="3" />
      <path className="pf-pot" d="M616 488 h40 v28 a10 10 0 0 1 -10 10 h-20 a10 10 0 0 1 -10 -10 Z" />
      <path className="pf-mug-handle" d="M656 496 a9 9 0 0 1 0 18" />
    </g>
  );
}

/**
 * Profe dans son salon. Dans une vignette ronde (.portrait), le CSS masque le salon et cadre
 * l'image sur le visage. L'interface ne change pas : on la place sous un élément qui porte data-state.
 */
export function ProfeScene({ className }: { className?: string }) {
  return (
    <div aria-hidden="true" className={`profe ${className ?? ""}`}>
      <div className="pf-stage">
        <svg viewBox="0 0 800 600" className="pf-room">
          <Room />
        </svg>
        <Figure sizes="(max-width: 767px) 260px, 560px" />
        <svg viewBox="0 0 800 600" className="pf-room pf-front">
          <Desk />
        </svg>
      </div>
    </div>
  );
}
