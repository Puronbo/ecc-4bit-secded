#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
ECC="${ECC:-./ecc}"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

dd if=/dev/urandom of="$tmp/input.bin" bs=1024 count=1024 2>/dev/null
"$ECC" encode "$tmp/input.bin" "$tmp/encoded.bin"
"$ECC" decode "$tmp/encoded.bin" "$tmp/decoded.bin" 2>"$tmp/decode.log"
cmp "$tmp/input.bin" "$tmp/decoded.bin"
grep -q "1048576 bytes, 0 corrected bits" "$tmp/decode.log"

"$ECC" flip "$tmp/encoded.bin" "$tmp/broken.bin" 17 5
"$ECC" decode "$tmp/broken.bin" "$tmp/restored.bin" 2>"$tmp/restore.log"
cmp "$tmp/input.bin" "$tmp/restored.bin"
grep -q "1 corrected bit" "$tmp/restore.log"

"$ECC" flip "$tmp/broken.bin" "$tmp/two.bin" 17 6
if "$ECC" decode "$tmp/two.bin" "$tmp/fail.bin" 2>"$tmp/fail.log"; then
    echo "double-bit decode should fail" >&2
    exit 1
fi
test ! -e "$tmp/fail.bin"
grep -q "uncorrectable" "$tmp/fail.log"

printf 'pipe test' | "$ECC" encode - - | "$ECC" decode - - > "$tmp/pipe.bin" 2>/dev/null
printf 'pipe test' > "$tmp/pipe.want"
cmp "$tmp/pipe.want" "$tmp/pipe.bin"

echo "PASS: command-line tool"
