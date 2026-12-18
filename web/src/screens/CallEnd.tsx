import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ApiError, api } from "@/api/client";
import { ProfeScene } from "@/ui/Profe";
import { ButtonLink } from "@/ui/Button";

interface EndState {
  sessionId: string;
  simulated: boolean;
  kind: "call" | "exam";
  /** Fin subie (coupure de la communication), à signaler avant le bilan. */
  reason?: string | null;
}

const POLL_MS = 2000;
const TIMEOUT_MS = 120_000;
const SIMULATED_DELAY_MS = 2600;

/** Transition après l'appel : « Profe prépare ton bilan… » puis bilan (ou bulletin d'examen). */
export function CallEnd() {
  const location = useLocation();
  const navigate = useNavigate();
  const st = location.state as EndState | null;
  const [late, setLate] = useState(false);

  useEffect(() => {
    if (!st) return;
    const target = st.kind === "exam" ? `/examen/bulletin/${encodeURIComponent(st.sessionId)}` : `/bilan/${encodeURIComponent(st.sessionId)}`;
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    const started = Date.now();
    const poll = async () => {
      try {
        await (st.kind === "exam" ? api.getExam(st.sessionId) : api.getSession(st.sessionId));
        if (alive) navigate(target, { replace: true });
        return;
      } catch (e) {
        if (!(e instanceof ApiError) || (e.status !== 404 && e.status !== 0)) {
          if (alive) navigate(target, { replace: true }); // l'écran du bilan affichera l'erreur
          return;
        }
      }
      if (Date.now() - started > TIMEOUT_MS) {
        if (alive) setLate(true);
        return;
      }
      timer = setTimeout(poll, POLL_MS);
    };
    timer = setTimeout(poll, st.simulated ? SIMULATED_DELAY_MS : POLL_MS);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [st, navigate]);

  if (!st) return <Navigate to="/" replace />;
  const exam = st.kind === "exam";
  return (
    <div
      className="flex min-h-screen flex-col items-center justify-center gap-6 bg-bg p-6 text-center"
      data-state="thinking"
      data-theme={exam ? "noche" : undefined}
    >
      <div className="portrait-rings">
        <div className="portrait">
          <ProfeScene />
        </div>
      </div>
      <div role="status" aria-live="polite">
        {st.reason ? <p className="mx-auto mb-4 w-fit rounded-xl bg-highlight-soft px-4 py-2 text-sm font-semibold text-ink">{st.reason}</p> : null}
        <h1 className="mb-2">{exam ? "Profe corrige ta copie…" : "Profe prépare ton bilan…"}</h1>
        <p className="m-0 text-ink-2">
          {late
            ? "C'est plus long que prévu. Le bilan apparaîtra dans ton carnet de notes dès qu'il sera prêt."
            : exam
              ? "Il relit chaque épreuve et calcule ton niveau par compétence."
              : "Il relit la conversation, note tes compétences et choisit tes trois erreurs clés."}
        </p>
      </div>
      {late ? (
        <div className="flex gap-3">
          <ButtonLink to="/carnet" variant="primary">
            Ouvrir le carnet
          </ButtonLink>
          <ButtonLink to="/">Accueil</ButtonLink>
        </div>
      ) : (
        <Link to="/" className="text-sm">
          Revenir à l'accueil sans attendre
        </Link>
      )}
    </div>
  );
}
