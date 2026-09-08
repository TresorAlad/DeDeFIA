import { useState } from "react";
import Icon from "./Icon";

const STATUS_OPTIONS = [
  { value: "", label: "Non suivi" },
  { value: "en_cours", label: "En cours" },
  { value: "corrige", label: "Corrigé" },
  { value: "ignore", label: "Ignoré" },
];

const STATUS_STYLES = {
  corrige: "border-success/30 bg-success/10 text-success",
  en_cours: "border-warning/30 bg-warning/10 text-warning",
  ignore: "border-outline-variant/30 bg-surface-variant/20 text-on-surface-variant",
};

function formatDate(value) {
  if (!value) return "";
  try {
    return new Date(value).toLocaleString("fr-FR", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "";
  }
}

export default function CorrectionTrackingRow({
  kind,
  index,
  tracking,
  disabled,
  onUpdate,
}) {
  const current = tracking || {};
  const status = current.status || "";
  const [assignee, setAssignee] = useState(current.assignee || "");

  function saveAssignee() {
    if ((assignee || "") === (current.assignee || "")) return;
    onUpdate({
      kind,
      index,
      status: status || null,
      assignee,
    });
  }

  return (
    <div className="mt-sm rounded border border-outline-variant/30 bg-surface-container-lowest p-sm">
      <div className="flex flex-wrap items-end gap-sm">
        <div className="min-w-[140px] flex-1">
          <label className="field-label">Statut</label>
          <select
            className="input-field"
            value={status}
            disabled={disabled}
            onChange={(e) =>
              onUpdate({
                kind,
                index,
                status: e.target.value || null,
                assignee: current.assignee || "",
              })
            }
          >
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value || "none"} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="min-w-[160px] flex-1">
          <label className="field-label">Responsable</label>
          <input
            className="input-field"
            type="text"
            placeholder="Nom ou équipe"
            value={assignee}
            disabled={disabled}
            onChange={(e) => setAssignee(e.target.value)}
            onBlur={saveAssignee}
          />
        </div>

        {status && (
          <span className={`chip ${STATUS_STYLES[status] || ""}`}>
            <Icon
              name={
                status === "corrige"
                  ? "check_circle"
                  : status === "en_cours"
                  ? "pending"
                  : "block"
              }
              size={14}
            />
            {STATUS_OPTIONS.find((o) => o.value === status)?.label}
          </span>
        )}
      </div>

      {current.updated_at && (
        <p className="mt-xs font-data-mono text-[11px] text-on-surface-variant">
          Dernière mise à jour : {formatDate(current.updated_at)}
        </p>
      )}
    </div>
  );
}

export function getTrackingItem(tracking, kind, index) {
  const key = kind === "recommendation" ? "recommendations" : "plan_correction";
  const list = tracking?.[key] || [];
  return list.find((item) => item.index === index) || null;
}
