"""Charts and tables built from results.csv. Viewer code only.

Nothing here runs an algorithm or touches the timing code: it reads the CSV that
bench.py wrote and draws it. Needs matplotlib (pip install matplotlib).

    python charts.py results.csv            # writes report.html next to results.csv
    python charts.py results.csv out.html
"""

import base64
import csv
import html
import io
import os
import sys

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

EXACT = (2, 3, 4, 5, 7, 8)          # variants that must return the optimal profit
PROPOSED = 7

SHORT = {
    2: "2D DP (baseline)",
    3: "1D DP + choice array",
    4: "2D DP + greedy",
    5: "Prune + GCD + 1D DP",
    6: "Pure greedy (inexact)",
    7: "All combined (proposed)",
    8: "All combined, hashmap",
}
# colour-blind-safe colours, plus a marker and line style per variant so the
# chart still reads in grayscale
STYLE = {
    2: ("#555555", "s", "-", 1.8),
    3: ("#0072B2", "o", "-", 1.8),
    4: ("#E69F00", "^", "-", 1.8),
    5: ("#009E73", "D", "-", 1.8),
    6: ("#D55E00", "v", "--", 1.8),
    7: ("#CC79A7", "*", "-", 3.0),
    8: ("#56B4E9", "P", "--", 1.8),
}
METRICS = {
    "time_ms": ("Running time (ms)", "Running time against budget"),
    "peak_kb": ("Peak Python memory (KB)", "Peak memory against budget"),
    "states": ("DP states computed", "Work done (DP states) against budget"),
}


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_results(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                row = dict(variant=int(r["variant"]), name=r.get("name", ""), n=int(r["n"]),
                           W=int(r["W"]), status=r["status"])
            except (KeyError, ValueError):
                continue
            for k in ("time_ms", "peak_kb"):
                row[k] = float(r[k]) if r.get(k) not in (None, "") else None
            for k in ("states", "profit"):
                row[k] = int(float(r[k])) if r.get(k) not in (None, "") else None
            for k in ("cpu", "cores", "python", "os", "cap_mb", "repeats", "data"):
                row[k] = r.get(k, "")
            rows.append(row)
    return rows


def item_counts(rows):
    return sorted({r["n"] for r in rows})


def budgets(rows, n=None):
    return sorted({r["W"] for r in rows if n is None or r["n"] == n})


def variants(rows, n=None):
    return sorted({r["variant"] for r in rows if n is None or r["n"] == n})


def _get(rows, v, n, W):
    for r in rows:
        if r["variant"] == v and r["n"] == n and r["W"] == W:
            return r
    return None


def _ok(r, metric=None):
    if r is None or r["status"] != "OK":
        return False
    return metric is None or r[metric] is not None


def fmt_w(w):
    if w >= 1_000_000 and w % 1_000_000 == 0:
        return f"{w // 1_000_000}M"
    if w >= 1000 and w % 1000 == 0:
        return f"{w // 1000}k"
    return str(w)


def _fmt_value(metric, x):
    if metric == "time_ms":
        return f"{x:.3f} ms" if x < 100 else f"{x:,.0f} ms"
    if metric == "peak_kb":
        return f"{x:,.0f} KB" if x < 10_000 else f"{x / 1024:,.1f} MB"
    return f"{x:,.0f}"


def _new_fig(size):
    fig = Figure(figsize=size, layout="constrained")
    FigureCanvasAgg(fig)
    return fig


def _mark_failures(ax, fails, top):
    """Draw an X for each variant that did not finish (OOM, TIMEOUT) above the data."""
    for v, W, status in fails:
        color = STYLE[v][0]
        ax.scatter([W], [top], marker="X", s=110, color=color, edgecolor="black", linewidth=0.8, zorder=5)
        ax.annotate(status, (W, top), textcoords="offset points", xytext=(0, 9), ha="center",
                    fontsize=8, color=color, fontweight="bold")


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------

def fig_vs_W(rows, n, metric, size=(9.5, 5.6)):
    """One line per variant: metric against budget, both axes logarithmic."""
    label, title = METRICS[metric]
    fig = _new_fig(size)
    ax = fig.add_subplot(111)
    Wl = budgets(rows, n)
    fails, ymax = [], 0
    for v in variants(rows, n):
        color, marker, ls, lw = STYLE[v]
        pts = sorted((r["W"], r[metric]) for r in rows
                     if r["n"] == n and r["variant"] == v and _ok(r, metric) and r[metric] > 0)
        if pts:
            ax.plot(*zip(*pts), color=color, marker=marker, linestyle=ls, linewidth=lw,
                    markersize=11 if marker == "*" else 6, label=f"{v}. {SHORT[v]}",
                    zorder=4 if v == PROPOSED else 3)
            ymax = max(ymax, max(y for _, y in pts))
        elif metric == "states" and v == 6:
            pass                                   # pure greedy builds no DP table
        for r in rows:
            if r["n"] == n and r["variant"] == v and r["status"] in ("OOM", "TIMEOUT", "ERROR"):
                fails.append((v, r["W"], r["status"]))
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(Wl, labels=[fmt_w(w) for w in Wl])
    ax.tick_params(axis="x", which="minor", bottom=False)
    ax.set_xlabel("Budget W (pesos)")
    ax.set_ylabel(label)
    if metric == "peak_kb":
        ax.axhline(500 * 1024, color="gray", linestyle=":", linewidth=1.2)
        ax.text(Wl[0], 500 * 1024 * 1.08, "500 MB cap (address space, a different measure)",
                fontsize=8, color="gray")
        ymax = max(ymax, 500 * 1024 / 3)
    if fails and ymax:
        top = ymax * 3
        _mark_failures(ax, fails, top)
        ax.set_ylim(top=top * 6)
    ax.grid(True, which="major", alpha=0.3)
    ax.set_title(f"{title}   (n = {n} items)")
    ax.legend(fontsize=8, loc="upper left" if metric != "states" else "best", framealpha=0.9)
    if fails:
        ax.text(0.99, 0.02, "X = did not finish (out of memory or timeout)", transform=ax.transAxes,
                ha="right", fontsize=8, color="gray")
    return fig


def fig_speedup(rows, n, metric="time_ms", size=(9.5, 5.6)):
    """How many times faster (or smaller) the proposed method is than each other variant."""
    what = "faster" if metric == "time_ms" else "smaller in memory"
    fig = _new_fig(size)
    ax = fig.add_subplot(111)
    Wl = budgets(rows, n)
    fails, ymax, ymin = [], 1, 1
    for v in variants(rows, n):
        if v == PROPOSED:
            continue
        color, marker, ls, lw = STYLE[v]
        pts = []
        for W in Wl:
            a, b = _get(rows, v, n, W), _get(rows, PROPOSED, n, W)
            if _ok(a, metric) and _ok(b, metric) and b[metric] > 0:
                pts.append((W, a[metric] / b[metric]))
            elif a is not None and a["status"] in ("OOM", "TIMEOUT", "ERROR"):
                fails.append((v, W, a["status"]))
        if pts:
            ax.plot(*zip(*pts), color=color, marker=marker, linestyle=ls, linewidth=lw, markersize=6,
                    label=f"vs {v}. {SHORT[v]}")
            ymax = max(ymax, max(y for _, y in pts))
            ymin = min(ymin, min(y for _, y in pts))
    ax.axhline(1, color="black", linewidth=1)
    ax.text(Wl[0], 1.06, "equal", fontsize=8)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(Wl, labels=[fmt_w(w) for w in Wl])
    ax.tick_params(axis="x", which="minor", bottom=False)
    if fails:
        top = ymax * 3
        _mark_failures(ax, fails, top)
        ax.set_ylim(bottom=ymin / 2, top=top * 6)
    ax.set_xlabel("Budget W (pesos)")
    ax.set_ylabel(f"times {what} than the other variant (above 1 = proposed wins)")
    ax.set_title(f"Proposed method (7) against each variant: {what}   (n = {n} items)")
    ax.grid(True, which="major", alpha=0.3)
    ax.legend(fontsize=8, loc="upper left", framealpha=0.9)
    return fig


def fig_ablation(rows, n, W, size=(13, 5.0)):
    """Horizontal bars for one (n, W): every variant side by side on time, memory and states."""
    fig = _new_fig(size)
    axes = fig.subplots(1, 3, sharey=True)
    vs = variants(rows, n)
    ref = next((v for v in (2, 3) if _ok(_get(rows, v, n, W))), None)
    panels = [("time_ms", "Time (ms)", "faster"), ("peak_kb", "Peak memory (KB)", "smaller"),
              ("states", "DP states", "fewer")]
    for ax, (metric, label, word) in zip(axes, panels):
        data = {v: _get(rows, v, n, W) for v in vs}
        vals = [r[metric] for r in data.values() if _ok(r, metric) and r[metric] > 0]
        if not vals:
            ax.set_title(label)
            continue
        lo, hi = min(vals) / 3, max(vals) * 60
        ax.set_xscale("log")
        ax.set_xlim(lo, hi)
        for i, v in enumerate(vs):
            r = data[v]
            color = STYLE[v][0]
            if _ok(r, metric) and r[metric] > 0:
                x = r[metric]
                ax.barh(i, x - lo, left=lo, color=color, edgecolor="black" if v == PROPOSED else "none",
                        linewidth=1.8, height=0.7)
                note = _fmt_value(metric, x)
                if ref is not None and v != ref:
                    base = _get(rows, ref, n, W)[metric]
                    if base and x:
                        ratio = base / x
                        big = (lambda q: f"{q:,.0f}" if q >= 100 else f"{q:.1f}")
                        note += f"  ({big(ratio)}x {word})" if ratio >= 1 else f"  ({big(1 / ratio)}x more)"
                elif v == ref:
                    note += "  (reference)"
                ax.text(x * 1.2, i, note, va="center", fontsize=8)
            elif r is not None and r["status"] in ("OOM", "TIMEOUT", "ERROR"):
                ax.text(lo * 1.2, i, r["status"], va="center", fontsize=10, color="#B00020", fontweight="bold")
            elif metric == "states" and v == 6:
                ax.text(lo * 1.2, i, "no DP table", va="center", fontsize=8, color="gray")
        ax.set_title(label)
        ax.grid(True, axis="x", alpha=0.3)
    axes[0].set_yticks(range(len(vs)), labels=[f"{v}. {SHORT[v]}" for v in vs])
    axes[0].invert_yaxis()
    ref_text = f"reference: variant {ref}" if ref else "no baseline finished"
    fig.suptitle(f"Ablation at n = {n} items, budget ₱{W:,}   ({ref_text}; log scale)")
    return fig


def _optimum(rows, n, W):
    vals = [r["profit"] for v in EXACT if (r := _get(rows, v, n, W)) and _ok(r, "profit")]
    return max(vals) if vals else None


def fig_gap(rows, size=(9.5, 5.4)):
    """How far pure greedy falls short of the optimal profit, per budget and item count."""
    fig = _new_fig(size)
    ax = fig.add_subplot(111)
    palette = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00"]
    Wl = budgets(rows)
    any_gap = False
    for idx, n in enumerate(item_counts(rows)):
        pts = []
        for W in budgets(rows, n):
            g, opt = _get(rows, 6, n, W), _optimum(rows, n, W)
            if _ok(g, "profit") and opt:
                pts.append((W, 100.0 * (opt - g["profit"]) / opt, opt - g["profit"]))
        if not pts:
            continue
        c = palette[idx % len(palette)]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", color=c, linewidth=1.8, label=f"n = {n}")
        for W, pct, peso in pts:
            if peso:                                   # label only real losses, staggered per line
                ax.annotate(f"₱{peso:,}", (W, pct), textcoords="offset points",
                            xytext=(10 + 14 * idx, 6 + 8 * idx), ha="left", fontsize=8, color=c)
            any_gap = any_gap or peso > 0
    ax.set_xscale("log")
    ax.set_xticks(Wl, labels=[fmt_w(w) for w in Wl])
    ax.tick_params(axis="x", which="minor", bottom=False)
    ax.set_xlabel("Budget W (pesos)")
    ax.set_ylabel("profit lost by pure greedy (% of optimal)")
    ax.set_ylim(bottom=-0.02)
    ax.grid(True, alpha=0.3)
    ax.set_title("What exactness buys: pure greedy against the optimal profit")
    ax.text(0.99, 0.5, "on the zero line = matched the optimum; labels show pesos lost",
            transform=ax.transAxes, ha="right", fontsize=8, color="gray")
    ax.legend(fontsize=9)
    if not any_gap:
        ax.text(0.5, 0.5, "pure greedy matched the optimum everywhere", transform=ax.transAxes,
                ha="center", color="gray")
    return fig


# ---------------------------------------------------------------------------
# Tables and findings
# ---------------------------------------------------------------------------

def table_rows(rows, n, metric):
    """(header, body) for one metric: a row per budget, a column per variant."""
    vs = variants(rows, n)
    header = ["Budget (₱)"] + [f"{v}. {SHORT[v]}" for v in vs]
    body = []
    for W in budgets(rows, n):
        line = [f"{W:,}"]
        for v in vs:
            r = _get(rows, v, n, W)
            if r is None:
                line.append("")
            elif r["status"] != "OK" or r[metric] is None:
                line.append(r["status"])
            elif metric == "time_ms":
                line.append(f"{r[metric]:.3f}")
            else:
                line.append(f"{r[metric]:,.0f}")
        body.append(line)
    return header, body


def findings(rows):
    """Plain-English observations computed from the data, so none is typed in by hand."""
    out = []
    for n in item_counts(rows):
        Wl = budgets(rows, n)
        for v in variants(rows, n):
            bad = [(W, _get(rows, v, n, W)["status"]) for W in Wl
                   if (r := _get(rows, v, n, W)) and r["status"] in ("OOM", "TIMEOUT")]
            if bad:
                out.append(f"n = {n}: {SHORT[v]} did not finish from budget ₱{bad[0][0]:,} ({bad[0][1]}).")
        done = [W for W in Wl if _ok(_get(rows, 2, n, W), "time_ms") and _ok(_get(rows, PROPOSED, n, W), "time_ms")]
        if done:
            W = done[-1]
            a, b = _get(rows, 2, n, W), _get(rows, PROPOSED, n, W)
            out.append(f"n = {n}, largest budget where both finished (₱{W:,}): the proposed method is "
                       f"{a['time_ms'] / b['time_ms']:,.0f}x faster and uses "
                       f"{a['peak_kb'] / b['peak_kb']:,.0f}x less peak memory than the 2D DP.")
        slower = [(W, _get(rows, PROPOSED, n, W), _get(rows, 5, n, W)) for W in Wl
                  if _ok(_get(rows, PROPOSED, n, W), "time_ms") and _ok(_get(rows, 5, n, W), "time_ms")
                  and _get(rows, PROPOSED, n, W)["time_ms"] > _get(rows, 5, n, W)["time_ms"]]
        for W, p, q in slower:
            out.append(f"n = {n}, ₱{W:,}: the full combination ({p['time_ms']:.3f} ms) is slower than "
                       f"pruning + GCD + 1D DP alone ({q['time_ms']:.3f} ms), so its overhead is not paid back here.")
        cases = [(W, opt - _get(rows, 6, n, W)["profit"], opt) for W in Wl
                 if _ok(_get(rows, 6, n, W), "profit") and (opt := _optimum(rows, n, W))]
        if cases:
            worst = max(cases, key=lambda c: c[1] / c[2])
            exact = sum(1 for c in cases if c[1] == 0)
            if worst[1] == 0:
                out.append(f"n = {n}: pure greedy matched the optimum at all {len(cases)} budgets.")
            else:
                out.append(f"n = {n}: pure greedy was exact at {exact} of {len(cases)} budgets; its largest loss was "
                           f"₱{worst[1]:,} ({100 * worst[1] / worst[2]:.2f}% of the optimum, at ₱{worst[0]:,}).")
        wrong = [(v, W) for v in EXACT for W in Wl
                 if (r := _get(rows, v, n, W)) and _ok(r, "profit") and (opt := _optimum(rows, n, W)) and r["profit"] != opt]
        if wrong:
            out.append(f"WARNING n = {n}: exact variants disagree on profit: {wrong[:4]}")
    return out


# ---------------------------------------------------------------------------
# HTML report
# ---------------------------------------------------------------------------

def _png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _img(fig, alt):
    return f'<img alt="{html.escape(alt)}" src="data:image/png;base64,{_png(fig)}">'


def _table_html(header, body):
    th = "".join(f"<th>{html.escape(h)}</th>" for h in header)
    trs = "".join("<tr>" + "".join(f"<td>{html.escape(c)}</td>" for c in line) + "</tr>" for line in body)
    return f"<table><tr>{th}</tr>{trs}</table>"


def export_html(rows, path):
    first = rows[0] if rows else {}
    meta = " | ".join(str(first.get(k, "")) for k in ("cpu", "os", "python", "data") if first.get(k))
    parts = [
        "<!doctype html><meta charset='utf-8'><title>Unbounded knapsack results</title>",
        "<style>body{font-family:Arial,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#222}"
        "img{max-width:100%;margin:8px 0}table{border-collapse:collapse;font-size:13px;margin:8px 0 20px}"
        "td,th{border:1px solid #ccc;padding:4px 8px;text-align:right}th{background:#f2f2f2}"
        "h2{margin-top:36px;border-bottom:1px solid #ddd}details{margin:8px 0}</style>",
        "<h1>Unbounded knapsack for sari-sari restocking: results</h1>",
        f"<p>Machine: {html.escape(meta)}. Memory is the peak Python memory seen by tracemalloc. "
        "Times are averages of repeated runs. Marked OOM or TIMEOUT means the variant did not finish.</p>",
        "<h2>Findings from the data</h2><ul>" + "".join(f"<li>{html.escape(f)}</li>" for f in findings(rows)) + "</ul>",
    ]
    for n in item_counts(rows):
        parts.append(f"<h2>n = {n} items</h2>")
        for metric in ("time_ms", "peak_kb", "states"):
            parts.append(_img(fig_vs_W(rows, n, metric), f"{metric} against budget, n={n}"))
        parts.append(_img(fig_speedup(rows, n, "time_ms"), f"speedup, n={n}"))
        parts.append(_img(fig_speedup(rows, n, "peak_kb"), f"memory ratio, n={n}"))
        parts.append("<details open><summary>Ablation at each budget</summary>")
        for W in budgets(rows, n):
            parts.append(_img(fig_ablation(rows, n, W), f"ablation n={n} W={W}"))
        parts.append("</details>")
        for metric, label in (("time_ms", "Time (ms)"), ("peak_kb", "Peak memory (KB)"),
                              ("states", "DP states"), ("profit", "Profit (₱)")):
            parts.append(f"<details><summary>Table: {label}</summary>{_table_html(*table_rows(rows, n, metric))}</details>")
    parts.append("<h2>Exact against greedy</h2>")
    parts.append(_img(fig_gap(rows), "greedy gap"))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    return path


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "results.csv"
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(src)[0] + "_report.html"
    data_rows = load_results(src)
    if not data_rows:
        sys.exit(f"No usable rows in {src}")
    print("Wrote", export_html(data_rows, dst))
