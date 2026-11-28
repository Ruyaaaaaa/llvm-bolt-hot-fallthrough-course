#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
revision=$(tr -d '\r\n' < "${project_dir}/llvm-revision.txt")
[[ "${revision}" =~ ^[0-9a-f]{40}$ ]] || { echo "Invalid LLVM revision" >&2; exit 2; }

work_dir=${BOLT_WORK_DIR:-"${HOME}/bolt-course-${revision:0:12}"}
jobs=${BOLT_JOBS:-5}
src="${work_dir}/source"
build="${work_dir}/build"
mkdir -p "${work_dir}"

if [[ -d "${src}/.git" ]]; then
    [[ "$(git -C "${src}" rev-parse HEAD)" == "${revision}" ]]
elif [[ -s "${work_dir}/verified.txt" ]]; then
    grep -Fx "LLVM main commit ${revision}" "${work_dir}/verified.txt"
else
    archive="${project_dir}/.cache/llvm-${revision}.tar.gz"
    mkdir -p -- "$(dirname -- "${archive}")"
    if [[ ! -s "${archive}" ]]; then
        curl --fail --location --silent --show-error --retry 2 \
            --connect-timeout 15 --max-time 4500 \
            "https://codeload.github.com/llvm/llvm-project/tar.gz/${revision}" \
            -o "${archive}.part"
        mv -- "${archive}.part" "${archive}"
    fi
    mkdir -p "${src}"
    tar -xzf "${archive}" --strip-components=1 -C "${src}"
    printf 'LLVM main commit %s\n' "${revision}" > "${work_dir}/verified.txt"
fi

patch="${project_dir}/late-hot-fallthrough.patch"
if ! git -C "${src}" apply --reverse --check "${patch}" 2>/dev/null; then
    git -C "${src}" apply --check "${patch}"
    git -C "${src}" apply "${patch}"
fi

linker=()
if command -v ld.lld >/dev/null; then
    linker=(-DLLVM_USE_LINKER=lld)
fi
cmake -G Ninja -S "${src}/llvm" -B "${build}" \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=clang \
    -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_CXX_FLAGS_RELEASE="-O1 -DNDEBUG" \
    -DLLVM_ENABLE_PROJECTS=bolt -DLLVM_TARGETS_TO_BUILD=X86 \
    -DLLVM_ENABLE_ASSERTIONS=ON -DLLVM_INCLUDE_TESTS=OFF \
    -DLLVM_INCLUDE_EXAMPLES=OFF -DLLVM_INCLUDE_BENCHMARKS=OFF \
    -DLLVM_ENABLE_ZLIB=OFF -DLLVM_ENABLE_ZSTD=OFF -DLLVM_ENABLE_LIBXML2=OFF \
    -DLLVM_FORCE_VC_REVISION="${revision}" \
    -DLLVM_FORCE_VC_REPOSITORY=https://github.com/llvm/llvm-project.git \
    -DLLVM_PARALLEL_LINK_JOBS=1 "${linker[@]}"
cmake --build "${build}" --parallel "${jobs}" --target bolt
printf 'LLVM_REVISION=%s\nSOURCE=%s\nBUILD=%s\n' "${revision}" "${src}" "${build}"
"${build}/bin/llvm-bolt" --version
