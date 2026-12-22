# Local end-to-end testing

The suite in `tests/e2e` tests the Tailscale, Headscale, and Derper snaps
together in an isolated LXD environment.

This is a developer test. It is not a replacement for the
[Azure test procedure](https://github.com/canonical/tailscale-snap/blob/main/docs/e2e-testing-headscale-derper-tailscale.md)
or production qualification.

## Prerequisites

The host must provide:

- Linux with a working local LXD installation and access to its socket
- a `default` LXD storage pool and the `ubuntu:24.04` image remote
- Terraform 1.5 or later
- uv, OpenSSL, and OpenSSH client tools
- internet access for the Ubuntu image and package installation
- enough capacity for five LXD containers
- a host firewall that lets the suite's two bridges reach the host for DHCP and DNS

If the containers get no address and installing the first snap fails with a DNS
error, the host firewall is the likely cause. With `firewalld`, trust the bridges:

```bash
sudo firewall-cmd --zone=trusted --change-interface=tse2es --permanent
sudo firewall-cmd --zone=trusted --change-interface=tse2eu --permanent
sudo firewall-cmd --reload
```

See [LXD's firewall guide](https://documentation.ubuntu.com/lxd/latest/howto/network_bridge_firewalld/)
for other firewalls.

All three snaps install from `latest/edge` by default.

Each snap's source can be overridden with environment variables. For `TAILSCALE`,
`HEADSCALE`, and `DERPER`:

| Variable | Effect | Precedence |
|----------|--------|------------|
| `<SNAP>_TEST_SNAP` | Install this local artifact (must be an absolute path). | 1 (highest) |
| `<SNAP>_TEST_CHANNEL` | Install from this snap channel. | 2 |
| neither | Install from `latest/edge`. | 3 |

For example, to test a locally built Tailscale snap against Headscale from
another track:

```bash
TAILSCALE_TEST_SNAP="$(realpath ../tailscale-snap/tailscale_*.snap)" \
HEADSCALE_TEST_CHANNEL=0.28/edge \
  uv run --project tests/e2e pytest tests/e2e -v -x -s
```

## Run the test

From the repository root:

```bash
uv run --project tests/e2e pytest tests/e2e -v -x -s
```

This initializes Terraform, creates the LXD environment, installs the three
snaps, runs the tests, and destroys the environment. Cleanup runs after both success and failure.

To retain the environment for inspection:

```bash
KEEP_ENV=1 uv run --project tests/e2e pytest tests/e2e -v -x -s
```

List the retained containers with:

```bash
lxc list --project tailscale-e2e
```

To rerun tests without reinstalling or reconfiguring the snaps:

```bash
KEEP_ENV=1 REUSE_ENV=1 uv run --project tests/e2e pytest tests/e2e -v -x -s
```

`REUSE_ENV=1` is only for debugging. It skips provisioning and can hide setup
failures or reuse state left by an interrupted test.

## Cleanup

The runner keeps Terraform data outside `tests/e2e`. Use the same data
directory when destroying a retained environment:

```bash
TF_DATA_DIR=.terraform/e2e/data \
  terraform -chdir=tests/e2e destroy -auto-approve
```

Running `terraform -chdir=tests/e2e destroy` without `TF_DATA_DIR` uses a
different backend and fails with `Backend initialization required`.

If the backend metadata is missing, reinitialize it before cleanup:

```bash
TF_DATA_DIR=.terraform/e2e/data \
  terraform -chdir=tests/e2e init -reconfigure \
  -backend-config="path=$(pwd)/.terraform/e2e/terraform.tfstate"

TF_DATA_DIR=.terraform/e2e/data \
  terraform -chdir=tests/e2e destroy -auto-approve
```

After an interrupted run, destroying and recreating the environment is safer
than assuming its Headscale, Derper, or Tailscale state was restored.

## Running the workflow with non-default snaps

The `End-to-end tests` workflow can be dispatched manually from this repository.
All six inputs are optional; with none of them set, all three snaps install from
`latest/edge`.

| Input | Effect | Default |
|-------|--------|---------|
| `tailscale-channel` | Install Tailscale from this snap channel | `latest/edge` |
| `tailscale-branch` | Build Tailscale from this ref of `canonical/tailscale-snap` | not built |
| `headscale-channel` | Install Headscale from this snap channel | `latest/edge` |
| `headscale-branch` | Build Headscale from this ref of `canonical/headscale-snap` | not built |
| `derper-channel` | Install Derper from this snap channel | `latest/edge` |
| `derper-branch` | Build Derper from this ref of `canonical/derper-snap` | not built |

Setting both a channel and a branch for the same snap fails the run immediately.

A `*-branch` input also accepts a tag or a commit SHA; it is passed straight to `actions/checkout`.

### Headscale configuration across versions

The Headscale snap's install hook writes a `config.yaml` matching the Headscale
version it ships. The suite does not replace that file, instead, it deep-merges
`tests/e2e/config/headscale-overrides.yaml` over it, so keys the suite does not
care about keep whatever the installed version considers correct. This is an attempt
to make `headscale-channel` and `headscale-branch` usable across releases that
move configuration keys.

Keep the overrides file minimal. Every key in it is a key an upstream release
can rename or relocate. Do not restate values the snap's own default already
gets right.

## What the test does

Terraform creates five containers in the fixed `tailscale-e2e` LXD project:

- `headscale`
- `derper`
- `internal-1`
- `user-1`
- `user-2`

The environment uses separate services and users networks. Cross-network
underlay traffic is rejected, IPv6 is disabled, and Headscale and Derper are
attached to both networks. This prevents a direct peer path and forces traffic
between users and internal services through the custom DERP server.

The fixture:

- installs local snap files with `--dangerous` and the others from their channel
- connects interfaces required by dangerous snap installation
- creates a local certificate authority and manual TLS certificates
- configures Headscale by merging `tests/e2e/config/headscale-overrides.yaml` over
  the configuration the Headscale snap installed itself, then adds a policy and
  one custom DERP region
- enrolls three Tailscale nodes with pre-authentication keys
- enrolls `user-2` through Headscale's interactive registration flow
- configures SSH keys used for connectivity checks

The tests verify:

- the custom DERP map reaches a Tailscale client
- MagicDNS resolves short and fully qualified names to the overlay address
- the underlay is isolated while overlay SSH works
- representative allow, deny, ICMP, and port-based ACL behavior
- sustained relay through the custom DERP without a direct upgrade
- `verify-clients=true` fails closed when the verifier socket is disconnected
- `verify-clients=true` fails closed when the local Tailscale verifier is logged out
- `verify-clients=false` permits relay without an authenticated verifier

## What the test does not do

The local suite does not test:

- public DNS, public IP addresses, or internet ingress
- ACME certificate issuance or renewal
- real NAT traversal or direct WireGuard peer paths
- IPv6 connectivity
- Snap Store assertions, review, or interface auto-connection
- snap refreshes, upgrades, rollbacks, or data migration
- every Headscale ACL edge or every Tailscale command
- performance, scale, long-running stability, or resource consumption
- production hardening or security boundaries outside snap confinement
- architectures other than those represented by the supplied artifacts

LXD containers share the host kernel. Results do not prove equivalent behavior
on VMs, public clouds, or different kernels. All three snaps take part in every
test, so a failure does not by itself identify which snap is defective.

The project and network names are fixed. Do not run this suite concurrently on
the same LXD host.
