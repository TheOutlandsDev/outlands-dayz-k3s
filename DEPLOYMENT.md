# Deployment and rollback playbook

## 1. Inventory without changing production

On an administrative machine, use your own kubeconfig and context:

```sh
kubectl config current-context
kubectl get nodes -o wide
kubectl get nodes -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,RAM:.status.allocatable.memory,DISK:.status.allocatable.ephemeral-storage
kubectl get pods -A -o wide
kubectl top nodes
```

The last command requires a configured metrics API; if unavailable, use trusted host telemetry rather than treating missing data as zero. On the chosen storage **Linux host**, check:

```sh
free -h
df -h
df -i
cat /proc/pressure/cpu /proc/pressure/memory /proc/pressure/io
```

Inspect the intended data mount with `findmnt` against a known device identity and confirm it is mounted read/write, rather than falling back silently to the root filesystem. Compare free bytes/inodes with game size, expected updates, logs and backup requirements; check actual CPU, available RAM and storage I/O during peak demand. Resource requests and limits in the example are illustrative, not measured sizing requirements. Leave capacity for system workloads and avoid switching many stateful games simultaneously.

Record the existing image identity, exact runtime command and arguments, environment variable names (not values in public docs), file mounts and access modes, UID/GID, protocol/port mappings, mod versions, service restart policies, launchers, game query and save procedures, and owner-maintained backups. Keep this inventory private.

## 2. Review the data and backup strategy

Identify all mutable world/character/config/database state. Decide what must be copied versus retained in place. While the original game is running, only stage immutable files you have local distribution permission for; never assume live database file copies are consistent.

Before the cutover, arrange a maintenance window, block player admissions, disable scheduled/automatic restarts for the old launcher, request a graceful game save/shutdown using your image's supported procedure, and confirm no writer remains. Record that the old endpoint is fenced and neither Kubernetes nor another host can launch a second writer.

Create a timestamped backup of the full protected state on independent storage after quiescence, recording content integrity, permissions, symlinks and hardlink assumptions. If a database uses a WAL or journal, use an application-consistent backup procedure that includes required sidecars or an official database backup. Verify the backup manifest, restore it into a **separate** scratch location, and check database integrity (where applicable, run SQLite `PRAGMA integrity_check;` only on an isolated restored database), critical config and file ownership. Keep the source and recovery point protected. Do not delete or overwrite either as part of this walkthrough.

The example uses a static local PV with Retain policy. It does not provision, format, mount, migrate, back up, or create host directories. Verify the directory exists on the intended mounted disk before setting its path. Do not place it on the root filesystem accidentally.

## 3. Stage the inert example

Copy the original template to a local, untracked file; adapt all variables before review.

```sh
python3 scripts/check-example.py
cp examples/dayz-k3s.json dayz.local.json
```

Replace the placeholder node hostname with the actual storage node's `kubernetes.io/hostname` label. Use an absolute storage mount path, matching PV and PVC capacity, a unique namespace/PV/service name for each instance, and a pinned image reference you are authorized to run. The example uses `imagePullPolicy: Never` for a locally imported image; import the verified image into the target node's K3s runtime following your local operational procedure. If your deployment instead uses a trusted registry, explicitly choose the pull policy and provision any credential securely outside the repository. Re-check all selectors, app write paths, image settings and security identity against your image. Do not enable privileged execution to force an incompatible image to run.

The Service is internal only, with these **example** UDP ports: 2302–2305 and 27016. Confirm the actual game settings and protocols against your version/image and client. Do not assume port mappings are universal.

Confirm that no objects with your chosen names will be overwritten. Validate with a server dry run (the Namespace may need to be pre-created separately on a fresh cluster to validate namespaced resources):

```sh
kubectl apply --dry-run=server -f dayz.local.json
```

Only after checking the reviewed file has replicas=0 and ClusterIP Service exposure, and the correct mounted directory is selected, apply it:

```sh
kubectl apply -f dayz.local.json
kubectl -n game-dayz get deployment,pvc,service
kubectl get pv
kubectl -n game-dayz get pods
```

Substitute your namespace if changed. Confirm that the PVC is Bound to the intended PV with the correct storage node, deployment desired replicas is zero, and no game pod exists. Do not modify existing unrelated resources.

## 4. Start only after the single-writer gate passes

Verify the old Docker process is stopped, restart policy and scheduled launchers are fenced, storage and backup checks passed, and the new endpoint is still withheld from players. Explicitly inspect the reviewed Deployment settings first and run:

```sh
kubectl -n game-dayz scale deployment/dayz --replicas=1
kubectl -n game-dayz get pods -o wide
kubectl -n game-dayz describe deployment/dayz
kubectl -n game-dayz logs deployment/dayz --tail=100
```

The Recreate strategy and replica count help avoid overlapping Pods during controlled updates, but cannot guarantee single-writer behavior against a separate Docker launcher, another deployment, forced deletion during node failure, or manual game starts. Keep the fence active. Do not force-delete a game pod on an unreachable host without verifying the process is actually terminated.

Check mission startup and sustained heartbeat with your image's/logging tools; redact private details when sharing. Observe crash/restart counts and actual resource pressure. A Pod's Ready status without an application-specific readiness probe only indicates container startup readiness; the generic template intentionally does not invent a game-specific probe. Configure a known valid game-specific readiness check after validating your image. Hold player traffic at the perimeter until independent game checks pass.

## 5. Route and verify

The internal ClusterIP Service is not directly reachable by ordinary external clients in typical clusters. Keep the existing player-facing address if possible using infrastructure you control: e.g., a supported UDP load balancer or owner-reviewed UDP forwarding to the appropriate Service, or a carefully reviewed NodePort design. Exact wiring depends on the K3s networking stack and firewall. Do not assume HTTP ingress can carry arbitrary UDP or add a deprecated Service externalIPs mapping blindly. Preserve source-address behavior required by the game and confirm return routing; test from a genuinely separate authorized client.

Map only required UDP ports, maintain default-deny rules for unrelated traffic, and retain an exact tested inverse of your routing changes. Check Service/endpoints before permitting admissions:

```sh
kubectl -n game-dayz get service dayz
kubectl -n game-dayz get endpointslice -l kubernetes.io/service-name=dayz
```

Use a trusted A2S-compatible query client, configured to the actual query port and intended destination, first inside your network and then from the same network path as a real player. Record response and mission heartbeat. Confirm routing is scoped, and test one consenting client: join, perform a reversible save-producing action, disconnect and reconnect to confirm persistence. Verify logs and mission state. Only then re-open ordinary player admissions and monitor the workload. A2S and heartbeat are helpful but cannot substitute for the actual join/save/reconnect test.

## 6. Roll back if necessary

If the pod crashes, game query fails, state is wrong, or resource pressure is unsafe, re-block admissions and undo only the reviewed route change. Use the game's graceful shutdown mechanism where supported, scale down the K3s writer, and verify termination:

```sh
kubectl -n game-dayz scale deployment/dayz --replicas=0
kubectl -n game-dayz get pods
kubectl -n game-dayz get deployment dayz
```

Wait until no game Pods remain. On the actual hosts independently verify there is no game process or listener and no concurrent writer. Preserve evidence and data. Decide with the owner whether to use the now-current data only if compatible with the original instance, or the verified pre-cutover checkpoint; restoring the older checkpoint may discard writes since cutover, so do not overwrite state automatically. Only after the K3s writer is confirmed stopped and the correct data selected, restore the original Docker configuration, start one original writer, verify its exact endpoint, mission, query, join/save/reconnect, and restore its authorized launchers/admissions. Never run the two writers against the same state.

Do not delete PVC/PV or the original data as part of rollback. The Retain policy helps avoid automatic underlying volume removal, but it is not a backup and does not prevent operator errors.
