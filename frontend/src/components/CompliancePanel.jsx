import { useEffect, useState } from "react";
import Icon from "./Icon";
import { api } from "../api/client";
import { scoreTone, themeColor } from "../themeColors";

const FRAMEWORK_LABELS = {
  cdp: "CDP",
  rgpd: "RGPD",
  bceao: "BCEAO",
};

const SEVERITY_STYLES = {
  critical: "border-critical/30 bg-critical/10 text-critical",
  high: "border-warning/30 bg-warning/10 text-warning",
  medium: "border-primary-container/30 bg-primary-container/10 text-primary-container",
  low: "border-outline-variant/30 bg-surface-variant/30 text-on-surface-variant",
  info: "border-outline-variant/30 bg-surface-variant/30 text-on-surface-variant",
};

function levelTone(level) {
  if (level === "Conforme") return themeColor("success");
  if (level === "Partiellement conforme") return themeColor("warning");
  if (level === "Non conforme") return themeColor("critical");
  return themeColor("critical");
}

export default function CompliancePanel({ auditId, completed }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState(null);

  useEffect(() => {
    if (!completed || !auditId) return undefined;

    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const result = await api(`/reports/${auditId}/compliance`);
        if (active) setData(result);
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
  }, [auditId, completed]);

  if (!completed) return null;

  const scoreColor = data ? scoreTone(data.compliance_score).color : themeColor("on-surface-variant");

  return (
    <div className="col-span-12 lg:col-span-8">
      <div className="panel h-full">
        <div className="panel-veil" />
        <div className="relative z-10 p-md">
          <div className="mb-md flex flex-wrap items-start justify-between gap-sm border-b border-outline-variant/30 pb-xs">
            <div>
              <h2 className="panel-title">Conformité régionale</h2>
              <p className="mt-xs font-data-mono text-[12px] text-on-surface-variant">
                Cartographie CDP, RGPD et BCEAO a partir des écarts détectés.
              </p>
            </div>
            <Icon name="shield_lock" className="text-on-surface-variant" />
          </div>

          {error && (
            <p className="mb-sm flex items-center gap-base rounded border border-critical/30 bg-critical/10 px-sm py-base font-data-mono text-[12px] text-critical">
              <Icon name="error" size={16} />
              {error}
            </p>
          )}

          {loading && !data && (
            <p className="font-data-mono text-[12px] text-on-surface-variant">
              Analyse de conformité en cours...
            </p>
          )}

          {data && (
            <div className="space-y-md">
              <div className="grid gap-sm md:grid-cols-3">
                <div className="rounded border border-outline-variant/30 bg-surface-container-lowest p-sm">
                  <p className="font-label-caps text-label-caps uppercase text-on-surface-variant">
                    Score conformité
                  </p>
                  <p
                    className="mt-xs font-display-lg text-[28px] leading-none"
                    style={{ color: scoreColor }}
                  >
                    {Math.round(data.compliance_score)}/100
                  </p>
                </div>
                <div className="rounded border border-outline-variant/30 bg-surface-container-lowest p-sm">
                  <p className="font-label-caps text-label-caps uppercase text-on-surface-variant">
                    Niveau
                  </p>
                  <p
                    className="mt-xs font-headline-sm text-[18px]"
                    style={{ color: levelTone(data.compliance_level) }}
                  >
                    {data.compliance_level}
                  </p>
                </div>
                <div className="rounded border border-outline-variant/30 bg-surface-container-lowest p-sm">
                  <p className="font-label-caps text-label-caps uppercase text-on-surface-variant">
                    Écarts recensés
                  </p>
                  <p className="mt-xs font-display-lg text-[28px] leading-none text-on-surface">
                    {data.total_gaps}
                  </p>
                </div>
              </div>

              <div className="grid gap-sm lg:grid-cols-3">
                {(data.frameworks || []).map((fw) => {
                  const isOpen = expanded === fw.code;
                  const fwColor = scoreTone(fw.score).color;
                  return (
                    <div
                      key={fw.code}
                      className="rounded border border-outline-variant/30 bg-surface-container-low p-sm"
                    >
                      <button
                        type="button"
                        onClick={() => setExpanded(isOpen ? null : fw.code)}
                        className="flex w-full items-start justify-between gap-sm text-left"
                      >
                        <div>
                          <p className="font-label-caps text-label-caps uppercase text-primary-container">
                            {FRAMEWORK_LABELS[fw.code] || fw.code.toUpperCase()}
                          </p>
                          <p className="mt-xs text-[13px] leading-5 text-on-surface-variant">
                            {fw.name}
                          </p>
                          <p className="mt-sm font-display-lg text-[22px]" style={{ color: fwColor }}>
                            {Math.round(fw.score)}/100
                          </p>
                          <p className="mt-xs font-data-mono text-[11px] text-on-surface-variant">
                            {fw.gaps_count} écart(s)
                          </p>
                        </div>
                        <Icon
                          name={isOpen ? "chevron_right" : "chevron_right"}
                          className={`text-on-surface-variant transition-transform ${isOpen ? "rotate-90" : ""}`}
                        />
                      </button>

                      {isOpen && fw.gaps?.length > 0 && (
                        <ul className="mt-sm space-y-xs border-t border-outline-variant/20 pt-sm">
                          {fw.gaps.map((gap, index) => (
                            <li
                              key={`${gap.article}-${index}`}
                              className="rounded border border-outline-variant/20 bg-surface-container-lowest p-xs"
                            >
                              <div className="flex flex-wrap items-center gap-xs">
                                <span
                                  className={`chip ${
                                    SEVERITY_STYLES[gap.severity] ||
                                    SEVERITY_STYLES.info
                                  }`}
                                >
                                  {gap.severity}
                                </span>
                                <span className="font-data-mono text-[10px] text-on-surface-variant">
                                  {gap.article}
                                </span>
                              </div>
                              <p className="mt-xs text-[12px] font-medium text-on-surface">
                                {gap.title}
                              </p>
                              {gap.description && (
                                <p className="mt-xs text-[11px] text-on-surface-variant">
                                  {gap.description}
                                </p>
                              )}
                            </li>
                          ))}
                        </ul>
                      )}

                      {isOpen && !fw.gaps?.length && (
                        <p className="mt-sm border-t border-outline-variant/20 pt-sm text-[12px] text-success">
                          Aucun écart identifié pour ce référentiel.
                        </p>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
