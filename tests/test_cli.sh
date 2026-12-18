#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
ECC="${ECC:-./ecc}"
test "$("$ECC" --version)" = "ecc 1.4.0"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

dd if=/dev/urandom of="$tmp/input.bin" bs=1024 count=1024 2>/dev/null
"$ECC" encode "$tmp/input.bin" "$tmp/encoded.bin"
"$ECC" decode "$tmp/encoded.bin" "$tmp/decoded.bin" 2>"$tmp/decode.log"
cmp "$tmp/input.bin" "$tmp/decoded.bin"
grep -q "1048576 bytes, 0 corrected bits" "$tmp/decode.log"

"$ECC" check "$tmp/encoded.bin" 2>"$tmp/check.log"
grep -q "check: 1048576 bytes, 0 corrected bits" "$tmp/check.log"

"$ECC" flip "$tmp/encoded.bin" "$tmp/broken.bin" 17 5
"$ECC" decode "$tmp/broken.bin" "$tmp/restored.bin" 2>"$tmp/restore.log"
cmp "$tmp/input.bin" "$tmp/restored.bin"
grep -q "1 corrected bit (byte 8 high position 6)" "$tmp/restore.log"

"$ECC" check "$tmp/broken.bin" 2>"$tmp/checkbroken.log"
grep -q "check: 1048576 bytes, 1 corrected bit (byte 8 high position 6)" \
    "$tmp/checkbroken.log"

"$ECC" flip "$tmp/broken.bin" "$tmp/two.bin" 17 6
if "$ECC" decode "$tmp/two.bin" "$tmp/fail.bin" 2>"$tmp/fail.log"; then
    echo "double-bit decode should fail" >&2
    exit 1
fi
test ! -e "$tmp/fail.bin"
grep -q "uncorrectable" "$tmp/fail.log"

if "$ECC" check "$tmp/two.bin" 2>"$tmp/checkfail.log"; then
    echo "double-bit check should fail" >&2
    exit 1
fi
grep -q "check: uncorrectable error at output byte 8" "$tmp/checkfail.log"

printf 'pipe test' | "$ECC" encode - - | "$ECC" decode - - > "$tmp/pipe.bin" 2>/dev/null
printf 'pipe test' > "$tmp/pipe.want"
cmp "$tmp/pipe.want" "$tmp/pipe.bin"

# A size that crosses the 64 KiB chunk boundary.
dd if=/dev/urandom of="$tmp/chunk.bin" bs=1000 count=70 2>/dev/null
"$ECC" encode "$tmp/chunk.bin" "$tmp/chunk.ecc"
"$ECC" decode "$tmp/chunk.ecc" "$tmp/chunk.out" 2>/dev/null
cmp "$tmp/chunk.bin" "$tmp/chunk.out"
"$ECC" encode64 "$tmp/chunk.bin" "$tmp/chunk.e64"
"$ECC" decode64 "$tmp/chunk.e64" "$tmp/chunk.out64" 2>/dev/null
cmp "$tmp/chunk.bin" "$tmp/chunk.out64"
"$ECC" encode64raw "$tmp/chunk.bin" "$tmp/chunk.raw"
"$ECC" decode64raw "$tmp/chunk.raw" "$tmp/chunk.outraw" 2>/dev/null
cmp "$tmp/chunk.bin" "$tmp/chunk.outraw"

# 64-bit mode
"$ECC" encode64 "$tmp/input.bin" "$tmp/encoded64.bin"
size="$(wc -c < "$tmp/encoded64.bin" | tr -d ' ')"
want=$(( (1048576 / 8 + 1) * 9 ))
test "$size" -eq "$want"

"$ECC" decode64 "$tmp/encoded64.bin" "$tmp/decoded64.bin" 2>"$tmp/decode64.log"
cmp "$tmp/input.bin" "$tmp/decoded64.bin"
grep -q "1048576 bytes, 0 corrected bits" "$tmp/decode64.log"

"$ECC" check64 "$tmp/encoded64.bin" 2>"$tmp/check64.log"
grep -q "check64: 1048576 bytes, 0 corrected bits" "$tmp/check64.log"

"$ECC" flip "$tmp/encoded64.bin" "$tmp/broken64.bin" 0 0
"$ECC" decode64 "$tmp/broken64.bin" "$tmp/restored64.bin" 2>"$tmp/restore64.log"
cmp "$tmp/input.bin" "$tmp/restored64.bin"
grep -q "1 corrected bit (block 0 position 1)" "$tmp/restore64.log"

"$ECC" check64 "$tmp/broken64.bin" 2>"$tmp/checkbroken64.log"
grep -q "check64: 1048576 bytes, 1 corrected bit (block 0 position 1)" \
    "$tmp/checkbroken64.log"

"$ECC" flip "$tmp/broken64.bin" "$tmp/two64.bin" 0 1
if "$ECC" decode64 "$tmp/two64.bin" "$tmp/fail64.bin" 2>"$tmp/fail64.log"; then
    echo "64-bit double-bit decode should fail" >&2
    exit 1
fi
test ! -e "$tmp/fail64.bin"
grep -q "uncorrectable error at output byte 0" "$tmp/fail64.log"

if "$ECC" check64 "$tmp/two64.bin" 2>"$tmp/checkfail64.log"; then
    echo "64-bit double-bit check should fail" >&2
    exit 1
fi
grep -q "check64: uncorrectable error at output byte 0" \
    "$tmp/checkfail64.log"

# A safe place to flip a bit in the length word.
trailer_start=$((want - 9))
"$ECC" flip "$tmp/encoded64.bin" "$tmp/badlen64.bin" "$trailer_start" 0
"$ECC" decode64 "$tmp/badlen64.bin" "$tmp/fixedlen64.bin" 2>"$tmp/fixlen64.log"
cmp "$tmp/input.bin" "$tmp/fixedlen64.bin"
grep -q "1 corrected bit (length word position 1)" "$tmp/fixlen64.log"

"$ECC" check64 "$tmp/badlen64.bin" 2>"$tmp/checklen64.log"
grep -q "check64: 1048576 bytes, 1 corrected bit (length word position 1)" \
    "$tmp/checklen64.log"

"$ECC" flip "$tmp/badlen64.bin" "$tmp/twolen64.bin" "$trailer_start" 1
if "$ECC" decode64 "$tmp/twolen64.bin" "$tmp/faillen64.bin" 2>"$tmp/faillen64.log"; then
    echo "64-bit length-word error should fail" >&2
    exit 1
fi
test ! -e "$tmp/faillen64.bin"
grep -q "uncorrectable error in length word" "$tmp/faillen64.log"

if "$ECC" check64 "$tmp/twolen64.bin" 2>"$tmp/checklenfail64.log"; then
    echo "64-bit length-word check should fail" >&2
    exit 1
fi
grep -q "check64: uncorrectable error in length word" \
    "$tmp/checklenfail64.log"

dd if="$tmp/encoded64.bin" of="$tmp/short64.bin" bs=1 count=10 2>/dev/null
if "$ECC" decode64 "$tmp/short64.bin" "$tmp/failfmt64.bin" 2>"$tmp/failfmt64.log"; then
    echo "truncated 64-bit stream should fail" >&2
    exit 1
fi
test ! -e "$tmp/failfmt64.bin"
grep -q "invalid 64-bit encoded stream" "$tmp/failfmt64.log"

if "$ECC" check64 "$tmp/short64.bin" 2>"$tmp/checkfmt64.log"; then
    echo "truncated 64-bit check should fail" >&2
    exit 1
fi
grep -q "check64: invalid 64-bit encoded stream" "$tmp/checkfmt64.log"

printf 'pipe test 64' | "$ECC" encode64 - - | "$ECC" decode64 - - > "$tmp/pipe64.bin" 2>/dev/null
printf 'pipe test 64' > "$tmp/pipe64.want"
cmp "$tmp/pipe64.want" "$tmp/pipe64.bin"

: > "$tmp/empty.bin"
"$ECC" encode64 "$tmp/empty.bin" "$tmp/empty64.bin"
test "$(wc -c < "$tmp/empty64.bin" | tr -d ' ')" -eq 9
"$ECC" decode64 "$tmp/empty64.bin" "$tmp/empty64.out" 2>/dev/null
cmp "$tmp/empty.bin" "$tmp/empty64.out"

# repair (4-bit)
"$ECC" repair "$tmp/broken.bin" "$tmp/repaired4.bin" 2>"$tmp/repair4.log"
cmp "$tmp/encoded.bin" "$tmp/repaired4.bin"
grep -q "repair: 2097152 bytes, 1 corrected bit (byte 8 high position 6)" \
    "$tmp/repair4.log"
"$ECC" decode "$tmp/repaired4.bin" "$tmp/repaired4.out" 2>/dev/null
cmp "$tmp/input.bin" "$tmp/repaired4.out"

cp "$tmp/broken.bin" "$tmp/inplace4.bin"
"$ECC" repair "$tmp/inplace4.bin" "$tmp/inplace4.bin" 2>/dev/null
cmp "$tmp/encoded.bin" "$tmp/inplace4.bin"

"$ECC" repair "$tmp/encoded.bin" "$tmp/clean4.bin" 2>"$tmp/repairclean4.log"
cmp "$tmp/encoded.bin" "$tmp/clean4.bin"
grep -q "repair: 2097152 bytes, 0 corrected bits" "$tmp/repairclean4.log"

if "$ECC" repair "$tmp/two.bin" "$tmp/repairfail4.bin" 2>"$tmp/repairfail4.log"; then
    echo "double-bit repair should fail" >&2
    exit 1
fi
test ! -e "$tmp/repairfail4.bin"
grep -q "repair: uncorrectable error at encoded byte 16" \
    "$tmp/repairfail4.log"

cp "$tmp/two.bin" "$tmp/inplacefail4.bin"
if "$ECC" repair "$tmp/inplacefail4.bin" "$tmp/inplacefail4.bin" \
    2>"$tmp/inplacefail4.log"; then
    echo "in-place double-bit repair should fail" >&2
    exit 1
fi
cmp "$tmp/two.bin" "$tmp/inplacefail4.bin"

dd if="$tmp/encoded.bin" of="$tmp/odd4.bin" bs=1 count=3 2>/dev/null
if "$ECC" repair "$tmp/odd4.bin" "$tmp/odd4.out" 2>"$tmp/odd4.log"; then
    echo "odd-length repair should fail" >&2
    exit 1
fi
test ! -e "$tmp/odd4.out"
grep -q "repair: input length must be even" "$tmp/odd4.log"

# repair (64-bit)
"$ECC" repair64 "$tmp/broken64.bin" "$tmp/repaired64.bin" 2>"$tmp/repair64.log"
cmp "$tmp/encoded64.bin" "$tmp/repaired64.bin"
grep -q "repair64: $want bytes, 1 corrected bit (block 0 position 1)" \
    "$tmp/repair64.log"
"$ECC" decode64 "$tmp/repaired64.bin" "$tmp/repaired64.out" 2>/dev/null
cmp "$tmp/input.bin" "$tmp/repaired64.out"

"$ECC" repair64 "$tmp/badlen64.bin" "$tmp/repairedlen64.bin" \
    2>"$tmp/repairlen64.log"
cmp "$tmp/encoded64.bin" "$tmp/repairedlen64.bin"
grep -q "repair64: $want bytes, 1 corrected bit (length word position 1)" \
    "$tmp/repairlen64.log"

cp "$tmp/broken64.bin" "$tmp/inplace64.bin"
"$ECC" repair64 "$tmp/inplace64.bin" "$tmp/inplace64.bin" 2>/dev/null
cmp "$tmp/encoded64.bin" "$tmp/inplace64.bin"

if "$ECC" repair64 "$tmp/two64.bin" "$tmp/repairfail64.bin" \
    2>"$tmp/repairfail64.log"; then
    echo "64-bit double-bit repair should fail" >&2
    exit 1
fi
test ! -e "$tmp/repairfail64.bin"
grep -q "repair64: uncorrectable error at encoded byte 0" \
    "$tmp/repairfail64.log"

if "$ECC" repair64 "$tmp/twolen64.bin" "$tmp/repairfaillen64.bin" \
    2>"$tmp/repairfaillen64.log"; then
    echo "64-bit length-word repair should fail" >&2
    exit 1
fi
test ! -e "$tmp/repairfaillen64.bin"
grep -q "repair64: uncorrectable error in length word" \
    "$tmp/repairfaillen64.log"

if "$ECC" repair64 "$tmp/short64.bin" "$tmp/repairfmt64.bin" \
    2>"$tmp/repairfmt64.log"; then
    echo "truncated 64-bit repair should fail" >&2
    exit 1
fi
test ! -e "$tmp/repairfmt64.bin"
grep -q "repair64: invalid 64-bit encoded stream" \
    "$tmp/repairfmt64.log"

# 64-bit raw stream (no length word)
"$ECC" encode64raw "$tmp/input.bin" "$tmp/raw64.bin"
want_raw=$(( 1048576 / 8 * 9 ))
test "$(wc -c < "$tmp/raw64.bin" | tr -d ' ')" -eq "$want_raw"
"$ECC" decode64raw "$tmp/raw64.bin" "$tmp/raw64.out" 2>"$tmp/decode64raw.log"
cmp "$tmp/input.bin" "$tmp/raw64.out"
grep -q "decode64raw: 1048576 bytes, 0 corrected bits" \
    "$tmp/decode64raw.log"

"$ECC" check64raw "$tmp/raw64.bin" 2>"$tmp/check64raw.log"
grep -q "check64raw: 1048576 bytes, 0 corrected bits" "$tmp/check64raw.log"

"$ECC" flip "$tmp/raw64.bin" "$tmp/rawbad64.bin" 0 0
"$ECC" decode64raw "$tmp/rawbad64.bin" "$tmp/rawfixed64.out" 2>"$tmp/rawfix64.log"
cmp "$tmp/input.bin" "$tmp/rawfixed64.out"
grep -q "1 corrected bit (block 0 position 1)" "$tmp/rawfix64.log"

"$ECC" flip "$tmp/rawbad64.bin" "$tmp/rawtwo64.bin" 0 1
if "$ECC" decode64raw "$tmp/rawtwo64.bin" "$tmp/rawfail64.out" \
    2>"$tmp/rawfail64.log"; then
    echo "64-bit raw double-bit decode should fail" >&2
    exit 1
fi
test ! -e "$tmp/rawfail64.out"
grep -q "decode64raw: uncorrectable error at output byte 0" \
    "$tmp/rawfail64.log"

if "$ECC" check64raw "$tmp/rawtwo64.bin" 2>"$tmp/rawcheckfail64.log"; then
    echo "64-bit raw double-bit check should fail" >&2
    exit 1
fi
grep -q "check64raw: uncorrectable error at output byte 0" \
    "$tmp/rawcheckfail64.log"

dd if="$tmp/raw64.bin" of="$tmp/rawshort64.bin" bs=1 count=10 2>/dev/null
if "$ECC" decode64raw "$tmp/rawshort64.bin" "$tmp/rawfmt64.out" \
    2>"$tmp/rawfmt64.log"; then
    echo "truncated raw stream should fail" >&2
    exit 1
fi
test ! -e "$tmp/rawfmt64.out"
grep -q "decode64raw: invalid 64-bit encoded stream" "$tmp/rawfmt64.log"

printf 'abcde' > "$tmp/five.bin"
"$ECC" encode64raw "$tmp/five.bin" "$tmp/five.raw"
test "$(wc -c < "$tmp/five.raw" | tr -d ' ')" -eq 9
"$ECC" decode64raw "$tmp/five.raw" "$tmp/five.out" 2>"$tmp/five.log"
test "$(wc -c < "$tmp/five.out" | tr -d ' ')" -eq 8
dd if="$tmp/five.out" of="$tmp/five.head" bs=1 count=5 2>/dev/null
cmp "$tmp/five.bin" "$tmp/five.head"
grep -q "decode64raw: 8 bytes, 0 corrected bits" "$tmp/five.log"

: > "$tmp/emptyraw.in"
"$ECC" encode64raw "$tmp/emptyraw.in" "$tmp/empty.raw"
test "$(wc -c < "$tmp/empty.raw" | tr -d ' ')" -eq 0
"$ECC" decode64raw "$tmp/empty.raw" "$tmp/empty.raw.out" 2>"$tmp/emptyraw.log"
test "$(wc -c < "$tmp/empty.raw.out" | tr -d ' ')" -eq 0
grep -q "decode64raw: 0 bytes, 0 corrected bits" "$tmp/emptyraw.log"

printf 'raw pipe' | "$ECC" encode64raw - - | "$ECC" decode64raw - - \
    > "$tmp/rawpipe.bin" 2>/dev/null
printf 'raw pipe' > "$tmp/rawpipe.want"
cmp "$tmp/rawpipe.want" "$tmp/rawpipe.bin"

# repair64raw
"$ECC" repair64raw "$tmp/rawbad64.bin" "$tmp/rawrepaired64.bin" \
    2>"$tmp/rawrepair64.log"
cmp "$tmp/raw64.bin" "$tmp/rawrepaired64.bin"
grep -q "repair64raw: $want_raw bytes, 1 corrected bit (block 0 position 1)" \
    "$tmp/rawrepair64.log"
"$ECC" decode64raw "$tmp/rawrepaired64.bin" "$tmp/rawrepaired64.out" \
    2>/dev/null
cmp "$tmp/input.bin" "$tmp/rawrepaired64.out"

cp "$tmp/rawbad64.bin" "$tmp/rawinplace64.bin"
"$ECC" repair64raw "$tmp/rawinplace64.bin" "$tmp/rawinplace64.bin" 2>/dev/null
cmp "$tmp/raw64.bin" "$tmp/rawinplace64.bin"

"$ECC" repair64raw "$tmp/raw64.bin" "$tmp/rawclean64.bin" \
    2>"$tmp/rawrepairclean64.log"
cmp "$tmp/raw64.bin" "$tmp/rawclean64.bin"
grep -q "repair64raw: $want_raw bytes, 0 corrected bits" \
    "$tmp/rawrepairclean64.log"

if "$ECC" repair64raw "$tmp/rawtwo64.bin" "$tmp/rawrepairfail64.bin" \
    2>"$tmp/rawrepairfail64.log"; then
    echo "raw double-bit repair should fail" >&2
    exit 1
fi
test ! -e "$tmp/rawrepairfail64.bin"
grep -q "repair64raw: uncorrectable error at encoded byte 0" \
    "$tmp/rawrepairfail64.log"

cp "$tmp/rawtwo64.bin" "$tmp/rawinplacefail64.bin"
if "$ECC" repair64raw "$tmp/rawinplacefail64.bin" \
    "$tmp/rawinplacefail64.bin" 2>/dev/null; then
    echo "raw in-place repair with double-bit error should fail" >&2
    exit 1
fi
cmp "$tmp/rawtwo64.bin" "$tmp/rawinplacefail64.bin"

if "$ECC" repair64raw "$tmp/rawshort64.bin" "$tmp/rawrepairfmt64.bin" \
    2>"$tmp/rawrepairfmt64.log"; then
    echo "truncated raw repair should fail" >&2
    exit 1
fi
test ! -e "$tmp/rawrepairfmt64.bin"
grep -q "repair64raw: invalid 64-bit encoded stream" \
    "$tmp/rawrepairfmt64.log"

"$ECC" repair64raw "$tmp/empty.raw" "$tmp/empty.repaired.raw" \
    2>"$tmp/emptyrepair.log"
test "$(wc -c < "$tmp/empty.repaired.raw" | tr -d ' ')" -eq 0
grep -q "repair64raw: 0 bytes, 0 corrected bits" \
    "$tmp/emptyrepair.log"

printf 'raw pipe' | "$ECC" encode64raw - - | \
    "$ECC" repair64raw - - 2>/dev/null | "$ECC" decode64raw - - \
    > "$tmp/rawrepairpipe.bin" 2>/dev/null
cmp "$tmp/rawpipe.want" "$tmp/rawrepairpipe.bin"

# ECCF file header
printf 'header test' > "$tmp/header.in"
"$ECC" encode --header "$tmp/header.in" "$tmp/header4.ecc"
test "$(wc -c < "$tmp/header4.ecc" | tr -d ' ')" -eq $(( 11 * 2 + 6 ))
dd if="$tmp/header4.ecc" bs=1 count=6 2>/dev/null | od -An -tx1 | tr -d ' \n' > "$tmp/header4.hex"
test "$(cat "$tmp/header4.hex")" = "454343460134"
"$ECC" decode64 "$tmp/header4.ecc" "$tmp/header4.out" 2>"$tmp/header4.log"
cmp "$tmp/header.in" "$tmp/header4.out"

"$ECC" encode64 --header "$tmp/header.in" "$tmp/header64.ecc"
test "$(wc -c < "$tmp/header64.ecc" | tr -d ' ')" -eq $(( ( (11 + 7) / 8 + 1 ) * 9 + 6 ))
dd if="$tmp/header64.ecc" bs=1 count=6 2>/dev/null | od -An -tx1 | tr -d ' \n' > "$tmp/header64.hex"
test "$(cat "$tmp/header64.hex")" = "454343460136"
"$ECC" decode "$tmp/header64.ecc" "$tmp/header64.out" 2>"$tmp/header64.log"
cmp "$tmp/header.in" "$tmp/header64.out"
"$ECC" check "$tmp/header64.ecc" 2>"$tmp/header64.check"
grep -q "11 bytes, 0 corrected bits" "$tmp/header64.check"

"$ECC" encode64raw --header "$tmp/header.in" "$tmp/header64raw.ecc"
dd if="$tmp/header64raw.ecc" bs=1 count=6 2>/dev/null | od -An -tx1 | tr -d ' \n' > "$tmp/header64raw.hex"
test "$(cat "$tmp/header64raw.hex")" = "454343460152"
"$ECC" decode64raw "$tmp/header64raw.ecc" "$tmp/header64raw.out" 2>/dev/null
test "$(wc -c < "$tmp/header64raw.out" | tr -d ' ')" -eq 16
dd if="$tmp/header64raw.out" of="$tmp/header64raw.head" bs=1 count=11 2>/dev/null
cmp "$tmp/header.in" "$tmp/header64raw.head"

# Repair keeps the header and corrects only payload positions.
"$ECC" flip "$tmp/header4.ecc" "$tmp/header4.bad" 6 0
"$ECC" repair64 "$tmp/header4.bad" "$tmp/header4.fixed" 2>"$tmp/header4.repair"
cmp "$tmp/header4.ecc" "$tmp/header4.fixed"
grep -q "22 bytes, 1 corrected bit (byte 0 low position 1)" "$tmp/header4.repair"

# Header detection works through stdin pipes.
printf 'pipe header' | "$ECC" encode --header - - | "$ECC" decode64 - - > "$tmp/headerpipe.out" 2>/dev/null
printf 'pipe header' > "$tmp/headerpipe.want"
cmp "$tmp/headerpipe.want" "$tmp/headerpipe.out"

# Bad header version is rejected.
cp "$tmp/header4.ecc" "$tmp/headerbad.ecc"
printf '\002' | dd of="$tmp/headerbad.ecc" bs=1 seek=4 conv=notrunc 2>/dev/null
if "$ECC" decode "$tmp/headerbad.ecc" "$tmp/headerbad.out" 2>"$tmp/headerbad.log"; then
    echo "bad header version should fail" >&2
    exit 1
fi
grep -q "bad header version" "$tmp/headerbad.log"

echo "PASS: command-line tool"
