#!/usr/bin/env python3
"""Review declared host access in one supplied Pod; never collect or modify it."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from review_common import Report, instant, pairs, read_input  # noqa: E402


def mapping(value):
    if not isinstance(value, dict):
        raise ValueError("object required")
    return value


def identifier(value):
    return isinstance(value, str) and 0 < len(value) <= 1024


def finding(report, code, message, source, *, unknown=False):
    report.findings.append(
        {"code": code, "severity": "unknown" if unknown else "blocker", "message": message, "source": source}
    )


def boolean_risk(obj, key, report, code, message, source):
    value = obj.get(key)
    if value is not None and type(value) is not bool:
        raise ValueError("boolean required")
    if value is True:
        finding(report, code, message, source + "/" + key)


def security_context(value, report, source):
    context = {} if value is None else mapping(value)
    windows = context.get("windowsOptions")
    if windows is not None:
        boolean_risk(
            mapping(windows),
            "hostProcess",
            report,
            "host-process",
            "Declared Windows host-process access needs separate owner review.",
            source + "/windowsOptions",
        )
    return context


def analyze(data, report, now):
    captured = data.get("captured_at")
    captured_time = instant(captured) if isinstance(captured, str) else None
    if captured_time is not None:
        report.observations["capture_time"] = captured_time.astimezone(timezone.utc).isoformat()
    if captured_time is None or not 0 <= (now - captured_time).total_seconds() <= 300:
        finding(
            report,
            "evidence-age",
            "Supply a capture time within the preceding five minutes.",
            "/captured_at",
            unknown=True,
        )
    for field in ("context", "namespace"):
        expected = data.get("expected_" + field)
        known = identifier(expected) and identifier(data.get(field))
        if not known or data[field] != expected:
            finding(
                report,
                "scope-" + field,
                "Explicit intended and observed scope must agree.",
                "/" + field,
                unknown=not known,
            )
    if data.get("snapshot_complete") is not True:
        finding(
            report,
            "snapshot-completeness",
            "The supplied snapshot's completeness is unconfirmed.",
            "/snapshot_complete",
            unknown=True,
        )
    pod = data.get("pod")
    if pod is None:
        finding(report, "pod-missing", "Supply the selected native Pod JSON.", "/pod", unknown=True)
        return
    pod = mapping(pod)
    if pod.get("apiVersion") != "v1" or pod.get("kind") != "Pod":
        raise ValueError("one native v1 Pod required")
    metadata = mapping(pod.get("metadata"))
    bound = True
    for actual, expected in (("name", "expected_pod_name"), ("uid", "expected_pod_uid")):
        known = identifier(data.get(expected)) and identifier(metadata.get(actual))
        if not known or metadata[actual] != data[expected]:
            finding(
                report,
                "pod-identity",
                "The supplied Pod identity is missing or does not match the intended object.",
                "/pod/metadata/" + actual,
                unknown=not known,
            )
            bound = False
    if metadata.get("namespace") != data.get("expected_namespace"):
        finding(
            report,
            "pod-namespace",
            "The Pod must belong to the intended namespace.",
            "/pod/metadata/namespace",
            unknown=not identifier(metadata.get("namespace")),
        )
        bound = False
    if not identifier(metadata.get("resourceVersion")):
        finding(
            report,
            "pod-version",
            "The supplied Pod lacks a resource-version record.",
            "/pod/metadata/resourceVersion",
            unknown=True,
        )
    if not bound or any(f["code"].startswith("scope-") for f in report.findings):
        return
    spec = pod.get("spec")
    if spec is None:
        finding(report, "pod-spec", "The supplied Pod specification is missing.", "/pod/spec", unknown=True)
        return
    spec = mapping(spec)
    for flag in ("hostNetwork", "hostPID", "hostIPC"):
        boolean_risk(
            spec, flag, report, "host-namespace", "Declared host-namespace sharing needs owner review.", "/pod/spec"
        )
    security_context(spec.get("securityContext"), report, "/pod/spec/securityContext")
    names = set()
    counts = {}
    for category in ("containers", "initContainers", "ephemeralContainers"):
        containers = spec.get(category)
        if containers is None and category == "containers":
            finding(
                report,
                "containers-missing",
                "The Pod's application containers are missing.",
                "/pod/spec/containers",
                unknown=True,
            )
            return
        containers = [] if containers is None else containers
        if not isinstance(containers, list) or len(containers) > 128 or (category == "containers" and not containers):
            raise ValueError("bounded container array required")
        counts[category] = len(containers)
        for index, container in enumerate(containers):
            container = mapping(container)
            name = container.get("name")
            if not identifier(name) or name in names:
                raise ValueError("unique container identity required")
            names.add(name)
            source = f"/pod/spec/{category}/{index}/securityContext"
            context = security_context(container.get("securityContext"), report, source)
            boolean_risk(
                context,
                "privileged",
                report,
                "privileged-container",
                "Declared privileged container needs owner review.",
                source,
            )
    volumes = spec.get("volumes")
    volumes = [] if volumes is None else volumes
    if not isinstance(volumes, list) or len(volumes) > 512:
        raise ValueError("bounded volume array required")
    volume_names = set()
    for index, volume in enumerate(volumes):
        volume = mapping(volume)
        name = volume.get("name")
        if not identifier(name) or name in volume_names:
            raise ValueError("unique volume identity required")
        volume_names.add(name)
        if volume.get("hostPath") is not None:
            finding(
                report,
                "hostpath-declaration",
                "Non-null hostPath configuration is declared; read-only or unused declarations do not clear this review hold.",
                f"/pod/spec/volumes/{index}/hostPath",
            )
    report.observations.update(
        container_counts=counts,
        volume_count=len(volumes),
        review_scope="Declared fields in the supplied selected Pod only; no collection or admission test.",
        security_assurance="Not established; a reviewed input is not an isolation or compliance verdict.",
        unverified=[
            "source authenticity and live state",
            "admission and network-policy enforcement",
            "RBAC and credential/mount privilege paths",
            "capabilities, privilege escalation, seccomp and other Pod security controls",
        ],
    )


def reject_constant(_):
    raise ValueError("non-finite JSON")


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite JSON number")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--as-of", help="Explicit historical fixture time; defaults to current UTC")
    args = parser.parse_args()
    report = Report()
    try:
        raw = read_input(args.input)
        data = mapping(
            json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant, parse_float=finite_float)
        )
        if data.get("schema") != "coreweave-evidence/v1":
            raise ValueError("unsupported schema")
        now = instant(args.as_of) if args.as_of else datetime.now(timezone.utc)
        analyze(data, report, now)
        result = report.result()
        result.update(
            input_sha256=hashlib.sha256(raw).hexdigest(), evaluated_at=now.astimezone(timezone.utc).isoformat()
        )
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, OSError, RecursionError, OverflowError):
        result = {
            "status": "blocked",
            "findings": [
                {
                    "code": "invalid-input",
                    "severity": "blocker",
                    "message": "Malformed or unsupported bounded input. No evidence content echoed.",
                }
            ],
            "observations": {},
        }
    print(json.dumps(result, indent=2, allow_nan=False))
    return {"reviewed": 0, "blocked": 2, "incomplete": 3}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
