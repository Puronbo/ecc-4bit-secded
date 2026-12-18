#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
ECC="${ECC:-./ecc}"
test "$("$ECC" --version)" = "ecc 1.5.0"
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
test ! -e "$tmp/rawfil64.out"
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
cmp "$tmp/input.bin" "$tmp/rawrrepaired64.out"

cr "$tmp/rawbad64.bin" "$tmp/rawinplace64.bin"
"$ECC" repair64raw "$tmp/rawbž‘…”ØÐ¹‰¥¸ˆ€ˆ‘ÑµÀ½É…Ý¥¹Á±…”ØÐ¹‰¥¸ˆ€Èø½‘•Ø½¹Õ±°)µÀ€ˆ‘ÑµÀ½É…ÜØÐ¹‰¥¸ˆ€ˆ‘ÑµÀ½É…Ý¥¹Á±…”ØÐ¹‰¥¸ˆ(((ˆ‘ˆÉ•Á…¥ÈØÑÉ…Ü€ˆ‘ÑµÀ½É…ÜØÐ¹‰¥¸ˆ€ˆ‘ÑµÀ½É…Ý±•…¸ØÐ¹‰¥¸ˆp(€€€€Èøˆ‘ÑµÀ½É…ÝÉÉ•Á…¥É±•…¸ØÐ¹±½œˆ)µÀ€ˆ‘ÑµÀ½É…ÜØÐ¹‰¥¸ˆ€ˆ‘ÑµÀ½É…Ý±•…¸ØÐ¹‰¥¸ˆ)É•À€µÄ€‰É•Á…¥ÈØÑÉ…Üè€‘Ý…¹Ñ}É…Ü‰åÑ•Ì°€À½ÉÉ•Ñ•‰¥ÑÌˆp(€€€€ˆ‘ÑµÀ½É…ÝÉÉ•Á…¥É±•…¸ØÐ¹±½œˆ(()¥˜€ˆ‘ˆÉ•Á…¥ÈØÑÉ…Ü€ˆ‘ÑµÀ½É…ÝÑÝ¼ØÐ¹‰¥¸ˆ€ˆ‘ÑµÀ½É…ÝÉ•Á…¥É™…¥°ØÐ¹‰¥¸ˆp(€€€€Èøˆ‘ÑµÀ½É…ÝÉÉ•Á…¥É™…¥°ØÐ¹±½œˆìÑ¡•¸(€€€•¡¼€‰É…Ü‘½Õ‰±”µ‰¥ÐÉ•Á…¥ÈÍ¡½Õ±™…¥°ˆ€ø˜È(€€€•á¥Ð€Ä)™¤)Ñ•ÍÐ€„€µ”€ˆ‘ÑµÀ½É…ÝÉ•Á…¥É™…¥°ØÐ¹‰¥¸ˆ)É•À€µÄ€‰É•Á…¥ÈØÑÉ…ÜèÕ¹½ÉÉ•Ñ…‰±”•ÉÉ½È…Ð•¹½‘•‰åÑ”€Àˆp(€€€€ˆ‘ÑµÀ½É…ÝÉÉ•Á…¥É™…¥°ØÐ¹±½œˆ()À€ˆ‘ÑµÀ½É…ÝÑÝ¼ØÐ¹‰¥¸ˆ€ˆ‘ÑµÀ½É…Ý¥¹Á±…•™…¥°ØÐ¹‰¥¸ˆ)¥˜€ˆ‘ˆÉ•Á…¥ÈØÑÉ…Ü€ˆ‘ÑµÀ½É…ÝŠzF6ScBæ&–â"À¢"GF×÷&v–çÆ6Vf–ÃcBæ&–â"#âöFWböçVÆÃ²F†Và¢V6†ò'&r–â×Æ6R&W—"v—F‚F÷V&ÆRÖ&—BW'&÷"6†÷VÆBf–Â"âc ¢W†—B¦f§FW7BÖR"GF×÷&v–çÆ6Vf–ÃcBæ&–â ¦w&W×'&w'&W—&f–ÃcBæÆör""GF×÷&v–çÆ6Vf–ÃcBæ&–â   ¦–b"DT42"&W—#cG&r"GF×÷&w6†÷'CcBæ&–â""GF×÷&w'&W—&f×CcBæ&–â"À¢#â"GF×÷&w&W—&f×CcBæÆör#²F†Và¢V6†ò'G'Væ6FVB&r&W—"6†÷VÆBf–Â"âc ¢W†—B¦f§FW7BÖR"GF×÷&w&W—&f×CcBæ&–â ¦w&W×'&W—#cG&s¢–çfÆ–BcBÖ&—BVæ6öFVB7G&VÒ"À¢"GF×÷&w&W—&f×CcBæÆör   ¢"DT42"&W—#cG&r"GF×öV×G’ç&r""GF×öV×G’ç&W—&VBç&r"À¢#â"GF×öV×G—&W—"æÆör §FW7B"B‡v2Ö2Â"GF×öV×G’ç&W—&VBç&r"ÂG"ÖBrr’"ÖW  ¦w&W×'&W—#cG&s¢'—FW2Â6÷'&V7FVB&—G2"À¢"GF×öV×G—&W—"æÆör  §&–çFbw&r—RrÂ"DT42"Væ6öFScG&rÒÒÂÀ¢"DT42"&W—#cG&rÒÒ#âöFWböçVÆÂÂ"DT42"FV6öFScG&rÒÒÀ¢â"GF×÷&w'&W—'—Ræ&–â"#âöFWböçVÆÀ¦6×"GF×÷&w&—RçvçB""GF×÷&w'&W—'—Ræ&–â   ¢2T44bf–ÆR†VFW §&–çFbv†VFW"FW7Brâ"GF×ö†VFW"æ–â ¢"DT42"Væ6öFRÒÖ†VFW""GF×ö†VFW"æ–â""GF×ö†VFW#BæV62 §FW7B"B‡v2Ö2Â"GF×ö†VFW#BæV62"ÂG"ÖBrr’"ÖWB‚‚¢"²b’¦FB–cÒ"GF×ö†VFW#BæV62"'3Ó6÷VçCÓb#âöFWböçVÆÂÂöBÔâ×GƒÂG"ÖBrÆârâ"GF×ö†VFW#Bæ†W‚ §FW7B"B†6B"GF×ö†VFW#Bæ†W‚"’"Ò#CSC3C3Cc3B ¢"DT42"FV6öFScB"GF×ö†VFW#BæV62""GF×ö†VFW#Bæ÷WB"#â"GF×ö†VFW#BæÆör ¦6×"GF×ö†VFW"æ–â""GF×ö†VFW#Bæ÷WB  ¢"DT42"Væ6öFScBÒÖ†VFW""GF×ö†VFW"æ–â""GF×ö†VFW#cBæV62 §FW7B"B‡v2Ö2Â"GF×ö†VFW#cBæV62"ÂG"ÖBrr’"ÖWB‚‚‚‚²r’ò‚²’¢’²b’¦FB–cÒ"GF×ö†VFW#cBæV62"'3Ó6÷VçCÓb#âöFWböçVÆÂÂöBÔâ×GƒÂG"ÖBrÆârâ"GF×ö†VFW#cBæ†W‚ §FW7B"B†6B"GF×ö†VFW#cBæ†W‚"’"Ò#CSC3C3Cc3b ¢"DT42"FV6öFR"GF×ö†VFW#cBæV62""GF×ö†VFW#cBæ÷WB"#â"GF×ö†VFW#cBæÆör ¦6×"GF×ö†VFW"æ–â""GF×ö†VFW#cBæ÷WB ¢"DT42"6†V6²"GF×ö†VFW#cBæV62"#â"GF×ö†VFW#cBæ6†V6² ¦w&W×#'—FW2Â6÷'&V7FVB&—G2""GF×ö†VFW#cBæ6†V6²  ¢"DT42"Væ6öFScG&rÒÖ†VFW""GF×ö†VFW"æ–â""GF×ö†VFW#cG&ræV62 ¦FB–cÒ"GF×ö†VFW#cG&ræV62"'3Ó6÷VçCÓb#âöFWböçVÆÂÂöBÔâ×GƒÂG"ÖBrÆârâ"GF×ö†VFW#cG&ræ†W‚ §FW7B"B†6B"GF×ö†VFW#cG&ræ†W‚"’"Ò#CSC3C3CcS" ¢"DT42"FV6öFScG&r"GF×ö†VFW#cG&ræV62""GF×ö†VFW#cG&ræ÷WB"#âöFWböçVÆÀ§FW7B"B‡v2Ö2Â"GF×ö†VFW#cG&ræ÷WB"ÂG"ÖBrr’"ÖW`¦FB–cÒ"GF×ö†VFW#cG&ræ÷WB"öcÒ"GF×ö†VFW#cG&ræ†VB"'3Ó6÷VçCÓ#âöFWböçVÆÀ¦6×"GF×ö†VFW"æ–â""GF×ö†VFW#cG&ræ†VB  ¢2&W—"¶VW2F†R†VFW"æB6÷'&V7G2öæÇ’–ÆöB÷6—F–öç2à¢"DT42"fÆ—"GF×ö†VFW#BæV62""GF×ö†VFW#Bæ&B"b ¢"DT42"&W—#cB"GF×ö†VFW#Bæ&B""GF×ö†VFW#Bæf—†VB"#â"GF×ö†VFW#Bç&W—" ¦6×"GF×ö†VFW#BæV62""GF×ö†VFW#Bæf—†VB ¦w&W×##"'—FW2Â6÷'&V7FVB&—B†'—FRÆ÷r÷6—F–öâ’""GF×ö†VFW#Bç&W—"  ¢2†VFW"FWFV7F–öâv÷&·2F‡&÷Vv‚7FF–â—W2à§&–çFbw—R†VFW"rÂ"DT42"Væ6öFRÒÖ†VFW"ÒÒÂ"DT42"FV6öFScBÒÒâ"GF×ö†VFW'—Ræ÷WB"#âöFWböçVÆÀ§&–çFbw—R†VFW"râ"GF×ö†VFW'—RçvçB ¦6×"GF×ö†VFW'—RçvçB""GF×ö†VFW'—Ræ÷WB  ¢2&B†VFW"fW'6–öâ—2&V¦V7FVBà¦7"GF×ö†VFW#BæV62""GF×ö†VFW&&BæV62 §&–çFbuÃ"rÂFBöcÒ"GF×ö†VFW&&BæV62"'3Ó6VV³ÓB6öçcÖæ÷G'Væ2#âöFWböçVÆÀ¦–b"DT42"FV6öFR"GF×ö†VFW&&BæV62""GF×ö†VFW&&Bæ÷WB"#â"GF×ö†VFW&&BæÆör#²F†Và¢V6†ò&&B†VFW"fW'6–öâ6†÷VÆBf–Â"âc ¢W†—B¦f¦w&W×&&B†VFW"fW'6–öâ""GF×ö†VFW&&BæÆör  ¦V6†ò%53¢6öÖÖæBÖÆ–æRFööÂ  