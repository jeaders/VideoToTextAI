#!/bin/bash
set -e

echo "Building for Netlify..."

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

mkdir -p public/static/css
mkdir -p public/static/js

cp static/css/* public/static/css/
cp static/js/* public/static/js/

echo "Build complete! Output in public/"
