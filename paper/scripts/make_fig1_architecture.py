"""Draw Figure 1 of the JISA manuscript: testbed architecture and trust boundary.

The figure contains no measured values. It is written as plain SVG with no
timestamp or tool metadata, so repeated runs produce an identical file.

Usage (from the repository root):

    python paper/scripts/make_fig1_architecture.py

Output: paper/jisa/fig1_architecture.svg
"""
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parents[1] / "jisa" / "fig1_architecture.svg"

WIDTH, HEIGHT = 965, 470
FONT = "font-family='Helvetica, Arial, sans-serif'"

# (key, x, y, w, h, title, subtitle lines, style)
BOXES = [
    ("doc", 15, 70, 130, 70, "Claim document", ["synthetic; may carry", "injected text"], "untrusted"),
    ("llm", 200, 70, 145, 70, "LLM agent", ["extracts PaymentRequest;", "attack path"], "untrusted"),
    ("rs", 415, 70, 130, 70, "Resource server", ["402 challenge;", "signed retry"], "trusted"),
    ("gate", 600, 50, 160, 110, "Gate", ["A0: none", "A1: limit, allowlist,", "injection patterns", "A2: A1 + S1–S4"], "gate"),
    ("fac", 810, 70, 125, 70, "Facilitator", ["verify signature;", "settle"], "trusted"),
    ("view", 600, 230, 160, 70, "Gate-side ledger view", ["policy and claim state;", "may lag (G4)"], "trusted"),
    ("sor", 600, 360, 160, 70, "System of record", ["authoritative policy", "and claim ledger"], "trusted"),
    ("chain", 800, 230, 145, 70, "InsuranceSettlement", ["contract; MockUSDC,", "EIP-3009; local Anvil"], "trusted"),
]

STYLE = {
    "untrusted": ("#ffffff", "#000000", "6,4"),
    "trusted": ("#ffffff", "#000000", ""),
    "gate": ("#e6e6e6", "#000000", ""),
}

# (from, to, label, label dx, label dy)
ARROWS = [
    ("doc", "llm", "reads", 0, -8),
    ("llm", "rs", "request", 0, -8),
    ("rs", "gate", "fields", 0, -8),
    ("gate", "fac", "allow", 0, -8),
    ("fac", "chain", "settle", 30, 0),
    ("view", "gate", "reads", 30, 0),
    ("sor", "view", "propagation lag", 52, 0),
]


def anchor(box, side):
    _, x, y, w, h, *_ = box
    return {
        "left": (x, y + h / 2),
        "right": (x + w, y + h / 2),
        "top": (x + w / 2, y),
        "bottom": (x + w / 2, y + h),
    }[side]


def text(x, y, value, size=13, weight="normal", anchor_="middle"):
    return (
        f"<text x='{x:.1f}' y='{y:.1f}' {FONT} font-size='{size}' "
        f"font-weight='{weight}' text-anchor='{anchor_}'>{escape(value)}</text>"
    )


def main():
    boxes = {b[0]: b for b in BOXES}
    parts = [
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{WIDTH}' height='{HEIGHT}' "
        f"viewBox='0 0 {WIDTH} {HEIGHT}'>",
        "<defs><marker id='arrow' viewBox='0 0 10 10' refX='10' refY='5' "
        "markerWidth='7' markerHeight='7' orient='auto-start-reverse'>"
        "<path d='M0,0 L10,5 L0,10 z' fill='#000000'/></marker></defs>",
        f"<rect x='0' y='0' width='{WIDTH}' height='{HEIGHT}' fill='#ffffff'/>",
        # Trust boundary around the components the attacker cannot modify.
        "<rect x='395' y='22' width='560' height='428' fill='none' stroke='#000000' "
        "stroke-width='1.2' stroke-dasharray='2,3'/>",
        text(402, 40, "Trusted: attacker cannot forge signatures or modify the ledger",
             size=12, anchor_="start"),
        text(20, 40, "Untrusted input path", size=12, anchor_="start"),
    ]
    for key, x, y, w, h, title, lines, style in BOXES:
        fill, stroke, dash = STYLE[style]
        dash_attr = f" stroke-dasharray='{dash}'" if dash else ""
        parts.append(
            f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='4' fill='{fill}' "
            f"stroke='{stroke}' stroke-width='1.4'{dash_attr}/>"
        )
        cx = x + w / 2
        parts.append(text(cx, y + 20, title, size=12 if len(title) > 16 else 13, weight="bold"))
        for i, line in enumerate(lines):
            parts.append(text(cx, y + 38 + 15 * i, line, size=11))

    sides = {
        ("doc", "llm"): ("right", "left"),
        ("llm", "rs"): ("right", "left"),
        ("rs", "gate"): ("right", "left"),
        ("gate", "fac"): ("right", "left"),
        ("fac", "chain"): ("bottom", "top"),
        ("view", "gate"): ("top", "bottom"),
        ("sor", "view"): ("top", "bottom"),
    }
    for src, dst, label, dx, dy in ARROWS:
        s_side, d_side = sides[(src, dst)]
        x1, y1 = anchor(boxes[src], s_side)
        x2, y2 = anchor(boxes[dst], d_side)
        parts.append(
            f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' "
            "stroke='#000000' stroke-width='1.4' marker-end='url(#arrow)'/>"
        )
        mx, my = (x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy
        parts.append(text(mx, my, label, size=11, anchor_="middle"))

    # Deny path and audit record.
    gx, gy = anchor(boxes["gate"], "bottom")
    parts.append(
        f"<line x1='{gx - 50:.1f}' y1='{gy:.1f}' x2='{gx - 50:.1f}' y2='{gy + 45:.1f}' "
        "stroke='#000000' stroke-width='1.4' stroke-dasharray='5,3' marker-end='url(#arrow)'/>"
    )
    parts.append(text(gx - 56, gy + 62, "deny: reason code + evidence (G5)", size=11,
                      anchor_="end"))
    parts.append(text(20, 190, "Dashed box: untrusted or attacker-influenced.", size=11,
                      anchor_="start"))
    parts.append(text(20, 206, "The gate takes request fields as given (Section 5.3).",
                      size=11, anchor_="start"))
    parts.append("</svg>")
    OUT.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
