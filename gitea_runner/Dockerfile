FROM docker.io/gitea/runner:5.4.1

USER root

ARG BUILD_VERSION=5.4.1-rch2
ARG BUILD_ARCH=amd64

# checkout v5.1.0 uses Node.js 24. Install the supported Alpine package
# and fail the image build if the distribution's major version drifts.
RUN apk add --no-cache bash ca-certificates git jq python3 tini 'nodejs~24' \
    && node --version \
    && node -e 'if (process.versions.node.split(".")[0] !== "24") process.exit(1)'

# Detect upstream CLI flag drift during the multi-arch image build, before
# upgrading a runner that already owns persistent registration data.
RUN set -eu; \
    gitea-runner register --help >/tmp/runner-register-help.txt; \
    for flag in --no-interactive --instance --token-file --name --labels; do \
        grep -q -- "$flag" /tmp/runner-register-help.txt; \
    done; \
    gitea-runner daemon --help >/tmp/runner-daemon-help.txt; \
    grep -q -- '--labels' /tmp/runner-daemon-help.txt; \
    rm -f /tmp/runner-register-help.txt /tmp/runner-daemon-help.txt

COPY run.sh /run-ha.sh
COPY clean-env.sh /clean-env.sh
RUN chmod 0755 /run-ha.sh /clean-env.sh

WORKDIR /data

LABEL io.hass.version="${BUILD_VERSION}" \
      io.hass.type="app" \
      io.hass.arch="${BUILD_ARCH}" \
      org.opencontainers.image.source="https://github.com/riederch/ha-apps" \
      org.opencontainers.image.description="Home Assistant wrapper for Gitea Runner 5.4.1"

ENTRYPOINT ["/clean-env.sh", "/sbin/tini", "--", "/run-ha.sh"]
