"""
Generate vector SVG diagrams for Figure 1 and Figure 2 directly from
results/analytical_checks.json.

Default run writes figures/figure1_architecture.svg and
figures/figure2_outage_timeline.svg using the Python standard library.
Pass --png-dir <dir> (requires pymupdf and pillow) to also render 1200-DPI PNGs.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
MATH_JSON = BASE_DIR / "results" / "analytical_checks.json"
FIG_DIR = BASE_DIR / "figures"

with open(MATH_JSON, "r", encoding="utf-8") as f:
    M = json.load(f)

CP = M["fig2_checkpoints"]
FONT = "DejaVu Sans, Arial, Helvetica, sans-serif"

SVG_SUB_RE = re.compile(r"\b(C_payload|C_pay|Q_h|c_i|u_i|x_t|B_0|H_act|T_sync)\b")


def format_svg_subscripts(s: str, base_size: float, use_tspan: bool = True) -> str:
    """Convert mathematical variable tokens into clean SVG <tspan> subscripts."""
    if not use_tspan:
        return s.replace("C_pay", "C_payload")
    sub_sz = max(7.0, base_size * 0.74)

    def repl(m):
        tok = m.group(1)
        if tok == "C_pay":
            tok = "C_payload"
        base, sub = tok.split("_", 1)
        return f'{base}<tspan dy="2.5" font-size="{sub_sz:.1f}">{sub}</tspan><tspan dy="-2.5"></tspan>'

    return SVG_SUB_RE.sub(repl, s)


def txt(x, y, s, size=11, weight="normal", fill="#1E293B", anchor="middle", rotate=None):
    rot = f' transform="rotate({rotate} {x:.1f} {y:.1f})"' if rotate is not None else ""
    has_sub = bool(SVG_SUB_RE.search(s))
    if has_sub and anchor == "middle" and rotate is None:
        plain_est = re.sub(r"&amp;", "&", s).replace("C_pay", "C_payload")
        est_w = len(plain_est) * size * 0.51
        x = x - est_w / 2.0
        anchor = "start"
    s_fmt = format_svg_subscripts(s, size, use_tspan=(anchor == "start"))
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" '
        f'font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}"{rot}>{s_fmt}</text>'
    )


def arrow_head(x2, y2, x1, y1, color="#1E3A5F", size=8.5):
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    if L == 0:
        return ""
    ux, uy = dx / L, dy / L
    px, py = -uy, ux
    bx, by = x2 - ux * size, y2 - uy * size
    w = size * 0.48
    return (
        f'<polygon points="{x2:.1f},{y2:.1f} '
        f'{bx + px * w:.1f},{by + py * w:.1f} '
        f'{bx - px * w:.1f},{by - py * w:.1f}" fill="{color}"/>'
    )


def dashed_segments(pts, color="#64748B", width=1.6, dash_len=7.0, gap_len=4.5):
    segs = []
    for (x1, y1), (x2, y2) in zip(pts[:-1], pts[1:]):
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        if L == 0:
            continue
        ux, uy = dx / L, dy / L
        pos = 0.0
        while pos < L:
            end = min(L, pos + dash_len)
            sx, sy = x1 + ux * pos, y1 + uy * pos
            ex, ey = x1 + ux * end, y1 + uy * end
            segs.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{color}" stroke-width="{width}"/>')
            pos += dash_len + gap_len
    return "\n  ".join(segs)


def arrow_poly(pts, color="#1E3A5F", width=1.9, dash=None, head_size=8.5):
    x1, y1 = pts[-2]
    x2, y2 = pts[-1]
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    adj_pts = list(pts)
    if L > head_size * 0.6:
        ux, uy = dx / L, dy / L
        adj_pts = list(pts[:-1]) + [(x2 - ux * (head_size * 0.65), y2 - uy * (head_size * 0.65))]
    if dash:
        line = dashed_segments(adj_pts, color=color, width=width, dash_len=6.5, gap_len=4.0)
    else:
        p_str = " ".join(f"{x:.1f},{y:.1f}" for x, y in adj_pts)
        line = f'<polyline points="{p_str}" fill="none" stroke="{color}" stroke-width="{width}"/>'
    head = arrow_head(x2, y2, x1, y1, color=color, size=head_size)
    return line + "\n  " + head


def build_figure_1_svg() -> str:
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="710" viewBox="0 0 1240 710">',
        '  <rect x="0" y="0" width="1240" height="710" fill="#FFFFFF"/>',
    ]

    # External left ingress
    parts += [
        '  <rect x="16" y="92" width="154" height="104" rx="8" fill="#F1F5F9" stroke="#475569" stroke-width="1.6"/>',
        "  " + txt(93, 114, "Observed Traffic", 11.8, "bold", "#0F172A"),
        "  " + txt(93, 132, "Regimes T1 / T2 / T3", 10.2, "bold", "#1E3A5F"),
        "  " + txt(93, 149, "LAN / Branch Switch", 9.8, "normal", "#334155"),
        "  " + txt(93, 165, "TAP or Port Mirror", 9.8, "normal", "#334155"),
        "  " + txt(93, 181, "(Observable flows only)", 9.4, "normal", "#475569"),
    ]

    # Tier 1 container
    parts += [
        '  <rect x="206" y="18" width="564" height="600" rx="10" fill="#F8FAFC" stroke="#1E3A5F" stroke-width="2"/>',
        '  <path d="M 206 28 Q 206 18 216 18 L 760 18 Q 770 18 770 28 L 770 56 L 206 56 Z" fill="#1E3A5F"/>',
        "  " + txt(488, 42, "TIER 1: AUTONOMOUS EDGE DETECTION NODE (LOCAL CONTINUITY)", 12.6, "bold", "#FFFFFF"),
    ]

    # Box 1A
    parts += [
        '  <rect x="252" y="88" width="222" height="104" rx="7" fill="#FFFFFF" stroke="#1E3A5F" stroke-width="1.6"/>',
        "  " + txt(363, 109, "Bounded Capture &amp;", 11.6, "bold", "#0F172A"),
        "  " + txt(363, 124, "Feature Extraction", 11.6, "bold", "#0F172A"),
        "  " + txt(363, 143, "Fixed-window packet/flow stats", 9.8, "normal", "#334155"),
        "  " + txt(363, 159, "Bounded ring (eBPF / pcap)", 9.8, "normal", "#334155"),
        "  " + txt(363, 175, "Drop counters &amp; RAM ceiling", 9.8, "normal", "#334155"),
    ]

    # Box 1B
    parts += [
        '  <rect x="524" y="88" width="226" height="104" rx="7" fill="#FFFFFF" stroke="#1E3A5F" stroke-width="1.6"/>',
        "  " + txt(637, 109, "Local Lightweight", 11.6, "bold", "#0F172A"),
        "  " + txt(637, 124, "ML Inference Engine", 11.6, "bold", "#0F172A"),
        "  " + txt(637, 143, "Quantized tree / ensemble / TCN", 9.8, "normal", "#334155"),
        "  " + txt(637, 159, "Autonomous WAN-free scoring", 9.8, "normal", "#334155"),
        "  " + txt(637, 175, "Lightweight score-drift monitors", 9.8, "normal", "#334155"),
    ]

    # Box 1D
    parts += [
        '  <rect x="252" y="226" width="214" height="92" rx="7" fill="#F8FAFC" stroke="#64748B" stroke-width="1.5"/>',
        "  " + txt(359, 248, "Optional Local Policy Hook", 11.2, "bold", "#475569"),
        "  " + txt(359, 266, "Local ACL / rate-limit trigger", 9.8, "normal", "#475569"),
        "  " + txt(359, 282, "Decoupled from WAN state", 9.8, "normal", "#475569"),
        "  " + txt(359, 298, "(Passive forensic mode default)", 9.5, "normal", "#64748B"),
    ]

    # Box 1C
    parts += [
        '  <rect x="514" y="226" width="236" height="92" rx="7" fill="#EFF6FF" stroke="#1D4ED8" stroke-width="1.6"/>',
        "  " + txt(632, 248, "Alert Admission &amp; Coalescing", 11.4, "bold", "#1E3A8A"),
        "  " + txt(632, 266, "Fixed key and output limits", 9.8, "normal", "#1E293B"),
        "  " + txt(632, 282, "Separate health quota Q_h", 9.8, "normal", "#1E293B"),
        "  " + txt(632, 298, "Count merged and suppressed alerts", 9.8, "normal", "#1E293B"),
    ]

    # Box 1E
    parts += [
        '  <rect x="252" y="352" width="222" height="104" rx="7" fill="#EEF2F6" stroke="#475569" stroke-width="1.6"/>',
        "  " + txt(363, 373, "Read-Only OS and", 11.4, "bold", "#0F172A"),
        "  " + txt(363, 388, "Signed Model Slots", 11.4, "bold", "#0F172A"),
        "  " + txt(363, 406, "Stage in inactive slot", 9.8, "normal", "#334155"),
        "  " + txt(363, 422, "Verify signature and digest", 9.8, "normal", "#334155"),
        "  " + txt(363, 438, "Persist active slot and version", 9.8, "normal", "#334155"),
    ]

    # Box 1F
    parts += [
        '  <rect x="514" y="352" width="236" height="104" rx="7" fill="#FFFBEB" stroke="#B45309" stroke-width="1.7"/>',
        "  " + txt(632, 373, "Checksummed WAL Alert Store", 11.4, "bold", "#78350F"),
        "  " + txt(632, 391, "Dedicated quota Q (usable C_payload)", 9.6, "normal", "#334155"),
        "  " + txt(632, 407, "Group-commit fsync &amp; CRC32", 9.8, "normal", "#334155"),
        "  " + txt(632, 423, "Boot ID, sequence, time quality", 9.8, "normal", "#334155"),
        "  " + txt(632, 439, "Log rejections or evictions", 9.8, "normal", "#334155"),
    ]

    # Box 1G
    parts += [
        '  <rect x="252" y="492" width="498" height="108" rx="7" fill="#E0F2FE" stroke="#0369A1" stroke-width="1.6"/>',
        "  " + txt(501, 514, "Recovery, Clock &amp; Resource Isolation Controller", 11.8, "bold", "#0C4A6E"),
        "  " + txt(501, 533, "OS cgroups: strict CPU, RAM, and disk IOPS caps isolating capture/inference", 9.9, "bold", "#1E293B"),
        "  " + txt(501, 550, "Check WAL commit markers and checksums before restoring state", 9.8, "normal", "#334155"),
        "  " + txt(501, 567, "RTC or signed time bootstrap, then NTS and normal certificate checks", 9.8, "normal", "#334155"),
        "  " + txt(501, 584, "Track drops, health and evictions in reserve Q_h", 9.8, "normal", "#334155"),
    ]

    # Intermittent WAN boundary
    parts += [
        '  <rect x="784" y="24" width="114" height="594" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.4"/>',
        "  " + txt(841, 48, "UNTRUSTED", 10.2, "bold", "#64748B"),
        "  " + txt(841, 63, "INTERMITTENT", 10.2, "bold", "#64748B"),
        "  " + txt(841, 78, "WAN LINK", 10.2, "bold", "#64748B"),
        '  <rect x="794" y="94" width="94" height="44" rx="5" fill="#FEF2F2" stroke="#DC2626" stroke-width="1.2"/>',
        "  " + txt(841, 113, "Disruptions", 10.0, "bold", "#991B1B"),
        "  " + txt(841, 128, "Outage / Cap", 9.4, "normal", "#7F1D1D"),
    ]

    # Tier 2 container
    parts += [
        '  <rect x="912" y="18" width="312" height="482" rx="10" fill="#F0FDFA" stroke="#0F5257" stroke-width="2"/>',
        '  <path d="M 912 28 Q 912 18 922 18 L 1214 18 Q 1224 18 1224 28 L 1224 56 L 912 56 Z" fill="#0F5257"/>',
        "  " + txt(1068, 42, "TIER 2: CENTRAL COORDINATION", 12.6, "bold", "#FFFFFF"),
    ]

    # Box 2A
    parts += [
        '  <rect x="932" y="88" width="272" height="106" rx="7" fill="#FFFFFF" stroke="#0F5257" stroke-width="1.6"/>',
        "  " + txt(1068, 109, "Rate-Capped Alert Collector", 11.6, "bold", "#0F4C5C"),
        "  " + txt(1068, 127, "Durable insert before ACK", 9.8, "normal", "#334155"),
        "  " + txt(1068, 143, "Per-sensor service (c_i)", 9.8, "normal", "#334155"),
        "  " + txt(1068, 159, "Water-filling multi-site drain", 9.8, "normal", "#334155"),
        "  " + txt(1068, 175, "Absorbs reconnection bursts", 9.8, "normal", "#334155"),
    ]

    # Box 2B
    parts += [
        '  <rect x="932" y="224" width="272" height="106" rx="7" fill="#FFFFFF" stroke="#0F5257" stroke-width="1.6"/>',
        "  " + txt(1068, 245, "Multi-Site Correlation &amp; Forensics", 11.4, "bold", "#0F4C5C"),
        "  " + txt(1068, 263, "Cross-branch space-time fusion", 9.8, "normal", "#334155"),
        "  " + txt(1068, 279, "Alert cohort &amp; loss reconciliation", 9.8, "normal", "#334155"),
        "  " + txt(1068, 295, "Track clock uncertainty", 9.8, "normal", "#334155"),
        "  " + txt(1068, 311, "Fleet-wide drift &amp; health audit", 9.8, "normal", "#334155"),
    ]

    # Box 2C
    parts += [
        '  <rect x="932" y="360" width="272" height="122" rx="7" fill="#FFFFFF" stroke="#0F5257" stroke-width="1.6"/>',
        "  " + txt(1068, 381, "Offline Training, Optional Async", 11.2, "bold", "#0F4C5C"),
        "  " + txt(1068, 396, "FL &amp; Signed Model Packaging", 11.2, "bold", "#0F4C5C"),
        "  " + txt(1068, 414, "Retraining &amp; threshold tuning", 9.8, "normal", "#334155"),
        "  " + txt(1068, 430, "Staleness-tolerant async FL", 9.8, "normal", "#334155"),
        "  " + txt(1068, 446, "Cryptographic manifest signing", 9.8, "normal", "#334155"),
        "  " + txt(1068, 462, "Based on RFC 9019 and RFC 9124", 9.6, "normal", "#334155"),
    ]

    # External Bottom-Right Corpus
    parts += [
        '  <rect x="932" y="540" width="272" height="78" rx="8" fill="#F1F5F9" stroke="#475569" stroke-width="1.6"/>',
        "  " + txt(1068, 563, "Authorized Labeled Corpus", 11.6, "bold", "#0F172A"),
        "  " + txt(1068, 581, "Validated traffic benchmarks,", 9.8, "normal", "#334155"),
        "  " + txt(1068, 597, "operator labels &amp; threat feeds", 9.8, "normal", "#334155"),
    ]

    # Arrows
    parts.append("  " + arrow_poly([(170, 140), (250, 140)], "#1E3A5F", 2.0))
    parts.append("  " + arrow_poly([(474, 136), (522, 136)], "#1E3A5F", 2.0))
    parts.append("  " + txt(498, 127, "x_t", 10.4, "bold", "#1E3A5F"))

    parts.append("  " + arrow_poly([(637, 192), (637, 224)], "#1E3A5F", 2.0))
    parts.append("  " + txt(646, 212, "Scores / Alerts", 9.8, "bold", "#1E3A5F", anchor="start"))

    parts.append("  " + arrow_poly([(562, 192), (562, 210), (359, 210), (359, 224)], "#64748B", 1.5, dash="5,3"))
    parts.append("  " + txt(422, 204, "Local score trigger", 9.5, "bold", "#475569"))

    parts.append("  " + arrow_poly([(632, 318), (632, 350)], "#1E3A5F", 2.0))
    parts.append("  " + txt(642, 338, "Admitted + Q_h", 9.8, "bold", "#1E3A5F", anchor="start"))

    parts.append("  " + arrow_poly([(474, 384), (494, 384), (494, 164), (522, 164)], "#475569", 1.6, dash="4,3"))
    parts.append("  " + txt(486, 286, "Verified model", 9.4, "bold", "#475569", anchor="middle", rotate=-90))

    parts.append("  " + arrow_poly([(338, 492), (338, 458)], "#0369A1", 1.7))
    parts.append("  " + txt(330, 480, "Boot check", 9.2, "bold", "#0369A1", anchor="end"))

    parts.append("  " + arrow_poly([(632, 492), (632, 458)], "#0369A1", 1.7))
    parts.append("  " + txt(640, 485, "WAL replay / sync", 9.2, "bold", "#0369A1", anchor="start"))

    parts.append("  " + arrow_poly([(252, 546), (226, 546), (226, 164), (250, 164)], "#B91C1C", 1.8, dash="6,3"))
    parts.append("  " + txt(218, 355, "Backpressure &amp; resource isolation (cgroups)", 9.6, "bold", "#991B1B", anchor="middle", rotate=-90))

    parts.append("  " + arrow_poly([(750, 388), (841, 388), (841, 148), (930, 148)], "#0F766E", 2.2))
    parts += [
        '  <rect x="786" y="220" width="110" height="58" rx="5" fill="#FFFFFF" stroke="#0F766E" stroke-width="1.2"/>',
        "  " + txt(841, 236, "mTLS Replay", 9.5, "bold", "#0F5257"),
        "  " + txt(841, 251, "+ Durable", 9.5, "bold", "#0F5257"),
        "  " + txt(841, 266, "ACK (rate c_i ≤ u_i)", 8.8, "bold", "#0F5257"),
    ]

    parts.append("  " + arrow_poly([(932, 426), (868, 426), (868, 468), (422, 468), (422, 458)], "#1E3A5F", 1.7, dash="6,3"))
    parts += [
        '  <rect x="787" y="448" width="108" height="40" rx="5" fill="#FFFFFF" stroke="#1E3A5F" stroke-width="1.1"/>',
        "  " + txt(841, 464, "Signed Models", 9.5, "bold", "#1E3A5F"),
        "  " + txt(841, 479, "(RFC 9019/9124)", 9.2, "normal", "#1E3A5F"),
    ]

    parts.append("  " + arrow_poly([(1068, 194), (1068, 222)], "#0F766E", 2.0))
    parts.append("  " + txt(1078, 212, "Stored alerts", 9.8, "bold", "#0F5257", anchor="start"))

    parts.append("  " + arrow_poly([(1068, 330), (1068, 358)], "#0F766E", 2.0))
    parts.append("  " + txt(1078, 348, "Drift &amp; feedback", 9.8, "bold", "#0F5257", anchor="start"))

    parts.append("  " + arrow_poly([(1068, 540), (1068, 484)], "#475569", 2.0))
    parts.append("  " + txt(1078, 516, "Offline training input", 9.8, "bold", "#475569", anchor="start"))

    # Legend bar
    parts += [
        '  <rect x="16" y="638" width="1208" height="52" rx="6" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.2"/>',
        "  " + arrow_poly([(34, 664), (74, 664)], "#1E3A5F", 2.0, head_size=7.5),
        "  " + txt(84, 668, "Local data / control path", 10.6, "normal", "#1E293B", anchor="start"),

        "  " + arrow_poly([(276, 664), (316, 664)], "#0F766E", 2.2, head_size=7.5),
        "  " + txt(326, 668, "Authenticated WAN replay (mTLS + ACK)", 10.6, "normal", "#1E293B", anchor="start"),

        "  " + arrow_poly([(614, 664), (654, 664)], "#B91C1C", 1.8, dash="6,3", head_size=7.5),
        "  " + txt(664, 668, "Backpressure / resource isolation", 10.6, "normal", "#1E293B", anchor="start"),

        "  " + arrow_poly([(904, 664), (944, 664)], "#64748B", 1.6, dash="5,3", head_size=7.5),
        "  " + txt(954, 668, "Optional / WAN-decoupled path", 10.6, "normal", "#1E293B", anchor="start"),
        "</svg>",
    ]
    return "\n".join(parts)


def build_figure_2_svg() -> str:
    X0, X1 = 195.0, 1145.0
    T_MAX = 70.0

    def tx(t_min: float) -> float:
        return X0 + (t_min / T_MAX) * (X1 - X0)

    t0, t20, t40, t42, t60, t62, t_clr = (
        CP["t0_min"], CP["t20_power_lost_min"], CP["t40_power_on_min"],
        CP["t42_detect_valid_min"], CP["t60_wan_return_min"], CP["t62_sync_done_min"],
        CP["t_clear_min"],
    )
    b0, b20, b60, b62 = CP["b0_MiB"], CP["b20_MiB"], CP["b60_reconn_MiB"], CP["b62_sync_ret_MiB"]
    b60_naive = M["B_1h_MiB"]
    t_clr_naive = 60.0 + M["drain_1h_64KiBs_s"] / 60.0

    Y_BOT, Y_TOP, Y_MAX = 595.0, 375.0, 22.0

    def by(mib: float) -> float:
        return Y_BOT - (mib / Y_MAX) * (Y_BOT - Y_TOP)

    x0, x20, x40, x42, x60, x62, xclr, x70 = (
        tx(t0), tx(t20), tx(t40), tx(t42), tx(t60), tx(t62), tx(t_clr), tx(70.0)
    )
    xclr_naive = tx(t_clr_naive)
    y_b0, y_b20, y_b60, y_b62, y_zero = by(b0), by(b20), by(b60), by(b62), by(0.0)
    y_naive = by(b60_naive)

    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="700" viewBox="0 0 1240 700">',
        '  <rect x="0" y="0" width="1240" height="700" fill="#FFFFFF"/>',
    ]

    parts.append("  " + txt(24, 26, "(a) Operational Subsystem States Across Compound WAN Outage, Power Cut, Boot, and Sync Pause", 12.8, "bold", "#0F172A", anchor="start"))

    parts += [
        "  " + txt(x0, 50, "t=0: WAN Lost", 10.2, "bold", "#1E293B", anchor="start"),
        f'  <line x1="{x0:.1f}" y1="54" x2="{x0:.1f}" y2="82" stroke="#475569" stroke-width="1.1"/>',

        "  " + txt(x20, 50, "t=20: Power Cut", 10.2, "bold", "#991B1B", anchor="middle"),
        f'  <line x1="{x20:.1f}" y1="54" x2="{x20:.1f}" y2="82" stroke="#DC2626" stroke-width="1.1"/>',

        "  " + txt(x40 - 12, 50, "t=40: Power On", 10.2, "bold", "#B45309", anchor="end"),
        f'  <polyline points="{x40 - 8:.1f},53 {x40:.1f},63 {x40:.1f},82" fill="none" stroke="#D97706" stroke-width="1.1"/>',

        "  " + txt(x42 + 10, 50, "t=42: Detect Valid", 10.2, "bold", "#0369A1", anchor="start"),
        f'  <polyline points="{x42 + 6:.1f},53 {x42:.1f},63 {x42:.1f},82" fill="none" stroke="#0284C7" stroke-width="1.1"/>',

        "  " + txt(x60 - 18, 50, "t=60: WAN Back", 10.2, "bold", "#6D28D9", anchor="end"),
        f'  <polyline points="{x60 - 12:.1f},53 {x60:.1f},63 {x60:.1f},82" fill="none" stroke="#7C3AED" stroke-width="1.1"/>',

        "  " + txt(x62 + 6, 50, "t=62: Sync Done", 10.0, "bold", "#0F766E", anchor="start"),
        f'  <polyline points="{x62 + 4:.1f},53 {x62:.1f},62 {x62:.1f},82" fill="none" stroke="#0F766E" stroke-width="1.1"/>',

        "  " + txt(xclr + 6, 72, "t=66.0: Cleared", 10.0, "bold", "#0F5257", anchor="start"),
        f'  <line x1="{xclr:.1f}" y1="74" x2="{xclr:.1f}" y2="82" stroke="#0F5257" stroke-width="1.1"/>',
    ]

    parts += [
        f'  <rect x="{x20:.1f}" y="84" width="{x40 - x20:.1f}" height="{Y_BOT - 84:.1f}" fill="#FEE2E2" opacity="0.26"/>',
        f'  <rect x="{x40:.1f}" y="84" width="{x42 - x40:.1f}" height="{Y_BOT - 84:.1f}" fill="#FEF3C7" opacity="0.52"/>',
        f'  <rect x="{x60:.1f}" y="84" width="{x62 - x60:.1f}" height="{Y_BOT - 84:.1f}" fill="#EDE9FE" opacity="0.58"/>',
        f'  <rect x="{x62:.1f}" y="84" width="{xclr - x62:.1f}" height="{Y_BOT - 84:.1f}" fill="#CCFBF1" opacity="0.42"/>',
    ]

    for xv, col in [(x20, "#DC2626"), (x40, "#D97706"), (x42, "#0284C7"), (x60, "#7C3AED"), (x62, "#0F766E"), (xclr, "#0F5257")]:
        parts.append(f'  <line x1="{xv:.1f}" y1="84" x2="{xv:.1f}" y2="{Y_BOT:.1f}" stroke="{col}" stroke-width="1.1" opacity="0.55"/>')

    parts.append(f'  <rect x="{X0:.1f}" y="84" width="{X1 - X0:.1f}" height="182" fill="none" stroke="#CBD5E1" stroke-width="1.2"/>')

    parts += [
        "  " + txt(X0 - 12, 110, "Power Supply (P)", 10.8, "bold", "#1E293B", anchor="end"),
        f'  <rect x="{x0:.1f}" y="94" width="{x20 - x0:.1f}" height="23" rx="3" fill="#15803D"/>',
        "  " + txt((x0 + x20) / 2, 109.5, "Powered (P = 1)", 10.0, "bold", "#FFFFFF"),
        f'  <rect x="{x20:.1f}" y="94" width="{x40 - x20:.1f}" height="23" rx="3" fill="#B91C1C"/>',
        "  " + txt((x20 + x40) / 2, 109.5, "Unpowered (P = 0; 20 min)", 10.0, "bold", "#FFFFFF"),
        f'  <rect x="{x40:.1f}" y="94" width="{x70 - x40:.1f}" height="23" rx="3" fill="#15803D"/>',
        "  " + txt((x40 + x70) / 2, 109.5, "Powered (P = 1)", 10.0, "bold", "#FFFFFF"),

        "  " + txt(X0 - 12, 145, "Local Visibility (O)", 10.8, "bold", "#1E293B", anchor="end"),
        f'  <rect x="{x0:.1f}" y="129" width="{x20 - x0:.1f}" height="23" rx="3" fill="#0369A1"/>',
        "  " + txt((x0 + x20) / 2, 144.5, "Observable LAN (O = 1)", 10.0, "bold", "#FFFFFF"),
        f'  <rect x="{x20:.1f}" y="129" width="{x40 - x20:.1f}" height="23" rx="3" fill="#0369A1"/>',
        "  " + txt((x20 + x40) / 2, 144.5, "LAN visible (O = 1, P = 0)", 10.0, "bold", "#FFFFFF"),
        f'  <rect x="{x40:.1f}" y="129" width="{x70 - x40:.1f}" height="23" rx="3" fill="#0369A1"/>',
        "  " + txt((x40 + x70) / 2, 144.5, "LAN visible during boot and operation (O = 1)", 10.0, "bold", "#FFFFFF"),

        "  " + txt(X0 - 12, 180, "Local Detection (V)", 10.8, "bold", "#1E293B", anchor="end"),
        f'  <rect x="{x0:.1f}" y="164" width="{x20 - x0:.1f}" height="23" rx="3" fill="#1E3A5F"/>',
        "  " + txt((x0 + x20) / 2, 179.5, "Valid Detection (V = 1)", 10.0, "bold", "#FFFFFF"),
        f'  <rect x="{x20:.1f}" y="164" width="{x40 - x20:.1f}" height="23" rx="3" fill="#B91C1C"/>',
        "  " + txt((x20 + x40) / 2, 179.5, "Off (V = 0)", 10.0, "bold", "#FFFFFF"),
        f'  <rect x="{x40:.1f}" y="164" width="{x42 - x40:.1f}" height="23" rx="2" fill="#D97706"/>',
        f'  <rect x="{x42:.1f}" y="164" width="{x70 - x42:.1f}" height="23" rx="3" fill="#1E3A5F"/>',
        "  " + txt((x42 + x70) / 2, 179.5, "Valid Detection Restored (V = 1)", 10.0, "bold", "#FFFFFF"),

        "  " + txt(X0 - 12, 215, "WAN &amp; Sync State", 10.8, "bold", "#1E293B", anchor="end"),
        f'  <rect x="{x0:.1f}" y="199" width="{x60 - x0:.1f}" height="23" rx="3" fill="#475569"/>',
        "  " + txt((x0 + x60) / 2, 214.5, "WAN disconnected (60 min, active detection H_act = 38 min)", 10.0, "bold", "#FFFFFF"),
        f'  <rect x="{x60:.1f}" y="199" width="{x62 - x60:.1f}" height="23" rx="2" fill="#7C3AED"/>',
        f'  <rect x="{x62:.1f}" y="199" width="{x70 - x62:.1f}" height="23" rx="3" fill="#0F766E"/>',
        "  " + txt((x62 + x70) / 2, 214.5, "WAN Up", 9.8, "bold", "#FFFFFF"),

        "  " + txt(X0 - 12, 250, "Persistent Queue", 10.8, "bold", "#1E293B", anchor="end"),
        f'  <rect x="{x0:.1f}" y="234" width="{x20 - x0:.1f}" height="23" rx="3" fill="#2563EB"/>',
        "  " + txt((x0 + x20) / 2, 249.5, "WAL Buffering (+5.86 MiB)", 9.8, "bold", "#FFFFFF"),
        f'  <rect x="{x20:.1f}" y="234" width="{x42 - x20:.1f}" height="23" rx="3" fill="#CBD5E1"/>',
        "  " + txt((x20 + x42) / 2, 249.5, "Frozen on Flash (7.86 MiB)", 9.8, "bold", "#0F172A"),
        f'  <rect x="{x42:.1f}" y="234" width="{x60 - x42:.1f}" height="23" rx="3" fill="#2563EB"/>',
        "  " + txt((x42 + x60) / 2, 249.5, "WAL Buffering (+5.27 MiB)", 9.8, "bold", "#FFFFFF"),
        f'  <rect x="{x60:.1f}" y="234" width="{x62 - x60:.1f}" height="23" rx="2" fill="#7C3AED"/>',
        f'  <rect x="{x62:.1f}" y="234" width="{xclr - x62:.1f}" height="23" rx="2" fill="#0D9488"/>',
        f'  <rect x="{xclr:.1f}" y="234" width="{x70 - xclr:.1f}" height="23" rx="3" fill="#15803D"/>',
    ]

    # Panel A Color Key
    parts += [
        f'  <rect x="{X0:.1f}" y="276" width="{X1 - X0:.1f}" height="30" rx="5" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1"/>',
        '  <rect x="208" y="285" width="12" height="12" rx="2" fill="#1E3A5F"/>',
        "  " + txt(226, 295, "Valid local detection", 10.0, "normal", "#1E293B", anchor="start"),

        '  <rect x="370" y="285" width="12" height="12" rx="2" fill="#B91C1C"/>',
        "  " + txt(388, 295, "Power off", 10.0, "normal", "#1E293B", anchor="start"),

        '  <rect x="514" y="285" width="12" height="12" rx="2" fill="#D97706"/>',
        "  " + txt(532, 295, "Boot &amp; WAL replay (2 min)", 10.0, "normal", "#1E293B", anchor="start"),

        '  <rect x="706" y="285" width="12" height="12" rx="2" fill="#7C3AED"/>',
        "  " + txt(724, 295, "Time and session setup T_sync (120 s)", 10.0, "normal", "#1E293B", anchor="start"),

        '  <rect x="946" y="285" width="12" height="12" rx="2" fill="#0D9488"/>',
        "  " + txt(964, 295, "Backlog drain (238.1 s)", 10.0, "normal", "#1E293B", anchor="start"),
    ]

    parts.append("  " + txt(24, 344, "(b) Retained Alert Payload B(t) Under Analytical Fluid Model (Eqs. 1–5)", 12.8, "bold", "#0F172A", anchor="start"))

    for val in (0, 5, 10, 15, 20):
        yy = by(val)
        parts.append(f'  <line x1="{X0:.1f}" y1="{yy:.1f}" x2="{X1:.1f}" y2="{yy:.1f}" stroke="#E2E8F0" stroke-width="1"/>')
        parts.append("  " + txt(X0 - 10, yy + 4, str(val), 10.5, "normal", "#334155", anchor="end"))

    parts.append(f'  <rect x="{X0:.1f}" y="{Y_TOP:.1f}" width="{X1 - X0:.1f}" height="{Y_BOT - Y_TOP:.1f}" fill="none" stroke="#475569" stroke-width="1.4"/>')

    for tm in (0, 10, 20, 30, 40, 50, 60, 70):
        xx = tx(tm)
        parts.append(f'  <line x1="{xx:.1f}" y1="{Y_BOT:.1f}" x2="{xx:.1f}" y2="{Y_BOT + 6:.1f}" stroke="#475569" stroke-width="1.2"/>')
        parts.append("  " + txt(xx, Y_BOT + 22, str(tm), 10.5, "normal", "#334155", anchor="middle"))

    parts.append("  " + txt(138, (Y_TOP + Y_BOT) / 2, "Retained Backlog B(t) [MiB]", 11.4, "bold", "#1E293B", anchor="middle", rotate=-90))
    parts.append("  " + txt((X0 + X1) / 2, 640, "Elapsed Time t [minutes from WAN outage onset]", 11.4, "bold", "#1E293B", anchor="middle"))

    parts += [
        '  <rect x="208" y="384" width="460" height="44" rx="5" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.1"/>',
        "  " + txt(218, 401, "Model parameters: Q = 64 MiB, Q_h = 4 MiB, η = 0.25 → C_payload = 48.0 MiB", 9.8, "bold", "#0F172A", anchor="start"),
        "  " + txt(218, 418, "B_0 = 2.0 MiB, r = 10 rec/s, s = 512 B (5.0 KiB/s), c = 64 KiB/s, T_sync = 120 s", 9.6, "normal", "#334155", anchor="start"),
    ]

    compound_poly = (
        f"{x0:.1f},{y_b0:.1f} {x20:.1f},{y_b20:.1f} {x40:.1f},{y_b20:.1f} "
        f"{x42:.1f},{y_b20:.1f} {x60:.1f},{y_b60:.1f} {x62:.1f},{y_b62:.1f} "
        f"{xclr:.1f},{y_zero:.1f} {x70:.1f},{y_zero:.1f}"
    )
    compound_area = f"{x0:.1f},{y_zero:.1f} {compound_poly} {x70:.1f},{y_zero:.1f}"
    naive_pts = [(x0, y_b0), (x60, y_naive), (xclr_naive, y_zero)]

    parts += [
        f'  <polygon points="{compound_area}" fill="#BFDBFE" opacity="0.36"/>',
        "  " + dashed_segments(naive_pts, color="#64748B", width=2.1, dash_len=8.0, gap_len=5.0),
        f'  <polyline points="{compound_poly}" fill="none" stroke="#1E3A5F" stroke-width="3.0"/>',
    ]

    parts += [
        f'  <circle cx="{x60:.1f}" cy="{y_naive:.1f}" r="4.2" fill="#64748B"/>',
        "  " + txt(x60 - 10, y_naive - 6, "WAN outage only, 19.58 MiB", 9.8, "bold", "#475569", anchor="end"),

        f'  <circle cx="{x0:.1f}" cy="{y_b0:.1f}" r="4.5" fill="#1E3A5F"/>',
        "  " + txt(x0 + 6, y_b0 - 15, "2.00 MiB", 10.0, "bold", "#0F172A", anchor="start"),

        f'  <circle cx="{x20:.1f}" cy="{y_b20:.1f}" r="4.5" fill="#1E3A5F"/>',
        f'  <circle cx="{x42:.1f}" cy="{y_b20:.1f}" r="4.5" fill="#1E3A5F"/>',
        "  " + txt((x20 + x42) / 2, y_b20 + 18, "7.86 MiB (held on flash across 20 min cut + 2 min boot)", 9.8, "bold", "#1E3A5F", anchor="middle"),

        f'  <circle cx="{x60:.1f}" cy="{y_b60:.1f}" r="4.5" fill="#7C3AED"/>',
        f'  <line x1="{x60:.1f}" y1="{y_b60 + 5:.1f}" x2="{x60 - 10:.1f}" y2="{y_b60 + 42:.1f}" stroke="#7C3AED" stroke-width="1.1"/>',
        "  " + txt(x60 - 12, y_b60 + 53, "13.13 MiB at WAN return", 9.8, "bold", "#6D28D9", anchor="end"),

        f'  <circle cx="{x62:.1f}" cy="{y_b62:.1f}" r="5.0" fill="#0F766E"/>',
        f'  <line x1="{x62:.1f}" y1="{y_b62:.1f}" x2="960.0" y2="444.0" stroke="#0F766E" stroke-width="1.3"/>',
        '  <rect x="756" y="424" width="204" height="36" rx="5" fill="#FFFFFF" stroke="#0F766E" stroke-width="1.2"/>',
        "  " + txt(858, 439, "Peak: 13.72 MiB (+0.59 MiB)", 10.0, "bold", "#0F5257"),
        "  " + txt(858, 453, "accumulated during T_sync", 9.4, "normal", "#334155"),

        f'  <circle cx="{xclr:.1f}" cy="{y_zero:.1f}" r="4.8" fill="#0F5257"/>',
        "  " + txt(xclr + 7, y_zero - 20, "Cleared", 10.0, "bold", "#0F5257", anchor="start"),
        "  " + txt(xclr + 7, y_zero - 7, "(358.1 s)", 9.5, "normal", "#334155", anchor="start"),
    ]

    parts += [
        f'  <rect x="{X0:.1f}" y="656" width="{X1 - X0:.1f}" height="30" rx="5" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1"/>',
        '  <line x1="210" y1="671" x2="246" y2="671" stroke="#1E3A5F" stroke-width="3"/>',
        "  " + txt(254, 675, "Compound outage (H_act = 38 min, T_sync = 120 s, recovery = 358.1 s)", 10.0, "normal", "#1E293B", anchor="start"),
        "  " + dashed_segments([(692, 671), (730, 671)], color="#64748B", width=2.2, dash_len=7.5, gap_len=4.5),
        "  " + txt(738, 675, "WAN outage only (no pause, 19.58 MiB peak)", 10.0, "normal", "#1E293B", anchor="start"),
        "</svg>",
    ]
    return "\n".join(parts)


def render_svg_to_pngs(svg_path: Path, png_hires: Path, png_preview: Path, target_width_in: float = 6.0, dpi: int = 1200):
    import pymupdf
    from PIL import Image

    doc = pymupdf.open(str(svg_path))
    page = doc[0]
    rect = page.rect
    scale_hi = (target_width_in * dpi) / rect.width
    pix_hi = page.get_pixmap(matrix=pymupdf.Matrix(scale_hi, scale_hi), alpha=False)
    img_hi = Image.frombytes("RGB", [pix_hi.width, pix_hi.height], pix_hi.samples)
    png_hires.parent.mkdir(parents=True, exist_ok=True)
    img_hi.save(str(png_hires), format="PNG", dpi=(dpi, dpi), optimize=True)

    scale_prev = 1860.0 / rect.width
    pix_prev = page.get_pixmap(matrix=pymupdf.Matrix(scale_prev, scale_prev), alpha=False)
    img_prev = Image.frombytes("RGB", [pix_prev.width, pix_prev.height], pix_prev.samples)
    img_prev.save(str(png_preview), format="PNG", dpi=(300, 300), optimize=True)
    doc.close()
    print(f"Rendered {png_hires.name}: {img_hi.size[0]}x{img_hi.size[1]} px @ {dpi} DPI ({png_hires.stat().st_size} B)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--png-dir", type=Path, default=None, help="Optional directory for 1200-DPI PNG and preview outputs.")
    args = ap.parse_args()

    FIG_DIR.mkdir(parents=True, exist_ok=True)
    f1_svg = FIG_DIR / "figure1_architecture.svg"
    f2_svg = FIG_DIR / "figure2_outage_timeline.svg"
    f1_svg.write_text(build_figure_1_svg(), encoding="utf-8")
    f2_svg.write_text(build_figure_2_svg(), encoding="utf-8")
    print(f"Generated {f1_svg} ({f1_svg.stat().st_size} B) and {f2_svg} ({f2_svg.stat().st_size} B)")

    if args.png_dir is not None:
        render_svg_to_pngs(f1_svg, args.png_dir / "Figure_1.png", args.png_dir / "Figure_1_preview.png")
        render_svg_to_pngs(f2_svg, args.png_dir / "Figure_2.png", args.png_dir / "Figure_2_preview.png")
