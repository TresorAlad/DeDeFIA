import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import AppShell from "../components/AppShell";
import AgentActivity from "../components/AgentActivity";
import AgentGraph from "../components/AgentGraph";
import AuditProgress from "../components/AuditProgress";
import ConfirmDialog from "../components/ConfirmDialog";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";
import RiskList from "../components/RiskList";
import AuditDiffPanel from "../components/AuditDiffPanel";
import CompliancePanel from "../components/CompliancePanel";
import CorrectionTrackingRow, { getTrackingItem } from "../components/CorrectionTrackingRow";
import ScoreGauge from "../components/ScoreGauge";
import StatusBadge from "../components/StatusBadge";
import { CardSkeleton } from "../components/Skeleton";
import { api, downloadFile } from "../api/client";

function formatSummary(value) {
  if (!value) return "";
  const text = String(value).trim();
  if (!text.startsWith("{")) return text;
  try {
    const parsed = JSON.parse(text);
    if (typeof parsed.summary === "string") return parsed.summary;
  } catch {
    const match = text.match(/"summary"\s*:\s*"((?:[^"\\]|\\.)*)"/);
    if (match) return match[1].replace(/\\"/g, '"').replace(/\\n/g, "\n");
  }
  return text;
}

function engineLabel(engine) {
  return engine === "agents" ? "Agents IA" : "Scanners";
}

function stepText(step) {
  const raw = typeof step === "string" ? step : step?.etape || step?.title || JSON.stringify(step);
  // L'IA renvoie parfois "1. Faire X" alors que la liste HTML numérote déjà.
  return String(raw).replace(/^\s*\d+[\.\)\-:]\s*/, "");
}

function stepCommand(step) {
  if (typeof step === "string") return "";
  return step?.commande || step?.command || "";
}

function stepDetails(step) {
  if (typeof step === "string") return "";
  return step?.details || step?.detail || "";
}

function stepWhere(step) {
  if (typeof step === "string") return "";
  return step?.ou_le_faire || step?.where || "";
}

function normalizeRecommendation(rec) {
  if (typeof rec === "string") {
    return { title: rec, priority: "", why: "", steps: [], command: "" };
  }
  const steps = Array.isArray(rec.etapes)
    ? rec.etapes
    : Array.isArray(rec.steps)
    ? rec.steps
    : [];
  const detail = rec.detail || rec.description || "";
  return {
    title: rec.titre || rec.title || detail || "Recommandation",
    priority: (rec.priorite || rec.priority || "").toLowerCase(),
    why: rec.pourquoi || rec.why || (steps.length ? detail : ""),
    steps: steps.length ? steps : detail && (rec.titre || rec.title) ? [detail] : [],
    command: rec.commande || rec.command || "",
  };
}

const PRIORITY_STYLES = {
  haute: "border-critical/30 bg-critical/10 text-critical",
  moyenne: "border-warning/30 bg-warning/10 text-warning",
  basse: "border-primary-container/30 bg-primary-container/10 text-primary-container",
};

function Section({ title, subtitle, icon, children }) {
  return (
    <div className="col-span-12">
      <div className="panel">
        <div className="panel-veil" />
        <div className="relative z-10 p-md">
          <div className="mb-md flex items-center justify-between border-b border-outline-variant/30 pb-xs">
            <div>
              <h2 className="panel-title">{title}</h2>
              {subtitle && (
                <p className="mt-xs font-data-mono text-[12px] text-on-surface-variant">{subtitle}</p>
              )}
            </div>
            {icon && <Icon name={icon} className="text-on-surface-variant" />}
          </div>
          {children}
        </div>
      </div>
    </div>
  );
}

function auditPdfFilename(auditId) {
  return `ƉeƉeFIA-rapport-AUD-${String(auditId).padStart(4, "0")}.pdf`;
}

export default function Report() {
  const { auditId } = useParams();
  const navigate = useNavigate();
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [downloadingPolicy, setDownloadingPolicy] = useState(false);
  const [reanalyzing, setReanalyzing] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [shareInfo, setShareInfo] = useState(null);
  const [sharing, setSharing] = useState(false);
  const [shareOpen, setShareOpen] = useState(false);
  const [trackingBusy, setTrackingBusy] = useState(false);

  async function handleCancelAudit() {
    setCancelling(true);
    setError("");
    try {
      await api(`/audits/${auditId}/cancel`, { method: "POST" });
      const data = await api(`/reports/${auditId}`);
      setReport(data);
      setCancelOpen(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setCancelling(false);
    }
  }

  async function handleDeleteReport() {
    setDeleting(true);
    setError("");
    try {
      await api(`/audits/${auditId}`, { method: "DELETE" });
      setDeleteOpen(false);
      navigate("/reports");
    } catch (err) {
      setError(err.message);
    } finally {
      setDeleting(false);
    }
  }

  async function handleReanalyze() {
    setReanalyzing(true);
    setError("");
    try {
      const data = await api(`/reports/${auditId}/reanalyze`, { method: "POST" });
      setReport(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setReanalyzing(false);
    }
  }

  async function handleDownloadPdf() {
    setDownloading(true);
    setError("");
    try {
      await downloadFile(`/reports/${auditId}/pdf`, auditPdfFilename(auditId));
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloading(false);
    }
  }

  async function handleDownloadPolicy() {
    setDownloadingPolicy(true);
    setError("");
    try {
      const data = await api(`/reports/${auditId}/policy`);
      const blob = new Blob([data.pssi_markdown || ""], { type: "text/markdown;charset=utf-8" });
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `ƉeƉeFIA-PSSI-AUD-${String(auditId).padStart(4, "0")}.md`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloadingPolicy(false);
    }
  }

  async function handleShareReport() {
    setSharing(true);
    setError("");
    try {
      const data = await api(`/reports/${auditId}/share`, { method: "POST" });
      setShareInfo(data);
      setShareOpen(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setSharing(false);
    }
  }

  async function handleTrackingUpdate(payload) {
    setTrackingBusy(true);
    setError("");
    try {
      const data = await api(`/reports/${auditId}/tracking`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      setReport(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setTrackingBusy(false);
    }
  }

  function copyText(value, label) {
    navigator.clipboard?.writeText(value).catch(() => {});
    setError("");
    setShareInfo((prev) => (prev ? { ...prev, _copied: label } : prev));
  }

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const data = await api(`/reports/${auditId}`);
        if (!active) return;
        setReport(data);
        setError("");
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
  }, [auditId]);

  useEffect(() => {
    if (!report || (report.status !== "queued" && report.status !== "running")) return undefined;
    const timer = setInterval(async () => {
      try {
        const data = await api(`/reports/${auditId}`);
        setReport(data);
      } catch {
        /* ignore */
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [auditId, report?.status]);

  const completed = report?.status === "completed";
  const cancellable = report?.status === "queued" || report?.status === "running";

  return (
    <AppShell>
      <div className="col-span-12">
        <Link
          to="/reports"
          className="inline-flex items-center gap-xs font-label-caps text-label-caps uppercase text-on-surface-variant transition-colors hover:text-primary"
        >
          <Icon name="arrow_back" size={16} />
          Retour aux rapports
        </Link>
      </div>

      <PageHeader
        title={`AUD-${String(auditId).padStart(4, "0")}`}
        subtitle={
          report
            ? `${report.target || "Cible"} · ${engineLabel(report.engine)}${
                report.risk_level ? ` · risque ${report.risk_level}` : ""
              }`
            : "Chargement du rapport..."
        }
        actions={
          <div className="flex flex-wrap items-center gap-sm">
            {report?.engine === "agents" && (
              <span className="chip border-primary-container/30 bg-primary-container/10 text-primary-container">
                <Icon name="neurology" size={16} />
                Audit par agents IA
              </span>
            )}
            {report && <StatusBadge value={report.status} />}
            {cancellable && (
              <button
                type="button"
                onClick={() => setCancelOpen(true)}
                disabled={cancelling}
                className="btn-danger"
              >
                <Icon name="cancel" size={16} />
                {cancelling ? "Annulation..." : "Annuler l'audit"}
              </button>
            )}
            <button
              type="button"
              onClick={handleReanalyze}
              disabled={reanalyzing || !completed}
              className="btn-ghost"
              title="Régénère les recommandations sans relancer le scan"
            >
              <Icon name="refresh" size={16} className={reanalyzing ? "animate-spin" : ""} />
              {reanalyzing ? "Analyse..." : "Régénérer"}
            </button>
            <button
              type="button"
              onClick={handleShareReport}
              disabled={sharing || !completed}
              className="btn-ghost"
            >
              <Icon name="share" size={16} />
              {sharing ? "Partage..." : "Partager"}
            </button>
            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={downloading || !completed}
              className="btn-ghost"
            >
              <Icon name="download" size={16} />
              {downloading ? "Génération..." : "PDF"}
            </button>
            <button
              type="button"
              onClick={handleDownloadPolicy}
              disabled={downloadingPolicy || !completed}
              className="btn-ghost"
              title="Politique de Sécurité des Systèmes d'Information (PSSI)"
            >
              <Icon name="description" size={16} />
              {downloadingPolicy ? "Export..." : "PSSI"}
            </button>
            <button
              type="button"
              onClick={() => setDeleteOpen(true)}
              disabled={deleting}
              className="btn-danger"
            >
              <Icon name="delete" size={16} />
              {deleting ? "Suppression..." : "Supprimer"}
            </button>
            <Link to={`/reports/${auditId}/chat`} className="btn-primary">
              <Icon name="forum" size={16} />
              Assistant IA
            </Link>
          </div>
        }
      />

      <ConfirmDialog
        open={deleteOpen}
        tone="danger"
        title="Supprimer ce rapport ?"
        description="Le rapport, son score et toutes les données associées seront définitivement effacés. Cette action est irréversible."
        confirmLabel="Supprimer définitivement"
        cancelLabel="Conserver le rapport"
        loading={deleting}
        loadingLabel="Suppression..."
        onConfirm={handleDeleteReport}
        onCancel={() => !deleting && setDeleteOpen(false)}
      />

      {shareOpen && shareInfo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <button
            type="button"
            aria-label="Fermer"
            onClick={() => setShareOpen(false)}
            className="absolute inset-0 bg-surface-container-lowest/70 backdrop-blur-sm"
          />
          <div className="glass-panel relative z-10 w-full max-w-lg rounded-xl p-md">
            <h2 className="panel-title">Partager ce rapport</h2>
            <p className="mt-sm text-on-surface-variant">
              Lien public en lecture seule et badge embeddable pour votre site.
            </p>
            <div className="mt-md space-y-sm">
              <div>
                <p className="font-label-caps text-label-caps uppercase text-on-surface-variant">Lien public</p>
                <code className="mt-xs block break-all rounded border border-outline-variant/30 bg-background px-sm py-base font-data-mono text-[11px]">
                  {shareInfo.public_url}
                </code>
                <button type="button" className="btn-ghost mt-xs" onClick={() => copyText(shareInfo.public_url, "Lien public")}>
                  Copier le lien
                </button>
              </div>
              <div>
                <p className="font-label-caps text-label-caps uppercase text-on-surface-variant">Badge HTML</p>
                <code className="mt-xs block break-all rounded border border-outline-variant/30 bg-background px-sm py-base font-data-mono text-[11px]">
                  {shareInfo.embed_html}
                </code>
                <button type="button" className="btn-ghost mt-xs" onClick={() => copyText(shareInfo.embed_html, "Code embed")}>
                  Copier le code embed
                </button>
              </div>
              {shareInfo._copied && <p className="text-success">{shareInfo._copied} copié.</p>}
            </div>
            <div className="mt-md flex justify-end">
              <button type="button" className="btn-primary" onClick={() => setShareOpen(false)}>
                Fermer
              </button>
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={cancelOpen}
        tone="danger"
        title="Annuler cet audit ?"
        description="L'analyse en cours sera interrompue. Vous pourrez en lancer une nouvelle ensuite."
        confirmLabel="Annuler l'audit"
        cancelLabel="Continuer l'audit"
        loading={cancelling}
        loadingLabel="Annulation..."
        onConfirm={handleCancelAudit}
        onCancel={() => !cancelling && setCancelOpen(false)}
      />

      {error && (
        <div className="col-span-12">
          <p className="flex items-center gap-base rounded border border-critical/30 bg-critical/10 px-sm py-base font-data-mono text-data-mono text-critical">
            <Icon name="error" size={16} />
            {error}
          </p>
        </div>
      )}

      {loading && (
        <>
          <div className="col-span-12 lg:col-span-6">
            <CardSkeleton lines={5} />
          </div>
          <div className="col-span-12 lg:col-span-6">
            <CardSkeleton lines={5} />
          </div>
        </>
      )}

      {report && !loading && (
        <>
          <div className="col-span-12">
            <AuditProgress
              status={report.status}
              createdAt={report.created_at}
              startedAt={report.started_at}
              finishedAt={report.finished_at}
              progress={report.progress}
            />
          </div>

          {report.engine === "agents" && (
            <Section
              title="Orchestration des agents"
              subtitle={
                report.agent_graph?.agents?.length
                  ? "Graphe d'orchestration de l'équipe d'agents IA — chaque nœud est un agent, chaque arête une délégation parent → enfant."
                  : "Le graphe d'orchestration se construit pendant que les agents travaillent…"
              }
              icon="hub"
            >
              <AgentGraph
                agents={report.agent_graph?.agents || []}
                events={report.agent_graph?.events || []}
                height={420}
              />
            </Section>
          )}

          {report.engine === "agents" && (report.agent_graph?.events || []).length > 0 && (
            <Section
              title="Activité des agents"
              subtitle="Journal des messages et appels d'outils des agents IA"
              icon="terminal"
            >
              <AgentActivity events={report.agent_graph.events} agents={report.agent_graph.agents} />
            </Section>
          )}

          {report.note && (
            <div className="col-span-12">
              <div className="flex items-start gap-sm rounded border-l-4 border-warning bg-warning/10 p-md">
                <Icon name="info" size={18} className="mt-0.5 text-warning" />
                <p className="leading-relaxed text-warning">{report.note}</p>
              </div>
            </div>
          )}

          {completed && (
            <>
              <div className="col-span-12 lg:col-span-4">
                <ScoreGauge
                  score={report.score || 0}
                  risk={report.risk_level || "Inconnu"}
                  title="Score de l'audit"
                />
              </div>

              <CompliancePanel auditId={auditId} completed={completed} />

              {(report.open_ports || []).length > 0 && (
                <Section title="Ports ouverts" subtitle="Services detectes avant filtrage web" icon="radar">
                  <ul className="flex flex-wrap gap-base">
                    {(report.open_ports || []).map((item, index) => (
                      <li
                        key={`${item.host}-${item.port}-${index}`}
                        className="rounded border border-outline-variant/30 bg-surface-container-lowest px-sm py-base font-data-mono text-[12px]"
                      >
                        {item.host}:{item.port}
                        {item.type === "obsolete_service" ? " (sensible)" : ""}
                      </li>
                    ))}
                  </ul>
                </Section>
              )}

              {(report.web_targets || []).length > 0 && (
                <Section title="Cibles web actives" subtitle="Services HTTP/HTTPS confirmes par httpx" icon="http">
                  <ul className="space-y-xs">
                    {(report.web_targets || []).map((target, index) => (
                      <li key={index} className="font-data-mono text-[12px] text-on-surface-variant">
                        {target.url}
                        {target.status_code ? ` (${target.status_code})` : ""}
                        {target.title ? ` - ${target.title}` : ""}
                      </li>
                    ))}
                  </ul>
                </Section>
              )}

              <AuditDiffPanel auditId={auditId} completed={completed} />

              {(report.surface_hosts || []).length > 0 && (
                <Section
                  title="Surface découverte"
                  subtitle="Hôtes identifiés et pris en compte dans l'audit"
                  icon="hub"
                >
                  <ul className="flex flex-wrap gap-base">
                    {(report.surface_hosts || []).map((host) => (
                      <li
                        key={host}
                        className="rounded border border-outline-variant/30 bg-surface-container-lowest px-sm py-base font-data-mono text-[12px] text-on-surface"
                      >
                        {host}
                      </li>
                    ))}
                  </ul>
                </Section>
              )}

              <Section title="Synthèse" icon="description">
                <p className="whitespace-pre-wrap leading-relaxed text-on-surface-variant">
                  {formatSummary(report.summary) || "Synthèse non encore générée."}
                </p>
              </Section>

              <div className="col-span-12">
                <h2 className="mb-sm panel-title">Risques détectés</h2>
                <RiskList items={report.findings || []} />
              </div>

              <Section
                title="Recommandations"
                subtitle="Plan d'action vivant : suivez l'avancement de chaque correction"
                icon="lightbulb"
              >
                <ul className="space-y-sm">
                  {(report.recommendations || []).map((raw, i) => {
                    const rec = normalizeRecommendation(raw);
                    const question = `Peux-tu m'expliquer en détail, étape par étape, comment appliquer la recommandation : "${rec.title}" ?`;
                    return (
                      <li
                        key={i}
                        className="rounded border border-outline-variant/30 bg-surface-container p-md"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-sm">
                          <div className="flex items-start gap-sm">
                            <Icon name="check_circle" size={18} className="mt-0.5 text-primary-container" />
                            <p className="font-medium text-primary">{rec.title}</p>
                          </div>
                          {rec.priority && (
                            <span
                              className={`chip ${
                                PRIORITY_STYLES[rec.priority] ||
                                "border-outline-variant/30 bg-surface-variant/30 text-on-surface-variant"
                              }`}
                            >
                              {rec.priority}
                            </span>
                          )}
                        </div>

                        {rec.why && <p className="mt-sm pl-lg text-on-surface-variant">{rec.why}</p>}

                        {rec.steps.length > 0 && (
                          <ol className="mt-sm list-decimal space-y-base pl-xl text-on-surface-variant">
                            {rec.steps.map((step, s) => (
                              <li key={s}>{typeof step === "string" ? step : stepText(step)}</li>
                            ))}
                          </ol>
                        )}

                        {rec.command && (
                          <code className="ml-lg mt-sm block overflow-x-auto rounded border border-outline-variant/30 bg-surface-container-lowest px-sm py-base font-data-mono text-[12px] text-primary-container">
                            {rec.command}
                          </code>
                        )}

                        <CorrectionTrackingRow
                          kind="recommendation"
                          index={i}
                          tracking={getTrackingItem(report.correction_tracking, "recommendation", i)}
                          disabled={trackingBusy}
                          onUpdate={handleTrackingUpdate}
                        />

                        <div className="mt-sm pl-lg">
                          <Link
                            to={`/reports/${auditId}/chat?q=${encodeURIComponent(question)}`}
                            className="inline-flex items-center gap-xs font-label-caps text-label-caps uppercase text-primary-container transition-colors hover:text-primary"
                          >
                            <Icon name="forum" size={14} />
                            Demander à l'IA
                          </Link>
                        </div>
                      </li>
                    );
                  })}
                  {!(report.recommendations || []).length && (
                    <li className="text-on-surface-variant">Aucune recommandation pour le moment.</li>
                  )}
                </ul>
              </Section>

              <Section
                title="Plan de correction"
                subtitle="Chaque étape précise où agir et quelle commande utiliser"
                icon="construction"
              >
                <ol className="space-y-sm">
                  {(report.plan_correction || []).map((step, i) => {
                    const command = stepCommand(step);
                    const details = stepDetails(step);
                    const where = stepWhere(step);
                    const question = `Peux-tu détailler davantage cette étape du plan de correction : "${stepText(
                      step
                    )}" ? Explique où le faire et quelles commandes utiliser.`;
                    return (
                      <li
                        key={i}
                        className="rounded border border-outline-variant/30 bg-surface-container p-md"
                      >
                        <div className="flex items-start gap-sm">
                          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded border border-primary-container/30 bg-primary-container/10 font-data-mono text-[12px] text-primary-container">
                            {i + 1}
                          </span>
                          <div className="min-w-0 flex-1">
                            <p className="font-medium text-primary">{stepText(step)}</p>
                            {where && (
                              <p className="mt-xs font-label-caps text-label-caps uppercase text-primary-container">
                                Où : {where}
                              </p>
                            )}
                            {details && <p className="mt-sm text-on-surface-variant">{details}</p>}
                            {command && (
                              <code className="mt-sm block overflow-x-auto rounded border border-outline-variant/30 bg-surface-container-lowest px-sm py-base font-data-mono text-[12px] text-primary-container">
                                {command}
                              </code>
                            )}

                            <CorrectionTrackingRow
                              kind="plan"
                              index={i}
                              tracking={getTrackingItem(report.correction_tracking, "plan", i)}
                              disabled={trackingBusy}
                              onUpdate={handleTrackingUpdate}
                            />

                            <div className="mt-sm">
                              <Link
                                to={`/reports/${auditId}/chat?q=${encodeURIComponent(question)}`}
                                className="inline-flex items-center gap-xs font-label-caps text-label-caps uppercase text-primary-container transition-colors hover:text-primary"
                              >
                                <Icon name="forum" size={14} />
                                Demander à l'IA
                              </Link>
                            </div>
                          </div>
                        </div>
                      </li>
                    );
                  })}
                  {!(report.plan_correction || []).length && (
                    <li className="text-on-surface-variant">Aucun plan de correction pour le moment.</li>
                  )}
                </ol>
              </Section>
            </>
          )}
        </>
      )}
    </AppShell>
  );
}
