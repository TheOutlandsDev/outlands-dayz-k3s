# DayZ on K3s: a single-writer hosting pattern

This independent reference describes running an existing, authorized DayZ dedicated server image on a Linux K3s cluster, without changing the game’s public-facing address unnecessarily. It is a starting point for self-hosters, **not** a distribution of DayZ or its mods, and not an official DayZ, Bohemia Interactive, or K3s project.

## What has actually worked

In our lab, the DayZ workload reached Ready in K3s, an A2S query responded, mission heartbeat was observed, and the original Docker writer was stopped and fenced. A restored checkpoint containing 2,002 entries was observed, with SQLite integrity checks passing. A real player join, save, and reconnect remained to be verified at the time of this report. These are observations from a specific deployment, not a guarantee that this generic template has itself been deployed or that any other image or cluster will behave the same way.

## Architecture

![Outlands Dev Lab logical hosting architecture](docs/architecture.svg)

The visual is a public-safe logical reference, not a diagram of the live network. The text diagram below is an accessible description of the same architecture.

```mermaid
flowchart LR
  P[Game client] --> N[Existing authorized UDP endpoint]
  N --> R[Owner-reviewed UDP routing]
  R --> S[ClusterIP Service]
  S --> D[One DayZ Pod]
  D --> V[Retained local persistent volume]
  V --> B[Protected backup and isolated restore]
  K[K3s controller] --> D
  W[Storage-capable worker] -. schedules .-> D
  F[Old Docker writer] -. stopped and fenced .-> V
```

The controller schedules an entire Pod on one machine. K3s does **not** combine the CPUs or RAM of multiple machines into one DayZ process. Move independent game instances or supporting services to other nodes to distribute workload. A local PV is intentionally pinned to the disk's node and cannot fail over to an arbitrary worker.

## Prerequisites

- A working Linux K3s cluster, with a healthy control plane, a Ready storage node, and an authenticated administrative kubeconfig. Use the official [K3s documentation](https://docs.k3s.io/) to install and operate your own cluster.
- A legally obtained dedicated-server image that you have permission to run; prepare/download it separately according to the publisher's applicable terms. No game content, mods, binaries, Steam credentials, or image are supplied here.
- An already prepared persistent data directory on a dedicated mounted filesystem, with verified permissions for your image's non-root identity or whatever restricted identity the image supports. The example assumes the image can keep every required persistent file under a mounted /game-data volume and accept its own correctly configured startup entry point. Adapt that contract to your image.
- A verified offline recovery point and a tested rollback plan. Keep credentials and saves out of source control and public logs. Keep backups access-controlled.
- Independent means to test the client-facing UDP route, game query, and actual player joins. Never expose the Kubernetes API or kubelet to players.

## Deploy in phases

![Outlands Dev Lab staged K3s migration workflow](docs/migration-workflow.svg)

See the [public hosting and OPSEC guide](OPSEC.md) for what belongs in public documentation versus a private deployment.

Read [the deployment and rollback playbook](DEPLOYMENT.md) before applying anything. The checked-in manifest is deliberately inert: a zero-replica Deployment, ClusterIP-only routing, placeholder image and path, and retained local storage. The original writer must be fenced before a game process starts. Run `python3 scripts/check-example.py` for offline checks; this tests the example's shape, not the target cluster or DayZ runtime.

Example files:

- `examples/dayz-k3s.json` — generic Namespace, static local PV/PVC, Deployment, and Service in Kubernetes JSON format.
- `scripts/check-example.py` — standard-library-only static checks.

See the [Kubernetes local volume documentation](https://kubernetes.io/docs/concepts/storage/volumes/#local), [persistent volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/), and [Services](https://kubernetes.io/docs/concepts/services-networking/service/) for primitives used here.

## Related guides

- [Blueprint fleet and K3s starting points](https://github.com/TheOutlandsDev/outlands-private-workspace-blueprint/blob/main/docs/START-HERE.md#learn-the-k3s-setup)
- [SPT and Fika on K3s](https://github.com/TheOutlandsDev/outlands-spt-k3s/blob/main/README.md) for backend and headless workload placement with separate local storage

## Limits and responsibilities

A Ready Pod is not necessarily a usable game. A query or mission heartbeat alone does not establish gameplay or save persistence. Confirm game/mod version compatibility, anti-cheat and publisher requirements, storage behavior, permissions, graceful stop and correct network routing on your own platform. Do not enable privileged containers or broadly disable security policy to bypass a startup failure. Local storage is not high availability or a backup. Monitor filesystem and memory pressure, and allow headroom for the control plane and existing workloads.

The MIT license covers only original material in this repository. Third-party software, assets, trademarks, game data, and dependencies retain their respective rights and are not relicensed by this project.
