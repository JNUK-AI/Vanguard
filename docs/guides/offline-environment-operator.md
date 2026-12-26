# Offline Verification Environment Operator Guide

This guide describes offline execution using immutable Open Container Initiative (`OCI`) images.

## Prerequisites

- Install rootless `Podman` (reference runtime) or `Docker`.
- Build and pin local images using observed `@sha256` manifest digests.
- Keep consumer repositories and Vanguard submodules outside the container image.
- Note that rootless Podman requires zero `KVM` (`KVM` applies only to optional `QEMU` `VM` boot lanes).

## Build and Pin the Local Image

```bash
mkdir -p /tmp/vanguard-image-ctx/tools
cp containers/full/Containerfile /tmp/vanguard-image-ctx/Containerfile
cp -L .cache/verify-tools/bin/syster /tmp/vanguard-image-ctx/tools/syster
cp -L .cache/verify-tools/tlc/tla2tools.jar /tmp/vanguard-image-ctx/tools/tla2tools.jar
podman build -t localhost/vanguard-full:local -f /tmp/vanguard-image-ctx/Containerfile /tmp/vanguard-image-ctx
podman inspect --format '{{index .RepoDigests 0}}' localhost/vanguard-full:local
rm -rf /tmp/vanguard-image-ctx
```

Configure `[environment].image` with the printed `localhost/vanguard-full@sha256:<digest>` reference.

## Offline Verification Commands

```bash
python3 vanguard.py environment-check .
python3 vanguard.py test-matrix . build --container
python3 vanguard.py sysml-verify . build --container
python3 vanguard.py release-bundle . build --container --check-readiness
```

## Qualification Lanes

Record each lane honestly as `PASS`, `FAIL`, `BLOCKED`, or `INCOMPLETE`:

- `native`: Host execution compatibility baseline.
- `podman_rootless`: Two fresh container runs compared canonically.
- `docker`: Same pinned image checked for decision parity.
- `victorios_qemu_tcg`: Clean build and serial guest smoke output.
- `independent_host`: Repeated qualifying run on a second host.
- `kvm_or_hardware`: Separately authorised Kernel-based Virtual Machine (`KVM`) run.

## Rollback

Restore `[environment].image` in `vanguard.toml` to the retained prior `@sha256` digest and re-run `environment-check`.
