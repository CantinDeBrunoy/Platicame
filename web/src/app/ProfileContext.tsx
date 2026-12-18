import type { ReactNode } from "react";
import { api } from "@/api/client";
import { useApi } from "@/api/hooks";
import { ProfileCtx } from "./profileCtx";

/** Profil de l'apprenant, chargé une fois et partagé (barre latérale, accueil, appels). */
export function ProfileProvider({ children }: { children: ReactNode }) {
  const loaded = useApi(() => api.getProfile(), []);
  return <ProfileCtx.Provider value={loaded}>{children}</ProfileCtx.Provider>;
}
