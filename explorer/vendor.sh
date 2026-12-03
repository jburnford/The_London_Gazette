#!/usr/bin/env bash
# Download the pinned front-end libraries and world outline into docs/vendor/ (run from anywhere),
# then verify them against explorer/vendor.sha256.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cd "$here/../docs"
mkdir -p vendor
cd vendor
CDN=https://cdn.jsdelivr.net/npm
fetch() { # fetch <file> <url>: download to a temporary file, move it into place on success
  curl -fsSL --retry 3 --connect-timeout 15 -o "$1.tmp" "$2"
  mv "$1.tmp" "$1"
}
fetch d3.min.js "$CDN/d3@7.9.0/dist/d3.min.js"
fetch d3.LICENSE "$CDN/d3@7.9.0/LICENSE"
fetch topojson-client.min.js "$CDN/topojson-client@3.1.0/dist/topojson-client.min.js"
fetch topojson-client.LICENSE "$CDN/topojson-client@3.1.0/LICENSE"
fetch land-110m.json "$CDN/world-atlas@2.0.2/land-110m.json"
fetch world-atlas.LICENSE "$CDN/world-atlas@2.0.2/LICENSE"
head -c 60 d3.min.js; echo
sha256sum -c "$here/vendor.sha256"
