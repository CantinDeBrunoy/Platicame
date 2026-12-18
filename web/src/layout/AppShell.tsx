import { BookCopy, House, MapPin, NotebookText, Route, SlidersHorizontal, type LucideIcon } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { useProfile } from "@/app/profileCtx";
import { ACCENT_LABEL } from "@/lib/labels";
import { cn } from "@/lib/cn";
import { DemoBadge } from "./DemoBadge";
import { Wordmark } from "./Wordmark";
import { useApi } from "@/api/hooks";
import { api } from "@/api/client";

interface NavItem {
  to: string;
  label: string;
  short: string;
  icon: LucideIcon;
  end?: boolean;
  count?: number;
}

/** Coquille : barre latérale de 244 px (desktop) ou barre du bas à 6 onglets (mobile). */
export function AppShell() {
  const { data: profile } = useProfile();
  const settings = useApi(() => api.getSettings(), []);
  const items: NavItem[] = [
    { to: "/", label: "Accueil", short: "Accueil", icon: House, end: true },
    { to: "/parcours", label: "Parcours", short: "Parcours", icon: Route },
    { to: "/revisions", label: "Révisions", short: "Révisions", icon: BookCopy, count: profile?.dueReviews },
    { to: "/scenarios", label: "Scénarios", short: "Scénarios", icon: MapPin },
    { to: "/carnet", label: "Carnet de notes", short: "Carnet", icon: NotebookText },
    { to: "/parametres", label: "Paramètres", short: "Réglages", icon: SlidersHorizontal },
  ];

  return (
    <div className="flex min-h-screen max-md:flex-col">
      <a href="#contenu" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-raised focus:p-3">
        Aller au contenu
      </a>
      <aside
        className={cn(
          "flex w-[244px] flex-none flex-col gap-7 border-r border-line bg-surface px-4 py-6",
          "max-md:sticky max-md:bottom-0 max-md:z-10 max-md:order-2 max-md:w-auto max-md:flex-row max-md:gap-0 max-md:border-t max-md:border-r-0 max-md:px-1 max-md:py-1.5",
          "md:sticky md:top-0 md:h-screen",
        )}
      >
        <Wordmark className="px-2.5 max-md:hidden" />
        <nav aria-label="Navigation principale" className="flex flex-col gap-1 max-md:flex-1 max-md:flex-row max-md:justify-around max-md:gap-0">
          {items.map((it) => (
            <NavLink
              key={it.to}
              to={it.to}
              end={it.end}
              className={({ isActive }) =>
                cn(
                  "relative flex min-h-11 items-center gap-3 rounded-xl px-3 font-medium text-ink-2 no-underline hover:text-ink",
                  "max-md:min-h-[52px] max-md:min-w-[52px] max-md:flex-col max-md:justify-center max-md:gap-0.5 max-md:px-1 max-md:py-1.5 max-md:text-center max-md:text-[10.5px] max-md:leading-tight",
                  isActive && "bg-accent-soft font-bold text-accent-strong max-md:bg-transparent max-md:text-accent",
                )
              }
            >
              <it.icon className="size-5 flex-none" aria-hidden="true" />
              <span className="max-md:hidden">{it.label}</span>
              <span className="md:hidden">{it.short}</span>
              {it.count ? (
                <span className="count ml-auto max-md:absolute max-md:top-0.5 max-md:right-0.5 max-md:h-[17px] max-md:min-w-[18px] max-md:px-[5px] max-md:text-[10.5px]">
                  <span className="sr-only">, à faire : </span>
                  {it.count}
                </span>
              ) : null}
            </NavLink>
          ))}
        </nav>
        <div className="mt-auto flex flex-col gap-2 max-md:hidden">
          <DemoBadge />
          {profile ? (
            <div className="flex items-center gap-2.5 rounded-[14px] bg-bg p-3">
              <span className="flex size-9 items-center justify-center rounded-full bg-success font-bold text-on-success" aria-hidden="true">
                {profile.name.charAt(0).toUpperCase()}
              </span>
              <span className="flex flex-col leading-tight">
                <span className="font-medium">{profile.name}</span>
                <span className="text-[13px] text-ink-3">
                  {profile.globalLevel}
                  {settings.data ? ` · ${ACCENT_LABEL[settings.data.accent]}` : ""}
                </span>
              </span>
            </div>
          ) : null}
        </div>
      </aside>
      <main id="contenu" className="min-w-0 flex-1 px-10 pt-8 pb-12 max-md:px-4 max-md:pt-5 max-md:pb-7">
        <div className="md:hidden">
          <DemoBadge compact />
        </div>
        <div className="mx-auto flex max-w-[1160px] flex-col gap-6">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
