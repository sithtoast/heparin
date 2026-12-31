# Heparin for Linux on x86-64. `docker/build` makes it: it first takes what a program for Linux is linked with from `parts`,
# builds Heparin on the Mac, and then puts it into the image.
FROM debian:trixie-slim AS base

FROM base AS linking
RUN apt-get update && apt-get install -y --no-install-recommends libc6-dev libgcc-14-dev

FROM scratch AS parts
COPY --from=linking /usr/include /usr/include
COPY --from=linking /usr/lib/x86_64-linux-gnu /usr/lib/x86_64-linux-gnu
COPY --from=linking /usr/lib/gcc /usr/lib/gcc

FROM base
# curl fetches playlists, guides and pictures; tini passes on signals and tidies up after ended programs.
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl tini tzdata && rm -rf /var/lib/apt/lists/*
COPY heparin start /usr/local/bin/
# So that Unraid's template can be taken from here.
COPY my-heparin.xml /
COPY licenses /usr/share/doc/heparin
# GitHub's registry shows these, and knows by the first which repository the image belongs to.
LABEL org.opencontainers.image.source="https://github.com/sithtoast/heparin" org.opencontainers.image.title="Heparin" \
    org.opencontainers.image.description="Live TV and recordings from your provider's playlist, and channels made of your own films" \
    org.opencontainers.image.licenses="GPL-3.0-or-later"
# With NVIDIA's runtime (`--runtime=nvidia`), the chip gets in, and what its driver needs to convert video. Without it, these do nothing.
ENV NVIDIA_VISIBLE_DEVICES=all NVIDIA_DRIVER_CAPABILITIES=compute,video,utility
# PUID and PGID are Unraid's `nobody` and `users`.
ENV PUID=99 PGID=100 HEPARIN_PORT=8090 HEPARIN_RECORDINGS=/recordings
EXPOSE 8090
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD curl -fsS -o /dev/null "http://127.0.0.1:$HEPARIN_PORT/api/door"
ENTRYPOINT ["tini", "--", "start"]
