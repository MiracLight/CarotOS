#!/bin/bash
# lb build'den ONCE calistirilir (derleme klonunda):  bash tools/iso/paketle.sh
# CarotOS uygulamalarini .deb yapip imaja koyar; 9999-carotos-uygulama-paketleri kancasi bunlari kurar.
# Boylece imajdaki uygulamalar dpkg'nin sahip oldugu paketlerdir ve apt ile guncellenir.
set -euo pipefail
KOK="$(cd "$(dirname "$0")/../.." && pwd)"
D="$KOK/config/includes.chroot/var/cache/carotos-paket"
rm -rf "$D"
mkdir -p "$D"
for p in $(awk '!/^#/ && NF {print $1}' "$KOK/tools/apt/surumler"); do
    bash "$KOK/tools/apt/paket-yap.sh" "$p" "$D" >/dev/null
done
for f in "$D"/*.deb; do
    printf '%s %s\n' "$(dpkg-deb -f "$f" Package)" "$(dpkg-deb -f "$f" Version)"
done > "$D/liste.txt"
echo "Imaja hazir: $(wc -l < "$D/liste.txt") uygulama paketi. Simdi: lb build"
