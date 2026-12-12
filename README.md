# Home Assistant with OIDC and HACS

Extends the official Home Assistant Container for `linux/amd64` and `linux/arm64`.
Pinned upstreams:

| Upstream | Pin |
| --- | --- |
| Home Assistant | `2026.12.2`, multi-platform digest in `Dockerfile` |
| [hass-oidc-auth](https://github.com/christiaangoossens/hass-oidc-auth/releases/tag/v1.2.1) | `v1.2.1`, release ZIP SHA-256 in `Dockerfile` |
| [HACS](https://github.com/hacs/integration/releases/tag/2.0.5) | `2.0.5`, release ZIP SHA-256 in `Dockerfile` |

The integration's [HACS metadata](https://github.com/christiaangoossens/hass-oidc-auth/blob/v1.2.1/hacs.json)
requires HA >= 2025.11. Its [manifest](https://github.com/christiaangoossens/hass-oidc-auth/blob/v1.2.1/custom_components/auth_oidc/manifest.json)
requires `aiofiles`, `jinja2`, and `joserfc`. The pinned base already installs these
at `25.1.0`, `3.1.6`, and `1.8.0`; the build checks their versions and imports.
The release ZIP contains compiled CSS/JS; a raw source checkout is insufficient.
HACS requires HA >= 2024.4.1 and `aiogithubapi>=22.10.1`; the base includes
`aiogithubapi==26.0.0`, verified at build time. Its release ZIP includes the HACS
frontend. Both integrations are preinstalled; no download script is needed.

Components live at `/opt/hass-oidc-auth/auth_oidc` and `/opt/hacs/hacs` in the image.
The official `/init` runs our hook before Home Assistant, copying them into
`/config/custom_components/{auth_oidc,hacs}` **after the persistent volume is mounted**.
Both directories are image-managed and replaced on each start, including removal
of stale files. Update OIDC and HACS through image version updates, not HACS's UI.
HACS's `.storage` settings, `www/community` downloads, and other custom components
remain intact. `/config` must be writable; do not override `/init`
or run multiple HA instances against the same volume. Symlinks in the managed
component path are rejected.

## Build and validate locally

```sh
docker buildx build --platform linux/arm64 --load -t ha-oidc:local .
python3 tests/smoke.py ha-oidc:local linux/arm64
```

Use `linux/amd64` on x86 or with Docker's emulation support. Smoke tests create
and remove a temporary named volume and containers, exercising real `/init`,
dependency imports, persistent-volume installation, and stale-file cleanup.
Run workflow lint with `actionlint .github/workflows/image.yml`.
For a multi-platform local artifact (without publishing):

```sh
docker buildx create --name ha-builder --driver docker-container --use
docker buildx build --platform linux/amd64,linux/arm64 \
  --provenance=mode=max --sbom=true --output type=oci,dest=/tmp/ha-oidc.tar .
```

## Publishing and tags

`.github/workflows/image.yml` builds and smoke-tests both architectures on PRs
without logging into GHCR or publishing. Pushes to `main` and `v*` tags publish
only after validation. Release tags must be `vMAJOR.MINOR.PATCH` (for this custom
image, independently of either upstream version).

Images go to `ghcr.io/<owner>/<repo>` in lowercase, currently
`ghcr.io/ramielrowe/homeassistant-image`:

| Tag | Meaning |
| --- | --- |
| `sha-<full 40-character commit SHA>` | Commit image, reused on reruns |
| `v1.0.0` (example) | Explicit release, never overwritten by this workflow |
| `main` | Moving development tag |

No `latest`, major, or minor aliases are published. BuildKit provenance
(`mode=max`) and an SBOM are attached to the published OCI index; promotion
preserves that index and its attestations. Inspect with
`docker buildx imagetools inspect ghcr.io/ramielrowe/homeassistant-image:v1.0.0`.
Use `image@sha256:<index-digest>` for registry-enforced deployment immutability:
GHCR tags can still be changed by other authorized clients. Publishers are
serialized and existing commit/version tags are checked before writing.

Enable GitHub Actions and allow the pinned `actions/checkout` and Docker actions
in repository/organization policies. The publish job needs policy to allow
`GITHUB_TOKEN` with `contents: read` and `packages: write`; PR jobs only receive
`contents: read`. No PAT, registry secret, or `id-token: write` is needed for CI.
For an existing GHCR package, link it to this repository and grant the repository
write access under **Package settings → Manage Actions access**. Organization
policy must allow package creation. The workflow supplies the source repository
label. Protect `main` and release tags from untrusted changes and require both
validation jobs before merging.

## Deployment

Mount your configuration externally; no HA configuration, provider URL, client
secret, or registry credentials are built into the image. Configure OIDC at
runtime through Settings → Devices & Services → Add Integration → OpenID
Connect/SSO Authentication, or follow the upstream
[YAML guide](https://github.com/christiaangoossens/hass-oidc-auth/blob/v1.2.1/docs/configuration.md).

To enable HACS, go to Settings → Devices & Services → Add Integration → HACS,
acknowledge its prompts, and complete GitHub device authorization. Hard-refresh
the browser if HACS is missing from the list. A GitHub account and outbound
access to GitHub/HACS services are required; authorization and downloaded
content stay in the persistent volume. See the
[HACS setup guide](https://www.hacs.xyz/docs/use/configuration/basic/).

```sh
docker run -d --name homeassistant --restart unless-stopped \
  -p 8123:8123 -v homeassistant-config:/config \
  ghcr.io/ramielrowe/homeassistant-image:v1.0.0
```

Replace the example version with a published tag or digest. Use host networking
on Linux if your integrations require local network discovery, and add device
access only for integrations that need it.

For Kubernetes, use one replica with `strategy: {type: Recreate}`, a writable PVC
mounted at `/config`, and port 8123. Mount OIDC/HA secrets at runtime or keep them
in the protected PVC. Example container/volume fields for a Deployment pod:

```yaml
spec:
  # Omit imagePullSecrets for a public GHCR package.
  imagePullSecrets:
    - name: ghcr-pull
  containers:
    - name: homeassistant
      image: ghcr.io/ramielrowe/homeassistant-image:v1.0.0
      ports:
        - containerPort: 8123
      volumeMounts:
        - name: config
          mountPath: /config
  volumes:
    - name: config
      persistentVolumeClaim:
        claimName: homeassistant-config
```

GHCR packages start **private**. Either change package visibility to **public**
for anonymous pulls, or provision a `kubernetes.io/dockerconfigjson` Secret named
`ghcr-pull` in the workload namespace. Authenticate to `ghcr.io` using a GitHub
username and a **classic PAT with `read:packages`**, whose account can read the
package; authorize organizational SSO if required. Provision that secret through
your secret manager, keep it out of git, and rotate the PAT. Do not use the
short-lived Actions `GITHUB_TOKEN` for Kubernetes. See
[GitHub's GHCR authentication and access documentation](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry).

## Updating upstreams

1. Update the HA version and multi-platform index digest in `Dockerfile`
   (`docker buildx imagetools inspect ghcr.io/home-assistant/home-assistant:<version>`).
2. Update the OIDC/HACS release URLs and SHA-256 checksums; compare against GitHub
   release asset digests when available (HACS 2.0.5 has no published asset digest;
   its pin was computed from the downloaded release ZIP). Recheck compatibility,
   `manifest.json`, frontend assets, and release notes for installation changes.
3. Update version assertions and dependency versions in
   `scripts/install-integration.py`, the smoke-test expectation, image labels,
   and this README. If the new base lacks a required dependency, explicitly pin
   and install it at build time rather than relying on runtime downloads.
4. Resolve action updates to reviewed full commit SHAs. Validate both builds and
   smoke tests, merge, then create a new `vMAJOR.MINOR.PATCH` repository tag.

The allowlisted `.dockerignore` keeps runtime files and credentials out of the
build context. Upstream HA retains its Apache-2.0 license; OIDC and HACS retain
their MIT licenses, included in the image under their `/opt` directories.
