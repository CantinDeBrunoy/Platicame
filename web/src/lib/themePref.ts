// Préférence d'apparence (claire « sable », sombre « noche » ou celle du système), gardée
// dans le navigateur : ce n'est pas un paramètre du backend.
export type ThemePref = "sable" | "noche" | "system";
const KEY = "platicame.theme";

export function readThemePref(): ThemePref {
  const v = typeof localStorage !== "undefined" ? localStorage.getItem(KEY) : null;
  return v === "sable" || v === "noche" || v === "system" ? v : "sable";
}

export function applyThemePref(pref: ThemePref): void {
  const dark = pref === "noche" || (pref === "system" && window.matchMedia?.("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "noche" : "sable";
}

export function saveThemePref(pref: ThemePref): void {
  localStorage.setItem(KEY, pref);
  applyThemePref(pref);
}
