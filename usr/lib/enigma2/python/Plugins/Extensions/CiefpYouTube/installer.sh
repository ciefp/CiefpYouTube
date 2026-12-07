#!/bin/bash
PLUGIN_DIR="/usr/lib/enigma2/python/Plugins/Extensions/CiefpYouTube"
TEMP_DIR="/tmp/ciefpyoutube_update"
ZIP_URL="https://github.com/ciefp/CiefpYoutube/archive/refs/heads/main.zip"

echo "[UPDATE] Starting..."

rm -rf "$TEMP_DIR"
mkdir -p "$TEMP_DIR"
cd "$TEMP_DIR" || exit 1

wget -q --no-check-certificate -O update.zip "$ZIP_URL" || exit 1
unzip -q update.zip || exit 1

SRC_DIR=$(find . -maxdepth 1 -type d -name "CiefpYoutube-*" | head -1)
[ -z "$SRC_DIR" ] && echo "Source not found" && exit 1

# Sačuvaj korisničke podatke
for f in user_channels.json live_channels.json settings.json; do
    [ -f "$PLUGIN_DIR/$f" ] && cp "$PLUGIN_DIR/$f" "$TEMP_DIR/$f.bak"
done

# Kopiraj novo
cp -rf "$SRC_DIR"/* "$PLUGIN_DIR"/ 2>/dev/null

# Vrati korisničke podatke
for f in user_channels.json live_channels.json settings.json; do
    [ -f "$TEMP_DIR/$f.bak" ] && cp "$TEMP_DIR/$f.bak" "$PLUGIN_DIR/$f"
done

rm -rf "$TEMP_DIR"
echo "[UPDATE] Done."
exit 0