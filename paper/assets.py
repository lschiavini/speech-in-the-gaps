"""Generate the manuscript tables and vector figures from the shared evidence."""

import csv
import json
import re
from decimal import ROUND_CEILING, Decimal, localcontext
from fractions import Fraction
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
E = Path("evidence")
V = E / "validation"
NAMES = {
    "tiny": "TinyASR",
    "parakeet": "Parakeet 110M",
    "moonshine": "Moonshine Base",
    "k110": "Kirinki 110M v2",
    "global": "Kirinki Global",
    "v3": "Parakeet v3",
    "small": "Whisper Small",
    "distil": "Distil Large v3",
    "turbo": "Whisper Turbo",
    "large": "Whisper Large v3",
}
MLX = ["small", "distil", "turbo", "large"]
LANG = {"en": "English", "it": "Italian", "pt": "Portuguese"}
TESTS = {
    "en": "Turbo vs. Parakeet v3",
    "it": "Large v3 vs. TinyASR",
    "pt": "Turbo vs. TinyASR",
}


def csv_rows(name, root=V):
    with (root / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ix(rows, *keys):
    result = {tuple(x[k] for k in keys): x for x in rows}
    if len(result) != len(rows):
        raise ValueError("Duplicate " + str(keys))
    return result


def read(name, root=V):
    return json.loads((root / (name + ".json")).read_text())


def number(x, digits=2, signed=False):
    if x is None or x == "":
        return "—"
    fmt = ("+" if signed else "") + "." + str(digits) + "f"
    return format(float(x), fmt).replace("-", "−")


def gap(x):
    return number(x, 2, True)


def count(x):
    if x == "" or x is None:
        return "—"
    return format(int(x), ",").replace("-", "−")


def probability(x):
    x = float(x)
    if not 0 < x <= 1:
        raise ValueError("Invalid probability")
    if x >= 0.0001:
        return number(x, 4)
    mantissa, exponent = format(x, ".2e").split("e")
    return (
        mantissa
        + " × 10"
        + str(int(exponent)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
    )


def interval(r, key=""):
    return "[" + gap(r[key + "lo"]) + ", " + gap(r[key + "hi"]) + "]"


def tex(s):
    power = re.fullmatch(r"(\d\.\d+) × 10(⁻[⁰¹²³⁴⁵⁶⁷⁸⁹]+)", str(s))
    if power:
        exp = power[2].translate(str.maketrans("⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "-0123456789"))
        return "$" + power[1] + r"\times10^{" + exp + "}$"
    mapping = {
        "&": r"\&",
        "%": r"\%",
        "#": r"\#",
        "_": r"\_",
        "×": r"$\times$",
        "−": r"$-$",
        "—": "---",
        "–": "--",
        "<": r"$<$",
        "≤": r"$\leq$",
        "Δ": r"$\Delta$",
        "⅓": r"$\frac{1}{3}$",
        "’": "'",
    }
    return "".join(mapping.get(ch, ch) for ch in str(s))


def safe(s):
    return escape(str(s), quote=True)


class Assets:
    """A single data grid supplies both the LaTeX booktabs and HTML table."""

    def __init__(self):
        self.texfiles = {}
        self.html = {}

    def table(
        self,
        key,
        caption,
        header,
        rows,
        *,
        align=None,
        breaks=(),
        spacing="1.04",
        atlas=False,
    ):
        name = "tables/" + key
        align = align or "l" + "r" * (len(header) - 1)
        rows = list(rows)
        if (
            len(align) != len(header)
            or not rows
            or any(len(r) != len(header) for r in rows)
        ):
            raise ValueError("Invalid table shape " + key)

        def line(cells):
            return " & ".join(map(tex, cells)) + r" \\"

        lines = [
            r"\begin{table}[!htb]",
            r"\centering",
            r"\caption{" + tex(caption) + "}",
            r"\label{tab:" + key + "}",
            r"\small",
            r"\setlength{\tabcolsep}{3pt}",
            r"\renewcommand{\arraystretch}{" + spacing + "}",
            r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}" + align + "@{}}",
            r"\toprule",
            line(header),
            r"\midrule",
        ]
        web = [
            '<div class="table-wrap" tabindex="0" role="region" aria-label="'
            + safe(header[0])
            + '"><table id="tab-'
            + key
            + '">',
            "<caption><b>Table NUMBERLABEL</b> " + safe(caption) + "</caption>",
        ]

        def webrow(r, h=False):
            cells = []
            for j, x in enumerate(r):
                tag, scope = (
                    ("th", ' scope="col"')
                    if h
                    else (("th", ' scope="row"') if j == 0 else ("td", ""))
                )
                cells.append(
                    "<"
                    + tag
                    + scope
                    + ' class="'
                    + align[j]
                    + '">'
                    + safe(x)
                    + "</"
                    + tag
                    + ">"
                )
            return "".join(cells)

        group_header = ""
        if key == "shared":
            labels = ["Separate choice per pair", "One choice for all pairs"]
            lines[-2:-2] = [
                " & & "
                + " & ".join(r"\multicolumn{2}{c}{" + tex(v) + "}" for v in labels)
                + r" \\",
                r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}",
            ]
            group_header = (
                '<tr><td colspan="2"></td>'
                + "".join(
                    '<th scope="colgroup" colspan="2" class="c">' + safe(v) + "</th>"
                    for v in labels
                )
                + "</tr>"
            )
        web += [
            "<thead>" + group_header + "<tr>" + webrow(header, True) + "</tr></thead>",
            "<tbody>",
        ]
        for i, r in enumerate(rows):
            if i in breaks:
                lines.append(r"\midrule")
            elif atlas and i and i % 5 == 0:
                lines.append(r"\addlinespace[2pt]")
            lines.append(line(r))
            web.append(
                ('<tr class="group">' if i in breaks else "<tr>") + webrow(r) + "</tr>"
            )
        lines += [r"\bottomrule", r"\end{tabular*}", r"\end{table}"]
        web.append("</tbody></table></div>")
        self.texfiles[name] = "\n".join(lines) + "\n"
        self.html[name] = "\n".join(web)

    def figure(self, key, caption, drawing):
        name = "figures/" + key
        self.texfiles[name] = (
            "\n".join(
                [
                    r"\begin{figure}[!htb]",
                    r"\centering",
                    drawing.latex(),
                    r"\caption{" + tex(caption) + "}",
                    r"\label{fig:" + key + "}",
                    r"\end{figure}",
                ]
            )
            + "\n"
        )
        self.html[name] = (
            '<figure id="fig-'
            + key
            + '">'
            + drawing.svg()
            + "<figcaption><b>Figure NUMBERLABEL</b> "
            + safe(caption)
            + "</figcaption></figure>"
        )

    def save(self, folder, check=False):
        for k, text in self.texfiles.items():
            p = folder / (k + ".tex")
            if check:
                if p.read_text() != text:
                    raise ValueError("Stale or hand-edited asset " + str(p))
            else:
                p.parent.mkdir(exist_ok=True, parents=True)
                p.write_text(text)


class Drawing:
    """One coordinate system for PDF-native TikZ and standalone inline SVG."""

    def __init__(self, h, label, w=388):
        self.w, self.h, self.label = w, h, label
        self.t = [
            r"\begin{tikzpicture}[x=1pt,y=-1pt,inner sep=0pt]",
            r"\path[use as bounding box] (0,0) rectangle ("
            + str(w)
            + ","
            + str(h)
            + ");",
        ]
        self.web = []

    def line(self, x, y, x2, y2, width=0.6, dashed=False):
        self.t.append(
            f"\\draw[line width={width}pt"
            + (",densely dotted" if dashed else "")
            + f"] ({x:.3f},{y:.3f}) -- ({x2:.3f},{y2:.3f});"
        )
        mode = ' stroke-dasharray="1,1.7"' if dashed else ""
        self.web.append(
            f'<line x1="{x:.3f}" y1="{y:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" stroke="currentColor" stroke-width="{width}"{mode}/>'
        )

    def rect(self, x, y, w, h, fill=False):
        kind = "black" if fill else "white"
        self.t.append(
            f"\\draw[line width=0.65pt,fill={kind}] ({x:.3f},{y:.3f}) rectangle ({x + w:.3f},{y + h:.3f});"
        )
        self.web.append(
            f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" stroke="currentColor" stroke-width=".65" fill="{kind}"/>'
        )

    def dot(self, x, y, r=2.5, fill=True):
        kind = "black" if fill else "white"
        self.t.append(
            f"\\draw[line width=0.85pt,fill={kind}] ({x:.3f},{y:.3f}) circle[radius={r}pt];"
        )
        self.web.append(
            f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{r}" stroke="currentColor" stroke-width=".85" fill="{kind}"/>'
        )

    def words(self, x, y, s, anchor="middle", bold=False, size=8.5):
        a = {"start": "west", "end": "east", "middle": "center"}[anchor]
        style = (
            r"\sffamily\fontsize{"
            + str(size)
            + r"}{10}\selectfont"
            + (r"\bfseries" if bold else "")
        )
        self.t.append(
            f"\\node[anchor={a},font={{{style}}}] at ({x:.3f},{y:.3f}) "
            + "{"
            + tex(s)
            + "};"
        )
        weight = "700" if bold else "400"
        self.web.append(
            f'<text x="{x:.3f}" y="{y:.3f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" dominant-baseline="central">{safe(s)}</text>'
        )

    def latex(self):
        return "\n".join([*self.t, r"\end{tikzpicture}"])

    def svg(self):
        return (
            f'<svg viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{safe(self.label)}" xmlns="http://www.w3.org/2000/svg" font-family="Arial,sans-serif">'
            + "\n".join(self.web)
            + "</svg>"
        )


def pause(assets):
    trials = [
        json.loads(x) for x in (E / "filter-replay.jsonl").read_text().splitlines()
    ]
    if [x["seed"] for x in trials] != list(range(30)):
        raise ValueError("Pause replay order changed")
    draw = Drawing(
        163, "Thirty repeated decodes of one pause. Only seed 17 kept words, all 157."
    )
    draw.words(2, 6, "Normalized words", "start", True)
    draw.rect(238, 3, 6, 6)
    draw.words(249, 6, "Returned", "start")
    draw.rect(311, 3, 6, 6, True)
    draw.words(322, 6, "Kept", "start")
    baseline = 126
    for y in [40, 80, 120, 160]:
        h = baseline - y * 0.62
        draw.line(26, h, 387, h, 0.38, True)
        draw.words(19, h, str(y), "end")
    draw.words(19, 126, "0", "end")
    for r in trials:
        x = 32 + 12 * r["seed"]
        for key in ("raw", "filtered"):
            h = r[key] * 0.62
            if h:
                draw.rect(x - 3.6, baseline - h, 7.2, h, key == "filtered")
        if r["raw"] >= 50:
            draw.words(x, baseline - r["raw"] * 0.62 - 7, str(r["raw"]), bold=True)
        if r["seed"] in {0, 5, 10, 12, 15, 17, 21, 25, 29}:
            draw.line(x, baseline, x, baseline + 3)
            draw.words(x, baseline + 10, str(r["seed"]))
    draw.line(26, baseline, 387, baseline)
    draw.words(206, 155, "Process seed")
    assets.figure(
        "pause",
        "Whisper Turbo decoded the same 5.18-second pause each time. Only seed 17 retained any words. The filled bar shows all 157. All processes received the same audio samples.",
        draw,
    )


def mixture(assets):
    sources = read("source-vertices")
    vertices = sources["followup-lexical-v3"]
    rates = ix(csv_rows("source-mixtures"), "phase", "policy", "model")
    t = rates["followup", "lexical", "turbo"]
    p = rates["followup", "lexical", "v3"]
    draw = Drawing(
        160,
        "Common Voice is at the top. Parakeet v3 minimizes WER above the boundary. Turbo minimizes below. The equal-source and pooled mixtures fall in different regions.",
    )

    def project(w):
        f, c, t = map(float, w)
        return 23 * f + 110 * c + 197 * t, 138 - 118 * c

    a, b, c = project([1, 0, 0]), project([0, 1, 0]), project([0, 0, 1])
    for start, end in [(a, b), (b, c), (a, c)]:
        draw.line(*start, *end, 0.7)
    edge = [
        project(list(map(Fraction, v))) for v in vertices if max(map(Fraction, v)) != 1
    ]
    if len(edge) != 2:
        raise ValueError("New source boundary")
    draw.line(*edge[0], *edge[1], 1.15)
    draw.words(110, 7, "Common Voice", bold=True)
    draw.words(23, 151, "FLEURS", bold=True)
    draw.words(197, 151, "TED", bold=True)
    draw.words(110, 65, "Parakeet v3", bold=True)
    draw.words(145, 119, "Turbo", bold=True)
    n = [int(t[k + "_words"]) for k in ("en", "cv", "ted")]
    draw.dot(*project([1 / 3] * 3), r=1.8, fill=False)
    draw.dot(*project([x / sum(n) for x in n]), r=2.2)
    draw.words(231, 23, "WER on the same 109 files", "start", True, 9)
    draw.line(230, 33, 386, 33, 0.5)
    for i, (tag, header) in enumerate(
        [("equal", "Equal source weights"), ("pooled_shared", "Pooled words")]
    ):
        y = 49 + 53 * i
        draw.dot(234, y, r=2.2 if i else 1.8, fill=bool(i))
        draw.words(244, y, header, "start", True, 9)
        for j, (v, label) in enumerate([(p, "Parakeet v3"), (t, "Turbo")]):
            draw.words(244, y + 15 + 12 * j, label, "start")
            draw.words(385, y + 15 + 12 * j, number(v[tag]) + "%", "end")
    assets.figure(
        "mixture",
        "Each point assigns weights to the three sources, with all weight on one source at each vertex. The line marks a tie under the revised English word policy. Moving weight toward Common Voice changes the minimizing system.",
        draw,
    )


def common(assets):
    assets.table(
        "samples",
        "Distinct short recordings. Each row counts its own files once. The Stanford address and process replays are separate. The three validation rows are disjoint.",
        ["Sample", "Speech", "Sounds", "Selection"],
        [
            ["Discovery", "960", "3", "Earlier benchmarks and controls"],
            ["Follow-up", "1,981", "30", "Two halves plus 37 English files"],
            ["Validation, accounts", "9,834", "—", "One recording per client ID"],
            ["Validation, panels", "3,561", "—", "75 language panels"],
            ["Validation, sounds", "—", "70", "Previously unused sources"],
        ],
        align="lrrl",
        breaks=(2,),
    )
    assets.table(
        "systems",
        "Execution settings and number of eligible panels. Counts in a row follow the order of the named variants. Parakeet v3 infers its language.",
        ["Pipeline", "Implementation", "Panels"],
        [
            ["TinyASR", "Native, internal voice detection, beam 4", "75"],
            ["Kirinki 110M v2, Global", "C++, verbatim output", "1, 12"],
            ["Parakeet 110M, 0.6B v3", "ONNX INT8, greedy", "1, 24"],
            ["Moonshine Base", "ONNX INT8, greedy", "1"],
            [
                "Whisper Small, Turbo, Large v3",
                "MLX FP16, specified language",
                "70, 71, 71",
            ],
            ["Distil-Whisper Large v3", "MLX FP16, English", "1"],
        ],
        align="llr",
    )
    pause(assets)
    audio = ix(
        [r for r in csv_rows("sounds-filter") if r["metric"] == "wer"], "panel", "model"
    )

    def sound(q, m, title):
        x = audio[q, m]
        stats = ["returned_positive", "kept_positive", "edits_before", "edits_after"]
        cols = ["logprob", "no_speech", "undefined"]
        return [
            title,
            *[count(x[k]) for k in stats],
            *[count(x[k]) if m in MLX else "—" for k in cols],
        ]

    assets.table(
        "sounds",
        "Seventy new sound controls. The first two pairs of columns give files with words and total words before and after the filter. The last three count strings changed by low log probability, high no-speech probability or undefined confidence alone. A dash means no extra rule.",
        [
            "System",
            "Files in",
            "Out",
            "Words in",
            "Out",
            "Low log",
            "No speech",
            "Missing",
        ],
        [sound("all", m, name) for m, name in NAMES.items()],
        breaks=(6,),
    )
    old = ix(
        [
            r
            for r in csv_rows("early-filter")
            if r["model"] == "turbo" and r["policy"] == "lexical"
        ],
        "panel",
    )
    classes = []
    for label, q1, q2 in [
        ("Typing", "typing", "keyboard_typing"),
        ("Clapping", "clapping", "clapping"),
        ("Breathing", "breathing", "breathing"),
        ("All", "all", "all"),
    ]:
        x, y = old[q1,], audio[q2, "turbo"]
        classes.append(
            [
                label,
                x["clips"],
                x["returned_words"],
                x["kept_words"],
                y["clips"],
                y["returned_positive"],
                y["kept_positive"],
                y["edits_before"],
                y["edits_after"],
            ]
        )
    assets.table(
        "classes",
        "Whisper Turbo by sound class under one word policy. The first three numeric columns refer to the 30 earlier sources. The last five give files, files with words and word totals for the 70 new sources. In and out denote the two sides of the extra filter.",
        ["Class", "Old n", "In", "Out", "New n", "Files in", "Out", "Words in", "Out"],
        classes,
        breaks=(3,),
    )
    en = ix(csv_rows("english-policies"), "phase", "model", "arm", "policy")
    rows = []
    for m, label in NAMES.items():
        old, field, new = (
            en["followup", m, "kept", k] for k in ("legacy", "field", "lexical")
        )
        rows.append(
            [
                label,
                old["edits"],
                number(old["rate"]),
                field["edits"],
                new["edits"],
                number(new["rate"]),
                number(new["equal_sources"]),
            ]
        )
    assets.table(
        "english",
        "The same 109 English files and outputs. Original uses 2,084 words. Field changes only the FLEURS column. Revised retains parentheses content and removes punctuation-only tokens on both sides. Both alternatives have 2,119 reference words. WER is in percent. Equal gives each of the three sources one third of the weight under the revised rule.",
        ["System", "Original", "WER", "Field edits", "Revised", "WER", "Equal"],
        rows,
    )
    mixture(assets)
    latency = {r["model"]: r for r in csv_rows("latency-summary", E)}
    jobs = {r["model"]: r for r in csv_rows("summary", E)}
    rows = []
    for m, name in NAMES.items():
        x = jobs[m]
        rows.append(
            [
                name,
                x["distinct"],
                *[number(x[k]) for k in ("minimum", "median", "maximum")],
                number(latency[m]["median_ms"], 1),
                number(latency[m]["rtfx"], 1) + "×",
            ]
        )
    assets.table(
        "address",
        "Original address WER (%) in 30 passes per system. Distinct counts different output digests. Warm latency in milliseconds and throughput relative to real time come from a separate experiment on this Mac.",
        ["System", "Distinct", "Min.", "Median", "Max.", "Warm ms", "Throughput"],
        rows,
    )


def new_samples(assets):
    tests = csv_rows("account-tests")
    if [x["panel"] for x in tests] != list(LANG):
        raise ValueError("Unexpected account ordering")
    ss = ix(csv_rows("accounts-scores"), "panel", "model", "metric", "stage")
    cost = ix(csv_rows("accounts-filter"), "panel", "model", "metric")
    costs = []
    for q, locale in LANG.items():
        for m in MLX:
            if m == "distil" and q != "en":
                continue
            name = {
                "turbo": "Turbo",
                "distil": "Distil",
                "small": "Small",
                "large": "Large v3",
            }[m]
            metric = "wer" if q == "en" else "cer"
            r = cost[q, m, metric]
            cells = [
                count(r[k])
                for k in (
                    "returned_positive",
                    "emptied",
                    "blank_worse",
                    "blank_tie",
                    "blank_better",
                    "edits_before",
                    "edits_after",
                )
            ]
            costs.append([locale, name, *cells])
    assets.table(
        "cost",
        "Filtering the account recordings. Of the outputs with scoring units, some became empty. Worse, tied and better compare edits before and after that loss. The final columns sum edits on all files, including partial changes. Units are words for English and characters elsewhere.",
        [
            "Locale",
            "Model",
            "Nonempty",
            "Emptied",
            "Worse",
            "Tied",
            "Better",
            "Before",
            "After",
        ],
        costs,
        align="llrrrrrrr",
        breaks=(4, 7),
    )
    rows = []
    for x in tests:
        q = x["panel"]
        cells = [
            count(x["observations"]),
            count(x["denominator"]),
            count(x["first_edits"]),
            count(x["second_edits"]),
            gap(x["delta"]),
        ]
        rows.append([LANG[q], TESTS[q], *cells])
    assets.table(
        "estimates",
        "Prespecified kept-text comparisons. The counts A and B are edits by the first and second system respectively. English uses reference words, the other two rows characters. The signed gap is A minus B in percentage points.",
        ["Locale", "Comparison", "Clients", "Units", "A", "B", "Gap"],
        rows,
        align="llrrrrr",
    )
    rows = []
    for x in tests:
        cells = [
            count(x["nonzero"]),
            interval(x),
            interval(x, "family_"),
            probability(x["p"]),
            probability(x["holm"]),
        ]
        rows.append([LANG[x["panel"]], *cells])
    assets.table(
        "probabilities",
        "Nonzero paired differences, bootstrap intervals in points and exact two-sided swap probabilities rounded to three significant digits. The wider interval on each row uses the family allocation.",
        ["Locale", "Nonzero", "95% interval", "98⅓% interval", "Raw p", "Holm p"],
        rows,
    )
    rows = []
    if sum(key[2:] == ("cer", "kept") for key in ss) != 22:
        raise ValueError("Incorrect account eligibility")
    for m, name in NAMES.items():

        def rate(q, metric, m=m):
            value = ss.get((q, m, metric, "kept"))
            return number(value["rate"]) if value else "—"

        rows.append(
            [
                name,
                rate("en", "wer"),
                rate("en", "legacy"),
                rate("it", "cer"),
                rate("pt", "cer"),
                rate("pt", "wer"),
            ]
        )
    assets.table(
        "accountmodels",
        "Kept-text rates (%) on the new Common Voice accounts. Old rule applies the original word scorer to the same English outputs. A dash denotes an ineligible system. Only the three specified pairs enter the testing family.",
        ["System", "English WER", "Old rule", "Italian CER", "PT CER", "PT WER"],
        rows,
    )
    sen = ix(csv_rows("account-sensitivities"), "panel", "stage", "metric")
    variants = []
    for q, m, alternative, title in [
        ("en", "wer", "legacy", "Old word rule"),
        ("it", "cer", "money", "Expand dollars"),
        ("pt", "cer", "wer", "Word units"),
    ]:
        a, b, c = (
            sen[q, "kept", m],
            sen[q, "returned", m],
            sen[q, "kept", alternative],
        )
        vals = [
            gap(a["delta"]),
            gap(a["mean_delta"]),
            gap(b["delta"]),
            title,
            gap(c["delta"]),
        ]
        variants.append([LANG[q], *vals])
    assets.table(
        "variants",
        "Paired gaps in points. Equal gives every file the same weight. Returned uses the text before filtering. The last column uses an alternative scoring rule on kept text. The Portuguese comparison changes units.",
        ["Locale", "Kept", "Equal", "Returned", "Alternative", "Alt. gap"],
        variants,
        align="lrrrlr",
    )
    rb = ix(csv_rows("robustness-accounts"), "panel")
    influence = []
    for x in tests:
        q = x["panel"]
        r = rb[q,]
        vals = [
            number(r["se"], 3),
            number(100 * float(r["max_variance_share"]), 1) + "%",
            count(r["batches"]),
            gap(r["drop_batch_lo"]),
            gap(r["drop_batch_hi"]),
        ]
        influence.append([LANG[q], *vals])
    assets.table(
        "influence",
        "Linearized standard error, largest share of the residual sum of squares from one client, and the range of pooled gaps after leaving out one batch at a time. Standard errors and gaps are in points.",
        ["Locale", "Std. error", "Largest share", "Batches", "Minimum", "Maximum"],
        influence,
    )
    scales = ix(csv_rows("account-groups"), "panel", "max_ids")
    limits = ["1", "2", "4", "8", "16"]
    assets.table(
        "grouping",
        "Maximum residual scale in points with a cap on IDs per person. One ID gives the uncorrected account scale. Larger caps allow more groupings of the same observations.",
        ["Locale", "1 ID", "2 IDs", "4 IDs", "8 IDs", "16 IDs"],
        [
            [LANG[q], *[number(scales[q, cap]["maximum_scale"], 3) for cap in limits]]
            for q in LANG
        ],
    )
    envelope = ix(csv_rows("account-swap-bounds"), "panel", "max_ids")

    def cap_value(p):
        """Round outward to three significant figures so the bound still holds."""
        with localcontext() as ctx:
            ctx.prec = 3
            ctx.rounding = ROUND_CEILING
            v = Decimal(1) * Decimal(p)
        if v >= Decimal("0.001"):
            return format(v, "f")
        mantissa, power = format(v, ".2E").split("E")
        return (
            mantissa
            + " × 10"
            + str(int(power)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
        )

    assets.table(
        "signs",
        "Upper bounds on the fraction of extreme signed totals, rounded up. Each entry covers all groupings up to the stated cap. The bounds can be conservative.",
        ["IDs per person, at most", "English", "Italian", "Portuguese"],
        [
            [cap, *[cap_value(envelope[q, cap]["upper"]) for q in LANG]]
            for cap in ["2", "4", "8", "16", "32", "64"]
        ],
    )
    old = ix(
        csv_rows("robustness-history"), "scope", "panel", "first", "second", "metric"
    )
    corpus = ix(csv_rows("archive-comparison"), "locale")
    matches = ix(csv_rows("account-overlap"), "panel", "distribution")
    audits = []
    for t in tests:
        q = t["panel"]
        c = corpus[q,]
        result = matches[q, "fsicoli"]
        if result["retained"] != c["retained"]:
            raise ValueError("Archive subset size")
        audits.append(
            [
                LANG[q] + (" A" if q == "pt" else ""),
                count(c["selected"]),
                count(c["distinct_flagged"]),
                count(c["retained"]),
                gap(t["delta"]),
                gap(result["delta"]),
            ]
        )
    second = read("pt-partitions")
    flags = {
        name
        for part in ("train", "dev")
        for rows in second["partitions"][part]["matches"].values()
        for name in rows
    }
    selected = second["selected"]
    other = matches["pt", "fixie-ai"]
    if int(other["excluded"]) != len(flags) or int(other["retained"]) != selected - len(
        flags
    ):
        raise ValueError("Alternate archive subset size")
    audits.append(
        [
            "Portuguese B",
            count(selected),
            count(len(flags)),
            count(selected - len(flags)),
            audits[-1][-2],
            gap(other["delta"]),
        ]
    )
    assets.table(
        "overlap",
        "Excluding files that share any checked field with train or development. The last two columns give the specified gap and the remaining subset gap in points. English and Italian use A. Both Portuguese rows use the same calls.",
        ["Locale", "Selected", "Flagged", "Remaining", "Full gap", "Subset gap"],
        audits,
    )
    labels = [
        (
            "English, prior",
            "Turbo vs. Large v3",
            old["english", "en", "turbo", "large", "lexical"],
        ),
        (
            "English, prior",
            "Turbo vs. Parakeet v3",
            old["english", "en", "turbo", "v3", "lexical"],
        ),
        (
            "Italian, reserve",
            "Large v3 vs. TinyASR",
            old["reserve", "it", "large", "tiny", "cer"],
        ),
    ]
    labels.extend((LANG[q] + ", new", TESTS[q], rb[q,]) for q in LANG)
    assets.table(
        "bounds",
        "Minimum numbers of arbitrary shared reference replacements to erase or strictly reverse a lead. Omit instead deletes whole files until the lead disappears. English uses the revised word policy. Gaps are signed edit counts before division.",
        ["Sample", "Comparison", "Gap", "Erase", "Reverse", "Omit"],
        [
            [
                name,
                pair,
                *(
                    [
                        count(r[k])
                        for k in (
                            "gap",
                            "replace_erase",
                            "replace_reverse",
                            "remove_erase",
                        )
                    ]
                ),
            ]
            for name, pair, r in labels
        ],
        align="llrrrr",
        breaks=(3,),
    )
    same = ix(csv_rows("shared-reference"), "scope")
    affected = []
    for k, label in [
        ("pooled", "Pooled leads"),
        ("primary-reserve", "Primary vs. reserve"),
        ("pooled-new", "Pooled vs. new"),
    ]:
        rec = same[k,]
        if rec["common_lower"] != rec["common_upper"]:
            raise ValueError("No sharp shared-reference result for " + k)
        affected.append(
            [
                label,
                *[
                    count(rec[key])
                    for key in (
                        "pairs",
                        "separate_omission",
                        "separate_replacement",
                        "common_omission",
                        "common_upper",
                    )
                ],
            ]
        )
    assets.table(
        "shared",
        "Strict leads in the original pooled sample and reversals between samples. Separate counts allow the choice of one file per pair. Common counts give the most that one omission or one identical reference replacement can erase across all pairs at once. Ties erase a lead.",
        [
            "Set",
            "Pairs",
            "Omit",
            "Replace",
            "Omit",
            "Replace",
        ],
        affected,
    )
    earlier = read("retrospective")["split"]
    ss2 = csv_rows("panel-transfer")

    def status(n, t):
        return [str(252 - n - t), str(n), str(t)]

    assets.table(
        "stability",
        "Direction of 252 paired character comparisons. A reversal means opposite nonzero signs. A tie in either sample takes precedence. Pooled combines the original primary and reserve.",
        ["Samples", "Same", "Reversed", "Tie"],
        [
            [
                "Discovery to primary",
                *status(earlier["earlier"], earlier["earlier_ties"]),
            ],
            ["Primary to reserve", *status(earlier["count"], earlier["tie"])],
            [
                "Pooled to new panels",
                *(
                    status(
                        sum(int(x["reversed"]) for x in ss2),
                        sum(int(x["tie_either"]) for x in ss2),
                    )
                ),
            ],
        ],
    )
    variants = csv_rows("panels-choices")
    checks = []
    for key, label in [
        ("equal", "Equal recording weights"),
        ("grapheme", "Grapheme clusters"),
        ("field", "Other FLEURS field"),
        ("returned", "Before application filter"),
        ("money", "Italian dollar expansion"),
        ("latin", "Serbian transliteration"),
    ]:
        sample = [r for r in variants if r["choice"] == key]
        totals = [
            sum(r["direction"] == k for r in sample) for k in ("same", "reverse", "tie")
        ]
        if not sample or sum(totals) != len(sample):
            raise ValueError("Invalid policy alternatives")
        checks.append([label, *([str(len(sample)), *map(str, totals)])])
    assets.table(
        "choices",
        "Changes relative to the kept, pooled code-point score on the same files. Each row counts only applicable pairs. Ties in either view are separate. A pair can occur in several rows.",
        ["Alternative", "Pairs", "Same", "Reversed", "Tie"],
        checks,
        breaks=(4,),
    )
    pan = ix(csv_rows("panels-scores"), "panel", "model", "stage", "metric")

    # Compare the full eligibility matrix, including English-only systems.
    panel_roster = csv_rows("expanded-languages", E)
    expected = {(r["panel"], m) for r in panel_roster for m in NAMES if r[m] != ""}
    measured = {
        (q, m) for q, m, stage, metric in pan if stage == "kept" and metric == "cer"
    }
    by_panel = read("panels-counts")
    if (
        expected != measured
        or len(expected) != 327
        or len(panel_roster) != 75
        or len(ss2) != 252
        or len({(r["panel"], r["first"]) for r in ss2}) != 252
        or sum(by_panel[r["panel"]]["selected"] for r in panel_roster) != 3561
    ):
        raise ValueError("Missing, duplicate or ineligible panel comparison")
    if any(
        int(pan[q, m, "kept", "cer"]["clips"]) != by_panel[q]["selected"]
        for q, m in expected
    ):
        raise ValueError("Unmatched panel inputs")

    def one_panel(x):
        q = x["panel"]
        rates = [
            pan.get((q, m, "kept", "cer"))
            for m in ("tiny", "global", "v3", "small", "turbo", "large")
        ]
        n = by_panel[q]["selected"]
        return [
            x["language"],
            str(n),
            *[number(r["rate"], 2) if r else "—" for r in rates],
        ]

    rows = list(map(one_panel, panel_roster))
    for key, subset in (("atlasone", rows[:37]), ("atlastwo", rows[37:])):
        assets.table(
            key,
            f"{subset[0][0]} to {subset[-1][0]}. Character error rates (%) on the indicated number of new recordings.",
            ["Language", "n", "Tiny", "Global", "P. v3", "Small", "Turbo", "Large"],
            subset,
            atlas=True,
            spacing="1.06",
        )
    replay = []
    for arm, name in [
        ("sounds", "Sounds"),
        ("accounts", "Accounts"),
        ("panels", "Panels"),
    ]:
        subset = [r for r in csv_rows(arm + "-replays") if r["panel"] == "all"]
        for a, b, title in [
            ("main", "reverse", "Order"),
            ("reverse", "stream", "Sampler"),
        ]:
            g = [x for x in subset if x["first"] == a and x["second"] == b]
            if len(g) != 4:
                raise ValueError("Incomplete replays")
            replay.append(
                [
                    name,
                    title,
                    *[
                        count(sum(int(x[k]) for x in g))
                        for k in (
                            "calls",
                            "trace_changed",
                            "returned_changed",
                            "kept_changed",
                            "edits_changed",
                        )
                    ],
                ]
            )
    assets.table(
        "replays",
        "Paired MLX diagnostics across four pipelines. Order compares main calls with the reversed subset. Sampler compares the two reversed replays. Columns count changed decoder traces, returned strings, kept strings and kept character edit totals per recording.",
        ["Arm", "Check", "Pairs", "Trace", "Returned", "Kept", "Edits"],
        replay,
        align="llrrrrr",
        breaks=(2, 4),
    )


def generate():
    assets = Assets()
    common(assets)
    new_samples(assets)
    return assets


if __name__ == "__main__":
    generate().save(HERE / "latex")
