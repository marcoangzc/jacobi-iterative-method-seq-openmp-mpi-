"""make_charts.py - turns results\\results_<mode>_raw.csv into report charts.

Every time is the MEDIAN of the repeated runs (one slow outlier run does not move it),
and speedup / efficiency are always measured against the sequential program.

Writes into results\\charts\\:
  fig1_time.svg/.png        execution time vs p, one panel per N, with the sequential time as reference
  fig2_speedup.svg/.png     speedup = T_seq / T_p, one panel per N, with the ideal line
  fig3_efficiency.svg/.png  efficiency = speedup / p, one panel per N
  fig4_seq_time.svg/.png    sequential time vs N
and results\\speedup_vs_seq.csv (the numbers behind fig 2 and 3, plus GFLOP/s with 7 flops per point,
for a table in the report).

Only the Python standard library is used. PNGs are rendered with Microsoft Edge (headless);
if Edge is not found, only the SVGs are written (Word can insert SVG directly).

Input (not included in this repository): the benchmark results, one row per run, in
  results\\results_seq_raw.csv, results\\results_omp_raw.csv, results\\results_mpi_raw.csv
with the columns  mode,N,p,run,time_s,iterations,residual
(time_s and iterations are read from each program's "Time:" and "... iterations" output lines).

Usage (from the repository root, after putting the three CSV files in results\\):
  python tools\\make_charts.py
"""
import csv, math, os, statistics, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
OUT = os.path.join(RES, "charts")

# colours (validated: categorical slots 1-2, text and grid inks)
C_OMP, C_MPI = "#257de0", "#f47230"
TXT, TXT2, GRID, AXIS, REF = "#191919", "#666666", "#e6e6e6", "#b3b3b3", "#8a8a8a"
FONT = "Segoe UI, Arial, Helvetica, sans-serif"
SERIES = [("omp", "OpenMP", C_OMP, "circle"), ("mpi", "MPI", C_MPI, "square")]


def load(mode):
    """median time per (N, p) over all runs in results_<mode>_raw.csv"""
    path = os.path.join(RES, f"results_{mode}_raw.csv")
    if not os.path.exists(path):
        sys.exit(f"Missing input file {os.path.relpath(path, ROOT)} (see the comment at the top of this script).")
    runs = {}
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            runs.setdefault((int(r["N"]), int(r["p"])), []).append(float(r["time_s"]))
    return {k: statistics.median(v) for k, v in runs.items()}


def load_iters():
    """iteration count per N, from the sequential runs (all versions run the same number)"""
    with open(os.path.join(RES, "results_seq_raw.csv"), encoding="utf-8-sig") as f:
        return {int(r["N"]): int(r["iterations"]) for r in csv.DictReader(f)}


SEQ, OMP, MPI = load("seq"), load("omp"), load("mpi")
ITERS = load_iters()
DATA = {"omp": OMP, "mpi": MPI}
SIZES = sorted({n for n, _ in SEQ})
PROCS = sorted({p for _, p in list(OMP) + list(MPI)})
TSEQ = {n: SEQ[(n, 1)] for n in SIZES}


# Floating-point operations per grid point per Jacobi iteration, counted in relax_jacobi():
#   utmp = 0.25 * (left + right + top + bottom)  -> 3 additions + 1 multiplication = 4
#   diff = utmp - u                              -> 1 subtraction               = 1
#   sum += diff * diff                           -> 1 multiplication + 1 addition = 2
# The original program prints MFlop/s with 11 per point; we use the counted value, 7.
FLOP_PER_POINT = 7


def gflops(n, t):
    """GFLOP/s = FLOP_PER_POINT * N^2 * iterations / (time * 1e9)"""
    return FLOP_PER_POINT * n * n * ITERS[n] / t / 1e9


def speedup(mode, n, p):
    t = DATA[mode].get((n, p))
    return TSEQ[n] / t if t else None


def nice_max(v):
    """smallest round axis top >= v with at most 6 intervals; returns (top, step)"""
    if v <= 0:
        return 1, 0.2
    e = 10 ** math.floor(math.log10(v) - 1)
    for m in (1, 2, 2.5, 5, 10, 20, 25, 50, 100):
        step = m * e
        n = math.ceil(v / step - 1e-9)
        if n <= 6:
            return n * step, step


def fmt(v):
    if v >= 100:
        return f"{v:.0f}"
    if v >= 10:
        return f"{v:.0f}" if abs(v - round(v)) < 1e-9 else f"{v:.1f}"
    if v >= 1:
        return f"{v:.1f}".rstrip("0").rstrip(".") if abs(v * 10 - round(v * 10)) < 1e-9 else f"{v:.2f}"
    return f"{v:.2f}".rstrip("0").rstrip(".") if v else "0"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, s, size=13, color=TXT, anchor="start", weight="normal", base="auto"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}" dominant-baseline="{base}">{esc(s)}</text>')


def marker(shape, x, y, color):
    # 8px marker with a 2px surface ring so it separates from crossing lines
    if shape == "circle":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{color}" stroke="#ffffff" stroke-width="2"/>'
    return f'<rect x="{x-4.5:.1f}" y="{y-4.5:.1f}" width="9" height="9" rx="1.5" fill="{color}" stroke="#ffffff" stroke-width="2"/>'


def legend(x, y, items):
    """items: (label, color, shape or None, dash or None)"""
    out, cx = [], x
    for label, color, shape, dash in items:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(f'<line x1="{cx}" y1="{y}" x2="{cx+26}" y2="{y}" stroke="{color}" stroke-width="2"{d}/>')
        if shape:
            out.append(marker(shape, cx + 13, y, color))
        out.append(text(cx + 32, y, label, 13, TXT, base="middle"))
        cx += 32 + 8.2 * len(label) + 26
    return out


def panel(x0, y0, w, h, n, series, ymax, ystep, refs, ylabel, ydigits=None):
    """series: list of (label, color, shape, [(p, value)]); refs: list of (kind, label, value-or-None)"""
    L, R, T, B = 52, 70, 30, 40   # inner margins: room for y ticks, end labels, title, x ticks
    px, py, pw, ph = x0 + L, y0 + T, w - L - R, h - T - B
    lo, hi = math.log2(PROCS[0]), math.log2(PROCS[-1])
    X = lambda p: px + (math.log2(p) - lo) / (hi - lo) * pw
    Y = lambda v: py + ph - v / ymax * ph
    o = [text(x0 + L, y0 + 16, f"N = {n}", 14, TXT, weight="600")]
    # grid + y ticks
    k = 0
    while k * ystep <= ymax + 1e-9:
        v = k * ystep
        yy = Y(v)
        o.append(f'<line x1="{px}" y1="{yy:.1f}" x2="{px+pw}" y2="{yy:.1f}" stroke="{GRID if k else AXIS}" stroke-width="1"/>')
        lab = (f"{v:.{ydigits}f}" if ydigits is not None else fmt(v))
        o.append(text(px - 8, yy, lab, 11.5, TXT2, "end", base="middle"))
        k += 1
    # x ticks
    for p in PROCS:
        o.append(f'<line x1="{X(p):.1f}" y1="{py+ph}" x2="{X(p):.1f}" y2="{py+ph+4}" stroke="{AXIS}"/>')
        o.append(text(X(p), py + ph + 18, str(p), 11.5, TXT2, "middle"))
    o.append(text(px + pw / 2, py + ph + 35, "p (threads / processes)", 11.5, TXT2, "middle"))
    o.append(f'<text transform="translate({x0+12},{py+ph/2}) rotate(-90)" font-size="11.5" fill="{TXT2}" '
             f'text-anchor="middle">{esc(ylabel)}</text>')
    # reference lines
    for kind, label, val in refs:
        if kind == "hline":
            yy = Y(val)
            o.append(f'<line x1="{px}" y1="{yy:.1f}" x2="{px+pw}" y2="{yy:.1f}" stroke="{REF}" stroke-width="1.5" stroke-dasharray="6 4"/>')
            o.append(text(px + pw - 2, yy - 6, label, 11, TXT2, "end"))
        elif kind == "ideal":
            pts = [(p, p) for p in PROCS if p <= ymax]
            path = " ".join(f"{'M' if i == 0 else 'L'}{X(p):.1f},{Y(v):.1f}" for i, (p, v) in enumerate(pts))
            o.append(f'<path d="{path}" fill="none" stroke="{REF}" stroke-width="1.5" stroke-dasharray="2 4"/>')
            lp = pts[-1]
            o.append(text(X(lp[0]) + 8, Y(lp[1]) + 2, label, 11, TXT2, "start", base="hanging"))
    # series lines
    ends = []
    for label, color, shape, pts in series:
        pts = [(p, v) for p, v in pts if v is not None]
        path = " ".join(f"{'M' if i == 0 else 'L'}{X(p):.1f},{Y(v):.1f}" for i, (p, v) in enumerate(pts))
        o.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>')
        for p, v in pts:
            o.append(marker(shape, X(p), Y(v), color))
        ends.append([Y(pts[-1][1]), label, X(pts[-1][0])])
    # direct labels at the line ends, pushed apart if they collide
    ends.sort()
    for i in range(1, len(ends)):
        if ends[i][0] - ends[i - 1][0] < 15:
            mid = (ends[i][0] + ends[i - 1][0]) / 2
            ends[i - 1][0], ends[i][0] = mid - 7.5, mid + 7.5
    for yy, label, xx in ends:
        o.append(text(xx + 10, yy, label, 12, TXT, base="middle"))
    return o


def figure(name, title, subtitle, legend_items, make_panel, cols=2, pw=470, ph=290):
    rows = math.ceil(len(SIZES) / cols)
    W, top = cols * pw + 20, 92
    H = top + rows * ph + 10
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         text(20, 30, title, 18, TXT, weight="600"),
         text(20, 52, subtitle, 12.5, TXT2)]
    o += legend(20, 76, legend_items)
    for i, n in enumerate(SIZES):
        o += make_panel(10 + (i % cols) * pw, top + (i // cols) * ph, pw, ph, n)
    o.append("</svg>")
    save(name, "\n".join(o), W, H)


def save(name, svg, W, H):
    path = os.path.join(OUT, name + ".svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)
    print("wrote", os.path.relpath(path, ROOT))
    SVGS.append((path, W, H))


SVGS = []


def series_for(n, fn):
    return [(lab, col, shp, [(p, fn(m, n, p)) for p in PROCS]) for m, lab, col, shp in SERIES]


def main():
    os.makedirs(OUT, exist_ok=True)
    base_legend = [(lab, col, shp, None) for _, lab, col, shp in SERIES]
    n_big = SIZES[-1]

    # fig 1: execution time
    def p1(x, y, w, h, n):
        vals = [v for m in DATA for (nn, p), v in DATA[m].items() if nn == n] + [TSEQ[n]]
        top, step = nice_max(max(vals) * 1.05)
        return panel(x, y, w, h, n, series_for(n, lambda m, nn, p: DATA[m].get((nn, p))), top, step,
                     [("hline", f"Sequential {TSEQ[n]:.2f} s", TSEQ[n])], "time (s)")
    figure("fig1_time", "Execution time vs number of threads / processes",
           "Jacobi solver, 5000 iterations, median of 3 runs. Each panel has its own time scale.",
           base_legend + [("Sequential", REF, None, "6 4")], p1)

    # fig 2: speedup against the sequential version
    smax = max(speedup(m, n, p) or 0 for m in DATA for n in SIZES for p in PROCS)
    top2 = 2 * math.ceil(smax / 2)          # tight to the data; the ideal line is clipped at the top
    step2 = 1 if top2 <= 6 else 2
    def p2(x, y, w, h, n):
        return panel(x, y, w, h, n, series_for(n, speedup), top2, step2, [("ideal", "ideal", None)], "speedup")
    figure("fig2_speedup", "Speedup over the sequential version",
           "Speedup = T_seq / T_p (medians), where T_seq is the sequential program, not the parallel program with p = 1.",
           base_legend + [("Ideal (= p)", REF, None, "2 4")], p2)

    # fig 3: efficiency
    emax = max((speedup(m, n, p) or 0) / p for m in DATA for n in SIZES for p in PROCS)
    top3 = max(1.2, math.ceil(emax * 5) / 5)
    def p3(x, y, w, h, n):
        return panel(x, y, w, h, n, series_for(n, lambda m, nn, p: (speedup(m, nn, p) or 0) / p or None),
                     top3, 0.2, [("hline", "1.0 = perfect scaling", 1.0)], "efficiency", ydigits=1)
    figure("fig3_efficiency", "Parallel efficiency",
           "Efficiency = speedup / p. Above 1 at p = 1 means the parallel program on one thread / process was faster than the sequential program.",
           base_legend + [("Perfect (1.0)", REF, None, "6 4")], p3)

    # fig 4: sequential time vs N (single series: bars, value on each bar)
    W, H = 640, 400
    L, R, T, B = 70, 30, 80, 60
    pw, ph = W - L - R, H - T - B
    top, step = nice_max(max(TSEQ.values()) * 1.1)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="{FONT}">',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         text(20, 30, "Sequential execution time vs problem size", 18, TXT, weight="600"),
         text(20, 52, "5000 iterations, median of 3 runs. Work per iteration grows with N\u00b2.", 12.5, TXT2)]
    k = 0
    while k * step <= top + 1e-9:
        yy = T + ph - k * step / top * ph
        o.append(f'<line x1="{L}" y1="{yy:.1f}" x2="{L+pw}" y2="{yy:.1f}" stroke="{GRID if k else AXIS}"/>')
        o.append(text(L - 8, yy, fmt(k * step), 11.5, TXT2, "end", base="middle"))
        k += 1
    slot = pw / len(SIZES)
    bw = min(64, slot * 0.5)
    for i, n in enumerate(SIZES):
        v = TSEQ[n]
        bh = v / top * ph
        cx = L + slot * (i + 0.5)
        yb = T + ph
        r = min(4, bh)
        # bar with 4px rounded data end, square on the baseline
        o.append(f'<path d="M{cx-bw/2:.1f},{yb} V{yb-bh+r:.1f} Q{cx-bw/2:.1f},{yb-bh:.1f} {cx-bw/2+r:.1f},{yb-bh:.1f} '
                 f'H{cx+bw/2-r:.1f} Q{cx+bw/2:.1f},{yb-bh:.1f} {cx+bw/2:.1f},{yb-bh+r:.1f} V{yb} Z" fill="{C_OMP}"/>')
        o.append(text(cx, yb - bh - 8, f"{v:.2f} s", 12, TXT, "middle"))
        o.append(text(cx, yb + 18, f"N = {n}", 12, TXT2, "middle"))
    o.append(f'<text transform="translate(22,{T+ph/2}) rotate(-90)" font-size="11.5" fill="{TXT2}" text-anchor="middle">time (s)</text>')
    o.append("</svg>")
    save("fig4_seq_time", "\n".join(o), W, H)

    # table behind fig 2 and 3
    tpath = os.path.join(RES, "speedup_vs_seq.csv")
    with open(tpath, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["N", "p", "T_seq_median_s", "T_omp_median_s", "speedup_omp", "efficiency_omp", "T_mpi_median_s", "speedup_mpi", "efficiency_mpi",
                    "gflops_seq", "gflops_omp", "gflops_mpi"])
        for n in SIZES:
            for p in PROCS:
                row = [n, p, f"{TSEQ[n]:.4f}"]
                for m in ("omp", "mpi"):
                    t = DATA[m].get((n, p))
                    row += [f"{t:.4f}", f"{TSEQ[n]/t:.2f}", f"{TSEQ[n]/t/p:.2f}"] if t else ["", "", ""]
                row.append(f"{gflops(n, TSEQ[n]):.2f}")
                for m in ("omp", "mpi"):
                    t = DATA[m].get((n, p))
                    row.append(f"{gflops(n, t):.2f}" if t else "")
                w.writerow(row)
    print("wrote", os.path.relpath(tpath, ROOT))

    render_png()


def render_png():
    edge = next((p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                             r"C:\Program Files\Microsoft\Edge\Application\msedge.exe") if os.path.exists(p)), None)
    if not edge:
        print("Edge not found: only SVG files were written")
        return
    for svg, W, H in SVGS:
        png = svg[:-4] + ".png"
        subprocess.run([edge, "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                        f"--window-size={W},{H}", f"--screenshot={png}", "file:///" + svg.replace("\\", "/")],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
        print("wrote" if os.path.exists(png) else "FAILED", os.path.relpath(png, ROOT))


if __name__ == "__main__":
    main()
