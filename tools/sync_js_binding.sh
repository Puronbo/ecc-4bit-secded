#!/bin/sh
# Keep the copied ecc.js files identical to bindings/js/ecc.js.
set -e
SRC=bindings/js/ecc.js
CHECK=0
if [ "$1" = "--check" ]; then CHECK=1; fi
for DST in site/ecc.js extensions/browser/ecc.js; do
  if [ "$CHECK" = "1" ]; then
    if ! cmp -s "$SRC" "$DST"; then echo "OUT OF SYNC: $DST"; exit 1; fi
  else
    cp "$SRC" "$DST"
  fi
done
if [ "$CHECK" = "1" ]; then echo OK; fi
