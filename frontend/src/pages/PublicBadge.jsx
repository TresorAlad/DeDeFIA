import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import ScoreBadge from "../components/ScoreBadge";
import { publicApi } from "../api/publicClient";

export default function PublicBadge() {
  const token = window.location.pathname.split("/").pop();
  const [meta, setMeta] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    publicApi(`/reports/public/${token}/badge`)
      .then(setMeta)
      .catch((err) => setError(err.message));
  }, [token]);

  if (error) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-md text-critical">
        {error}
      </div>
    );
  }

  if (!meta) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background p-md text-on-surface-variant">
        Chargement du badge...
      </div>
    );
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-md">
      <Link to={`/public/reports/${token}`} className="transition-opacity hover:opacity-90">
        <ScoreBadge
          score={meta.score || 0}
          risk={meta.risk_level || "Audité"}
          branded
          subtitle={meta.target}
        />
      </Link>
    </div>
  );
}
