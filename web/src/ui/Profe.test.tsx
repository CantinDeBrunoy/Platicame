// Ce test lit les fichiers (CSS, images) : types de Node pour ce fichier seulement.
/// <reference types="node" />
import { act, render } from "@testing-library/react";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { ProfeScene } from "./Profe";
import { TIMING } from "./profeAssets";

const ASSETS = join(process.cwd(), "src", "assets", "profe");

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
    for (const name of ["base", "think", "wait", "talk", "blink"]) {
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

    const css = readFileSync(join(process.cwd(), "src", "styles", "profe.css"), "utf8");
    const reduced = css.slice(css.indexOf("@media (prefers-reduced-motion: reduce)"));
    expect(reduced).toMatch(/\.pf-figure,\s*\.pf-nod,\s*\.pf-sway\s*\{\s*animation: none !important;/);
    expect(reduced).toMatch(/\.pf-tilt\s*\{\s*transition: none;/);
  });

  it("les images existent et pèsent moins de 600 Ko au total", () => {
    const files = readdirSync(ASSETS).filter((f) => f.endsWith(".webp"));
    for (const layer of ["base", "think", "wait", "talk", "blink"]) {
      for (const w of [360, 720]) expect(files).toContain(`${layer}-${w}.webp`);
    }
    const total = files.reduce((sum, f) => sum + statSync(join(ASSETS, f)).size, 0);
    expect(total).toBeLessThan(600 * 1024);
    // En-tête WebP (RIFF....WEBP)
    const head = readFileSync(join(ASSETS, "base-720.webp")).subarray(0, 12).toString("latin1");
    expect(head.startsWith("RIFF") && head.endsWith("WEBP")).toBe(true);
  });
});
