import { useEffect, useState, useSyncExternalStore } from "react";
import { ApiError, currentSource, detectSource, subscribeSource, type DataSource } from "./client";

export interface Loaded<T> {
  data: T | null;
  error: ApiError | Error | null;
  loading: boolean;
  reload: () => void;
}

interface Slot<T> {
  key: string | null;
  data: T | null;
  error: Error | null;
}

/**
 * Charge une ressource de l'API. `deps` (valeurs simples) relance le chargement ; pendant un
 * rechargement, la donnée précédente reste disponible.
 */
export function useApi<T>(loader: () => Promise<T>, deps: unknown[] = []): Loaded<T> {
  const [tick, setTick] = useState(0);
  const key = `${JSON.stringify(deps)}#${tick}`;
  const [slot, setSlot] = useState<Slot<T>>({ key: null, data: null, error: null });

  useEffect(() => {
    let alive = true;
    loader().then(
      (data) => alive && setSlot({ key, data, error: null }),
      (e: unknown) => alive && setSlot((s) => ({ key, data: s.data, error: e instanceof Error ? e : new Error(String(e)) })),
    );
    return () => {
      alive = false;
    };
    // Le chargeur change à chaque rendu : seule la clé (deps + rechargements) compte.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  return {
    data: slot.data,
    error: slot.key === key ? slot.error : null,
    loading: slot.key !== key,
    reload: () => setTick((t) => t + 1),
  };
}

/** Source des données courante : « backend », « demo », ou null tant qu'on ne sait pas. */
export function useDataSource(): DataSource | null {
  const s = useSyncExternalStore(subscribeSource, currentSource, currentSource);
  useEffect(() => {
    void detectSource();
  }, []);
  return s;
}
