#!/bin/sh
# SDS-07 IT Servis Masası - macOS / Linux için başlatma
# macOS: Finder'da çift tıklayın. Linux: terminalde  sh baslat.command
cd "$(dirname "$0")" || exit 1

if [ ! -x ".venv/bin/python" ]; then
  if ! command -v python3 >/dev/null 2>&1 || \
     ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
    echo "Python 3.11 veya daha yenisi bulunamadı: https://www.python.org/downloads/"
    exit 1
  fi
  echo "İlk kurulum yapılıyor (internet gerekir, 1-2 dakika sürebilir)..."
  python3 -m venv .venv && .venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt \
    || { echo "Kurulum başarısız oldu."; exit 1; }
fi

[ -f servicedesk.db ] || .venv/bin/python -m scripts.seed --reset

echo "Uygulama çalışıyor: http://localhost:8000  (durdurmak için Ctrl+C)"
( sleep 2; open http://localhost:8000 2>/dev/null || xdg-open http://localhost:8000 2>/dev/null ) &
exec .venv/bin/python -m uvicorn app.main:app --port 8000
