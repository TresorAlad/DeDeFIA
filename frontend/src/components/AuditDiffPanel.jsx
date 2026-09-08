import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Icon from "./Icon";
import RiskList from "./RiskList";
import { api } from "../api/client";
import { scoreTone, themeColor } from "../themeColors";

function formatAuditDate(value) {
  if (!value) return "-";
  try {
    return new Date(value).toLocaleDateString("fr-FR", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    });
  } catch {
    return "-";
  }
}

function formatAuditOption(audit) {
  const date = formatAuditDate(audit.created_at);
  const score = audit.score != null ? `${Math.round(audit.score)}/100` : "sans score";
  return `AUD-${String(audit.id).padStart(4, "0")} · ${date} · ${score}`;
}

function driftSeverityStyle(severity) {
  if (severity === "high") return "border-critical/30 bg-critical/10 text-critical";
  if (severity === "medium") return "border-warning/30 bg-warning/10 text-warning";
  return "border-outline-variant/30 bg-surface-variant/30 text-on-surface-variant";
}

function driftIcon(type) {
  if (type === "new_subdomain") return "dns";
  if (type === "score_drop") return "trending_down";
  if (type === "score_improvement") return "trending_up";
  if (type === "ssl_drift") return "lock";
  return "info";
}

function deltaTone(delta) {
  if (delta == null) return themeColor("outline-variant");
  if (delta > 0) return themeColor("success");
  if (delta < 0) return themeColor("critical");
  return themeColor("on-surface-variant");
}

function CategoryDiffTable({ changes }) {
  if (!changes?.length) {
    return (
      <p className="font-data-mono text-[12px] text-on-surface-variant">
        Aucune évolution de catégorie disponible pour cette comparaison.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[480px] border-collapse font-data-mono text-[12px]">
        <thead>
          <tr className="border-b border-outline-variant/40 text-left text-on-surface-variant">
            <th className="py-base pr-sm">Catégorie</th>
            <th className="py-base pr-sm">Avant</th>
            <th className="py-base pr-sm">Après</th>
            <th className="py-base">Évolution</th>
          </tr>
        </thead>
        <tbody>
          {changes.map((row) => {
            const prevDisplay =
              row.previous == null ? "Non évalué" : `${Math.round(row.previous)} %`;
            const curDisplay =
              row.current == null ? "Non évalué" : `${Math.round(row.current)} %`;
            const deltaColor = deltaTone(row.delta);
            let deltaLabel = "-";
            if (row.delta != null) {
              deltaLabel = row.delta > 0 ? `+${row.delta}` : String(row.delta);
            } else if (row.previous == null && row.current != null) {
              deltaLabel = "Nouvelle";
            } else if (row.previous != null && row.current == null) {
              deltaLabel = "Perdue";
            }

            return (
              <tr key={row.label} className="border-b border-outline-variant/20">
                <td className="py-sm pr-sm text-on-surface">{row.label}</td>
                <td className="py-sm pr-sm text-on-surface-variant">{prevDisplay}</td>
                <td className="py-sm pr-sm text-on-surface">{curDisplay}</td>
                <td className="py-sm font-semibold" style={{ color: deltaColor }}>
                  {deltaLabel}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export default function AuditDiffPanel({ auditId, completed }) {
  const [diff, setDiff] = useState(null);
  const [previousId, setPreviousId] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!completed || !auditId) return undefined;

    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const query = previousId ? `?previous_id=${previousId}` : "";
        const data = await api(`/reports/${auditId}/diff${query}`);
        if (!active) return;
        setDiff(data);
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    }

    load();
    return () => {
      active = false;
    };
  }, [auditId, completed, previousId]);

  if (!completed) return null;

  const comparable = (diff?.comparable_audits || []).filter((a) => a.id !== Number(auditId));
  const hasPrevious = Boolean(diff?.previous_audit_id);
  const scoreDelta = diff?.score_delta;
  const improving = diff?.improving;

  return (
    <div className="col-span-12">
      <div className="panel">
        <div className="panel-veil" />
        <div className="relative z-10 p-md">
          <div className="mb-md flex flex-wrap items-start justify-between gap-sm border-b border-outline-variant/30 pb-xs">
            <div>
              <h2 className="panel-title">Comparaison entre audits</h2>
              <p className="mt-xs font-data-mono text-[12px] text-on-surface-variant">
                {hasPrevious
                  ? `Audit du ${formatAuditDate(diff.previous_created_at)} vs ${formatAuditDate(diff.current_created_at)}`
                  : "Premier audit terminé sur cette plateforme : aucune comparaison disponible."}
              </p>
            </div>
            <Icon name="compare_arrows" className="text-on-surface-variant" />
          </div>

          {error && (
            <p className="mb-sm flex items-center gap-base rounded border border-critical/30 bg-critical/10 px-sm py-base font-data-mono text-[12px] text-critical">
              <Icon name="error" size={16} />
              {error}
            </p>
          )}

          {comparable.length > 0 && (
            <div className="mb-md max-w-xl">
              <label className="field-label" htmlFor="audit-diff-select">
                Comparer avec
              </label>
              <select
                id="audit-diff-select"
                className="input-field"
                value={previousId}
                onChange={(e) => setPreviousId(e.target.value)}
                disabled={loading}
              >
                <option value="">Audit précédent (automatique)</option>
                {comparable.map((audit) => (
                  <option key={audit.id} value={audit.id}>
                    {formatAuditOption(audit)}
                  </option>
                ))}
              </select>
            </div>
          )}

          {loading && !diff && (
            <p className="font-data-mono text-[12px] text-on-surface-variant">Analyse de l'évolution...</p>
          )}

          {diff && hasPrevious && (
            <div className="space-y-md">
              <div className="grid gap-sm md:grid-cols-3">
                <div className="rounded border border-outline-variant/30 bg-surface-container-lowest p-sm">
                  <p className="font-label-caps text-label-caps uppercase text-on-surface-variant">Score avant</p>
                  <p className="mt-xs font-display-lg text-[28px] leading-none text-on-surface-variant">
                    {diff.previous_score != null ? Math.round(diff.previous_score) : "-"}
                  </p>
                </div>
                <div className="rounded border border-outline-variant/30 bg-surface-container-lowest p-sm">
                  <p className="font-label-caps text-label-caps uppercase text-on-surface-variant">Score actuel</p>
                  <p
                    className="mt-xs font-display-lg text-[28px] leading-none"
                    style={{ color: scoreTone(diff.current_score || 0).color }}
                  >
                    {diff.current_score != null ? Math.round(diff.current_score) : "-"}
                  </p>
                </div>
                <div className="rounded border border-outline-variant/30 bg-surface-container-lowest p-sm">
                  <p className="font-label-caps text-label-caps uppercase text-on-surface-variant">Évolution</p>
                  <p
                    className="mt-xs flex items-center gap-base font-display-lg text-[28px] leading-none"
                    style={{ color: deltaTone(scoreDelta) }}
                  >
                    <Icon
                      name={improving ? "trending_up" : scoreDelta < 0 ? "trending_down" : "trending_flat"}
                      size={24}
                    />
                    {scoreDelta != null ? (scoreDelta > 0 ? `+${scoreDelta}` : scoreDelta) : "-"}
                  </p>
                  <p className="mt-xs font-data-mono text-[12px] text-on-surface-variant">
                    {improving
                      ? "La posture s'améliore."
                      : scoreDelta < 0
                      ? "La posture se dégrade."
                      : "Score stable."}
                  </p>
                </div>
              </div>

              <div>
                <h3 className="mb-sm font-headline-sm text-primary" style={{ fontSize: "18px" }}>
                  Évolution par catégorie
                </h3>
                <CategoryDiffTable changes={diff.category_changes} />
              </div>

              {(diff.drift_signals?.length > 0 || diff.alert_summary?.length > 0) && (
                <div>
                  <h3 className="mb-sm flex items-center gap-base font-headline-sm text-primary" style={{ fontSize: "18px" }}>
                    <Icon name="radar" size={18} />
                    Signaux de dérive
                  </h3>
                  <ul className="space-y-xs">
                    {(diff.drift_signals || []).map((signal, index) => (
                      <li
                        key={`drift-${signal.type}-${index}`}
                        className={`flex items-start gap-sm rounded border px-sm py-base ${driftSeverityStyle(signal.severity)}`}
                      >
                        <Icon name={driftIcon(signal.type)} size={18} className="mt-0.5 shrink-0" />
                        <div>
                          <p className="font-medium">{signal.title}</p>
                          {signal.detail && (
                            <p className="mt-xs font-data-mono text-[11px] opacity-90">{signal.detail}</p>
                          )}
                        </div>
                      </li>
                    ))}
                    {(diff.alert_summary || []).map((alert, index) => (
                      <li
                        key={`alert-${index}`}
                        className="flex items-start gap-sm rounded border border-outline-variant/30 bg-surface-container-low px-sm py-base text-on-surface-variant"
                      >
                        <Icon name="notifications" size={18} className="mt-0.5 shrink-0" />
                        <p className="font-data-mono text-[12px]">{alert}</p>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="grid gap-md lg:grid-cols-2">
                <div>
                  <h3 className="mb-sm flex items-center gap-base font-headline-sm text-critical" style={{ fontSize: "18px" }}>
                    <Icon name="add_circle" size={18} />
                    Nouvelles vulnérabilités ({diff.new_findings?.length || 0})
                  </h3>
                  <RiskList items={diff.new_findings || []} />
                </div>
                <div>
                  <h3 className="mb-sm flex items-center gap-base font-headline-sm text-success" style={{ fontSize: "18px" }}>
                    <Icon name="check_circle" size={18} />
                    Vulnérabilités corrigées ({diff.fixed_findings?.length || 0})
                  </h3>
                  <RiskList items={diff.fixed_findings || []} />
                </div>
              </div>

              {diff.previous_audit_id && (
                <p className="font-data-mono text-[12px] text-on-surface-variant">
                  Rapport de référence :{" "}
                  <Link to={`/reports/${diff.previous_audit_id}`} className="text-primary hover:underline">
                    AUD-{String(diff.previous_audit_id).padStart(4, "0")}
                  </Link>
                </p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
