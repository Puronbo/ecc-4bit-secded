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

# 64-bit mode
"$ECC" encode64 "$tmp/input.bin" "$tmp/encoded64.bin"
size="$(wc -c < "$tmp/encoded64.bin" | tr -d ' ')"
want=$(( (1048576 / 8 + 1) * 9 ))
test "$size" -eq "$want"

"$ECC" decode64 "$tmp/encoded64.bin" "$tmp/decoded64.bin" 2>"$tmp/decode64.log"
cmp "$tmp/input.bin" "$tmp/decoded64.bin"
grep -q "1048576 bytes, 0 corrected bits" "$tmp/decode64.log"

"$ECC" flip "$tmp/encoded64.bin" "$tmp/broken64.bin" 0 0
"$ECC" decode64 "$tmp/broken64.bin" "$tmp/restored64.bin" 2>"$tmp/restore64.log"
cmp "$tmp/input.bin" "$tmp/restored64.bin"
grep -q "1 corrected bit" "$tmp/restore64.log"

"$ECC" flip "$tmp/broken64.bin" "$tmp/two64.bin" 0 1
if "$ECC" decode64 "$tmp/two64.bin" "$tmp/fail64.bin" 2>"$tmp/fail64.log"; then
    echo "64-bit double-bit decode should fail" >&2
    exit 1
fi
test ! -e "$tmp/fail64.bin"
grep -q "uncorrectable error at output byte 0" "$tmp/fail64.log"

# A safe place to flip a bit in the length word.
trailer_start=$((want - 9))
"$ECC" flip "$tmp/encoded64.bin" "$tmp/badlen64.bin" "$trailer_start" 0
"$ECC" decode64 "$tmp/badlen64.bin" "$tmp/fixedlen64.bin" 2>"$tmp/fixlen64.log"
cmp "$tmp/input.bin" "$tmp/fixedlen64.bin"
grep -q "1 corrected bit" "$tmp/fixlen64.log"

"$ECC" flip "$tmp/badlen64.bin" "$tmp/twolen64.bin" "$trailer_start" 1
if "$ECC" decode64 "$tmp/twolen64.bin" "$tmp/faillen64.bin" 2>"$tmp/faillen64.log"; then
    echo "64-bit length-word error should fail" >&2
    exit 1
fi
test ! -e "$tmp/faillen64.bin"
grep -q "uncorrectable error in length word" "$tmp/faillen64.log"

dd if="$tmp/encoded64.bin" of="$tmp/short64.bin" bs=1 count=10 2>/dev/null
if "$ECC" decode64 "$tmp/short64.bin" "$tmp/failfmt64.bin" 2>"$tmp/failfmt64.log"; then
    echo "truncated 64-bit stream should fail" >&2
    exit 1
fi
test ! -e "$tmp/failfmt64.bin"
grep -q "invalid 64-bit encoded stream" "$tmp/failfmt64.log"

printf 'pipe test 64' | "$ECC" encode64 - - | "$ECC" decode64 - - > "$tmp/pipe64.bin" 2>/dev/null
printf 'pipe test 64' > "$tmp/pipe64.want"
cmp "$tmp/pipe64.want" "$tmp/pipe64.bin"

: > "$tmp/empty.bin"
"$ECC" encode64 "$tmp/empty.bin" "$tmp/empty64.bin"
test "$(wc -c < "$tmp/empty64.bin" | tr -d ' ')" -eq 9
"$ECC" decode64 "$tmp/empty64.bin" "$tmp/empty64.out" 2>/dev/null
cmp "$tmp/empty.bin" "$tmp/empty64.out"

echo "PASS: command-line tool"
