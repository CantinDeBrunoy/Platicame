"""Construit les maquettes Platícame : HTML autonomes (dépôt) + planches .dc.html (canevas)."""
import math
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
SRC = HERE / "src"
REPO = Path(sys.argv[1])
OUT_HTML = REPO / "design" / "maquettes"
OUT_DC = Path(os.environ.get("CANVAS_OUT", str(HERE / "canvas"))) / "project"
OUT_HTML.mkdir(parents=True, exist_ok=True)
OUT_DC.mkdir(parents=True, exist_ok=True)

ICONS = {
    "phone": '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',
    "hangup": '<path transform="rotate(135 12 12)" d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3M9 21h6"/>',
    "mic-off": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3M9 21h6M4 4l16 16"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14M12 17.5v.01"/>',
    "cc": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 15h4M13 15h4M7 11h10"/>',
    "cc-off": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 15h4M13 15h4M7 11h10M3 3l18 18"/>',
    "panel": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>',
    "home": '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>',
    "route": '<circle cx="6" cy="18" r="2"/><circle cx="18" cy="6" r="2"/><path d="M8 18h7a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h7"/>',
    "cards": '<rect x="4" y="7" width="13" height="13" rx="2"/><path d="M8 4h10a2 2 0 0 1 2 2v10"/>',
    "pin": '<path d="M12 21s-7-6.3-7-11a7 7 0 0 1 14 0c0 4.7-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    "book": '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 21V5M8 7h7"/>',
    "sliders": '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
    "flame": '<path d="M12 3c1 4 5 5.5 5 10a5 5 0 0 1-10 0c0-2.5 1.5-3.5 2-5 .8 1.2 1.5 1.6 2.3 1.8C11 7.5 11.5 5 12 3z"/>',
    "star": '<path fill="currentColor" stroke="none" d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z"/>',
    "up": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "down": '<path d="M12 5v14M6 13l6 6 6-6"/>',
    "flat": '<path d="M5 12h14M14 7l5 5-5 5"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "play": '<path fill="currentColor" stroke="none" d="M8 5.5v13l10.5-6.5z"/>',
    "chev-down": '<path d="M6 9l6 6 6-6"/>',
    "chev-right": '<path d="M9 6l6 6-6 6"/>',
    "chev-up": '<path d="M6 15l6-6 6 6"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "signal": '<path d="M5 19v-3M10 19v-7M15 19V9M20 19V5"/>',
    "spark": '<path d="M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z"/>',
    "target": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="0.6"/>',
    "filter": '<path d="M4 6h16M7 12h10M10 18h4"/>',
    "download": '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "calendar": '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
    "volume": '<path d="M4 10v4h4l5 4V6L8 10z"/><path d="M16.5 9a4 4 0 0 1 0 6"/>',
    "pencil": '<path d="M4 20l1-4L16 5l3 3L8 19z"/>',
}


def icon(m):
    name, _, cls = m.group(1).partition(":")
    body = ICONS[name]
    c = "i" + (" " + cls if cls else "")
    return (
        f'<svg class="{c}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{body}</svg>'
    )


SKILLS = [
    ("Compréhension", 13.5),
    ("Aisance", 11.2),
    ("Grammaire", 10.4),
    ("Vocabulaire", 12.8),
    ("Prononciation", 12.1),
    ("Interaction", 14.2),
]


def radar(_m):
    cx, cy, R = 220, 150, 112
    n = len(SKILLS)
    def pt(i, v):
        a = -math.pi / 2 + i * 2 * math.pi / n
        r = R * v / 20
        return cx + r * math.cos(a), cy + r * math.sin(a)
    parts = []
    for lvl in (5, 10, 15, 20):
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, lvl) for i in range(n)))
        parts.append(f'<polygon points="{pts}" fill="none" stroke="var(--line)" stroke-width="1"/>')
    for i in range(n):
        x, y = pt(i, 20)
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="var(--line)" stroke-width="1"/>')
    # cercle du seuil 12/20 (niveau maîtrisé)
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, 12) for i in range(n)))
    parts.append(f'<polygon points="{pts}" fill="none" stroke="var(--agave)" stroke-width="1.2" stroke-dasharray="3 4"/>')
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (pt(i, v) for i, (_, v) in enumerate(SKILLS)))
    parts.append(f'<polygon points="{pts}" fill="rgba(180,80,45,.18)" stroke="var(--accent)" stroke-width="2.2" stroke-linejoin="round"/>')
    for i, (label, v) in enumerate(SKILLS):
        x, y = pt(i, v)
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="var(--accent)"/>')
        lx, ly = pt(i, 22.6)
        anchor = "middle" if abs(lx - cx) < 5 else ("start" if lx > cx else "end")
        dy = -4 if ly < cy - 50 else (14 if ly > cy + 50 else 4)
        val = f"{v:.1f}".replace(".", ",")
        parts.append(
            f'<text x="{lx:.1f}" y="{ly + dy:.1f}" text-anchor="{anchor}" font-size="15" fill="var(--text-2)">{label}</text>'
        )
    return (
        '<svg class="radar" viewBox="0 0 440 300" role="img" aria-label="Radar des six compétences sur 20 : '
        + ", ".join(f"{l} {v:.1f}".replace(".", ",") for l, v in SKILLS)
        + '">' + "".join(parts) + "</svg>"
    )


NAV = [
    ("home", "Accueil", "Accueil", None),
    ("route", "Parcours", "Parcours", None),
    ("cards", "Révisions", "Révisions", "14"),
    ("pin", "Scénarios", "Scénarios", None),
    ("book", "Carnet de notes", "Carnet", None),
    ("sliders", "Paramètres", "Réglages", None),
]


def nav(m):
    active = m.group(1)
    links = []
    for ic, full, short, count in NAV:
        cur = ' aria-current="page"' if full == active else ""
        cnt = f'<span class="count" aria-label="{count} à réviser">{count}</span>' if count else ""
        links.append(
            f'<a href="#"{cur}>[[i:{ic}]]<span class="l-full">{full}</span><span class="l-short">{short}</span>{cnt}</a>'
        )
    return (
        '<aside class="side"><div class="wordmark">Plat<b>í</b>came</div>'
        '<nav class="nav" aria-label="Navigation principale">' + "".join(links) + "</nav>"
        '<div class="side-foot"><div class="avatar-me" aria-hidden="true">C</div><div><div style="font-weight:600">Camille</div>'
        '<div class="faint" style="font-size:13px">B1.1 · Latino neutre</div></div></div></aside>'
    )


def expand(text):
    text = re.sub(r"\[\[nav:([^\]]+)\]\]", nav, text)
    text = re.sub(r"\[\[radar\]\]", radar, text)
    text = re.sub(r"\[\[i:([a-z\-:]+)\]\]", icon, text)
    return text


BASE = (SRC / "base.css").read_text(encoding="utf-8")
PROFE_CSS = (SRC / "_profe.css").read_text(encoding="utf-8")
PROFE_SVG = (SRC / "_profe.svg").read_text(encoding="utf-8").strip()
FONTS = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700;12..96,800&amp;family=Inter:wght@400;500;600;700&amp;family=Nunito:wght@600;700;800;900&amp;display=swap">'

# (fichier source, slug HTML, nom .dc, titre, thème, style racine dc, remplacements)
SCREENS = [
    ("appel.html", "01-appel-desktop", "Main", "Appel — desktop", "", "", {"%STATE%": "speaking"}),
    ("appel.html", "01-appel-mobile", "Appel-mobile", "Appel — mobile", "", "width:390px", {"%STATE%": "waiting_patiently"}),
    ("etats.html", "01-appel-etats", "Appel-etats", "Appel — états de Profe", "", "", {}),
    ("accueil.html", "02-tableau-de-bord", "Tableau-de-bord", "Tableau de bord", "", "", {}),
    ("bilan.html", "03-bilan-appel", "Bilan-appel", "Bilan d'appel", "", "", {}),
    ("carnet.html", "04-carnet-notes", "Carnet-notes", "Carnet de notes", "", "", {}),
    ("bulletin.html", "04-bulletin", "Bulletin", "Bulletin de la semaine", "", "", {}),
    ("examen.html", "05-examen", "Examen", "Examen de départ — en cours", "noche", "", {}),
    ("bulletin-examen.html", "05-bulletin-examen", "Bulletin-examen", "Bulletin d'examen", "", "", {}),
]

only = set(sys.argv[2:])
for src, slug, dc, title, theme, root_style, repl in SCREENS:
    if only and slug not in only:
        continue
    raw = (SRC / src).read_text(encoding="utf-8")
    for k, v in repl.items():
        raw = raw.replace(k, v)
    raw = raw.replace("[[profe-css]]", PROFE_CSS).replace("[[profe]]", PROFE_SVG)
    raw = re.sub(r"\[\[profe:([\d ]+)\]\]", lambda m: PROFE_SVG.replace('viewBox="0 0 800 600" preserveAspectRatio="xMidYMax slice"', f'viewBox="{m.group(1)}" preserveAspectRatio="xMidYMid slice"', 1), raw)
    m = re.search(r"<style>(.*?)</style>", raw, re.S)
    page_css = m.group(1) if m else ""
    body = expand(raw[m.end():] if m else raw).strip()
    assert "{{" not in body, slug
    cls = "app" + (f" theme-{theme}" if theme else "")
    css = BASE + "\n/* ----- écran ----- */\n" + page_css
    html = (
        '<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>Platícame — {title}</title>\n<style>\nbody{{margin:0}}\n{css}</style>\n</head>\n<body>\n"
        f'<div class="{cls}">\n{body}\n</div>\n</body>\n</html>\n'
    )
    (OUT_HTML / f"{slug}.html").write_text(html, encoding="utf-8")
    style_attr = f' style="{root_style}"' if root_style else ""
    dc_html = (
        '<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{title}</title>\n<script src=\"./support.js\"></script>\n</head>\n<body>\n<x-dc>\n<helmet>\n{FONTS}\n"
        f"<style>\nbody{{margin:0}}\n{css}</style>\n</helmet>\n"
        f'<div class="{cls}"{style_attr}>\n{body}\n</div>\n</x-dc>\n'
        "<script type=\"text/x-dc\" data-dc-script data-props='{\"$preview\":{\"width\":%W%,\"height\":%H%}}'>\n"
        "class Component extends DCLogic {\n  renderVals() {\n    return {};\n  }\n}\n</script>\n</body>\n</html>\n"
    )
    (OUT_DC / f"{dc}.dc.html").write_text(dc_html, encoding="utf-8")
    print("ok", slug)
