// Ce test lit les fichiers (CSS, images) : types de Node pour ce fichier seulement.
/// <reference types="node" />
import { act, render } from "@testing-library/react";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ProfeScene } from "./Profe";
import { TIMING } from "./profeAssets";

const ASSETS = join(process.cwd(), "src", "assets", "profe");
const CSS = () => readFileSync(join(process.cwd(), "src", "styles", "profe.css"), "utf8");
const PROFE_LAYERS = ["base", "think", "wait", "talk", "blink", "blink-wait"];

function renderIn(state: string) {
  const utils = render(
    <div data-state={state}>
      <ProfeScene />
    </div>,
  );
  const host = utils.container.firstElementChild as HTMLElement;
  const figure = utils.container.querySelector(".pf-figure") as HTMLElement;
  const layer = (name: string) => utils.container.querySelector(`[data-layer="${name}"]`) as HTMLImageElement;
  // L'observateur de mutations réagit en microtâche : act asynchrone pour la laisser passer.
  const setState = (s: string) =>
    act(async () => {
      host.setAttribute("data-state", s);
      await Promise.resolve();
    });
  return { ...utils, host, figure, layer, setState };
}

function stubReducedMotion(reduce: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: reduce && query.includes("prefers-reduced-motion: reduce"),
    media: query,
    onchange: null,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
    addListener: () => undefined,
    removeListener: () => undefined,
    dispatchEvent: () => false,
  }));
}

/** Avance le temps et note ce qu'ont fait la bouche et les paupières. */
async function watch(figure: HTMLElement, ms: number, step = 10) {
  const seen = { mouthOpen: 0, mouthChanges: 0, blinks: 0 };
  let lastMouth = figure.dataset.mouth;
  let lastBlink = figure.dataset.blink;
  for (let t = 0; t < ms; t += step) {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(step);
    });
    if (figure.dataset.mouth === "open") seen.mouthOpen++;
    if (figure.dataset.mouth !== lastMouth) seen.mouthChanges++;
    if (figure.dataset.blink === "closed" && lastBlink !== "closed") seen.blinks++;
    lastMouth = figure.dataset.mouth;
    lastBlink = figure.dataset.blink;
  }
  return seen;
}

describe("Profe", () => {
  it("affiche l'illustration et ses calques, sans texte pour les lecteurs d'écran", () => {
    const { container, layer } = renderIn("listening");
    expect(container.querySelector(".profe")).toHaveAttribute("aria-hidden", "true");
    for (const name of PROFE_LAYERS) {
      expect(layer(name)).toHaveAttribute("alt", "");
      expect(layer(name).getAttribute("srcset")).toMatch(/360w.*720w/);
    }
    expect(layer("base")).toHaveClass("pf-base");
  });

  it("change d'expression selon le data-state de l'ancêtre", async () => {
    stubReducedMotion(false);
    const { figure, layer, setState } = renderIn("listening");
    expect(figure.dataset.expression).toBe("base");
    expect(layer("think")).not.toHaveClass("is-on");

    await setState("thinking");
    expect(figure.dataset.expression).toBe("think");
    expect(layer("think")).toHaveClass("is-on");
    expect(layer("wait")).not.toHaveClass("is-on");

    await setState("waiting_patiently");
    expect(figure.dataset.expression).toBe("wait");
    expect(layer("wait")).toHaveClass("is-on");
    expect(layer("think")).not.toHaveClass("is-on");

    await setState("speaking");
    expect(figure.dataset.expression).toBe("base");
    expect(layer("wait")).not.toHaveClass("is-on");
  });

  it("parle : la bouche s'ouvre et se ferme 6 à 9 fois par seconde, puis se ferme quand Profe se tait", async () => {
    stubReducedMotion(false);
    vi.useFakeTimers();
    const { figure, layer, setState } = renderIn("speaking");
    const seen = await watch(figure, 3000, 5);
    // Ouvertures par seconde : changements / 2 (pauses entre groupes de mots comprises)
    const perSecond = seen.mouthChanges / 2 / 3;
    expect(perSecond).toBeGreaterThan(4.5);
    expect(perSecond).toBeLessThan(9.5);

    await setState("listening");
    expect(figure.dataset.mouth).toBe("closed");
    expect(layer("talk")).not.toHaveClass("is-on");
    const after = await watch(figure, 1000);
    expect(after.mouthOpen).toBe(0);
  });

  it("cligne des yeux toutes les 3 à 6 s, environ 120 ms, mais pas en réfléchissant", async () => {
    stubReducedMotion(false);
    vi.useFakeTimers();
    const { figure, setState } = renderIn("listening");
    const seen = await watch(figure, 20_000, 20);
    expect(seen.blinks).toBeGreaterThanOrEqual(3);
    expect(seen.blinks).toBeLessThanOrEqual(7);
    expect(TIMING.blink).toBeGreaterThanOrEqual(100);
    expect(TIMING.blink).toBeLessThanOrEqual(150);

    await setState("thinking");
    const thinking = await watch(figure, 15_000, 20);
    expect(thinking.blinks).toBe(0);
  });

  it("continue de cligner quand les états s'enchaînent vite (le minuteur ne repart pas à zéro)", async () => {
    stubReducedMotion(false);
    vi.useFakeTimers();
    // Tirage fixe (une échéance toutes les 4,2 s) : avec le hasard, le test échouait environ 1 fois sur 70.
    vi.spyOn(Math, "random").mockReturnValue(0.4);
    const { figure, setState } = renderIn("listening");
    let blinks = 0;
    for (let i = 0; i < 15; i++) {
      // 2 s d'écoute, 0,5 s de réflexion : 37,5 s en tout
      blinks += (await watch(figure, 2000, 20)).blinks;
      await setState("thinking");
      blinks += (await watch(figure, 500, 20)).blinks;
      await setState("listening");
    }
    expect(blinks).toBeGreaterThanOrEqual(4);
    vi.restoreAllMocks();
  });

  it("avec prefers-reduced-motion : ni bouche qui bat, ni clignement, ni mouvement CSS", async () => {
    stubReducedMotion(true);
    vi.useFakeTimers();
    const { figure, layer, setState } = renderIn("speaking");
    const seen = await watch(figure, 10_000, 20);
    expect(seen.mouthOpen).toBe(0);
    expect(seen.blinks).toBe(0);
    // L'expression suit toujours l'état (fondu d'opacité seulement)
    await setState("thinking");
    expect(layer("think")).toHaveClass("is-on");

    const css = CSS();
    const reduced = css.slice(css.indexOf("@media (prefers-reduced-motion: reduce)"));
    expect(reduced).toMatch(/\.pf-figure,\s*\.pf-nod,\s*\.pf-sway\s*\{\s*animation: none !important;/);
  });

  it("avec prefers-reduced-motion : pas d'inclinaison de 1,2° en réflexion (relecture T14)", () => {
    const css = CSS();
    expect(css).toMatch(/\[data-state="thinking"\] \.pf-tilt\s*\{\s*transform: rotate\(1\.2deg\);/);
    const reduced = css.slice(css.indexOf("@media (prefers-reduced-motion: reduce)"));
    // La règle neutralise aussi le sélecteur de la réflexion, qui a la même spécificité et vient après.
    expect(reduced).toMatch(/\.pf-tilt,\s*\[data-state="thinking"\] \.pf-tilt\s*\{\s*transition: none;\s*transform: none;/);
  });

  it("en « attend », le clignement ne reprend que les paupières : pas les sourcils de l'écoute (relecture T14)", async () => {
    stubReducedMotion(false);
    vi.useFakeTimers();
    const { figure, layer } = renderIn("waiting_patiently");
    let seen = false;
    for (let t = 0; t < 8000 && !seen; t += 10) {
      await act(async () => {
        await vi.advanceTimersByTimeAsync(10);
      });
      if (figure.dataset.blink === "closed") {
        seen = true;
        expect(layer("blink-wait")).toHaveClass("is-on");
        expect(layer("blink")).not.toHaveClass("is-on");
        expect(layer("wait")).toHaveClass("is-on");
      }
    }
    expect(seen).toBe(true);
  });

  it("en écoute, c'est le clignement complet (yeux et sourcils) qui sert", async () => {
    stubReducedMotion(false);
    vi.useFakeTimers();
    const { figure, layer } = renderIn("listening");
    let seen = false;
    for (let t = 0; t < 8000 && !seen; t += 10) {
      await act(async () => {
        await vi.advanceTimersByTimeAsync(10);
      });
      if (figure.dataset.blink === "closed") {
        seen = true;
        expect(layer("blink")).toHaveClass("is-on");
        expect(layer("blink-wait")).not.toHaveClass("is-on");
      }
    }
    expect(seen).toBe(true);
  });

  it("les images de Profe existent et pèsent moins de 600 Ko au total", () => {
    const files = PROFE_LAYERS.flatMap((layer) => [360, 720].map((w) => `${layer}-${w}.webp`));
    const present = readdirSync(ASSETS);
    for (const f of files) expect(present).toContain(f);
    const total = files.reduce((sum, f) => sum + statSync(join(ASSETS, f)).size, 0);
    expect(total).toBeLessThan(600 * 1024);
    // En-tête WebP (RIFF....WEBP)
    const head = readFileSync(join(ASSETS, "base-720.webp")).subarray(0, 12).toString("latin1");
    expect(head.startsWith("RIFF") && head.endsWith("WEBP")).toBe(true);
  });
});

describe("le décor de Profe (images GPT)", () => {
  afterEach(() => {
    delete document.documentElement.dataset.theme;
  });

  const parts = (container: HTMLElement) => [...container.querySelectorAll(".pf-stage > *")].map((el) => (el as HTMLElement).dataset.part ?? el.className);

  it("thème clair : le salon de jour, et la bande du bureau du jour", () => {
    document.documentElement.dataset.theme = "sable";
    const { container } = render(<ProfeScene />);
    const decor = container.querySelector('[data-part="decor"]') as HTMLImageElement;
    const desk = container.querySelector('[data-part="desk"]') as HTMLImageElement;
    expect(decor.dataset.moment).toBe("day");
    expect(decor.getAttribute("src")).toMatch(/decor-day-1536\.webp/);
    expect(decor.getAttribute("srcset")).toMatch(/decor-day-768\.webp 768w, .*decor-day-1536\.webp 1536w/);
    expect(desk.getAttribute("src")).toMatch(/desk-day-1536\.webp/);
    expect(decor).toHaveAttribute("alt", "");
  });

  it("thème sombre (noche) : le salon du soir, et il suit un changement de thème en direct", async () => {
    document.documentElement.dataset.theme = "noche";
    const { container } = render(<ProfeScene />);
    const src = (part: string) => container.querySelector(`[data-part="${part}"]`)?.getAttribute("src");
    expect(src("decor")).toMatch(/decor-night-1536\.webp/);
    expect(src("desk")).toMatch(/desk-night-1536\.webp/);

    await act(async () => {
      document.documentElement.dataset.theme = "sable";
      await Promise.resolve();
    });
    expect(src("decor")).toMatch(/decor-day-1536\.webp/);
    expect(src("desk")).toMatch(/desk-day-1536\.webp/);
  });

  it("l'examen (data-theme=noche sur l'écran, thème clair ailleurs) : le salon du soir", () => {
    document.documentElement.dataset.theme = "sable";
    const { container } = render(
      <div data-theme="noche">
        <div data-state="listening">
          <ProfeScene />
        </div>
      </div>,
    );
    expect(container.querySelector('[data-part="decor"]')).toHaveAttribute("data-moment", "night");
  });

  it("la bande du bureau est au-dessus de Profe : décor, puis Profe, puis le bureau", () => {
    const { container } = render(<ProfeScene />);
    expect(parts(container)).toEqual(["decor", "pf-figure", "desk"]);
    // Pas de z-index qui changerait l'ordre du document.
    expect(CSS()).not.toMatch(/z-index/);
    // Le salon SVG provisoire a disparu.
    expect(container.querySelector("svg")).toBeNull();
  });

  it("dans une vignette ronde (.portrait) : le mur du salon derrière Profe, sans la bande du bureau (hors cadre)", () => {
    const { container } = render(
      <div data-theme="noche">
        <div className="portrait">
          <ProfeScene />
        </div>
      </div>,
    );
    expect(parts(container)).toEqual(["decor", "pf-figure"]);
    const decor = container.querySelector('[data-part="decor"]') as HTMLImageElement;
    // L'examen (thème « noche ») : le salon du soir ; la petite image suffit pour une vignette.
    expect(decor.dataset.moment).toBe("night");
    expect(decor.getAttribute("sizes")).toBe("360px");
    expect(CSS()).toMatch(/\.portrait \.pf-decor\s*\{[^}]*width: 298\.67%;/);
  });

  it("les images du décor existent, en 1536 et 768 px, et pèsent moins de 700 Ko au total", () => {
    const files = ["decor", "desk"].flatMap((part) =>
      ["day", "night"].flatMap((moment) => [1536, 768].map((w) => `${part}-${moment}-${w}.webp`)),
    );
    const present = readdirSync(ASSETS);
    for (const f of files) expect(present).toContain(f);
    const total = files.reduce((sum, f) => sum + statSync(join(ASSETS, f)).size, 0);
    expect(total).toBeLessThan(700 * 1024);
    for (const f of files) {
      const head = readFileSync(join(ASSETS, f)).subarray(0, 12).toString("latin1");
      expect(head.startsWith("RIFF") && head.endsWith("WEBP")).toBe(true);
    }
    // La bande du bureau est un WebP avec transparence (bloc VP8X, drapeau alpha).
    const desk = readFileSync(join(ASSETS, "desk-day-1536.webp"));
    expect(desk.subarray(12, 16).toString("latin1")).toBe("VP8X");
    expect(desk[20] & 0x10).toBe(0x10);
  });

  it("la bande du bureau occupe en CSS la même hauteur que dans l'image (144 px sur 1024)", () => {
    expect(CSS()).toMatch(/\.pf-desk\s*\{\s*bottom: 0;\s*height: 14\.0625%;/);
  });
});
