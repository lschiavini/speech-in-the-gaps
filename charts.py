"""Produce accessible, monochrome vector figures directly from score tables."""

import math, statistics as st, html
from analysis import R, order, rows, table, csv


def read(tag):
    with (R / (tag + ".csv")).open() as f:
        return list(csv.DictReader(f))


labels = [
    "TinyASR",
    "Parakeet 110",
    "Moonshine",
    "Kirinki 110",
    "K. Global",
    "Parakeet v3",
    "Small",
    "Distil",
    "Turbo",
    "Large v3",
]


def text(x, y, s, size=16, align="start", bold=False):
    return f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" font-weight="{700 if bold else 400}">{html.escape(str(s))}</text>'


def line(x, y, u, v, w=1):
    return f'<path stroke="black" stroke-width="{w}" d="M{x} {y}L{u} {v}"/>'


def dot(x, y, r=5, fill="black"):
    return f'<circle cx="{x}" cy="{y}" r="{r}" stroke="black" stroke-width="1.4" fill="{fill}"/>'


def fig(name, title, sub, body, h=410):
    a = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 {h}" font-family="Arial,sans-serif"><title>{title}</title><rect width="720" height="{h}" fill="white"/>'
    a += text(16, 31, title, 22, bold=True) + text(16, 56, sub, 15) + body + "</svg>"
    (R / (name + ".svg")).write_text(a)


def noise():
    d = {
        (x["model"], x["test"]): int(x["words"])
        for x in read("controls")
        if x["greedy"] == "False"
    }
    cols = [
        "pause",
        "zero1",
        "zero3",
        "zero5",
        "zero10",
        "room1",
        "room3",
        "room5",
        "room10",
        "typing",
        "clapping",
        "breathing",
    ]
    s = ""
    for j, v in enumerate(
        ["Jobs", "1", "3", "5", "10", "1", "3", "5", "10", "Keys", "Clap", "Air"]
    ):
        s += text(137 + 50 * j, 112, v, 15, "middle")
    for j, v in [(2.5, "Digital zeros (s)"), (6.5, "Room sound (s)"), (10, "ESC-50")]:
        s += text(137 + 50 * j, 85, v, 15, "middle", True)
    for i, name in enumerate(order):
        y = 123 + i * 36
        s += text(13, y + 21, labels[i], 15)
        for j, k in enumerate(cols):
            n = d[name, k]
            x = 137 + 50 * j
            s += (
                f'<rect x="{x - 23}" y="{y}" width="46" height="31" fill="{"black" if n else "white"}" stroke="black" stroke-width=".6"/><g fill="{"white" if n else "black"}">'
                + text(x, y + 21, n, 16, "middle")
                + "</g>"
            )
    fig(
        "noise",
        "Words retained on recordings without speech",
        "One pass per cell. Air means breathing. Room clips repeat or truncate the Stanford pause.",
        s,
        500,
    )


def spread():
    d = read("jobs")
    top = 2 * math.ceil(max(float(a["wer"]) for a in d) / 2)
    scale = 462 / top
    s = ""
    for i, n in enumerate(order):
        series = [float(x["wer"]) for x in d if x["model"] == n]
        y = 92 + 30 * i
        s += text(15, y + 6, labels[i])
        for val in set(series):
            x = 125 + val * scale
            s += dot(x, y, 3 + math.sqrt(series.count(val)) * 1.25)
        s += text(699, y + 6, f"{st.median(series):.2f}%", 16, "end")
    for tick in range(0, top + 1, 2):
        x = 125 + scale * tick
        s += line(x, 384, x, 389) + text(x, 409, f"{tick}%", 15, "middle")
    fig(
        "spread",
        "Stanford word error across 30 passes",
        "Larger dots mean more passes at the same score. The right column gives the median.",
        s + line(125, 384, 587, 384),
        422,
    )


def profile():
    data = []
    for a in rows(R / "timing.jsonl"):
        t = st.median(a["warm"])
        data.append(
            dict(
                model=a["model"],
                mib=round(a["bytes"] / 2**20, 1),
                peak_mib=round(a["peak_rss"] / 2**20, 1),
                cold_s=round(a["cold"], 4),
                warm_s=round(t, 4),
                rtfx=round(8 / t, 2),
            )
        )
    table("profile", data)
    return {a["model"]: a for a in data}


def scatter(d, key, title, unit):
    rates = {
        a["model"]: float(a["wer"]) for a in read("corpus") if a["dataset"] == "English"
    }
    vals = [d[n][key] for n in order]
    low = math.floor(math.log2(min(vals)))
    high = math.ceil(math.log2(max(vals)))
    top = math.ceil(max(rates.values()) / 2) * 2

    def xx(v):
        return 70 + 376 * (math.log2(v) - low) / (high - low)

    def yy(v):
        return 345 - 245 * v / top

    s = line(58, 92, 58, 345) + line(58, 345, 458, 345)
    for i in range(low, high + 1, max(1, math.ceil((high - low) / 7))):
        x = xx(2**i)
        s += line(x, 345, x, 350) + text(x, 368, 2**i, 14, "middle")
    for i in range(0, top + 1, 2):
        y = yy(i)
        s += line(52, y, 58, y) + text(47, y + 5, f"{i}%", 14, "end")
    s += text(246, 395, unit + " · log scale", 16, "middle")
    for i, n in enumerate(order):
        x = xx(d[n][key])
        y = yy(rates[n])
        z = 93 + i * 30
        dx,dy = ({4:(-16,8),7:(6,14)} if key=="mib" else {6:(-14,0),7:(7,13)}).get(i,(6,-8))
        s += dot(x,y,5)+text(x+dx,y+dy,i+1,14,bold=True)
        s += text(477, z, f"{i + 1}   {labels[i]}", 15) + text(
            699, z, "%.2f%%" % rates[n], 15, "end"
        )
    fig(
        key,
        title,
        "Lower is better on the vertical axis. English sample of 72 clips, weighted by reference words.",
        s,
    )


if __name__ == "__main__":
    noise()
    spread()
    d = profile()
    scatter(d, "mib", "Word error and local weight size", "Unpacked weights in MiB")
    scatter(d, "rtfx", "Word error and recognition speed", "Audio seconds per second")
