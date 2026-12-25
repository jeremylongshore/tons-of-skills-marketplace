#!/usr/bin/env python3
"""Classify supported signals in one supplied Pod snapshot; never collect or recover."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re

from review_common import Report, instant, pairs, read_input

CUDA_OOM = re.compile(r"^(?:(?:torch(?:\.cuda)?\.)?OutOfMemoryError|RuntimeError): CUDA out of memory\b", re.I)
NEXT = {
    "host-memory-termination": "Review same-container host memory limits, usage and termination context; GPU size is not a host-memory diagnosis.",
    "cuda-allocation-error": "Review the same attempt's GPU memory, model/batch shape and allocator evidence; this does not establish a hardware fault.",
    "image-pull-backoff": "Review the pinned image, registry availability and credential scope without printing credentials.",
    "container-restart-backoff": "Review the preceding same-container termination and bounded logs; a restart does not establish hardware failure.",
    "scheduling-blocked": "Review selected Pod scheduling events, requests, quota, placement, taints and PVC binding before changing capacity.",
    "storage-mount-failure": "Review the selected volume/PVC, binding, access mode and storage-controller evidence without changing mounts.",
}


def obj(value):
    if not isinstance(value, dict):
        raise ValueError("object required")
    return value


def selected(items, name):
    if not isinstance(items, list):
        raise ValueError("list required")
    indexed = {}
    for item in items:
        item = obj(item)
        key = item["name"]
        if not isinstance(key, str) or not key or key in indexed:
            raise ValueError("invalid or duplicate name")
        indexed[key] = item
    return indexed.get(name)


def fresh(value, now, report, code):
    valid = isinstance(value, str) and 0 <= (now - instant(value)).total_seconds() <= 300
    report.require(valid, code, "Dated evidence must be within the preceding five minutes.", unknown=True)
    return valid


def analyze(data, report, now):
    report.observations.update(
        failure_signals=[], root_cause="unknown", workload_health="not established", recovery_authorized=False
    )
    fresh(data.get("captured_at"), now, report, "evidence-age")
    for key in ("context", "namespace"):
        expected = data.get("expected_" + key)
        report.require(
            isinstance(expected, str) and bool(expected) and data.get(key) == expected,
            "scope-" + key,
            "Explicit intended and observed scope must agree.",
        )
    report.require(
        data.get("snapshot_complete") is True,
        "snapshot-completeness",
        "A partial snapshot cannot establish a classified observation.",
        unknown=True,
    )
    for key in ("expected_pod_name", "expected_pod_uid", "container"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise ValueError("explicit target required")
    if data.get("pod") is None:
        report.require(
            False,
            "pod-missing",
            "Supply the selected Pod; pre-admission/authentication failures need a separate review.",
            unknown=True,
        )
        return
    pod = obj(data["pod"])
    meta = obj(pod.get("metadata"))
    report.require(
        pod.get("kind") == "Pod" and pod.get("apiVersion") == "v1", "pod-format", "Require a native v1 Pod snapshot."
    )
    report.require(
        meta.get("name") == data["expected_pod_name"]
        and meta.get("uid") == data["expected_pod_uid"]
        and meta.get("namespace") == data["expected_namespace"],
        "pod-scope",
        "Pod name, UID and namespace must match the approved target.",
    )
    container = selected(obj(pod.get("spec")).get("containers", []), data["container"])
    report.require(
        container is not None,
        "container-missing",
        "Selected regular container is absent; init/ephemeral containers need separate review.",
        unknown=True,
    )
    status = obj(pod.get("status"))
    report.require(
        status.get("phase") in {"Pending", "Running", "Succeeded", "Failed", "Unknown"},
        "pod-phase",
        "The Pod phase is missing or unsupported.",
    )
    current = selected(status.get("containerStatuses", []), data["container"])
    report.require(
        current is not None or status.get("phase") == "Pending",
        "container-status-missing",
        "Selected container status is missing.",
        unknown=True,
    )
    signals = []

    def add(kind, pointer):
        signals.append(
            {
                "class": kind,
                "source_pointer": pointer,
                "interpretation": "observation in supplied evidence; not a root-cause or current-health verdict",
            }
        )

    if current is not None:
        index = status["containerStatuses"].index(current)
        prefix = f"/pod/status/containerStatuses/{index}"
        restart = current.get("restartCount")
        if isinstance(restart, bool) or not isinstance(restart, int) or not 0 <= restart <= 1_000_000_000:
            raise ValueError("invalid restart count")
        for field in ("state", "lastState"):
            state = obj(current.get(field, {}))
            if not set(state) <= {"running", "waiting", "terminated"} or len(state) > 1:
                raise ValueError("contradictory container state")
            for value in state.values():
                obj(value)
            if field == "state":
                report.require(
                    bool(state), "container-state-missing", "Current container state is missing.", unknown=True
                )
            termination = state.get("terminated")
            if termination is not None:
                termination = obj(termination)
                if termination.get("reason") == "OOMKilled":
                    fresh(termination.get("finishedAt"), now, report, "termination-age")
                    add("host-memory-termination", prefix + f"/{field}/terminated")
            waiting = state.get("waiting")
            if field == "state" and waiting is not None:
                reason = obj(waiting).get("reason")
                if reason in {"ErrImagePull", "ImagePullBackOff"}:
                    add("image-pull-backoff", prefix + "/state/waiting")
                if reason == "CrashLoopBackOff":
                    add("container-restart-backoff", prefix + "/state/waiting")

    conditions = status.get("conditions", [])
    if not isinstance(conditions, list):
        raise ValueError("conditions list required")
    scheduled = [obj(c) for c in conditions if obj(c).get("type") == "PodScheduled"]
    if len(scheduled) > 1:
        raise ValueError("duplicate scheduling condition")
    if scheduled and scheduled[0].get("status") == "False" and scheduled[0].get("reason") == "Unschedulable":
        report.require(
            status.get("phase") == "Pending",
            "scheduling-conflict",
            "An unschedulable observation conflicts with the supplied Pod phase.",
        )
        add("scheduling-blocked", f"/pod/status/conditions/{conditions.index(scheduled[0])}")

    events = data.get("events")
    if events is not None:
        events = obj(events)
        report.require(
            not obj(events.get("metadata", {})).get("continue"),
            "events-incomplete-page",
            "An EventList with a continuation token is incomplete.",
            unknown=True,
        )
        report.require(
            events.get("kind") == "EventList" and events.get("apiVersion") == "v1",
            "events-format",
            "Require a selected core/v1 EventList.",
        )
        items = events.get("items")
        if not isinstance(items, list) or len(items) > 1000:
            raise ValueError("bounded event list required")
        for index, event in enumerate(items):
            event = obj(event)
            report.require(
                event.get("kind") == "Event" and event.get("apiVersion") == "v1",
                "event-format",
                "Require native core/v1 events.",
            )
            target = obj(event.get("involvedObject"))
            report.require(
                target.get("kind") == "Pod"
                and target.get("name") == data["expected_pod_name"]
                and target.get("uid") == data["expected_pod_uid"]
                and target.get("namespace") == data["expected_namespace"],
                "event-scope",
                "Each supplied event must refer to the selected Pod UID and namespace.",
            )
            series = event.get("series")
            stamp = (
                obj({} if series is None else series).get("lastObservedTime")
                or event.get("eventTime")
                or event.get("lastTimestamp")
            )
            fresh(stamp, now, report, "event-age")
            if event.get("reason") in {"FailedMount", "FailedAttachVolume"}:
                add("storage-mount-failure", f"/events/items/{index}")
            if event.get("reason") == "FailedScheduling":
                add("scheduling-blocked", f"/events/items/{index}")

    application = data.get("application")
    if application is not None:
        application = obj(application)
        matched = (
            current is not None
            and application.get("pod_uid") == data["expected_pod_uid"]
            and application.get("container") == data["container"]
            and type(application.get("restart_count")) is int
            and application["restart_count"] == current["restartCount"]
        )
        report.require(
            matched,
            "application-scope",
            "The application excerpt must bind to the selected Pod UID, container and restart count.",
        )
        fresh(application.get("captured_at"), now, report, "application-age")
        text = application.get("text")
        if not isinstance(text, str) or len(text.encode("utf-8")) > 64_000:
            raise ValueError("bounded text excerpt required")
        if matched:
            for index, line in enumerate(text.splitlines()):
                if CUDA_OOM.match(line.strip()):
                    add("cuda-allocation-error", "/application/text")
                    signals[-1]["line"] = index + 1
                    break

    # Scope, freshness or completeness gaps must never escape as a classified verdict.
    if report.findings:
        return
    if not signals:
        report.require(
            False,
            "no-supported-failure-signal",
            "No supported failure signal; obtain scoped evidence, never infer healthy hardware or reset from a restart.",
            unknown=True,
        )
        return
    report.observations["failure_signals"] = signals
    report.observations["next_collection"] = [NEXT[kind] for kind in sorted({s["class"] for s in signals})]


def nonfinite(_):
    raise ValueError("nonfinite JSON")


def finite_float(value):
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError("nonfinite JSON")
    return parsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--as-of", help="Fixture replay time only; defaults to current UTC")
    args = parser.parse_args()
    try:
        raw = read_input(args.input)
        data = obj(json.loads(raw, object_pairs_hook=pairs, parse_constant=nonfinite, parse_float=finite_float))
        if data.get("schema") != "coreweave-evidence/v1":
            raise ValueError("unsupported schema")
        now = instant(args.as_of) if args.as_of else datetime.now(timezone.utc)
        report = Report()
        analyze(data, report, now)
        result = report.result()
        result.update(input_sha256=hashlib.sha256(raw).hexdigest(), evaluated_at=now.isoformat())
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, OSError, RecursionError):
        result = {
            "status": "blocked",
            "findings": [
                {
                    "code": "invalid-input",
                    "severity": "blocker",
                    "message": "Malformed evidence; no input content echoed.",
                }
            ],
            "observations": {},
        }
    print(json.dumps(result, indent=2, allow_nan=False))
    return {"reviewed": 0, "blocked": 2, "incomplete": 3}[result["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
