#!/usr/bin/env bash
# Gera PNG e SVG do C4 a partir dos .mmd (Mermaid). Requer node e Chromium/Chrome instalados.
set -euo pipefail
cd "$(dirname "$0")"
CHROME="${CHROME:-$(command -v chromium || command -v google-chrome)}"
CFG="$(mktemp)"; printf '{"executablePath": "%s"}\n' "$CHROME" > "$CFG"
for f in c4_*.mmd; do
  for ext in png svg; do
    saida=$(PUPPETEER_SKIP_DOWNLOAD=1 npx -y @mermaid-js/mermaid-cli@11.4.2 -p "$CFG" \
      -i "$f" -o "${f%.mmd}.$ext" -s 2 -b white 2>&1)
    if grep -q "Error" <<<"$saida"; then echo "$saida" >&2; exit 1; fi   # o mmdc não falha sozinho
  done
done
rm -f "$CFG"; echo "ok"
