#!/usr/bin/env python3
"""Review supplied gauge coverage, Prometheus sample age and collector state offline."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

from review_common import Report, instant, pairs, read_input

IDENTITY = ("uuid", "namespace", "pod", "pod_uid", "container", "job", "instance")
UNITS = {"percent", "ratio", "bytes", "MiB", "celsius", "watts", "seconds"}


def obj(value):
    if not isinstance(value, dict):
        raise ValueError("object required")
    return value


def num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("finite number required")
    return value


def fresh(value, now):
    return isinstance(value, str) and 0 <= (now - instant(value)).total_seconds() <= 300


def matrix(data, key, report):
    if data.get(key) is None:
        report.require(False, key + "-missing", "A required range-query response is missing.", unknown=True)
        return []
    response = obj(data[key])
    report.require(
        response.get("status") == "success",
        key + "-collector-error",
        "Query collection failed or is unconfirmed.",
        unknown=True,
    )
    for field in ("warnings", "infos"):
        annotations = response.get(field, [])
        if not isinstance(annotations, list) or not all(isinstance(item, str) for item in annotations):
            raise ValueError("annotation string list required")
        report.require(
            not annotations, key + "-annotations", "Query annotations need separate coverage review.", unknown=True
        )
    payload = obj(response.get("data", {}))
    report.require(
        payload.get("resultType") == "matrix",
        key + "-format",
        "A single vector, scalar or histogram is not this range contract.",
        unknown=True,
    )
    results = payload.get("result", [])
    if not isinstance(results, list):
        raise ValueError("result list required")
    return results if payload.get("resultType") == "matrix" else []


def index_series(results, fields, label_map, expected, report, prefix, metric_name=None):
    indexed = {}
    for index, series in enumerate(results):
        series = obj(series)
        labels = obj(series.get("metric"))
        if not all(isinstance(k, str) and isinstance(v, str) for k, v in labels.items()):
            raise ValueError("string labels required")
        if metric_name is not None:
            report.require(
                labels.get("__name__") == metric_name,
                prefix + "-metric",
                "Series metric differs from the reviewed contract.",
            )
        elif prefix == "timestamp":
            report.require(
                not labels.get("__name__"),
                "timestamp-metric",
                "A raw metric name does not match the supported timestamp-expression response.",
            )
        report.require(
            not any(labels.get(k) for k in ("GPU_I_ID", "GPU_I_PROFILE", "MIG_UUID")),
            "sharing-mode",
            "MIG/shared-device attribution needs a separate contract.",
            unknown=True,
        )
        known = all(labels.get(label_map[field]) for field in fields)
        report.require(known, prefix + "-identity", "Required resource/exporter labels are missing.", unknown=True)
        if not known:
            continue
        identity = tuple(labels[label_map[field]] for field in fields)
        report.require(
            identity in expected, prefix + "-scope", "Series is outside the approved resource/exporter inventory."
        )
        report.require(
            identity not in indexed,
            prefix + "-duplicate",
            "Duplicate series must not be averaged or silently deduplicated.",
        )
        indexed[identity] = (index, series)
    report.require(
        set(indexed) == expected,
        prefix + "-coverage",
        "Some expected series are missing or extra series were returned.",
        unknown=True,
    )
    return indexed


def points(series, grid, report, code):
    values = series.get("values")
    report.require(
        isinstance(values, list) and bool(values) and not series.get("histograms"),
        code + "-samples",
        "Required float samples are absent or unsupported.",
        unknown=True,
    )
    if not isinstance(values, list) or not values:
        return None
    parsed = []
    stamps = []
    for pair in values:
        if not isinstance(pair, list) or len(pair) != 2 or not isinstance(pair[1], str):
            raise ValueError("native timestamp/string-value pair required")
        stamp = num(pair[0])
        value = float(pair[1])
        if not math.isfinite(value):
            report.require(False, code + "-nonfinite", "Non-finite samples are invalid, never measured zero.")
            return None
        stamps.append(stamp)
        parsed.append(value)
    report.require(
        stamps == sorted(set(stamps)), code + "-order", "Sample timestamps must be unique and chronological."
    )
    aligned = len(stamps) == len(grid) and all(abs(a - b) <= 1e-6 for a, b in zip(stamps, grid))
    report.require(aligned, code + "-grid", "Samples do not cover the exact reviewed evaluation grid.", unknown=True)
    return parsed if aligned else None


def analyze(data, report, now):
    report.observations.update(
        telemetry_condition="unknown",
        coverage=[],
        workload_health="not established",
        measurement_cache_freshness="not established",
        savings="not established",
    )
    report.require(
        fresh(data.get("captured_at"), now),
        "evidence-age",
        "Snapshot must be within the preceding five minutes.",
        unknown=True,
    )
    for key in ("context", "namespace"):
        expected = data.get("expected_" + key)
        report.require(
            isinstance(expected, str) and bool(expected) and data.get(key) == expected,
            "scope-" + key,
            "Explicit intended and observed scope must agree.",
        )
    for key in ("expected_pod", "expected_pod_uid", "expected_container", "expected_metric"):
        if not isinstance(data.get(key), str) or not data[key]:
            raise ValueError("explicit target and metric required")
    report.require(
        data.get("snapshot_complete") is True,
        "snapshot-completeness",
        "A partial snapshot cannot establish coverage.",
        unknown=True,
    )
    datasource = data.get("expected_datasource")
    sources = obj(data.get("response_sources", {}))
    known_sources = (
        isinstance(datasource, str)
        and bool(datasource)
        and all(
            isinstance(sources.get(key), str) and bool(sources[key])
            for key in ("value_response", "timestamp_response", "up_response")
        )
    )
    report.require(
        known_sources
        and all(sources[key] == datasource for key in ("value_response", "timestamp_response", "up_response")),
        "datasource-scope",
        "Every response must identify the same approved datasource; references do not authenticate their origin.",
        unknown=not known_sources,
    )
    report.require(
        data.get("scope_mode") == "full_gpu",
        "sharing-mode",
        "This contract requires whole-device attribution; sharing/MIG needs separate review.",
        unknown=True,
    )
    window = obj(data.get("window"))
    start, end, step = [num(window[key]) for key in ("start", "end", "step_seconds")]
    if not 0 < step <= end - start <= 3600:
        raise ValueError("bounded window required")
    count = math.floor((end - start) / step + 1e-9) + 1
    if not 3 <= count <= 3601:
        raise ValueError("three to 3601 evaluation points required")
    grid = [start + i * step for i in range(count)]
    report.require(
        0 <= now.timestamp() - end <= 300, "window-age", "The requested window is stale or future-dated.", unknown=True
    )
    max_age = num(data.get("max_sample_age_seconds"))
    if not 0 < max_age <= 300:
        raise ValueError("explicit sample-age bound required")
    metadata = obj(data.get("metric_metadata"))
    report.require(
        metadata.get("name") == data["expected_metric"], "metadata-metric", "Metric metadata names a different field."
    )
    report.require(
        metadata.get("type") == "gauge",
        "metadata-type",
        "Counter/rate/histogram semantics need a separate contract.",
        unknown=True,
    )
    unit = metadata.get("unit")
    report.require(
        isinstance(unit, str)
        and unit in UNITS
        and isinstance(metadata.get("source"), str)
        and bool(metadata["source"]),
        "metadata-unit",
        "Supply reviewed unit/field documentation; do not infer units from a metric name.",
        unknown=True,
    )
    low, high = num(metadata.get("valid_min")), num(metadata.get("valid_max"))
    if low >= high:
        raise ValueError("reviewed domain required")
    report.require(
        (unit != "percent" or (low, high) == (0, 100))
        and (unit != "ratio" or (low, high) == (0, 1))
        and (unit not in {"bytes", "MiB", "watts", "seconds"} or low >= 0),
        "unit-domain",
        "Unit and supported numeric domain disagree.",
    )
    label_map = obj(data.get("label_map"))
    if (
        set(label_map) != set(IDENTITY)
        or not all(isinstance(v, str) and v and not v.startswith("__") for v in label_map.values())
        or len(set(label_map.values())) != len(IDENTITY)
    ):
        raise ValueError("explicit distinct label mapping required")
    assignments = data.get("assignments")
    if not isinstance(assignments, list) or not assignments:
        raise ValueError("explicit inventory required")
    expected = set()
    bounds = []
    for assignment in assignments:
        assignment = obj(assignment)
        if not all(isinstance(assignment.get(k), str) and assignment[k] for k in IDENTITY):
            raise ValueError("complete assignment required")
        identity = tuple(assignment[k] for k in IDENTITY)
        report.require(
            not any(identity[0] == other[0] for other in expected),
            "assignment-duplicate",
            "A GPU must have one reviewed whole-device assignment.",
        )
        expected.add(identity)
        report.require(
            assignment["namespace"] == data["expected_namespace"]
            and assignment["pod"] == data["expected_pod"]
            and assignment["pod_uid"] == data["expected_pod_uid"]
            and assignment["container"] == data["expected_container"],
            "assignment-scope",
            "GPU assignment differs from the approved workload incarnation.",
        )
        valid_from, valid_until = (
            instant(assignment["valid_from"]).timestamp(),
            instant(assignment["valid_until"]).timestamp(),
        )
        report.require(
            valid_from <= start <= end <= valid_until,
            "assignment-window",
            "Assignment does not cover the reviewed window.",
            unknown=True,
        )
        bounds.append((identity, valid_from, valid_until))
    if report.findings:
        return
    values = index_series(
        matrix(data, "value_response", report), IDENTITY, label_map, expected, report, "value", data["expected_metric"]
    )
    timestamps = index_series(
        matrix(data, "timestamp_response", report), IDENTITY, label_map, expected, report, "timestamp"
    )
    exporters = {identity[-2:] for identity in expected}
    up = index_series(
        matrix(data, "up_response", report), ("job", "instance"), label_map, exporters, report, "up", "up"
    )
    if report.findings:
        return
    coverage = []
    down = False
    for assignment_index, (identity, valid_from, valid_until) in enumerate(bounds):
        value_index, series = values[identity]
        timestamp_index, timestamp_series = timestamps[identity]
        up_index, up_series = up[identity[-2:]]
        samples = points(series, grid, report, "value")
        sources = points(timestamp_series, grid, report, "timestamp")
        collector = points(up_series, grid, report, "up")
        if samples is None or sources is None or collector is None:
            continue
        report.require(
            all(low <= v <= high for v in samples),
            "sample-domain",
            "Out-of-domain values or exporter sentinels are invalid, never clamped to zero.",
        )
        report.require(
            all(
                0 <= at - source <= max_age and valid_from <= source <= valid_until for at, source in zip(grid, sources)
            ),
            "source-sample-age",
            "Recent evaluation times do not establish fresh source samples.",
            unknown=True,
        )
        report.require(sources == sorted(sources), "source-order", "Source sample time went backwards.")
        source_values = {}
        consistent = True
        for source, value in zip(sources, samples):
            if source in source_values and source_values[source] != value:
                consistent = False
            source_values[source] = value
        report.require(
            consistent,
            "source-value-conflict",
            "One raw source sample timestamp is paired with conflicting gauge values.",
        )
        report.require(
            all(v in (0, 1) for v in collector), "up-domain", "Collector state must be supplied as zero or one."
        )
        if 0 in collector:
            down = True
            report.require(
                False,
                "collector-down",
                "Collector reported a failed scrape; do not interpret missing data as zero GPU activity.",
            )
        coverage.append(
            {
                "assignment_pointer": f"/assignments/{assignment_index}",
                "value_pointer": f"/value_response/data/result/{value_index}",
                "timestamp_pointer": f"/timestamp_response/data/result/{timestamp_index}",
                "up_pointer": f"/up_response/data/result/{up_index}",
                "sample_count": len(samples),
                "distinct_source_samples": len(source_values),
                "reported_zero_samples": samples.count(0),
                "minimum": min(samples),
                "maximum": max(samples),
                "mean": math.fsum(v / len(samples) for v in samples),
                "unit": unit,
            }
        )
    if report.findings:
        if down and {f["code"] for f in report.findings} == {"collector-down"}:
            report.observations["telemetry_condition"] = "observed collector failure"
        return
    report.observations.update(
        telemetry_condition="usable supplied query coverage",
        coverage=coverage,
        expected_gpus=len(assignments),
        evaluation_points=count,
        aggregation_basis="query evaluation points; not independent physical measurements",
        reported_zero_series=sum(c["reported_zero_samples"] == count for c in coverage),
    )


def finite_float(value):
    return num(float(value))


def nonfinite(_):
    raise ValueError("nonfinite JSON")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--as-of", help="Historical fixture replay only; defaults to current UTC")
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
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, OSError, OverflowError, RecursionError):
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
