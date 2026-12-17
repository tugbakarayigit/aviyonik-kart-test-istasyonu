#!/usr/bin/env bash
# Ekran kaydını README için GIF'e (ve küçük bir MP4'e) çevirir.
# Kullanım: bash kurulum/gif_yap.sh <kayit.webm> [hızlandırma]     (varsayılan hızlandırma: 2)
# Gerekli: sudo apt install ffmpeg
set -e
GIRDI="$1"
HIZ="${2:-2}"
if [ -z "$GIRDI" ]; then
    GIRDI="$(ls -t ~/Videolar/*/*.webm ~/Videos/*/*.webm ~/Videolar/*.webm ~/Videos/*.webm 2>/dev/null | head -1)"
    echo "Son ekran kaydı kullanılıyor: $GIRDI"
fi
[ -f "$GIRDI" ] || { echo "Kayıt bulunamadı. Kullanım: bash kurulum/gif_yap.sh <kayit.webm>"; exit 1; }
CIKTI="$(cd "$(dirname "$0")/.." && pwd)/gorseller"

# GIF: hızlandır, 10 kare/s, 960 piksel genişlik, renk paleti çıkarıp kaliteli dönüştür
ffmpeg -loglevel error -y -i "$GIRDI" -vf \
  "setpts=PTS/$HIZ,fps=10,scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" \
  "$CIKTI/demo.gif"
# MP4: GitHub'da ve LinkedIn'de paylaşmak için
ffmpeg -loglevel error -y -i "$GIRDI" -vf "setpts=PTS/$HIZ,scale=1280:-2" -an \
  -c:v libx264 -pix_fmt yuv420p -crf 28 -movflags +faststart "$CIKTI/demo.mp4"

for f in demo.gif demo.mp4; do
  echo "$f: $(du -h "$CIKTI/$f" | cut -f1)"
done
echo "GIF 10 MB'tan büyükse daha fazla hızlandırın: bash kurulum/gif_yap.sh \"$GIRDI\" 3"
