#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

VERSION="${VERSION:-$(sed -n 's/^#define ECC_VERSION "\(.*\)"/\1/p' include/ecc.h)}"
if [ -z "$VERSION" ]; then
    echo "cannot read ECC_VERSION from include/ecc.h" >&2
    exit 1
fi
ARCH="${ARCH:-$(dpkg --print-architecture)}"
OUT="${OUT:-dist}"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
chmod 755 "$STAGE"

make
make install DESTDIR="$STAGE" PREFIX=/usr

install -d "$STAGE/DEBIAN" "$STAGE/usr/share/doc/ecc"
cp LICENSE "$STAGE/usr/share/doc/ecc/copyright"
chmod 644 "$STAGE/usr/share/doc/ecc/copyright"

cat > "$STAGE/DEBIAN/control" <<EOF
Package: ecc
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Depends: libc6
Maintainer: Puronbo
Description: 4-bit and 64-bit SECDED ECC codec
 Small C library and command-line tool with two SECDED error-correcting codes.
EOF
chmod 644 "$STAGE/DEBIAN/control"

mkdir -p "$OUT"
deb="$OUT/ecc_${VERSION}_${ARCH}.deb"
dpkg-deb --build --root-owner-group "$STAGE" "$deb"
echo "$deb"
