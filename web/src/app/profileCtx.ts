import { createContext, useContext } from "react";
import type { Loaded } from "@/api/hooks";
import type { Profile } from "@/api/types";

export const ProfileCtx = createContext<Loaded<Profile> | null>(null);

export function useProfile(): Loaded<Profile> {
  const ctx = useContext(ProfileCtx);
  if (!ctx) throw new Error("useProfile hors de ProfileProvider");
  return ctx;
}
