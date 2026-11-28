#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
output=$(realpath -m -- "${1:?usage: build-workloads.sh OUTPUT_DIRECTORY}")
cache="${root}/.cache"
mkdir -p "${cache}" "${output}"

clang -O2 -Wall -Wextra -Werror -fno-pie -no-pie -Wl,--emit-relocs \
    "${root}/workloads/branch-driver.c" "${root}/workloads/branch-kernel.S" \
    -o "${output}/branch-driver"

version=5.4.9
tarball="${cache}/lua-${version}.tar.gz"
expected=2335b6c582a52654f94612bf10d2f4672805d05329aa6568b1d8cd9e5c6fb8e6
if [[ ! -f "${tarball}" ]]; then
    curl -fsSL --retry 2 --max-time 60 "https://www.lua.org/ftp/lua-${version}.tar.gz" \
        -o "${tarball}.part"
    mv -- "${tarball}.part" "${tarball}"
fi
printf '%s  %s\n' "${expected}" "${tarball}" | sha256sum --check -
src=$(mktemp -d)
tar -xzf "${tarball}" --strip-components=1 -C "${src}"
make -C "${src}/src" -j4 linux CC=clang MYCFLAGS=-fno-pie \
    'MYLDFLAGS=-no-pie -Wl,--emit-relocs'
cp -- "${src}/src/lua" "${output}/lua"
cp -- "${src}/doc/readme.html" "${output}/Lua-5.4.9-license.html"
"${output}/lua" -v
