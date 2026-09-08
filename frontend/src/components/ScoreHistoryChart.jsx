import { Link } from "react-router-dom";
import Icon from "./Icon";
import { scoreTone } from "../themeColors";

function formatShortDate(value) {
  if (!value) return "";
  try {
    return new Date(value).toLocaleDateString("fr-FR", {
      day: "2-digit",
      month: "short",
    });
  } catch {
    return "";
  }
}

function buildPoints(historique) {
  const sorted = [...(historique || [])].sort(
    (a, b) => new Date(a.date).getTime() - new Date(b.date).getTime()
  );
  if (!sorted.length) return { sorted, path: "", coords: [] };

  const width = 640;
  const height = 180;
  const padX = 24;
  const padY = 20;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const coords = sorted.map((point, index) => {
    const x = padX + (sorted.length === 1 ? innerW / 2 : (index / (sorted.length - 1)) * innerW);
    const y = padY + innerH - (Math.max(0, Math.min(100, point.score)) / 100) * innerH;
    return { ...point, x, y };
  });

  const path = coords.map((c, i) => `${i === 0 ? "M" : "L"} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(" ");

  return { sorted, path, coords, width, height };
}

export default function ScoreHistoryChart({ historique, loading }) {
  const { sorted, path, coords, width, height } = buildPoints(historique);

  return (
    <div className="panel">
      <div className="panel-veil" />
      <div className="relative z-10 p-md">
        <div className="mb-md flex items-center justify-between border-b border-outline-variant/30 pb-xs">
          <div>
            <h2 className="panel-title">Évolution des scores</h2>
            <p className="mt-xs font-data-mono text-[12px] text-on-surface-variant">
              Historique des audits terminés sur vos plateformes.
            </p>
          </div>
          <Icon name="monitoring" className="text-on-surface-variant" />
        </div>

        {loading && (
          <p className="font-data-mono text-[12px] text-on-surface-variant">Chargement...</p>
        )}

        {!loading && !sorted.length && (
          <p className="font-data-mono text-[12px] text-on-surface-variant">
            Aucun audit noté pour construire l'historique.
          </p>
        )}

        {!loading && sorted.length > 0 && (
          <>
            <div className="overflow-x-auto">
              <svg
                viewBox={`0 0 ${width} ${height}`}
                className="w-full min-w-[320px]"
                role="img"
                aria-label="Graphique d'évolution des scores de sécurité"
              >
                {[0, 25, 50, 75, 100].map((tick) => {
                  const y = 20 + (180 - 40) - (tick / 100) * (180 - 40);
                  return (
                    <g key={tick}>
                      <line
                        x1="24"
                        y1={y}
                        x2={width - 24}
                        y2={y}
                        stroke="currentColor"
                        strokeOpacity="0.08"
                      />
                      <text
                        x="8"
                        y={y + 4}
                        fill="currentColor"
                        fillOpacity="0.45"
                        fontSize="10"
                        fontFamily="monospace"
                      >
                        {tick}
                      </text>
                    </g>
                  );
                })}
                <path
                  d={path}
                  fill="none"
                  stroke="rgb(var(--color-primary-container))"
                  strokeWidth="2.5"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
                {coords.map((point) => {
                  const tone = scoreTone(point.score);
                  return (
                    <g key={point.audit_id}>
                      <circle
                        cx={point.x}
                        cy={point.y}
                        r="5"
                        fill={tone.color}
                        stroke="rgb(var(--color-surface-container-high))"
                        strokeWidth="2"
                      />
                      <title>
                        {point.platform_name}: {Math.round(point.score)}/100 (
                        {formatShortDate(point.date)})
                      </title>
                    </g>
                  );
                })}
              </svg>
            </div>

            <ul className="mt-md flex flex-wrap gap-sm">
              {sorted.slice(-6).map((point) => (
                <li key={point.audit_id}>
                  <Link
                    to={`/reports/${point.audit_id}`}
                    className="inline-flex items-center gap-xs rounded border border-outline-variant/30 bg-surface-container-low px-sm py-xs font-data-mono text-[11px] text-on-surface-variant transition-colors hover:border-primary hover:text-primary"
                  >
                    <span
                      className="inline-block h-2 w-2 rounded-full"
                      style={{ backgroundColor: scoreTone(point.score).color }}
                    />
                    {point.platform_name} · {Math.round(point.score)}/100 ·{" "}
                    {formatShortDate(point.date)}
                  </Link>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </div>
  );
}
