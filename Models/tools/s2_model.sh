#!/usr/bin/env bash
# Полный конвейер модели сцены 2: сборка + запекание AO, текстуры всех атласов, материалы и экспорт.
#   bash tools/s2_model.sh suit_fp s2_suit_fp.py        bash tools/s2_model.sh mayak_relay s2_relay.py
cd "$(dirname "$0")/.."
ID="$1"; SCRIPT="$2"
rm -f export/$ID/tris_*.npz export/$ID/_ao_*.png
BG_TAIL=14 bash tools/bg.sh "fresh(); run('$SCRIPT'); run('d_bake.py', BAKE_ID='$ID')" || exit 1
for AT in $(python -c "import json;print(' '.join(json.load(open('export/$ID/layout.json',encoding='utf-8'))['atlases']))"); do
  python tools/d_tex.py $ID $AT 2>&1 | tail -1 || exit 1
done
BG_TAIL=6 bash tools/bg.sh "load('$ID.blend'); os.environ['D_ID']='$ID'; run('d_final.py')"
echo S2_MODEL_DONE $ID
