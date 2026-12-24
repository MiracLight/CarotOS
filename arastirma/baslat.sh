#!/bin/bash
# Canli oturumda:  bash baslat.sh hazirla | dene H07 | otomatik | temiz | analiz | geri-al
# Kod bu klasordeki kod/ altinda, sonuclar sonuclar/ altinda tutulur (diskte kalir).
K="$(cd "$(dirname "$0")" && pwd)"
[ -w "$K/sonuclar" ] || sudo chown -R "$(id -u):$(id -g)" "$K"
export TABAN="$K/kod" SONUC="$K/sonuclar" CALISMA=/tmp/deney-calisma PYTHONDONTWRITEBYTECODE=1
cd "$K/kod" && exec python3 arastirma/deney.py "$@"
