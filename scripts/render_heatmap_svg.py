"""Generate an accessible animated GitHub calendar from the saved daily counts."""
from datetime import date
from html import escape
import json
from pathlib import Path

from fetch_contributions import validate

ROOT = Path(__file__).resolve().parents[1]
IN_PATH = ROOT / "data" / "contributions.json"
OUT_PATH = ROOT / "contrib-heatmap.svg"
PALETTE = ("#202c3c", "#12634f", "#1da681", "#48d6a6", "#b0f9c9")
THRESHOLDS = (1, 2, 4, 8)
MUTED = "#a7b8cc"
WHITE = "#edf5ff"
MINT = "#77ebbf"
STEP = 16
LEFT = 59
WIDTH = 936


def level_for(count):
    return sum(count >= threshold for threshold in THRESHOLDS)


def build_grid(days):
    validate(days)
    start = date.fromisoformat(days[0]["date"])
    lead = (start.weekday() + 1) % 7
    cells = [None] * lead + [(d["date"], d["count"], level_for(d["count"])) for d in days]
    cells += [None] * (-len(cells) % 7)
    return [cells[i:i + 7] for i in range(0, len(cells), 7)]


def quantity(value, unit="day"):
    return f"{value:,} {unit}" + ("s" if value != 1 else "")


def render(data):
    days = data["days"]
    grid = build_grid(days)
    width = max(WIDTH, LEFT + len(grid) * STEP + 28)
    start, end = days[0]["date"], days[-1]["date"]
    total = data["total_contributions"]
    username = escape(data["username"])
    active = data["active_days"]
    current = data["current_streak"]["length"]
    longest = data["longest_streak"]["length"]
    best = data["best_day"]
    recent = sum(day["count"] for day in days[-30:])
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="346" '
        f'viewBox="0 0 {width} 346" role="img" aria-labelledby="title desc" '
        'font-family="ui-monospace, Menlo, Consolas, monospace">',
        f'<title id="title">GitHub activity for @{username}</title>',
        f'<desc id="desc">{start} to {end}. {quantity(total, "contribution")} across {quantity(active, "active day")}. '
        f'Current streak {quantity(current)}. Longest streak {quantity(longest)}.</desc>',
        """<style>
        @media (prefers-reduced-motion: no-preference) {
          @keyframes reveal { from { opacity: 0; transform: translateY(-4px) } }
          .week { animation: reveal .32s ease-out backwards }
        }
        </style>""",
        f'<rect width="{width}" height="346" rx="18" fill="#0c1421"/>',
        f'<rect x=".5" y=".5" width="{width-1}" height="345" rx="18" fill="none" stroke="#2a3b51"/>',
    ]

    def label(x, y, value, size=13, color=MUTED, anchor="start", weight=400):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                     f'text-anchor="{anchor}" font-weight="{weight}">{value}</text>')

    for y in (53, 284):
        parts.append(f'<path d="M28 {y}H{width-28}" stroke="#29394e"/>')
    label(28, 34, f"@{username}", 17, MINT, weight=700)
    label(width-28, 34, f"{start}  →  {end}", 14, WHITE, "end")
    stats = [("Contributions", f"{total:,}"), ("Active days", active),
             ("Current streak", quantity(current)),
             ("Longest streak", quantity(longest))]
    for i, (name, value) in enumerate(stats):
        x = 28 + i * 225
        label(x, 82, name, 14)
        label(x, 115, value, 27, MINT if i == 0 else WHITE, weight=700)

    for row, day in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        label(23, 170 + row * STEP, day, 12)
    last_label = -4
    for column, week in enumerate(grid):
        x = LEFT + column * STEP
        first = next(date.fromisoformat(cell[0]) for cell in week if cell)
        if (column == 0 or first.day <= 7) and column - last_label >= 3:
            label(x, 147, first.strftime("%b"), 12)
            last_label = column
        parts.append(f'<g class="week" style="animation-delay:{column * 16}ms">')
        for row, cell in enumerate(week):
            if cell is None:
                continue
            iso, count, level = cell
            noun = "contribution" if count == 1 else "contributions"
            parts.append(f'<rect x="{x}" y="{159 + row * STEP}" width="13" height="13" '
                         f'rx="3" fill="{PALETTE[level]}"><title>{iso}: {count:,} {noun}</title></rect>')
        parts.append("</g>")

    label(28, 320, "Last day" if len(days) == 1 else f"Last {min(30, len(days))} days", 13)
    label(139, 320, f"{recent:,}", 15, MINT, weight=700)
    label(221, 320, "Best day", 13)
    best_text = f"{best['count']:,} on {escape(best['date'])}" if best["count"] else "—"
    label(302, 320, best_text, 14, WHITE)
    label(width - 324, 320, "Daily count", 12)
    for index, color in enumerate(PALETTE):
        x = width - 225 + index * 42
        parts.append(f'<rect x="{x}" y="309" width="12" height="12" rx="3" fill="{color}"/>')
        label(x+15, 320, ("0", "1", "2–3", "4–7", "8+")[index], 11, WHITE)
    return "\n".join(parts + ["</svg>"]) + "\n"


if __name__ == "__main__":
    data = json.loads(IN_PATH.read_text(encoding="utf-8"))
    OUT_PATH.write_text(render(data), encoding="utf-8")
    print(f"Wrote {OUT_PATH.name}")
