#!/usr/bin/env python3
"""Offline assertions for the checked-in inert example; does not call kubectl."""
import json
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "examples" / "dayz-k3s.json"
data = json.loads(path.read_text(encoding="utf-8"))
items = {item["kind"]: item for item in data["items"]}
assert data["kind"] == "List"
assert len(data["items"]) == len(items) == 5
assert set(items) == {"Namespace", "PersistentVolume", "PersistentVolumeClaim", "Deployment", "Service"}
ns = items["Namespace"]["metadata"]["name"]
pv = items["PersistentVolume"]["spec"]
pvc = items["PersistentVolumeClaim"]["spec"]
dep = items["Deployment"]["spec"]
service = items["Service"]["spec"]
pod = dep["template"]["spec"]
container, = pod["containers"]
assert dep["replicas"] == 0 and dep["strategy"]["type"] == "Recreate"
assert not pod.get("hostNetwork") and not pod.get("hostPID") and not pod.get("hostIPC")
assert pod["automountServiceAccountToken"] is False
assert container["image"] == "registry.example.invalid/dayz-server:replace-me"
assert container["imagePullPolicy"] == "Never"
security = container["securityContext"]
assert not security.get("privileged") and security["allowPrivilegeEscalation"] is False
assert security["capabilities"]["drop"] == ["ALL"]
assert security["seccompProfile"]["type"] == "RuntimeDefault"
assert pv["persistentVolumeReclaimPolicy"] == "Retain"
assert pv["local"]["path"].startswith("/replace-with-")
assert pv["nodeAffinity"]["required"]["nodeSelectorTerms"][0]["matchExpressions"][0]["values"] == ["replace-with-storage-node"]
assert pv["claimRef"] == {"name": items["PersistentVolumeClaim"]["metadata"]["name"], "namespace": ns}
assert pvc["volumeName"] == items["PersistentVolume"]["metadata"]["name"]
assert pvc["storageClassName"] == pv["storageClassName"] == ""
assert pvc["resources"]["requests"] == pv["capacity"]
assert pod["volumes"][0]["persistentVolumeClaim"]["claimName"] == pv["claimRef"]["name"]
assert service["type"] == "ClusterIP"
assert all(key not in service for key in ("externalIPs", "externalName", "loadBalancerIP"))
assert dep["selector"]["matchLabels"] == dep["template"]["metadata"]["labels"] == service["selector"]
expected = {2302, 2303, 2304, 2305, 27016}
assert len(container["ports"]) == len(service["ports"]) == 5
assert {port["containerPort"] for port in container["ports"]} == {port["port"] for port in service["ports"]} == expected
container_ports = {port["name"]: port["containerPort"] for port in container["ports"]}
assert all(port["protocol"] == "UDP" for port in container["ports"] + service["ports"])
assert all(port["port"] == container_ports[port["targetPort"]] and "nodePort" not in port for port in service["ports"])
print("PASS: inert JSON, retained local storage, matched claim, security defaults, internal-only five-port UDP service.")
