#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
build=$(realpath -- "${1:?usage: package-image.sh LLVM_BUILD LLVM_SOURCE WORKLOAD_BIN OUTPUT}")
source=$(realpath -- "${2:?missing LLVM source directory}")
workloads=$(realpath -- "${3:?missing compiled workloads directory}")
archive=$(realpath -m -- "${4:?missing output archive path}")
engine=${CONTAINER_ENGINE:-docker}
base=${BOLT_BASE_IMAGE:-docker.io/library/ubuntu:26.04}
image=bolt-course:late-fallthrough-1b2cd806
revision=$(tr -d '\r\n' < "${root}/llvm-revision.txt")
context="${root}/.container-context"
runtime=$(find "${build}" -type f -name libbolt_rt_instr.a -print -quit)
[[ -x "${build}/bin/llvm-bolt" && -n "${runtime}" ]] || {
    echo "llvm-bolt or its instrumentation runtime is missing" >&2
    exit 2
}

mkdir -p "${context}/bin" "${context}/workloads" \
    "${context}/licenses" "${context}/scripts" "$(dirname -- "${archive}")"
install -m 755 "${build}/bin/llvm-bolt" "${context}/llvm-bolt"
install -m 755 "${workloads}/branch-driver" "${workloads}/lua" "${context}/bin/"
cp -- "${runtime}" "${context}/libbolt_rt_instr.a"
cp -- "${source}/llvm/LICENSE.TXT" "${context}/licenses/LLVM-LICENSE.txt"
cp -- "${workloads}/Lua-5.4.9-license.html" "${context}/licenses/"
cp -- "${root}/scripts/experiment.py" "${context}/scripts/"
cp -- "${root}/workloads/"* "${context}/workloads/"
cp -- "${root}/Dockerfile" "${root}/llvm-revision.txt" "${context}/"

if [[ "${engine}" == podman ]]; then
    "${engine}" build --network host --format docker --layers \
        --build-arg "BASE_IMAGE=${base}" --build-arg "LLVM_REVISION=${revision}" \
        -t "${image}" "${context}"
    "${engine}" run --rm --network none "${image}"
    "${engine}" save --format docker-archive "${image}" | gzip -1 > "${archive}.part"
else
    "${engine}" build --build-arg "BASE_IMAGE=${base}" \
        --build-arg "LLVM_REVISION=${revision}" -t "${image}" "${context}"
    "${engine}" run --rm --network none "${image}"
    "${engine}" save "${image}" | gzip -1 > "${archive}.part"
fi
mv -- "${archive}.part" "${archive}"
(cd -- "$(dirname -- "${archive}")" && sha256sum "$(basename -- "${archive}")")
