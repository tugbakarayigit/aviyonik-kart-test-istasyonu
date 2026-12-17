#!/usr/bin/env bash
# IMU-01 Test İstasyonu'nu Ubuntu'ya masaüstü uygulaması olarak ekler.
#   - Uygulamalar menüsüne (Super tuşu ile aranabilir) bir giriş ekler
#   - Masaüstüne bir simge koyar
# Kullanım: bash kurulum/masaustu_kur.sh
set -e

PROJE="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="$PROJE/venv/bin/python3"
[ -x "$PYTHON" ] || PYTHON="$(command -v python3)"
AD="imu01-test-istasyonu.desktop"

DESKTOP_DOSYASI="$(mktemp)"
cat > "$DESKTOP_DOSYASI" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=IMU-01 Test İstasyonu
Comment=Aviyonik kart kabul testi (sanal kart ile)
Exec="$PYTHON" "$PROJE/kod/uygulama.py"
Path=$PROJE
Icon=$PROJE/gorseller/ikon.png
Terminal=false
Categories=Development;Electronics;
StartupWMClass=Imu01-istasyon
EOF

# 1) Uygulamalar menüsü
mkdir -p "$HOME/.local/share/applications"
install -m 755 "$DESKTOP_DOSYASI" "$HOME/.local/share/applications/$AD"

# 2) Masaüstü simgesi (klasör adı dile göre değişir: Masaüstü / Desktop)
MASAUSTU="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$MASAUSTU"
install -m 755 "$DESKTOP_DOSYASI" "$MASAUSTU/$AD"
# Ubuntu'nun masaüstü simgeyi "güvenilir" saysın (yoksa önce sağ tık > Başlatmaya İzin Ver gerekir)
gio set "$MASAUSTU/$AD" metadata::trusted true 2>/dev/null || true
rm -f "$DESKTOP_DOSYASI"

echo "Kuruldu:"
echo "  Menü     : $HOME/.local/share/applications/$AD"
echo "  Masaüstü : $MASAUSTU/$AD"
echo "Python   : $PYTHON"
