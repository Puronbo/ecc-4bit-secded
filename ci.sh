#!/bin/sh
set -eu
cd "$(dirname "$0")"

export CC="${CC:-cc}"

echo "== native build"
make clean
make
make test

echo "== sanitizers"
if printf 'int main(void){return 0;}\n' | $CC -fsanitize=address,undefined -x c - -o /tmp/ecc_san_probe 2>/dev/null; then
    make clean
    make sanitize
else
    echo "skip: sanitizers not available"
fi

if command -v c++ >/dev/null 2>&1; then
    echo "== c++ wrapper"
    make test-cpp
else
    echo "skip: c++ not found"
fi

if command -v clang >/dev/null 2>&1; then
    echo "== clang"
    make clean
    make CC=clang
    make test CC=clang
    if printf 'int LLVMFuzzerTestOneInput(const unsigned char *d, unsigned long n){return 0;}\n' | \
        clang -fsanitize=fuzzer -x c - -o /tmp/ecc_fuzz_probe 2>/dev/null; then
        echo "== libFuzzer"
        make tests/fuzz_libfuzzer
        ./tests/fuzz_libfuzzer -max_total_time=5
    else
        echo "skip: libFuzzer not available"
    fi
elif [ -n "${ECC_ZIG:-}" ]; then
    echo "== zig cc"
    make clean
    make CC="$ECC_ZIG cc"
    make test CC="$ECC_ZIG cc"
else
    echo "skip: clang not found"
fi

echo "== benchmark"
make bench


if [ -n "${ECC_TCC:-}" ]; then
    echo "== tcc"
    "$ECC_TCC" -std=c11 -Wall -Wextra -Iinclude \
        -o /tmp/ecc_tcc_test tests/test_ecc.c src/ecc.c
    /tmp/ecc_tcc_test
    "$ECC_TCC" -std=c11 -Wall -Wextra -Iinclude \
        -o /tmp/ecc_tcc_fuzz tests/fuzz_ecc.c src/ecc.c
    /tmp/ecc_tcc_fuzz
else
    echo "skip: set ECC_TCC for tcc"
fi

if [ -n "${ECC_ZIG:-}" ] && [ -n "${ECC_QEMU_I386:-}" ]; then
    echo "== 32-bit x86"
    "$ECC_ZIG" cc -target x86-linux-musl -static -O2 -std=c11 \
        -Wall -Wextra -Wpedantic -Iinclude \
        -o /tmp/ecc32_test tests/test_ecc.c src/ecc.c
    "$ECC_QEMU_I386" /tmp/ecc32_test
    "$ECC_ZIG" cc -target x86-linux-musl -static -O2 -std=c11 \
        -Wall -Wextra -Wpedantic -Iinclude \
        -o /tmp/ecc32_fuzz tests/fuzz_ecc.c src/ecc.c
    "$ECC_QEMU_I386" /tmp/ecc32_fuzz
    "$ECC_ZIG" cc -target x86-linux-musl -static -O2 -std=c11 \
        -Wall -Wextra -Wpedantic -Iinclude \
        -o /tmp/ecc32 src/ecc_cli.c src/ecc.c
    cat > /tmp/ecc32.sh <<EOF
#!/bin/sh
exec "$ECC_QEMU_I386" /tmp/ecc32 "\$@"
EOF
    chmod +x /tmp/ecc32.sh
    ECC=/tmp/ecc32.sh sh ./tests/test_cli.sh
else
    echo "skip: set ECC_ZIG and ECC_QEMU_I386 for 32-bit"
fi

if command -v cmake >/dev/null 2>&1; then
    echo "== cmake"
    rm -rf build
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
    cmake --build build
    (cd build && ctest --output-on-failure)
else
    echo "skip: cmake not found"
fi

echo "== python binding"
make shared
python3 bindings/python/test_ecc.py

if [ -n "${ECC_ZIG:-}" ] && [ -n "${ECC_QEMU_S390X:-}" ]; then
    echo "== big-endian s390x"
    "$ECC_ZIG" cc -target s390x-linux-musl -static -O2 -std=c11 \
        -Wall -Wextra -Wpedantic -Iinclude \
        -o /tmp/ecc_s390x tests/test_ecc.c src/ecc.c
    "$ECC_QEMU_S390X" /tmp/ecc_s390x
    "$ECC_ZIG" cc -target s390x-linux-musl -static -O2 -std=c11 \
        -Wall -Wextra -Wpedantic -Iinclude \
        -o /tmp/ecc_s390x_cli src/ecc_cli.c src/ecc.c
    cat > /tmp/ecc_s390x.sh <<EOF
#!/bin/sh
exec "$ECC_QEMU_S390X" /tmp/ecc_s390x_cli "\$@"
EOF
    chmod +x /tmp/ecc_s390x.sh
    ECC=/tmp/ecc_s390x.sh sh ./tests/test_cli.sh
else
    echo "skip: set ECC_ZIG and ECC_QEMU_S390X for big-endian"
fi

echo "PASS: ci"
