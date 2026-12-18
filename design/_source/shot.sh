# usage: shot.sh <repo> <slug> <width> <height> <outname> [dossier de travail]
# Dossier de travail (fichiers temporaires, profil Chrome) : 6e argument, sinon $TMPDIR/platicame-shot, sinon /tmp/platicame-shot.
# Chrome : variable CHROME, sinon l'emplacement Windows habituel.
# La page est chargée dans un iframe de la largeur exacte (Chrome sans interface impose une largeur de fenêtre minimale).
REPO="$1"; SLUG="$2"; W="$3"; H="$4"; OUT="$5"
SP="${6:-${TMPDIR:-/tmp}/platicame-shot}"
CHROME="${CHROME:-/c/Program Files/Google/Chrome/Application/chrome.exe}"
mkdir -p "$REPO/design/captures" "$SP/wrap"
SRC="file:///$(cygpath -m "$REPO/design/maquettes/$SLUG.html")"
printf '<!doctype html><html><body style="margin:0;background:#fff"><iframe src="%s" style="border:0;display:block;width:%spx;height:%spx"></iframe></body></html>' "$SRC" "$W" "$H" > "$SP/wrap/$OUT.html"
WW=$W; [ "$W" -lt 600 ] && WW=600
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --allow-file-access-from-files --user-data-dir="$(cygpath -w $SP/chrome-prof)" \
  --window-size="$WW,$H" --screenshot="$(cygpath -w "$SP/wrap/$OUT.png")" "file:///$(cygpath -m "$SP/wrap/$OUT.html")" 2>/dev/null
python -c "
import sys
from PIL import Image
im=Image.open(sys.argv[1]); im.crop((0,0,int(sys.argv[3]),int(sys.argv[4]))).save(sys.argv[2])
" "$(cygpath -w "$SP/wrap/$OUT.png")" "$(cygpath -w "$REPO/design/captures/$OUT.png")" "$W" "$H" && echo "ok $OUT"
