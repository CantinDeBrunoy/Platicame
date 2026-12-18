// Profe dans les écrans : les retouches de la relecture T14 (accueil, étiquette d'état sur mobile).
import { act } from "@testing-library/react";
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
    const artHeight = Number(/max-md:h-\[(\d+)px\]/.exec(art.className)?.[1]);
    const m = /max-md:!top-\[calc\((\d+)px_-_(\d+)px\)\]/.exec(chip.className);
    expect(m).not.toBeNull();
    expect(Number(m?.[1])).toBe(artHeight);
    const top = artHeight - Number(m?.[2]);
    const chipHeight = /max-md:!h-8\b/.test(chip.className) ? 32 : 40;
    // Le bord du bureau est à 87 % de la hauteur de l'image : l'étiquette tient entre lui et le bas.
    expect(top).toBeGreaterThanOrEqual(0.87 * artHeight);
    expect(top + chipHeight).toBeLessThanOrEqual(artHeight);
  });
});
