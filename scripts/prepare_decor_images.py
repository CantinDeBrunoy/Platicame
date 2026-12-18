"""Prépare le décor de l'appel (salon de Profe, GPT, 2026-12-18) pour le front.

L'utilisateur veut les images de GPT telles quelles : on ne fait que redimensionner, compresser,
et découper la bande du bureau le long de sa ligne droite pour la passer devant Profe.
Aucun redessin, aucun filtre.

Sorties (web/src/assets/profe/), pour day (1-salon-jour) et night (2-salon-soir) :
- decor-<moment>-<w>.webp : l'image entière (1536 × 1024, ou 768 × 512) ;
- desk-<moment>-<w>.webp : la bande du bas, de y = STRIP_TOP à 1024 (pixels source), transparente
  au-dessus du bord supérieur du bureau, opaque en dessous. Posée exactement sur le décor, elle
  passe devant Profe : Profe est « assise derrière le bureau ».

Le bord du bureau est mesuré dans chaque image (les compositions du jour et du soir ne sont pas
identiques au pixel près) : c'est la plus forte transition horizontale, au milieu de l'image.

Usage : python scripts/prepare_decor_images.py [--preview DOSSIER]
Dépendances : pillow, numpy.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "design" / "gpt" / "2026-12-18" / "decor"
OUT = ROOT / "web" / "src" / "assets" / "profe"

SOURCES = {"day": "1-salon-jour", "night": "2-salon-soir"}
SIZE = (1536, 1024)
WIDTHS = (1536, 768)
# Le bord du bureau est cherché entre ces lignes, sur la partie centrale
# (mur dégagé, sans objet posé).
LINE_SEARCH = (870, 920)
LINE_COLUMNS = (420, 1150)
# Haut de la bande du bureau (pixels source) : pair, pour tomber juste à 768 px, et un peu au-dessus
# de la ligne. La même valeur pour le jour et le soir : le CSS place les deux de la même façon.
STRIP_TOP = 880
WEBP_QUALITY = {"decor": 88, "desk": 88}
BUDGET = 700 * 1024


def long_path(p: Path) -> str:
    """Windows limite les chemins à 260 caractères : préfixe \\\\?\\ pour les dépasser."""
    s = str(p.resolve())
    if os.name == "nt" and not s.startswith("\\\\?\\"):
        return "\\\\?\\" + s
    return s


def load(name: str) -> Image.Image:
    with Image.open(long_path(SRC / f"{name}.png")) as im:
        out = im.convert("RGB")
    if out.size != SIZE:
        raise SystemExit(f"{name}.png : {out.size}, attendu {SIZE}")
    return out


def desk_line(img: Image.Image) -> tuple[int, list[int]]:
    """Première ligne du bureau (y), et la même mesure par tranche de 50 px.

    La mesure par tranche sert à vérifier que le bord est droit.
    """
    lum = np.asarray(img).astype(np.float32).mean(axis=2)
    y0, y1 = LINE_SEARCH
    x0, x1 = LINE_COLUMNS
    jump = np.abs(np.diff(lum[y0:y1, x0:x1], axis=0))
    # La transition la plus forte est entre la ligne y et y + 1 : le bureau commence à y + 1.
    per_slice = [
        int(jump[:, i : i + 50].mean(axis=1).argmax()) + y0 + 1 for i in range(0, x1 - x0, 50)
    ]
    first = int(jump.mean(axis=1).argmax()) + y0 + 1
    return first, per_slice


def desk_strip(img: Image.Image, first: int) -> Image.Image:
    """La bande du bas, transparente au-dessus du bureau.

    Les pixels sont ceux de l'image, sans retouche.
    """
    strip = img.crop((0, STRIP_TOP, SIZE[0], SIZE[1])).convert("RGBA")
    alpha = np.zeros((SIZE[1] - STRIP_TOP, SIZE[0]), dtype=np.uint8)
    alpha[first - STRIP_TOP :] = 255
    strip.putalpha(Image.fromarray(alpha))
    return strip


def save_webp(im: Image.Image, path: Path, quality: int) -> int:
    im.save(long_path(path), "WEBP", quality=quality, alpha_quality=100, method=6, exact=False)
    return path.stat().st_size


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--preview", type=Path, help="dossier où écrire des planches de contrôle")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    previews: dict[str, tuple[Image.Image, Image.Image]] = {}
    for moment, name in SOURCES.items():
        img = load(name)
        first, per_slice = desk_line(img)
        print(
            f"{name} : le bureau commence à y = {first} "
            f"(par tranche : {min(per_slice)} à {max(per_slice)})"
        )
        if max(per_slice) - min(per_slice) > 1:
            print(f"ERREUR : le bord du bureau n'est pas droit dans {name}", file=sys.stderr)
            return 1
        strip = desk_strip(img, first)
        previews[moment] = (img, strip)
        for w in WIDTHS:
            k = SIZE[0] // w
            decor = img if k == 1 else img.resize((w, SIZE[1] // k), Image.Resampling.LANCZOS)
            # Pillow prémultiplie l'alpha pour redimensionner : pas de liseré au bord du bureau.
            desk = (
                strip if k == 1 else strip.resize((w, strip.height // k), Image.Resampling.LANCZOS)
            )
            for kind, im in (("decor", decor), ("desk", desk)):
                size = save_webp(im, OUT / f"{kind}-{moment}-{w}.webp", WEBP_QUALITY[kind])
                total += size
                print(f"  {kind}-{moment}-{w}.webp  {im.width}×{im.height}  {size / 1024:.1f} Ko")
    print(f"total : {total / 1024:.1f} Ko (limite {BUDGET // 1024} Ko)")
    print(
        f"bande du bureau : de y = {STRIP_TOP} à {SIZE[1]}, "
        f"soit {(SIZE[1] - STRIP_TOP) / SIZE[1] * 100:.4f} % de la hauteur"
    )

    if args.preview:
        # Contrôle : la bande seule sur un fond magenta (ce qui est transparent doit l'être).
        args.preview.mkdir(parents=True, exist_ok=True)
        for moment, (_img, strip) in previews.items():
            sheet = Image.new("RGBA", (SIZE[0], strip.height), (255, 0, 255, 255))
            sheet.alpha_composite(strip)
            sheet.convert("RGB").save(args.preview / f"bande-{moment}.png")

    if total > BUDGET:
        print("ERREUR : les images dépassent le budget", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
