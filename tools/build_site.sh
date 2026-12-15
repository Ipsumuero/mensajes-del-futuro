#!/bin/sh
# Builds the static site into _site/ (used by Cloudflare Pages and GitHub Pages).
# Cloudflare Pages: build command "sh tools/build_site.sh", output directory "_site".
set -eu
OUT="${OUT:-_site}"
rm -rf "$OUT"
mkdir -p "$OUT/tools"
cp -R site/. "$OUT/"
cp PROTOCOL.md PROTOCOLO.md QUESTIONS.md llms.txt LICENSE "$OUT/"
cp tools/rt1.py "$OUT/tools/rt1.py"
if [ -f status.json ]; then cp status.json "$OUT/status.json"; fi
if [ -f ledger/messages.jsonl ]; then cp ledger/messages.jsonl "$OUT/ledger.jsonl"; else : > "$OUT/ledger.jsonl"; fi
if [ -f PROTOCOL.md.ots ]; then cp PROTOCOL.md.ots "$OUT/"; fi
if [ -d uptime ]; then cp -R uptime "$OUT/uptime"; fi
if [ -d reflexiones ]; then cp -R reflexiones "$OUT/reflexiones"; fi
echo "site built in $OUT/"
