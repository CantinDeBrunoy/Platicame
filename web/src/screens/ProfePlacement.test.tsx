// Profe dans les écrans : les retouches de la relecture T14 (accueil, étiquette d'état sur mobile).
// Ce test lit le CSS : types de Node pour ce fichier seulement.
/// <reference types="node" />
import { act } from "@testing-library/react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { renderRoute } from "@/test/utils";
import { CallScreen } from "./CallScreen";
import { Onboarding } from "./Onboarding";

describe("Profe dans les écrans", () => {
  it("accueil : la vignette de Profe écoute (sourire, clignement) au lieu de parler en continu", () => {
    vi.stubEnv("VITE_USE_MOCKS", "true");
    const { container } = renderRoute("/bienvenue", "/bienvenue", <Onboarding />);
    const scene = container.querySelector(".profe");
    expect(scene).not.toBeNull();
    expect(scene?.closest("[data-state]")).toHaveAttribute("data-state", "listening");
  });

  it("appel sur mobile : l'étiquette d'état est posée sur la bande du bureau, loin du chignon", async () => {
    vi.stubEnv("VITE_USE_MOCKS", "true");
    vi.useFakeTimers();
    const { container } = renderRoute("/appel", "/appel", <CallScreen />);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(100);
    });
    const art = container.querySelector(".art") as HTMLElement;
    const chip = container.querySelector(".st-chip") as HTMLElement;
    // La hauteur de l'image sur mobile est une variable CSS commune, définie dans le CSS de Profe.
    const css = readFileSync(join(process.cwd(), "src", "styles", "profe.css"), "utf8");
    const artHeight = Number(/--profe-art-h-mobile:\s*(\d+)px;/.exec(css)?.[1]);
    expect(artHeight).toBeGreaterThan(0);
    expect(art.className).toContain("max-md:h-[var(--profe-art-h-mobile)]");
    const m = /max-md:!top-\[calc\(var\(--profe-art-h-mobile\)_-_(\d+)px\)\]/.exec(chip.className);
    expect(m).not.toBeNull();
    const top = artHeight - Number(m?.[1]);
    const chipHeight = /max-md:!h-8\b/.test(chip.className) ? 32 : 40;
    // Le bord du bureau est à 87 % de la hauteur de l'image : l'étiquette tient entre lui et le bas.
    expect(top).toBeGreaterThanOrEqual(0.87 * artHeight);
    expect(top + chipHeight).toBeLessThanOrEqual(artHeight);
  });
});
