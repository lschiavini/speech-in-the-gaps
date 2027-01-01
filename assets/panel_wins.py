"""Regenerate both README charts and print the equal-panel medians with Python 3."""

import csv
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
SCORES = HERE.parent / "evidence/validation/panels-scores.csv"
LABELS = {
    "tiny": "TinyASR",
    "large": "Whisper Large v3",
    "turbo": "Whisper Turbo",
    "v3": "Parakeet v3",
    "global": "Kirinki Global",
    "small": "Whisper Small",
    "moonshine": "Moonshine Base",
    "distil": "Distil Large v3",
    "k110": "Kirinki 110M v2",
    "parakeet": "Parakeet 110M",
}


def summarize():
    by_panel = defaultdict(dict)
    with SCORES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if (row["metric"], row["stage"]) != ("cer", "kept"):
                continue
            panel, model = row["panel"], row["model"]
            if model in by_panel[panel]:
                raise ValueError(f"Duplicate score for {panel} / {model}")
            by_panel[panel][model] = Fraction(int(row["edits"]), int(row["units"]))

    # Compare exact pooled rates. Count a first-place tie for neither system.
    rates = defaultdict(list)
    wins = Counter()
    compared = 0
    for panel, scores in sorted(by_panel.items()):
        if len(scores) < 2:
            continue
        compared += 1
        best = min(scores.values())
        leaders = [m for m, value in scores.items() if value == best]
        if len(leaders) == 1:
            wins[leaders[0]] += 1
        else:
            print("First-place tie", panel, *leaders)
        for model, rate in scores.items():
            rates[model].append(rate)
    print(compared, "comparable panels out of", len(by_panel))
    for m, values in rates.items():
        if len(values) == compared:
            print(LABELS[m], "median CER", format(float(median(values)), ".2%"))
    return [(LABELS[m], n, len(rates[m])) for m, n in wins.most_common()]


def chart(rows, compact):
    width, start, font, step = (360, 119, 13, 33) if compact else (760, 152, 16, 35)
    win_x = width - (56 if compact else 80)
    count_x = width - 3
    span = win_x - start - (30 if compact else 50)
    height = 25 + step * len(rows)
    peak = max(n for _, n, _ in rows)
    summary = ". ".join(f"{name} won {n} of {total}" for name, n, total in rows)
    lines = [
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
  <title id="title">Outright wins by system</title>
  <desc id="desc">{summary}.</desc>
  <style>
    text {{ font: {font}px -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; fill: #1f2328 }}
    .canvas {{ fill: #fff }}
    .head {{ fill: #59636e; font-size: {font - 1}px; font-weight: 600 }}
    .bold {{ font-weight: 700 }}
    .first {{ fill: #2553e8 }}
    .other {{ fill: #06887e }}
    @media (prefers-color-scheme: dark) {{
      .canvas {{ fill: #0d1117 }}
      text {{ fill: #f0f6fc }}
      .head {{ fill: #b1bac4 }}
      .first {{ fill: #3b70f5 }}
      .other {{ fill: #2dd4bf }}
    }}
  </style>
  <rect class="canvas" width="100%" height="100%"/>
  <g text-anchor="end">
    <text class="head" x="{win_x}" y="17">Wins</text>
    <text class="head" x="{count_x}" y="17">Tested</text>
  </g>'''
    ]
    for i, (name, wins, tested) in enumerate(rows):
        y = 25 + step // 2 + i * step
        bold = ' class="bold"' if wins == peak else ""
        ink = "first" if wins == peak else "other"
        lines.append(f'''  <g transform="translate(0 {y})">
    <text{bold} x="1" y="{font // 3}">{name}</text>
    <rect class="{ink}" x="{start}" y="-6" width="{span * wins / peak:.2f}" height="12"/>
    <text class="bold" text-anchor="end" x="{win_x}" y="{font // 3}">{wins}</text>
    <text text-anchor="end" x="{count_x}" y="{font // 3}">{tested}</text>
  </g>''')
    return "\n".join(lines) + "\n</svg>\n"


if __name__ == "__main__":
    rows = summarize()
    for name, wins, tested in rows:
        print(name, wins, "wins in", tested, "panels")
    for suffix in ("", "-compact"):
        (HERE / f"panel-wins{suffix}.svg").write_text(
            chart(rows, compact=bool(suffix)), encoding="utf-8"
        )
