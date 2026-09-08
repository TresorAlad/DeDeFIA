import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../components/Icon";
import RiskList from "../components/RiskList";
import ScoreBadge from "../components/ScoreBadge";
import ScoreGauge from "../components/ScoreGauge";
import { publicApi } from "../api/publicClient";

function formatSummary(value) {
  if (!value) return "";
  const text = String(value).trim();
  if (!text.startsWith("{")) return text;
  try {
    const parsed = JSON.parse(text);
    if (typeof parsed.summary === "string") return parsed.summary;
  } catch {
    /* ignore */
  }
  return text;
}

export default function PublicReport() {
  const token = window.location.pathname.split("/").pop();
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    publicApi(`/reports/public/${token}`)
      .then(setReport)
      .catch((err) => setError(err.message));
  }, [token]);

  if (error) {
    return (
      <div className="mx-auto max-w-3xl p-lg text-critical">
        <p>{error}</p>
        <Link to="/" className="mt-sm inline-block text-primary">
          Retour à l'accueil
        </Link>
      </div>
    );
  }

  if (!report) {
    return (
      <div className="mx-auto max-w-3xl p-lg text-on-surface-variant">
        Chargement du rapport public...
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-outline-variant/40 bg-surface-container px-md py-sm">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-sm">
          <div>
            <p className="font-label-caps text-label-caps uppercase text-primary-container">
              Rapport public ƉeƉeFIA
            </p>
            <h1 className="font-headline-sm text-primary">
              AUD-{String(report.audit_id).padStart(4, "0")} · {report.target}
            </h1>
          </div>
          <ScoreBadge score={report.score || 0} risk={report.risk_level} branded />
        </div>
      </header>

      <main className="mx-auto grid max-w-5xl gap-md p-md md:grid-cols-3">
        <div className="md:col-span-1">
          <ScoreGauge score={report.score || 0} risk={report.risk_level || "Inconnu"} title="Score" />
        </div>

        <div className="md:col-span-2 rounded border border-outline-variant/30 bg-surface-container p-md">
          <h2 className="panel-title">Synthèse</h2>
          <p className="mt-sm whitespace-pre-wrap text-on-surface-variant">
            {formatSummary(report.summary) || "Synthèse non disponible."}
          </p>
        </div>

        <div className="md:col-span-3">
          <h2 className="mb-sm panel-title">Risques détectés</h2>
          <RiskList items={report.findings || []} />
        </div>
      </main>

      <footer className="border-t border-outline-variant/40 px-md py-sm text-center font-data-mono text-[12px] text-on-surface-variant">
        <Icon name="verified_user" size={14} className="mr-xs inline-block align-middle" />
        Audit réalisé par{" "}
        <Link to="/" className="text-primary">
          ƉeƉeFIA
        </Link>
      </footer>
    </div>
  );
}
