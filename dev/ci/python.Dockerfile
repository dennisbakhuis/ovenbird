# The Python job of make ci-local: the CI runner's tools on the release image's base.
FROM python:3.14-slim@sha256:9aaa474097d094040649f2162a627c0049b408f52138d980916788d80f04802f
COPY --from=ghcr.io/astral-sh/uv:0.13.7@sha256:96f40d3904aad8d0bd010539001d36c8e2188b981e1334471a90c4a1d93bb490 /uv /usr/local/bin/uv
RUN apt-get update \
    && apt-get install -y --no-install-recommends mosquitto make git \
    && rm -rf /var/lib/apt/lists/*
