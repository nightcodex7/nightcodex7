#!/usr/bin/env python3
"""Render GitHub-native dark and light contribution graph SVGs."""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys
import urllib.request

USERNAME = "nightcodex7"
API_URL = f"https://github-contributions-api.jogruber.de/v4/{USERNAME}"

THEMES = {
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "text": "#e6edf3",
        "muted": "#848d97",
        "levels": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"],
        "cell_stroke": "#21262d",
    },
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "text": "#1f2328",
        "muted": "#656d76",
        "levels": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
        "cell_stroke": "#d8dee4",
    },
}

MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def fetch_data(json_path: str | None = None) -> dict:
    if json_path:
        return json.loads(pathlib.Path(json_path).read_text(encoding="utf-8"))
    req = urllib.request.Request(API_URL, headers={"User-Agent": "nightcodex7-profile"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_grid(data: dict) -> tuple[int, str, list[list[tuple[dt.date, int, int]]]]:
    totals = data.get("total", {})
    all_time = sum(int(v) for v in totals.values())

    by_date: dict[dt.date, tuple[int, int]] = {}
    for item in data.get("contributions", []):
        d = dt.date.fromisoformat(item["date"])
        by_date[d] = (int(item.get("count", 0)), int(item.get("level", 0)))

    today = dt.date.today()
    # End on the Saturday of the current week, matching GitHub's grid (Sun=0..Sat=6).
    days_to_sat = (5 - today.weekday()) % 7
    end_date = today + dt.timedelta(days=days_to_sat)
    start_date = end_date - dt.timedelta(days=52 * 7 + 6)  # 53 weeks

    weeks: list[list[tuple[dt.date, int, int]]] = []
    cur = start_date
    while cur <= end_date:
        week: list[tuple[dt.date, int, int]] = []
        for _ in range(7):
            count, level = by_date.get(cur, (0, 0)) if cur <= today else (0, 0)
            level = max(0, min(4, level))
            week.append((cur, count, level))
            cur += dt.timedelta(days=1)
        weeks.append(week)

    years = sorted(int(y) for y, v in totals.items() if int(v) > 0)
    span = f"{years[0]} to {years[-1]}" if len(years) > 1 else (str(years[0]) if years else "")
    return all_time, span, weeks


def render_svg(theme_name: str, all_time: int, span: str, weeks: list[list[tuple[dt.date, int, int]]]) -> str:
    t = THEMES[theme_name]
    grid_x = 48
    grid_y = 66
    cell = 11
    gap = 2
    pitch = cell + gap  # 13px -> 53 * 13 - 2 = 687px
    total_grid_w = len(weeks) * pitch - gap
    right_edge = grid_x + total_grid_w
    width = right_edge + 22
    height = 194

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{all_time} total GitHub contributions">',
        f'<title>{all_time} total GitHub contributions</title>',
        '<style>',
        '  text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }',
        '</style>',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>',
        # Header: total contributions only (no streaks)
        f'<text x="22" y="32" font-size="15" font-weight="600" fill="{t["text"]}">{all_time:,} total contributions</text>',
        f'<text x="{right_edge}" y="32" text-anchor="end" font-size="12" fill="{t["muted"]}">Last 12 months</text>',
    ]

    # Month labels (placed at first week containing the 1st of a month, skipping tight overlaps)
    last_label_x = -100
    for wi, week in enumerate(weeks):
        x = grid_x + wi * pitch
        for d, _, _ in week:
            if d.day == 1:
                if x - last_label_x >= 34:
                    parts.append(
                        f'<text x="{x}" y="{grid_y - 9}" font-size="10.5" fill="{t["muted"]}">{MONTHS[d.month - 1]}</text>'
                    )
                    last_label_x = x
                break

    # Weekday labels (Mon, Wed, Fri)
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        y = grid_y + row * pitch + cell - 1.5
        parts.append(
            f'<text x="{grid_x - 8}" y="{y:.1f}" text-anchor="end" font-size="10" fill="{t["muted"]}">{label}</text>'
        )

    # Cells
    for wi, week in enumerate(weeks):
        x = grid_x + wi * pitch
        for ri, (d, count, level) in enumerate(week):
            y = grid_y + ri * pitch
            fill = t["levels"][level]
            stroke_attr = f' stroke="{t["cell_stroke"]}" stroke-width="0.6"' if level == 0 else ""
            parts.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" ry="2" fill="{fill}"{stroke_attr}>'
                f'<title>{d.isoformat()}: {count} contribution{"s" if count != 1 else ""}</title></rect>'
            )

    # Legend (bottom-right)
    legend_y = grid_y + 7 * pitch + 11
    legend_box = 10
    legend_gap = 3
    total_boxes_w = 5 * legend_box + 4 * legend_gap
    more_x = right_edge
    boxes_x = more_x - 32 - total_boxes_w
    less_x = boxes_x - 8

    parts.append(
        f'<text x="{less_x}" y="{legend_y + 8.5}" text-anchor="end" font-size="10" fill="{t["muted"]}">Less</text>'
    )
    for idx, fill in enumerate(t["levels"]):
        bx = boxes_x + idx * (legend_box + legend_gap)
        stroke_attr = f' stroke="{t["cell_stroke"]}" stroke-width="0.6"' if idx == 0 else ""
        parts.append(
            f'<rect x="{bx}" y="{legend_y}" width="{legend_box}" height="{legend_box}" rx="2" ry="2" fill="{fill}"{stroke_attr}/>'
        )
    parts.append(
        f'<text x="{more_x}" y="{legend_y + 8.5}" text-anchor="end" font-size="10" fill="{t["muted"]}">More</text>'
    )

    parts.append("</svg>\n")
    return "\n".join(parts)


def main() -> int:
    json_path = sys.argv[1] if len(sys.argv) > 1 else None
    out_dir = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path("assets")
    out_dir.mkdir(parents=True, exist_ok=True)

    data = fetch_data(json_path)
    all_time, span, weeks = build_grid(data)

    for theme_name in ("dark", "light"):
        svg = render_svg(theme_name, all_time, span, weeks)
        (out_dir / f"contributions-{theme_name}.svg").write_text(svg, encoding="utf-8")

    print(f"Rendered contributions-dark.svg and contributions-light.svg ({all_time} total, {span})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
