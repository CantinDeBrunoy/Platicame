"""Prépare les images de Profe (illustrations GPT du 2026-12-18) pour le front.

Aucun redessin : on ne fait que détourer, aligner, recadrer, redimensionner et compresser.
Sorties (web/src/assets/profe/) :
- base-<w>.webp : l'image d'écoute détourée, en entier ;
- <variante>-<w>.webp : calques de même taille que la base, transparents sauf sur la zone du
  visage qui change (yeux, sourcils, bouche), bords adoucis, à superposer sur la base ;
- blink-wait-<w>.webp : le clignement réservé à l'expression « attend » : les paupières fermées
  seules, prises à l'intérieur des verres des lunettes, sans les sourcils (ceux d'« attend »
  restent visibles pendant le clignement).

Usage : python scripts/prepare_profe_images.py [--preview DOSSIER]
Dépendances : pillow, numpy.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "design" / "gpt" / "2026-12-18" / "profe"
OUT = ROOT / "web" / "src" / "assets" / "profe"

BASE = "2-ecoute"
# Variante -> (nom du calque, zones du visage qu'on reprend : (y0, y1, x0, x1) en pixels source)
EYES = (425, 625, 440, 865)
MOUTH = (640, 765, 540, 790)
VARIANTS = {
    "3-clignement": ("blink", [EYES]),
    "4-parle": ("talk", [MOUTH]),
    "5-attend": ("wait", [EYES, MOUTH]),
    "6-reflechit": ("think", [EYES, MOUTH]),
}
# Clignement propre à « attend » : (source, nom du calque) ; la zone est l'intérieur des verres.
LENS_VARIANT = ("3-clignement", "blink-wait")
LENS_BOX = (400, 680, 420, 900)  # (y0, y1, x0, x1) : les deux verres en entier
WIDTHS = (720, 360)
# Ligne de coupe du buste : en dessous, le bas du dessin est légèrement en biais, on coupe droit.
CUT_Y = 1229
FLOOD_TOL = 18.0  # distance RVB au fond pour le remplissage
HOLE_MIN_AREA = 200  # poches de fond enfermées dans les cheveux (au-dessus de HOLE_MAX_Y)
HOLE_MAX_Y = 800
BAND = 3  # largeur (px) de la bande de bord où l'on calcule l'anticrénelage
WEBP_QUALITY = 90
BUDGET = 600 * 1024


def long_path(p: Path) -> str:
    """Windows limite les chemins à 260 caractères : préfixe \\\\?\\ pour les dépasser."""
    s = str(p.resolve())
    if os.name == "nt" and not s.startswith("\\\\?\\"):
        return "\\\\?\\" + s
    return s


def load_rgb(name: str) -> np.ndarray:
    with Image.open(long_path(SRC / f"{name}.png")) as im:
        return np.asarray(im.convert("RGB")).astype(np.float32)


def background_color(img: np.ndarray) -> np.ndarray:
    border = np.concatenate(
        [img[:20].reshape(-1, 3), img[:, :20].reshape(-1, 3), img[:, -20:].reshape(-1, 3)]
    )
    return np.median(border, axis=0)


def flood(passable: np.ndarray, seeds: list[tuple[int, int]]) -> np.ndarray:
    """Remplissage 4-connexe depuis les graines, à travers les pixels « passables »."""
    h, w = passable.shape
    seen = np.zeros_like(passable)
    q: deque[tuple[int, int]] = deque()
    for y, x in seeds:
        if passable[y, x] and not seen[y, x]:
            seen[y, x] = True
            q.append((y, x))
    while q:
        y, x = q.popleft()
        for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
            if 0 <= yy < h and 0 <= xx < w and passable[yy, xx] and not seen[yy, xx]:
                seen[yy, xx] = True
                q.append((yy, xx))
    return seen


def components(mask: np.ndarray) -> list[np.ndarray]:
    """Composantes connexes (liste de tableaux de coordonnées)."""
    h, w = mask.shape
    lab = np.zeros(mask.shape, dtype=bool)
    out = []
    for y, x in zip(*np.nonzero(mask), strict=True):
        if lab[y, x]:
            continue
        q = deque([(y, x)])
        lab[y, x] = True
        pts = []
        while q:
            cy, cx = q.popleft()
            pts.append((cy, cx))
            for yy, xx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = True
                    q.append((yy, xx))
        out.append(np.array(pts))
    return out


def shifted(a: np.ndarray, dy: int, dx: int, fill) -> np.ndarray:
    """Translation entière ; les bords découverts reçoivent `fill`."""
    out = np.empty_like(a)
    out[...] = fill
    h, w = a.shape[:2]
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = a[ys, xs]
    return out


def cutout(img: np.ndarray, bg: np.ndarray) -> np.ndarray:
    """Détourage : renvoie une image RVBA (float) détourée, fond rendu transparent."""
    h, w, _ = img.shape
    dist = np.sqrt(((img - bg) ** 2).sum(axis=2))
    passable = dist < FLOOD_TOL
    passable[CUT_Y:] = (
        False  # le bas est coupé droit : on ne remonte pas par là (la chemise y touche)
    )
    seeds = (
        [(0, x) for x in range(w)]
        + [(y, 0) for y in range(CUT_Y)]
        + [(y, w - 1) for y in range(CUT_Y)]
    )
    bgmask = flood(passable, seeds)
    # Poches de fond enfermées dans les boucles de cheveux : assez grandes,
    # et dans le haut de l'image.
    for pts in components(passable & ~bgmask):
        if len(pts) >= HOLE_MIN_AREA and pts[:, 0].max() < HOLE_MAX_Y:
            bgmask[pts[:, 0], pts[:, 1]] = True

    # Bande de bord : pixels du personnage à moins de BAND px du fond.
    bg_img = Image.fromarray((bgmask * 255).astype(np.uint8))
    near_bg = np.asarray(bg_img.filter(ImageFilter.MaxFilter(2 * BAND + 1))) > 0
    band = near_bg & ~bgmask

    # Couleur de premier plan locale F : le voisin (fenêtre 7×7, hors fond) le plus éloigné du fond.
    best_d = np.full((h, w), -1.0, dtype=np.float32)
    best_c = img.copy()
    fg = (~bgmask).astype(np.float32)
    for dy in range(-BAND, BAND + 1):
        for dx in range(-BAND, BAND + 1):
            d_s = shifted(dist * fg, dy, dx, 0.0)
            c_s = shifted(img, dy, dx, 0.0)
            better = d_s > best_d
            best_d[better] = d_s[better]
            best_c[better] = c_s[better]

    alpha = np.ones((h, w), dtype=np.float32)
    alpha[bgmask] = 0.0
    fb = best_c - bg
    cb = img - bg
    denom = np.maximum((fb**2).sum(axis=2), 1.0)
    a_band = np.clip((cb * fb).sum(axis=2) / denom, 0.0, 1.0)
    # Le bruit du fond donne de petits alphas : on les annule et on réétale le reste.
    a_band = np.clip((a_band - 0.06) / 0.94, 0.0, 1.0)
    alpha[band] = a_band[band]

    rgb = img.copy()
    # Décontamination : sur le bord, la couleur est celle du trait, sans teinte du fond
    # (pas de liseré clair).
    rgb[band] = best_c[band]
    rgb[bgmask] = 0.0
    rgb[CUT_Y:] = 0.0
    alpha[CUT_Y:] = 0.0
    return np.dstack([rgb, alpha * 255.0])


def best_shift(
    base: np.ndarray, other: np.ndarray, exclude: list[tuple[int, int, int, int]]
) -> tuple[int, int]:
    """Décalage entier qui aligne `other` sur `base`.

    Il est mesuré hors des zones du visage qui changent.
    """
    g_base = base.mean(axis=2)
    g_other = other.mean(axis=2)
    weight = np.ones(g_base.shape, dtype=bool)
    weight[CUT_Y - 10 :] = False
    for y0, y1, x0, x1 in exclude:
        weight[y0 - 30 : y1 + 30, x0 - 30 : x1 + 30] = False
    best = (np.inf, 0, 0)
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            e = np.abs(g_base - shifted(g_other, dy, dx, 0.0))[weight].mean()
            if e < best[0]:
                best = (e, dy, dx)
    return best[1], best[2]


def face_mask(
    base: np.ndarray, var: np.ndarray, boxes: list[tuple[int, int, int, int]]
) -> np.ndarray:
    """Masque adouci (0..1) de ce qui change vraiment dans les zones du visage."""
    diff = np.abs(var - base).max(axis=2)
    strong = np.zeros(diff.shape, dtype=bool)
    for y0, y1, x0, x1 in boxes:
        strong[y0:y1, x0:x1] = diff[y0:y1, x0:x1] > 45
    im = Image.fromarray((strong * 255).astype(np.uint8))
    # Ouverture : on retire les liserés d'un pixel dus au re-rendu, on garde les vraies formes.
    im = im.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    # Dilatation puis adoucissement : les bords du calque se fondent dans la peau.
    im = im.filter(ImageFilter.MaxFilter(17)).filter(ImageFilter.MaxFilter(9))
    im = im.filter(ImageFilter.GaussianBlur(5))
    m = np.asarray(im).astype(np.float32) / 255.0
    # On reste dans les boîtes (pas de débordement sur les cheveux ou le cou).
    clip = np.zeros_like(m)
    for y0, y1, x0, x1 in boxes:
        clip[y0:y1, x0:x1] = 1.0
    clip = (
        np.asarray(
            Image.fromarray((clip * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))
        )
        / 255.0
    )
    return np.clip(m * 1.15, 0, 1) * clip


def lens_interior(img: np.ndarray) -> np.ndarray:
    """Intérieur des deux verres (bool), trous compris (yeux) : la monture sombre fait barrière."""
    y0, y1, x0, x1 = LENS_BOX
    lum = img.mean(axis=2)[y0:y1, x0:x1]
    # La monture est épaissie de 2 px pour fermer les petites fuites (charnières, pont du nez).
    light = (
        np.asarray(
            Image.fromarray(((lum > 90) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5))
        )
        > 127
    )

    def border(h: int, w: int) -> list[tuple[int, int]]:
        return (
            [(0, x) for x in range(w)]
            + [(h - 1, x) for x in range(w)]
            + [(y, 0) for y in range(h)]
            + [(y, w - 1) for y in range(h)]
        )

    h, w = light.shape
    inner = light & ~flood(light, border(h, w))
    out = np.zeros(img.shape[:2], dtype=bool)
    for pts in sorted(components(inner), key=len, reverse=True)[:2]:
        cy0, cx0 = pts.min(axis=0)
        cy1, cx1 = pts.max(axis=0) + 1
        comp = np.zeros((cy1 - cy0, cx1 - cx0), dtype=bool)
        comp[pts[:, 0] - cy0, pts[:, 1] - cx0] = True
        # On bouche les trous (l'œil) : tout ce qui n'est pas atteint depuis le bord de la boîte.
        filled = ~flood(~comp, border(*comp.shape))
        out[y0 + cy0 : y0 + cy1, x0 + cx0 : x0 + cx1] |= filled
    return out


def lens_mask(images: list[np.ndarray]) -> np.ndarray:
    """Masque adouci (0..1) de l'intérieur des verres, commun à toutes les images données."""
    inside = np.logical_and.reduce([lens_interior(im) for im in images])
    im = (
        Image.fromarray((inside * 255).astype(np.uint8))
        .filter(ImageFilter.MinFilter(3))
        .filter(ImageFilter.GaussianBlur(2))
    )
    return np.asarray(im).astype(np.float32) / 255.0


def to_image(rgba: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(np.round(rgba), 0, 255).astype(np.uint8), "RGBA")


def save_webp(im: Image.Image, path: Path) -> int:
    im.save(long_path(path), "WEBP", quality=WEBP_QUALITY, alpha_quality=100, method=6, exact=False)
    return path.stat().st_size


def composite(layers: list[Image.Image], color: tuple[int, int, int]) -> Image.Image:
    out = Image.new("RGBA", layers[0].size, color + (255,))
    for layer in layers:
        out = Image.alpha_composite(out, layer)
    return out.convert("RGB")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--preview", type=Path, help="dossier où écrire des planches de contrôle")
    args = ap.parse_args()

    base = load_rgb(BASE)
    bg = background_color(base)
    print(f"fond mesuré : {bg.round().astype(int).tolist()}")
    base_rgba = cutout(base, bg)
    alpha = base_rgba[..., 3]

    # Recadrage commun à toutes les images : boîte du personnage + petite marge, bas coupé droit.
    ys, xs = np.nonzero(alpha > 0)
    m = 6
    box = (max(xs.min() - m, 0), max(ys.min() - m, 0), min(xs.max() + 1 + m, base.shape[1]), CUT_Y)
    print(f"recadrage (x0, y0, x1, y1) : {box}")

    layers: dict[str, np.ndarray] = {"base": base_rgba}
    for src, (name, boxes) in VARIANTS.items():
        var = load_rgb(src)
        dy, dx = best_shift(base, var, boxes)
        var = shifted(var, dy, dx, bg)
        mask = face_mask(base, var, boxes) * (alpha / 255.0)
        print(f"{src} -> {name} : décalage ({dy}, {dx}), zone {int((mask > 0.5).sum())} px")
        layers[name] = np.dstack([var, mask * 255.0])

    # Clignement d'« attend » : les paupières de 3-clignement, à l'intérieur des verres seulement.
    src, name = LENS_VARIANT
    var = load_rgb(src)
    dy, dx = best_shift(base, var, [EYES])
    var = shifted(var, dy, dx, bg)
    mask = lens_mask([base, var, load_rgb("5-attend")]) * (alpha / 255.0)
    print(f"{src} -> {name} : décalage ({dy}, {dx}), zone {int((mask > 0.5).sum())} px")
    layers[name] = np.dstack([var, mask * 255.0])

    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    full = {k: to_image(v).crop(box) for k, v in layers.items()}
    sized: dict[int, dict[str, Image.Image]] = {}
    for w in WIDTHS:
        h = round(full["base"].height * w / full["base"].width)
        sized[w] = {}
        for k, im in full.items():
            # Pillow prémultiplie l'alpha pour redimensionner : pas de halo sombre ou clair.
            small = im.resize((w, h), Image.Resampling.LANCZOS)
            sized[w][k] = small
            size = save_webp(small, OUT / f"{k}-{w}.webp")
            total += size
            print(f"  {k}-{w}.webp  {w}×{h}  {size / 1024:.1f} Ko")
    print(f"total : {total / 1024:.1f} Ko (limite {BUDGET // 1024} Ko)")

    if args.preview:
        args.preview.mkdir(parents=True, exist_ok=True)
        w = WIDTHS[0]
        b = sized[w]["base"]
        for bgname, color in (
            ("clair", (243, 227, 204)),
            ("sombre", (74, 55, 44)),
            ("noir", (0, 0, 0)),
        ):
            tiles = [composite([b], color)] + [
                composite([b, sized[w][k]], color) for k in ("blink", "talk", "wait", "think")
            ]
            tiles.append(composite([b, sized[w]["wait"], sized[w]["blink-wait"]], color))
            sheet = Image.new("RGB", (w * len(tiles), b.height))
            for i, t in enumerate(tiles):
                sheet.paste(t, (i * w, 0))
            sheet.save(args.preview / f"planche-{bgname}.png")
        # Comparaison avec l'original, au même cadrage
        orig = (
            Image.fromarray(base.astype(np.uint8))
            .crop(box)
            .resize(b.size, Image.Resampling.LANCZOS)
        )
        pair = Image.new("RGB", (w * 2, b.height))
        pair.paste(orig, (0, 0))
        pair.paste(composite([b], (74, 55, 44)), (w, 0))
        pair.save(args.preview / "original-vs-detoure.png")

    if total > BUDGET:
        print("ERREUR : les images dépassent le budget", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
