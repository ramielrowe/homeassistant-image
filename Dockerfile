# syntax=docker/dockerfile:1@sha256:4edf897a3ffa55b89f906fc8cc78afdb3f1834cc9c7083565e611a8a7d5fe99e
FROM ghcr.io/home-assistant/home-assistant:2026.10.0@sha256:1b64d38f38d922bf9d59336451fd6453e1d614f934456af4ee3d2a51061be3a4

# Use the release artifact: the source archive lacks compiled frontend assets.
ADD --checksum=sha256:e5badaaacaa63cfd6fe733924a05e76d75058836190398598fb24de57cd47ccd https://github.com/christiaangoossens/hass-oidc-auth/releases/download/v1.2.1/hass-oidc-auth.zip /tmp/auth_oidc.zip
ADD --checksum=sha256:97be6b824a4f38e683728cc6dd72367f6b8bad0a43428b1b3b987a3087adf413 https://github.com/hacs/integration/releases/download/2.0.5/hacs.zip /tmp/hacs.zip
COPY scripts/install-integration.py /tmp/install-integration.py
RUN python3 /tmp/install-integration.py && rm /tmp/auth_oidc.zip /tmp/hacs.zip /tmp/install-integration.py

COPY --chmod=755 scripts/50-custom-components /etc/cont-init.d/50-custom-components
COPY licenses/hass-oidc-auth.LICENSE.md /opt/hass-oidc-auth/LICENSE.md
COPY licenses/hacs.LICENSE /opt/hacs/LICENSE

# Inherit the official /init entrypoint, service, environment and /config workdir.
LABEL org.opencontainers.image.title="Home Assistant with OIDC and HACS" \
      io.homeassistant.version="2026.10.0" \
      io.hass-oidc-auth.version="1.2.1" \
      io.hacs.version="2.0.5"
