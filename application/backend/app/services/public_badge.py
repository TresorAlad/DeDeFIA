"""Génération du badge SVG public."""

from __future__ import annotations


def _score_color(score: float | None) -> str:
    value = float(score or 0)
    if value >= 75:
        return "#38DEBB"
    if value >= 50:
        return "#E6B800"
    return "#E05252"


def build_badge_svg(score: float | None, risk_level: str | None = None) -> str:
    value = round(float(score or 0))
    color = _score_color(score)
    risk = (risk_level or "Audité").replace("&", "&amp;").replace("<", "&lt;")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="280" height="72" viewBox="0 0 280 72" role="img" aria-label="Audité par ƉeƉeFIA {value}/100">
  <rect width="280" height="72" rx="10" fill="#0f1412" stroke="{color}" stroke-width="1.5"/>
  <text x="16" y="26" fill="#9fb8ad" font-family="Arial,sans-serif" font-size="11" letter-spacing="0.08em">AUDITÉ PAR</text>
  <text x="16" y="48" fill="#ffffff" font-family="Arial,sans-serif" font-size="16" font-weight="700">ƉeƉeFIA</text>
  <text x="200" y="44" fill="{color}" font-family="Arial,sans-serif" font-size="28" font-weight="700" text-anchor="middle">{value}</text>
  <text x="236" y="44" fill="#9fb8ad" font-family="Arial,sans-serif" font-size="14" text-anchor="start">/100</text>
  <text x="264" y="60" fill="#9fb8ad" font-family="Arial,sans-serif" font-size="10" text-anchor="end">{risk}</text>
</svg>"""
