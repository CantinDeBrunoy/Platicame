// Outils de test : rendu d'un écran dans un routeur en mémoire, avec le profil partagé.
import { render } from "@testing-library/react";
import type { ReactElement } from "react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { ProfileProvider } from "@/app/ProfileContext";

/** Affiche le chemin courant : permet de vérifier une navigation. */
export function LocationProbe() {
  const location = useLocation();
  return <output data-testid="location">{location.pathname}</output>;
}

export function renderRoute(path: string, routePattern: string, element: ReactElement) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ProfileProvider>
        <Routes>
          <Route path={routePattern} element={element} />
          <Route path="*" element={<LocationProbe />} />
        </Routes>
      </ProfileProvider>
    </MemoryRouter>,
  );
}

/** Réponse JSON pour un fetch simulé. */
export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
