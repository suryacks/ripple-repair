"""Draw the two report figures as SVG from the stored results. No plotting library needed.

  python scripts/make_figures.py

docs/figures/final.svg   strict success by task type: untrained 4B, untrained 35B, trained 4B
docs/figures/dev.svg     development-set strict success by training step (main run)
docs/figures/pipeline.svg  system diagram: task production, training and evaluation
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures"
INK, INK2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"  # categorical slots 1-3
FONT = 'font-family="Segoe UI, Helvetica, Arial, sans-serif"'


def text(x, y, s, size=12, fill=INK, anchor="start", weight="normal"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" {FONT} font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{s}</text>')


def bar(x, y0, w, h, fill, r=4):
    """A bar anchored to the baseline y0, rounded only at its data end."""
    if h <= 0:
        return ""
    r = min(r, h, w / 2)
    top = y0 - h
    return (f'<path d="M{x:.1f},{y0:.1f} V{top + r:.1f} Q{x:.1f},{top:.1f} {x + r:.1f},{top:.1f} '
            f'H{x + w - r:.1f} Q{x + w:.1f},{top:.1f} {x + w:.1f},{top + r:.1f} V{y0:.1f} Z" fill="{fill}"/>')


def svg(w, h, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<rect width="{w}" height="{h}" fill="{SURFACE}"/>' + "".join(body) + "</svg>\n")


def final_figure():
    c4 = json.loads((ROOT / "runs/paid/final/comparison.json").read_text(encoding="utf-8"))
    c35 = json.loads((ROOT / "runs/paid/final/comparison_35b.json").read_text(encoding="utf-8"))
    groups = [("All tasks", c4["overall"], c35["overall"])] + [
        (label, c4["by_kind"][k], c35["by_kind"][k]) for k, label in
        (("ripple0", "Ripple 0"), ("ripple1", "Ripple 1"), ("ripple2+", "Ripple 2+"), ("escalate", "Escalate"))]
    series = [("Qwen3.5-4B untrained", AQUA, lambda a, b: a["base"]),
              ("Qwen3.6-35B-A3B untrained", ORANGE, lambda a, b: b["base"]),
              ("Qwen3.5-4B trained (GRPO)", BLUE, lambda a, b: a["trained"])]
    W, H, left, right, top, bottom = 720, 380, 52, 16, 78, 44
    pw, ph = W - left - right, H - top - bottom
    y0 = top + ph
    body = [text(left, 24, "Strict success on 320 unseen tasks (16 environments, 4 tries each)", 15, weight="600"),
            text(left, 42, "Ripple n = knock-on changes needed; Escalate = no repair exists, name the rule to waive",
                 11.5, INK2)]
    for v in range(0, 101, 20):  # recessive grid and axis labels
        y = y0 - ph * v / 100
        body.append(f'<line x1="{left}" x2="{W - right}" y1="{y:.1f}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        body.append(text(left - 8, y + 4, f"{v}%", 11, INK2, "end"))
    lx = left  # legend, one row above the plot
    for name, color, _ in series:
        body.append(f'<rect x="{lx}" y="56" width="11" height="11" rx="2" fill="{color}"/>')
        body.append(text(lx + 16, 65.5, name, 11.5))
        lx += 22 + 6.4 * len(name)
    gw = pw / len(groups)
    bw, gap = 30, 2
    for i, (label, a, b) in enumerate(groups):
        x = left + gw * i + (gw - 3 * bw - 2 * gap) / 2
        for j, (_, color, get) in enumerate(series):
            v = get(a, b)
            bx = x + j * (bw + gap)
            body.append(bar(bx, y0, bw, ph * v, color))
            if j == 2:  # label only the trained model; the report table has every value
                body.append(text(bx + bw / 2, y0 - ph * v - 6, f"{v:.0%}", 11.5, INK, "middle", "600"))
        body.append(text(left + gw * i + gw / 2, y0 + 20, label, 12, INK, "middle"))
    body.append(f'<line x1="{left}" x2="{W - right}" y1="{y0}" y2="{y0}" stroke="{INK2}" stroke-width="1"/>')
    return svg(W, H, body)


def dev_figure():
    rows = [json.loads(x) for x in (ROOT / "runs/paid/main/dev.jsonl").read_text(encoding="utf-8").splitlines()]
    pts = [(r["step"], r["strict"]["mean"], *r["strict"]["ci95"]) for r in rows]
    W, H, left, right, top, bottom = 720, 330, 52, 24, 62, 48
    pw, ph = W - left - right, H - top - bottom
    y0, xmax, ymax = top + ph, 75, 0.8
    X = lambda s: left + pw * s / xmax
    Y = lambda v: y0 - ph * v / ymax
    body = [text(left, 24, "Development set during training (50 tasks x 2 tries, training environments)", 15,
                 weight="600"),
            text(left, 42, "Strict success with 95% interval. Step 50 was picked; the run stopped after step 70.",
                 11.5, INK2)]
    for v in (0, 0.2, 0.4, 0.6, 0.8):
        body.append(f'<line x1="{left}" x2="{W - right}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{GRID}"/>')
        body.append(text(left - 8, Y(v) + 4, f"{v:.0%}", 11, INK2, "end"))
    for s in range(0, 76, 10):
        body.append(text(X(s), y0 + 18, str(s), 11, INK2, "middle"))
    body.append(text(left + pw / 2, y0 + 38, "Training step", 11.5, INK2, "middle"))
    band = " ".join(f"{X(s):.1f},{Y(hi):.1f}" for s, _, _, hi in pts) + " " + \
        " ".join(f"{X(s):.1f},{Y(lo):.1f}" for s, _, lo, _ in reversed(pts))
    body.append(f'<polygon points="{band}" fill="{BLUE}" fill-opacity="0.15"/>')
    body.append(f'<polyline points="{" ".join(f"{X(s):.1f},{Y(m):.1f}" for s, m, _, _ in pts)}" fill="none" '
                f'stroke="{BLUE}" stroke-width="2"/>')
    for s, m, _, _ in pts:
        pick = s == 50
        body.append(f'<circle cx="{X(s):.1f}" cy="{Y(m):.1f}" r="{6 if pick else 4}" fill="{BLUE}" '
                    f'stroke="{SURFACE}" stroke-width="2"/>')
    s0, m0 = pts[0][:2]
    body.append(text(X(s0) + 8, Y(m0) + 16, f"untrained {m0:.0%}", 11.5, INK))
    s5, m5 = next(p[:2] for p in pts if p[0] == 50)
    body.append(text(X(s5), Y(m5) - 14, f"step 50: {m5:.0%} (picked)", 11.5, INK, "middle", "600"))
    body.append(f'<line x1="{left}" x2="{W - right}" y1="{y0}" y2="{y0}" stroke="{INK2}"/>')
    return svg(W, H, body)


def box(x, y, w, h, title, lines, accent):
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{SURFACE}" stroke="{accent}" '
           f'stroke-width="1.5"/>',
           f'<rect x="{x}" y="{y}" width="4" height="{h}" rx="2" fill="{accent}"/>',
           text(x + 12, y + 18, title, 12.5, INK, weight="600")]
    for i, s in enumerate(lines):
        out.append(text(x + 12, y + 35 + 15 * i, s, 10.5, INK2))
    return "".join(out)


def arrow(x1, y1, x2, y2, label=None):
    s = f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{INK2}" stroke-width="1.5" marker-end="url(#a)"/>'
    if label:
        s += text((x1 + x2) / 2 + 6, (y1 + y2) / 2 - 4, label, 10, INK2)
    return s


def pipeline_figure():
    W, H = 760, 440
    body = ['<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{INK2}"/></marker></defs>',
            text(20, 24, "Task production, training and evaluation", 15, weight="600"),
            text(20, 42, "Blue: task production (local, free). Orange: GRPO training on Tinker. Aqua: evaluation and checks.",
                 11, INK2)]
    bw, bh, y1 = 170, 92, 60
    xs = [20, 207, 394, 581]
    prod = [("1. Seeded world", ["envs.py, world.py", "plan, rules, caps, days off,", "disruption, one approved", "exception"]),
            ("2. Exact solver", ["CP-SAT minimum repair,", "or every working waiver;", "separate search re-proves", "each answer"]),
            ("3. Task builder", ["kind: ripple 0/1/2+ or", "escalate; twins; stale note;", "tables or written notes", "(tasks.py)"]),
            ("4. Splits", ["train 480 (12 envs)", "eval 320 (16 envs, frozen)", "dev 50, go/no-go 50,", "pilot 50 (data/*.jsonl)"])]
    for x, (t, ls) in zip(xs, prod):
        body.append(box(x, y1, bw, bh, t, ls, BLUE))
    for a, b in zip(xs, xs[1:]):
        body.append(arrow(a + bw, y1 + bh / 2, b - 2, y1 + bh / 2))
    y2 = 200
    body.append(box(394, y2, bw, 78, "Harbor export", ["harbor_export.py: 800 task", "folders; 28 run in Docker", "(reference 1.0, empty 0)"], BLUE))
    body.append(arrow(605, y1 + bh, 500, y2 - 2))
    # training loop
    tx, ty, tw, th = 20, 200, 170, 78
    loop = [(tx, ty, "Sample 8 attempts", ["Qwen3.5-4B + LoRA on Tinker,", "4 lookup tools, 1 submit"]),
            (tx + 187, ty, "Grade", ["grader.py: 1.0 minimum or", "working waiver, 0.3, or 0"]),
            (tx + 187, ty + 120, "GRPO update", ["advantage = reward - group", "mean; CISPO loss, Adam"]),
            (tx, ty + 120, "Dev check, every 10 steps", ["50 dev tasks x 2; early stop;", "best checkpoint: step 50"])]
    for x, y, t, ls in loop:
        body.append(box(x, y, tw, th, t, ls, ORANGE))
    body.append(arrow(tx + tw, ty + th / 2, tx + 185, ty + th / 2))
    body.append(arrow(tx + 187 + tw / 2, ty + th, tx + 187 + tw / 2, ty + 118))
    body.append(arrow(tx + 187, ty + 120 + th / 2, tx + tw + 2, ty + 120 + th / 2))
    body.append(arrow(tx + tw / 2, ty + 120, tx + tw / 2, ty + th + 2))
    body.append(text(tx + 186, ty + 104, "75 steps planned, 16 groups per step", 10, INK2, "middle"))
    body.append(arrow(xs[3] + 10, y1 + bh, tx + tw / 2 + 40, ty - 2))
    body.append(text(300, 168, "train 480", 10, INK2, "middle"))
    # evaluation
    ex, ey = 581, 200
    body.append(box(ex, ey, bw, 78, "Final evaluation", ["eval 320 x 4 tries: 4B", "untrained, 4B step 50,", "35B untrained"], AQUA))
    body.append(box(581, 320, bw, 78, "Statistics and checks", ["compare.py: bootstrap over", "environments; verify_final.py", "regrades all 3,840 answers"], AQUA))
    body.append(arrow(ex + bw / 2, ey + 78, ex + bw / 2, 318))
    body.append(arrow(ex + bw / 2, y1 + bh, ex + bw / 2, ey - 2, "eval 320"))
    body.append(arrow(tx + 187 + tw, ty + 120 + 39, ex - 2, ey + 60))
    body.append(text(462, 300, "step-50 adapter", 10, INK2, "middle"))
    body.append(text(20, H - 18, "Cost caps are enforced in code (cost.py) from Tinker's published prices; every paid run logs its spend.",
                     10.5, INK2))
    return svg(W, H, body)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "final.svg").write_text(final_figure(), encoding="utf-8")
    (OUT / "dev.svg").write_text(dev_figure(), encoding="utf-8")
    (OUT / "pipeline.svg").write_text(pipeline_figure(), encoding="utf-8")
    print("wrote", OUT / "final.svg", OUT / "dev.svg", "and", OUT / "pipeline.svg")
