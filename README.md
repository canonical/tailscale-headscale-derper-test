# End-to-end tests for the Tailscale, Headscale and Derper snaps

One shared test suite for three snaps that have to work together:
[tailscale-snap](https://github.com/canonical/tailscale-snap),
[headscale-snap](https://github.com/canonical/headscale-snap) and
[derper-snap](https://github.com/canonical/derper-snap).

The suite creates five LXD containers, installs the snaps, builds a small tailnet
and checks DERP, MagicDNS, ACLs and SSH over the overlay.
[Local end-to-end testing](docs/local-e2e-testing.md) explains what it covers and
how to run it on your machine.

## When it runs

| Trigger | Snaps tested |
|---------|--------------|
| Pull request in a snap repository | That repository's build, the other two from `latest/edge` |
| Pull request in this repository | All three from `latest/edge` |
| Every Saturday | All three from `latest/edge`; a failure is sent to Mattermost |
| Manual run of `End-to-end tests` | Any channel or branch of each snap |

The weekly run needs a `MATTERMOST_WEBHOOK_URL` secret in this repository.

## Use it from a snap repository

Add a workflow whose job calls this one. It needs no inputs: the shared workflow
reads the snap's name from the calling repository's `snap/snapcraft.yaml`.

```yaml
jobs:
  e2e:
    uses: canonical/tailscale-headscale-derper-test/.github/workflows/e2e.yaml@<commit sha> # v1.0.0
```

- Keep the version comment. Renovate does not update a commit SHA without one.
- Put any `concurrency` group in the calling workflow, not in this repository.

A change here reaches a snap repository only when that repository updates the
commit it points to.

## Change a snap and the suite together

1. Open a pull request here with the suite change.
2. In the snap's pull request, point `uses` at the last commit of that suite
   branch. The snap change is now tested with the new suite.
3. Merge the suite change and tag a release.
4. Point the snap's pull request at the new release, then merge it.

Step 3 must not break the snaps already in `latest/edge`, because the pull request
here tests against those.
