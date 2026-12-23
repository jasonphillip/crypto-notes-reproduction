# Environment for re-running the checks of anthropics/crypto-notes.
# Lean 4.34.1 and Mathlib at the commit that the notes pin, with Mathlib's compiled modules.
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates curl git python3 python3-venv build-essential zstd xz-utils time \
 && rm -rf /var/lib/apt/lists/*
ENV ELAN_HOME=/opt/elan
RUN curl -sSf https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh \
      | sh -s -- -y --default-toolchain leanprover/lean4:v4.34.1 --no-modify-path
ENV PATH=/opt/elan/toolchains/leanprover--lean4---v4.34.1/bin:/opt/elan/bin:$PATH
RUN lean --version && lake --version
ARG MATHLIB_REV=d13f23b723b8a846827a245b89c10fc7d3f11612
RUN git init -q /opt/mathlib4 && cd /opt/mathlib4 \
 && git remote add origin https://github.com/leanprover-community/mathlib4 \
 && git fetch -q --depth 1 origin ${MATHLIB_REV} && git checkout -q FETCH_HEAD \
 && lake exe cache get \
 && chmod -R a+rX /opt
ENV MATHLIB=/opt/mathlib4
