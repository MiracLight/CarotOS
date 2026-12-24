#!/bin/bash
# Deney kitini uretir (WSL/Linux): klasor, .tar.gz ve VirtualBox'a takilabilecek ext4 disk imaji.
#   bash arastirma/kit_hazirla.sh <cikti-dizini>
set -euo pipefail
AD="$(cd "$(dirname "$0")/.." && pwd)"; C="$1"; K="$C/deney_kiti"
rm -rf "$K"; mkdir -p "$K/kod/tests_eski" "$K/sonuclar"
(cd "$AD" && git archive HEAD config arastirma) | tar xf - -C "$K/kod"
(cd "$AD" && git archive 1f9e979 tests) | tar xf - -C "$K/kod/tests_eski" --strip-components=1
find "$K" -type f \( -name '*.py' -o -name '*.sh' -o -name '*.json' \) -exec sed -i 's/\r$//' {} +
cp "$K/kod/arastirma/baslat.sh" "$K/"; cp "$K/kod/arastirma/OGRENCI.md" "$K/" 2>/dev/null || true
cp "$K/kod/arastirma/OGRETMEN.md" "$K/" 2>/dev/null || true
(cd "$C" && tar czf deney_kiti.tar.gz deney_kiti)
B=$(( $(du -sm "$K" | cut -f1) * 2 + 64 ))
rm -f "$C/deney_kiti.img"; /sbin/mke2fs -q -t ext4 -L DENEYKITI -d "$K" "$C/deney_kiti.img" "${B}M"
echo "kit hazir: $C/deney_kiti.tar.gz ve deney_kiti.img (${B} MB)"
