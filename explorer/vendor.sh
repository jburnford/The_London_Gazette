#!/usr/bin/env bash
# Download the pinned front-end libraries and world outline into docs/vendor/ (run from anywhere).
set -euo pipefail
cd "$(dirname "$0")/../docs"
mkdir -p vendor
cd vendor
CDN=https://cdn.jsdelivr.net/npm
curl -fsSL -o d3.min.js "$CDN/d3@7.9.0/dist/d3.min.js"
curl -fsSL -o d3.LICENSE "$CDN/d3@7.9.0/LICENSE"
curl -fsSL -o topojson-client.min.js "$CDN/topojson-client@3.1.0/dist/topojson-client.min.js"
curl -fsSL -o topojson-client.LICENSE "$CDN/topojson-client@3.1.0/LICENSE"
curl -fsSL -o land-110m.json "$CDN/world-atlas@2.0.2/land-110m.json"
curl -fsSL -o world-atlas.LICENSE "$CDN/world-atlas@2.0.2/LICENSE"
head -c 60 d3.min.js; echo
