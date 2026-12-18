import { act, fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { renderRoute } from "@/test/utils";
import { CallScreen } from "./CallScreen";

/** Avance l'horloge par petits pas : React rend entre deux pas (chargements, démarrage de l'appel). */
async function advance(ms: number, step = 250) {
  for (let t = 0; t < ms; t += step) {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(Math.min(step, ms - t));
    });
  }
}

function renderCall(path = "/appel") {
  vi.stubEnv("VITE_USE_MOCKS", "true");
  vi.useFakeTimers();
  return renderRoute(path, "/appel", <CallScreen />);
}

describe("écran d'appel", () => {
  it("lance l'appel simulé et affiche Profe, les sous-titres et les commandes", async () => {
    renderCall();
    await advance(100);
    expect(screen.getByText(/Voix indisponible/)).toBeInTheDocument();
    expect(screen.getByLabelText("Durée de l'appel")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Aide en français/ })).toBeEnabled();
    expect(screen.getByRole("button", { name: /Raccrocher/ })).toBeEnabled();

    await advance(4_000);
    expect(screen.getByText(/Profe parle|Profe t'écoute|Profe réfléchit/)).toBeInTheDocument();
    expect(screen.getAllByText(/Camille/).length).toBeGreaterThan(0);
  });

  it("affiche la correction reçue pendant l'appel", async () => {
    renderCall();
    await advance(40_000);
    const panel = screen.getByRole("complementary", { name: "Corrections" });
    expect(panel).toHaveTextContent("Visité");
  });

  it("indique le mode et le niveau visé", async () => {
    renderCall("/appel?mode=debate");
    await advance(100);
    expect(screen.getByText(/Débat · niveau visé B1\.1/)).toBeInTheDocument();
  });

  it("raccrocher mène à la page de fin d'appel", async () => {
    renderCall();
    await advance(1_000);
    fireEvent.click(screen.getByRole("button", { name: /Raccrocher/ }));
    await advance(10);
    expect(screen.getByTestId("location")).toHaveTextContent("/appel/fin");
  });
});
