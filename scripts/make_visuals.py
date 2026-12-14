#!/usr/bin/env python3
"""Regenerate docs/assets/{results,architecture}.svg (stdlib only).

The results chart is computed live from the package's own demo seed
(``Store.seed_demo``) in an in-memory database at a fixed reference date:
exam countdowns, the rule-based daily plan for a 120-minute budget, and
the seeded study sessions. No retention figure is shown — the demo seed
contains no reviews, so ``stats().retention_pct`` is honestly ``None``.
Run:  python3 scripts/make_visuals.py
"""
from __future__ import annotations

import sys
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from atillai_study_planner.storage import Store  # noqa: E402

REF = date(2026, 12, 14)  # fixed so countdowns/plan are reproducible
PLAN_MINUTES = 120  # the daily-plan budget illustrated below
OUT = ROOT / "docs" / "assets"
FONT = "'Segoe UI', Tahoma, 'Noto Sans Arabic', sans-serif"
INK = "#1e1b4b"


def results_svg() -> str:
    store = Store(":memory:")
    store.seed_demo(REF)
    subjects = sorted(store.list_subjects(), key=lambda s: s.exam_date or REF)
    stats = store.stats(REF)
    plan = store.daily_plan(PLAN_MINUTES, REF)
    color = {s.id: s.color for s in subjects}

    # --- exam countdown timeline (days from the reference date) ---
    max_days = max(s.days_to_exam(REF) or 0 for s in subjects)
    tx = lambda d: 120 + d / max_days * 940  # noqa: E731
    timeline = [f'<line x1="{tx(0):.0f}" y1="238" x2="{tx(max_days):.0f}" y2="238" '
                f'stroke="#c7d2fe" stroke-width="5" stroke-linecap="round"/>',
                f'<circle cx="{tx(0):.0f}" cy="238" r="8" fill="{INK}"/>',
                f'<text x="{tx(0):.0f}" y="272" text-anchor="middle" font-size="14" fill="#6366f1">today امروز</text>']
    for s in subjects:
        d = s.days_to_exam(REF) or 0
        timeline.append(
            f'<circle cx="{tx(d):.0f}" cy="238" r="13" fill="{s.color}" stroke="#ffffff" stroke-width="3"/>'
            f'<text x="{tx(d):.0f}" y="206" text-anchor="middle" font-size="20" font-weight="700" fill="{INK}">{escape(s.name)}</text>'
            f'<text x="{tx(d):.0f}" y="272" text-anchor="middle" font-size="15" fill="#4338ca">in {d} days · {d} روز</text>'
        )

    # --- daily plan: one stacked bar, segment width ∝ allocated minutes ---
    segments, x = [], 120.0
    for block in plan:
        w = 960 * block.minutes / PLAN_MINUTES
        segments.append(
            f'<rect x="{x:.0f}" y="348" width="{w:.0f}" height="58" fill="{color[block.subject_id]}"/>'
            f'<text x="{x + w / 2:.0f}" y="374" text-anchor="middle" font-size="18" font-weight="700" fill="#ffffff">{escape(block.name)}</text>'
            f'<text x="{x + w / 2:.0f}" y="397" text-anchor="middle" font-size="15" fill="#ffffff">{block.minutes} min</text>'
            f'<text x="{x + w / 2:.0f}" y="434" text-anchor="middle" font-size="13.5" fill="#6366f1">{escape(block.reason)}</text>'
        )
        x += w

    # --- seeded sessions, oldest first (read back from the stats window) ---
    # seed_demo logs sessions at REF-2, REF-1, REF; query them directly.
    rows = store._conn.execute(  # noqa: SLF001 - same-repo reporting script
        "SELECT studied_on, minutes FROM sessions ORDER BY studied_on").fetchall()
    sessions = [(date.fromisoformat(r[0]), r[1]) for r in rows]
    max_min = max(m for _, m in sessions)
    bars = []
    for i, (day, minutes) in enumerate(sessions):
        bx = 170 + i * 150
        h = 92 * minutes / max_min
        label = {0: "today", 1: "yesterday"}.get((REF - day).days, f"{(REF - day).days} days ago")
        bars.append(
            f'<rect x="{bx}" y="{600 - h:.0f}" width="84" height="{h:.0f}" rx="8" fill="#6366f1"/>'
            f'<text x="{bx + 42}" y="{588 - h:.0f}" text-anchor="middle" font-size="17" font-weight="700" fill="{INK}">{minutes} min</text>'
            f'<text x="{bx + 42}" y="626" text-anchor="middle" font-size="14" fill="#6366f1">{label}</text>'
        )

    kpis = [("Due cards", str(stats.due_today)),
            ("Minutes (7 days)", str(stats.minutes_last_7_days)),
            ("Streak (days)", str(stats.study_streak_days))]
    kpi_svg = "".join(
        f'<rect x="{700 + i * 140}" y="500" width="128" height="100" rx="14" fill="#ffffff" stroke="#c7d2fe"/>'
        f'<text x="{764 + i * 140}" y="552" text-anchor="middle" font-size="32" font-weight="700" fill="{INK}">{v}</text>'
        f'<text x="{764 + i * 140}" y="582" text-anchor="middle" font-size="12" fill="#6366f1">{label}</text>'
        for i, (label, v) in enumerate(kpis)
    )
    grid = "".join(
        f'<line x1="{x}" y1="0" x2="{x}" y2="675" stroke="#e0e7ff" stroke-width="1"/>'
        for x in range(60, 1200, 60)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675" font-family="{FONT}">
<rect width="1200" height="675" fill="#eef2ff"/>
{grid}
<text x="56" y="62" font-size="34" font-weight="700" fill="{INK}">Exam countdown &amp; today's plan</text>
<text x="56" y="96" font-size="17" fill="#6366f1">Demo seed data — Store.seed_demo() · {stats.subjects} subjects · {stats.cards} flashcards · reference date {REF.isoformat()}</text>
<text x="56" y="150" font-size="19" font-weight="700" fill="#4338ca">Days to each exam</text>
{''.join(timeline)}
<text x="56" y="322" font-size="19" font-weight="700" fill="#4338ca">Daily plan for {PLAN_MINUTES} available minutes (rule-based: exam proximity + due cards)</text>
<clipPath id="planclip"><rect x="120" y="348" width="960" height="58" rx="14"/></clipPath>
<g clip-path="url(#planclip)">{''.join(segments)}</g>
<text x="56" y="488" font-size="19" font-weight="700" fill="#4338ca">Seeded study sessions</text>
{''.join(bars)}
{kpi_svg}
<text x="1144" y="656" text-anchor="end" font-size="13" fill="#a5b4fc">scripts/make_visuals.py</text>
</svg>
'''


def architecture_svg() -> str:
    # The SM-2 review loop as a cycle, with interfaces and storage around it.
    grid = "".join(
        f'<line x1="{x}" y1="0" x2="{x}" y2="675" stroke="#e0e7ff" stroke-width="1"/>'
        for x in range(60, 1200, 60)
    )

    def node(cx, cy, title, sub, fill, tcol="#ffffff", scol="#e0e7ff"):
        return (f'<rect x="{cx - 132}" y="{cy - 44}" width="264" height="88" rx="16" fill="{fill}"/>'
                f'<text x="{cx}" y="{cy - 6}" text-anchor="middle" font-size="19" font-weight="700" fill="{tcol}">{title}</text>'
                f'<text x="{cx}" y="{cy + 22}" text-anchor="middle" font-size="13.5" fill="{scol}">{sub}</text>')

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675" font-family="{FONT}">
<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#4f46e5"/></marker></defs>
<rect width="1200" height="675" fill="#eef2ff"/>
{grid}
<text x="56" y="62" font-size="34" font-weight="700" fill="{INK}">Architecture — the SM-2 loop</text>
<text x="56" y="96" font-size="17" fill="#6366f1">Zero runtime dependencies · classic SM-2 (Wozniak, 1987) + a transparent priority rule, no ML</text>
<path d="M 600 196 A 168 168 0 1 1 599 196" fill="none" stroke="#c7d2fe" stroke-width="3" stroke-dasharray="8 7"/>
{node(600, 196, "Due cards", "storage.due_cards()", "#4f46e5")}
{node(768, 364, "Grade recall 0–5", "CLI / web review", "#7c3aed")}
{node(600, 532, "sm2_update() · core.py", "ease · interval 1 → 6 → ×ease", "#2563eb")}
{node(432, 364, "Next due date", "stored per card", "#0891b2")}
<line x1="700" y1="240" x2="742" y2="312" stroke="#4f46e5" stroke-width="2.5" marker-end="url(#a)"/>
<line x1="742" y1="416" x2="700" y2="488" stroke="#4f46e5" stroke-width="2.5" marker-end="url(#a)"/>
<line x1="500" y1="488" x2="458" y2="416" stroke="#4f46e5" stroke-width="2.5" marker-end="url(#a)"/>
<line x1="458" y1="312" x2="500" y2="240" stroke="#4f46e5" stroke-width="2.5" marker-end="url(#a)"/>
{node(180, 196, "CLI · cli.py", "atillai-study (argparse)", "#ffffff", INK, "#6366f1")}
{node(1020, 196, "Web UI · web.py", "http.server · Persian RTL", "#ffffff", INK, "#6366f1")}
{node(180, 532, "build_daily_plan()", "core.py · exam proximity + due pressure", "#ffffff", INK, "#6366f1")}
{node(1020, 532, "SQLite · storage.py", "study-planner.db — one file", "#1e1b4b")}
<text x="1144" y="656" text-anchor="end" font-size="13" fill="#a5b4fc">atillai_study_planner · fa.py: Persian digits / Jalali dates</text>
</svg>
'''


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.svg").write_text(results_svg(), encoding="utf-8")
    (OUT / "architecture.svg").write_text(architecture_svg(), encoding="utf-8")
    print("wrote", OUT / "results.svg", "and", OUT / "architecture.svg")
