#!/usr/bin/env bash
# Makes the files that install.sh downloads, in dist/. Upload both to a GitHub release.
# The program is static, so it runs on any x86-64 Linux. That needs musl: `sudo pacman -S musl`
# or `sudo apt install musl-dev`, or BLOOD_MUSL_SYSROOT set to a folder with its include/ and lib/.
set -euo pipefail
cd "$(dirname "$0")"

file=potatui-linux-x86_64.tar.gz
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
# Arch installs musl here, where Blood doesn't look by itself.
if [[ -z "${BLOOD_MUSL_SYSROOT:-}" && -f /usr/lib/musl/include/stdlib.h ]]; then
  export BLOOD_MUSL_SYSROOT=/usr/lib/musl
fi
# Blood builds for CPUs with AVX2 by default; `generic` starts on older ones too.
BLOOD_CPU=generic blood build --target x86_64-unknown-linux-musl -o "$work/potatui"
if readelf -l "$work/potatui" | grep -q INTERP; then echo "release: the program is not static" >&2; exit 1; fi
mkdir -p dist
tar -czf "dist/$file" --owner=0 --group=0 -C "$work" potatui -C "$PWD" LICENSE
(cd dist && sha256sum "$file" > "$file.sha256")
ls -l dist
