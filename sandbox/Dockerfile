# syntax=docker/dockerfile:1
#
# Sandbox images for reproductions (ADR-021). Two targets:
#
#   default  CPython 3.15.0 (GIL build) + the pinned packages in requirements.txt
#   ft       CPython 3.15.0 free-threaded build (GIL disabled), stdlib only
#
# Build both with ./build.sh. Building needs the network once; running never does.
#
# The official `python` images publish no free-threaded variant, so the `ft`
# target builds the same 3.15.0 source tarball (SHA-256 copied from
# docker-library/python's 3.15 Dockerfile) with --disable-gil, on top of the same
# digest-pinned base image the default target uses.

# python:3.15.0-slim-trixie (multi-arch index digest)
FROM python:3.15.0-slim-trixie@sha256:2da676046630d7bf14c6764ae1143dc7fa0377a53f94bf5a642f0b214aca5bce AS base

# PYTHONDONTWRITEBYTECODE is deliberately not set. The container's root is read-only
# at run time, so nothing is written either way; what matters is that the stdlib and
# the installed packages already carry .pyc files (compileall below), so an import
# unmarshals cached code instead of compiling from source.
ENV PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_ROOT_USER_ACTION=ignore


# ---------------------------------------------------------------------------
FROM base AS ft-build

ENV PYTHON_VERSION=3.15.0 \
    PYTHON_SHA256=ba4bed1ba346b916890b76d9e320451420aa69f6408997d33c66482eeae3d575

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
        ca-certificates gcc libc6-dev make wget xz-utils \
        libbz2-dev libffi-dev liblzma-dev libncursesw5-dev libreadline-dev \
        libsqlite3-dev libssl-dev libzstd-dev uuid-dev zlib1g-dev; \
    wget -O /tmp/python.tar.xz "https://www.python.org/ftp/python/${PYTHON_VERSION}/Python-${PYTHON_VERSION}.tar.xz"; \
    echo "${PYTHON_SHA256} */tmp/python.tar.xz" | sha256sum -c -; \
    mkdir -p /usr/src/python; \
    tar --extract --directory /usr/src/python --strip-components=1 --file /tmp/python.tar.xz; \
    cd /usr/src/python; \
    ./configure \
        --prefix=/opt/python-ft \
        --disable-gil \
        --enable-option-checking=fatal \
        --without-ensurepip; \
    make -j "$(nproc)"; \
    make install; \
    find /opt/python-ft -depth \
        \( -type d \( -name test -o -name tests -o -name idle_test \) \
        -o -type f \( -name '*.pyc' -o -name '*.pyo' -o -name 'libpython*.a' \) \) \
        -exec rm -rf '{}' +; \
    /opt/python-ft/bin/python3 -m compileall -q -j 0 /opt/python-ft/lib


# ---------------------------------------------------------------------------
FROM base AS ft

COPY --from=ft-build /opt/python-ft /opt/python-ft
ENV PATH=/opt/python-ft/bin:${PATH}
USER 65534:65534
WORKDIR /tmp
ENTRYPOINT ["python3"]


# ---------------------------------------------------------------------------
# Last stage: a plain `docker build` without --target produces this one.
FROM base AS default

COPY requirements.txt /tmp/requirements.txt
RUN set -eux; \
    pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/requirements.txt; \
    rm /tmp/requirements.txt; \
    python3 -m compileall -q -j 0 /usr/local/lib/python3.15
USER 65534:65534
WORKDIR /tmp
ENTRYPOINT ["python3"]
