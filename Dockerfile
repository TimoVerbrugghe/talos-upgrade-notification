# ── Stage 1: download talosctl ────────────────────────────────────────────────
FROM alpine:3.21 AS talosctl-downloader

# TARGETARCH is set automatically by BuildKit (amd64 / arm64).
# Override with --build-arg TARGETARCH=arm64 if needed.
ARG TARGETARCH=amd64

RUN apk add --no-cache curl && \
    curl -fsSL \
      -o /talosctl \
      "https://github.com/siderolabs/talos/releases/latest/download/talosctl-linux-${TARGETARCH}" && \
    chmod +x /talosctl

# ── Stage 2: runtime image ───────────────────────────────────────────────────
FROM alpine:3.21

RUN apk add --no-cache curl jq && \
  addgroup -g 10001 appgroup && \
  adduser -D -u 10001 -G appgroup -h /home/appuser -s /bin/sh appuser

COPY --from=talosctl-downloader /talosctl /usr/local/bin/talosctl
COPY app/entrypoint.sh /app/entrypoint.sh

RUN chmod +x /app/entrypoint.sh

# /tmp must be a writable tmpfs mount at runtime (readOnlyRootFilesystem: true)
VOLUME ["/tmp"]

USER 10001:10001

ENTRYPOINT ["/app/entrypoint.sh"]
