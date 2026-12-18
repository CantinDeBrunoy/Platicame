// Échec du démarrage (création de la séance) : l'appel et l'examen proposent de réessayer ou de
// revenir à l'accueil, et le bouton de fin ramène à l'accueil au lieu de ne rien faire.
import { act, fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "@/api/client";
import { renderRoute } from "@/test/utils";
import { CallScreen } from "./CallScreen";
import { ExamScreen } from "./Exam";

vi.mock("@/call/rtvi", () => ({
  CONNECTION_LOST: "connexion perdue",
  RtviClosedError: class extends Error {},
  RtviConnection: class {},
  openMicrophone: () => {
    const track = { stop: () => undefined, enabled: true };
    return Promise.resolve({ getTracks: () => [track], getAudioTracks: () => [track] });
  },
}));

beforeEach(() => {
  vi.stubEnv("VITE_USE_MOCKS", "true");
  vi.spyOn(api, "voiceAvailable").mockResolvedValue(true);
});

describe("appel : échec du démarrage", () => {
  it("affiche l'erreur, réessaie, puis revient à l'accueil", async () => {
    const startCall = vi.spyOn(api, "startCall").mockRejectedValue(new Error("serveur indisponible"));
    renderRoute("/appel", "/appel", <CallScreen />);
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Impossible de démarrer l'appel : serveur indisponible");
    expect(startCall).toHaveBeenCalledTimes(1);

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Réessayer/ }));
    });
    expect(startCall).toHaveBeenCalledTimes(2);
    expect(await screen.findByRole("alert")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Retour à l'accueil/ }));
    expect(screen.getByTestId("location")).toHaveTextContent(/^\/$/);
  });

  it("le bouton Raccrocher ramène à l'accueil", async () => {
    vi.spyOn(api, "startCall").mockRejectedValue(new Error("serveur indisponible"));
    renderRoute("/appel", "/appel", <CallScreen />);
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: /Raccrocher/ }));
    expect(screen.getByTestId("location")).toHaveTextContent(/^\/$/);
  });
});

describe("examen : échec du démarrage", () => {
  it("affiche l'erreur et propose de réessayer ou de quitter vers l'accueil", async () => {
    const startExam = vi.spyOn(api, "startExam").mockRejectedValue(new Error("serveur indisponible"));
    renderRoute("/examen?type=placement", "/examen", <ExamScreen />);
    fireEvent.click(await screen.findByRole("button", { name: /Commencer l'examen/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Impossible de démarrer l'examen : serveur indisponible");

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /Réessayer/ }));
    });
    expect(startExam).toHaveBeenCalledTimes(2);

    const quit = screen.getByRole("button", { name: "Quitter l'examen" });
    expect(quit).toBeEnabled();
    fireEvent.click(quit);
    expect(screen.getByTestId("location")).toHaveTextContent(/^\/$/);
  });
});
