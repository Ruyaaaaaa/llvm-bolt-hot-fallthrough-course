ARG BASE_IMAGE=ubuntu:26.04
FROM ${BASE_IMAGE} AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       python3 binutils libstdc++6 libgcc-s1 \
    && apt-get clean \
    && find /var/lib/apt/lists -maxdepth 1 -type f -delete

FROM runtime
ARG LLVM_REVISION
LABEL org.opencontainers.image.title="LLVM BOLT late hot fall-through" \
      org.opencontainers.image.revision="$LLVM_REVISION" \
      org.opencontainers.image.source="https://github.com/llvm/llvm-project"

COPY llvm-bolt /opt/bolt/bin/llvm-bolt
COPY libbolt_rt_instr.a /opt/bolt/lib/libbolt_rt_instr.a
COPY bin/ /project/bin/
COPY workloads/ /project/workloads/
COPY scripts/experiment.py /project/scripts/experiment.py
COPY licenses/ /project/licenses/
COPY llvm-revision.txt /project/llvm-revision.txt

WORKDIR /project
ENV PATH="/opt/bolt/bin:${PATH}"
ENTRYPOINT ["python3", "/project/scripts/experiment.py"]
CMD ["--output", "/tmp/results", "--pairs", "0", "--iterations", "500000", "--lua-rounds", "8"]
