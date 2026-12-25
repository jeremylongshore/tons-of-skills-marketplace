#!/usr/bin/env python3
"""Review supplied redacted identity evidence; never load a Kubernetes client."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

from review_common import Report, finite_json_float, instant, pairs, read_input


def mapping(value):
    if not isinstance(value, dict):
        raise ValueError("object required")
    return value


def named(items, name):
    if not isinstance(items, list):
        raise ValueError("list required")
    index = {}
    for item in items:
        item = mapping(item)
        key = item["name"]
        if not isinstance(key, str) or not key or key in index:
            raise ValueError("invalid or duplicate identity")
        index[key] = item
    return index.get(name)


def recent(value, now):
    return isinstance(value, str) and 0 <= (now - instant(value)).total_seconds() <= 300


def reject_constant(_):
    raise ValueError("non-finite JSON")


def bound_record(data, record, report, now, prefix):
    if record is None:
        report.require(False, prefix + "-missing", "A matching evidence record was not supplied.", unknown=True)
        return False
    record = mapping(record)
    fresh = recent(record.get("captured_at"), now)
    report.require(fresh, prefix + "-age", "Evidence must be within the preceding five minutes.", unknown=True)
    bindings = (
        ("context", "expected_context"),
        ("server", "expected_server"),
        ("subject", "expected_subject"),
        ("credential_ref", "credential_ref"),
    )
    known = all(
        isinstance(record.get(key), str)
        and bool(record[key])
        and isinstance(data.get(expected), str)
        and bool(data[expected])
        for key, expected in bindings
    )
    scope = known and all(record[key] == data[expected] for key, expected in bindings)
    report.require(
        scope,
        prefix + "-scope",
        "Record identity, endpoint or credential reference is missing or does not match.",
        unknown=not known,
    )
    return fresh and scope


def inspect_config(data, report):
    config = data.get("kubeconfig")
    if config is None:
        report.require(False, "kubeconfig-missing", "Supply the selected redacted kubeconfig structure.", unknown=True)
        return
    config = mapping(config)
    report.require(
        config.get("apiVersion") == "v1" and config.get("kind") == "Config",
        "kubeconfig-format",
        "Unsupported kubeconfig structure.",
    )
    current = config.get("current-context")
    report.require(
        current == data["expected_context"],
        "kubeconfig-context",
        "Active context differs from the approved context.",
        unknown=current is None,
    )
    context = named(config.get("contexts", []), current)
    if context is None:
        report.require(
            False, "kubeconfig-context-missing", "The selected context is not in the supplied snapshot.", unknown=True
        )
        return
    context = mapping(context["context"])
    native_namespace = context.get("namespace")
    if native_namespace in (None, ""):
        native_namespace = "default"
    elif not isinstance(native_namespace, str):
        raise ValueError("invalid context namespace")
    namespace = data.get("namespace_override", native_namespace)
    report.require(
        namespace == data["expected_namespace"],
        "kubeconfig-namespace",
        "Effective namespace differs from the approved namespace.",
    )
    cluster = named(config.get("clusters", []), context.get("cluster"))
    user = named(config.get("users", []), context.get("user"))
    if cluster is None or user is None:
        report.require(False, "kubeconfig-reference", "The selected cluster or user is absent.", unknown=True)
        return
    settings = mapping(cluster["cluster"])
    server = settings.get("server")
    report.require(
        server == data["expected_server"],
        "kubeconfig-server",
        "Cluster endpoint is missing or differs from the approved endpoint.",
        unknown=server is None,
    )
    endpoint = urlsplit(data["expected_server"])
    report.require(
        endpoint.scheme == "https"
        and bool(endpoint.hostname)
        and endpoint.username is None
        and endpoint.password is None
        and (endpoint.port is None or 1 <= endpoint.port <= 65535)
        and not endpoint.query
        and not endpoint.fragment
        and all(ord(character) > 32 for character in data["expected_server"]),
        "endpoint-trust",
        "The approved endpoint must be an exact HTTPS URL without embedded credentials, query or fragment.",
    )
    report.require(
        settings.get("insecure-skip-tls-verify", False) is False, "tls-disabled", "Do not disable TLS verification."
    )
    tls_name = settings.get("tls-server-name", "")
    report.require(
        isinstance(tls_name, str) and (not tls_name or tls_name.casefold() == (endpoint.hostname or "").casefold()),
        "tls-name-review",
        "A different TLS certificate name requires separate trust-path review.",
    )
    report.require(
        "proxy-url" not in settings,
        "proxy-review",
        "A configured proxy requires separate endpoint and credential review.",
    )
    report.require(
        "certificate-authority-data" not in settings,
        "managed-ca-review",
        "Custom CA metadata needs managed-endpoint and trust-path review; do not remove it automatically.",
        unknown=True,
    )
    for item in config.get("clusters", []):
        report.require(
            "certificate-authority" not in mapping(item["cluster"]),
            "external-trust-file",
            "External trust files are not read by this reviewer.",
        )
    for item in config.get("users", []):
        credential = mapping(item["user"])
        report.require(
            not ({"as", "as-uid", "as-groups", "as-user-extra"} & credential.keys()),
            "impersonation-config",
            "Configured impersonation is outside this identity review; do not infer the original subject's access.",
        )
        report.require(
            not ({"exec", "auth-provider"} & credential.keys()),
            "credential-plugin",
            "Credential plugins are untrusted code and are never invoked.",
        )
        report.require(
            not ({"tokenFile", "client-certificate", "client-key"} & credential.keys()),
            "external-credential-file",
            "External credential files are never opened.",
        )
        report.require(
            not ({"password", "client-key-data", "client-certificate-data", "username"} & credential.keys()),
            "credential-format",
            "This reviewer accepts only redacted Managed Auth token evidence.",
        )
        report.require(
            credential.get("token") == "REDACTED",
            "credential-redaction",
            "Supply a Managed Auth token field redacted to the literal REDACTED before inspection.",
            unknown="token" not in credential,
        )


def analyze(data, report, now):
    report.observations.update(authentication="unknown", authorization="unknown", credential_execution="not attempted")
    report.observations["source_pointers"] = {
        "target": "/expected_context, /expected_namespace, /expected_organization, /expected_server, /expected_subject",
        "config": "/kubeconfig",
        "authentication": "/authentication",
        "authorization": "/authorization",
        "permission": "/requested_permission",
    }
    report.observations["captured_at"] = {
        key: instant(record["captured_at"]).isoformat()
        for key, record in (
            ("snapshot", data),
            ("authentication", data.get("authentication")),
            ("authorization", data.get("authorization")),
        )
        if isinstance(record, dict) and record.get("captured_at") is not None
    }
    report.observations["snapshot_complete"] = data.get("snapshot_complete") is True
    report.require(
        recent(data.get("captured_at"), now),
        "evidence-age",
        "Snapshot must be within the preceding five minutes.",
        unknown=True,
    )
    for key in ("context", "namespace", "organization"):
        expected = data.get("expected_" + key)
        if not isinstance(expected, str) or not expected:
            raise ValueError("explicit expected scope required")
        observed = data.get(key)
        report.require(
            observed == expected,
            "scope-" + key,
            "Supplied observed and approved scope must agree.",
            unknown=observed is None,
        )
    report.require(
        data.get("snapshot_complete") is True,
        "snapshot-completeness",
        "Incomplete identity evidence cannot establish access.",
        unknown=True,
    )
    inspect_config(data, report)
    auth = data.get("authentication")
    auth_ok = bound_record(data, auth, report, now, "authentication")
    expired = data.get("credential_expires_at")
    if expired is not None and instant(expired) <= now:
        report.require(
            False, "authentication-expired", "Supplied expiry is past; request credential renewal, not wider RBAC."
        )
        report.observations["authentication"] = "expired in supplied metadata"
        auth_ok = False
    revoked = data.get("credential_revoked")
    if revoked is not None and not isinstance(revoked, bool):
        raise ValueError("revocation flag must be boolean")
    if revoked is True:
        report.require(
            False, "authentication-revoked", "Supplied credential is revoked; wider permissions do not repair it."
        )
        report.observations["authentication"] = "revoked in supplied metadata"
        auth_ok = False
    if auth_ok:
        state = auth.get("state", "unknown")
        if state not in {"authenticated", "unauthenticated", "unknown"}:
            raise ValueError("unsupported authentication state")
        auth_ok = state == "authenticated"
        report.require(
            auth_ok,
            "authentication-unverified",
            "Authentication is not established for the approved subject.",
            unknown=state == "unknown",
        )
        if auth_ok:
            report.observations["authentication"] = "authenticated in supplied evidence"
    status = data.get("http_status")
    if status is not None and (isinstance(status, bool) or not isinstance(status, int) or not 100 <= status <= 599):
        raise ValueError("invalid HTTP status")
    if status == 401:
        report.require(
            False,
            "authentication-route",
            "A 401 needs authentication-method and endpoint review; do not infer token expiry or grant access.",
        )
    if status is not None and not 200 <= status < 300 and status not in {401, 403}:
        report.require(
            False,
            "request-outcome",
            "The supplied request failed or redirected; the access decision alone does not explain it.",
            unknown=True,
        )
    authorization = data.get("authorization")
    authz_ok = bound_record(data, authorization, report, now, "authorization")
    if status == 403 and (not auth_ok or not authz_ok):
        report.require(
            False,
            "ambiguous-forbidden",
            "A bare 403 cannot distinguish credential failure from missing permissions.",
            unknown=True,
        )
    request = data.get("requested_permission")
    if request is None:
        report.require(
            False,
            "permission-missing",
            "Supply the exact approved read action before requesting permissions.",
            unknown=True,
        )
        return
    request = mapping(request)
    groups = {
        "pods": "",
        "events": "",
        "deployments": "apps",
        "replicasets": "apps",
        "resourcequotas": "",
        "persistentvolumeclaims": "",
    }
    report.require(
        set(request) == {"namespace", "verb", "group", "resource"}
        and request.get("namespace") == data["expected_namespace"]
        and request.get("verb") in {"get", "list", "watch"}
        and request.get("resource") in groups
        and request.get("group") == groups.get(request.get("resource"))
        and not request.get("subresource")
        and not request.get("name"),
        "permission-scope",
        "Only the exact approved namespaced diagnostic read is eligible; no secrets, cluster-wide or mutating grant.",
    )
    if not authz_ok:
        return
    if authorization.get("review") is None:
        report.require(
            False, "authorization-result-missing", "The access-review response was not supplied.", unknown=True
        )
        return
    review = mapping(authorization["review"])
    report.require(
        review.get("kind") == "SelfSubjectAccessReview" and review.get("apiVersion") == "authorization.k8s.io/v1",
        "authorization-format",
        "Require a supplied SelfSubjectAccessReview result, not a failed impersonation or review request.",
    )
    attributes = mapping(mapping(review.get("spec")).get("resourceAttributes"))
    report.require(
        attributes == request, "authorization-action", "The supplied decision is for a different action or namespace."
    )
    if review.get("status") is None:
        report.require(
            False,
            "authorization-result-missing",
            "A request without a response status is not an access decision.",
            unknown=True,
        )
        return
    decision = mapping(review["status"])
    allowed, denied = decision.get("allowed"), decision.get("denied", False)
    if allowed is None:
        report.require(
            False, "authorization-result-missing", "No allowed/not-allowed result was supplied.", unknown=True
        )
        return
    if not isinstance(allowed, bool) or not isinstance(denied, bool) or (allowed and denied):
        raise ValueError("invalid authorization decision")
    error = decision.get("evaluationError", "")
    if not isinstance(error, str):
        raise ValueError("invalid evaluation error")
    report.require(
        not error,
        "authorization-evaluation",
        "The supplied authorization evaluation has an error; do not treat it as a clean decision.",
        unknown=True,
    )
    report.require(
        not (allowed and status == 403),
        "authorization-response-conflict",
        "The supplied allowed decision does not explain an observed 403; investigate the conflicting evidence.",
        unknown=True,
    )
    # No allowed/denied observation or grant request survives a scope, age or trust gap.
    if not auth_ok or report.findings:
        return
    report.observations["authorization"] = (
        "allowed in supplied decision" if allowed else "not allowed in supplied decision"
    )
    if not allowed:
        report.require(
            False, "authorization-denied", "The supplied authorization check did not allow the requested read."
        )
        report.observations["minimum_permission_request"] = {
            "source_pointer": "/requested_permission",
            "scope": "approved namespace only",
            "apply": False,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--as-of", help="Fixture replay time only; defaults to current UTC")
    args = parser.parse_args()
    report = Report()
    try:
        raw = read_input(args.input)
        data = json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant, parse_float=finite_json_float)
        if mapping(data).get("schema") != "coreweave-evidence/v1":
            raise ValueError("unsupported schema")
        now = instant(args.as_of) if args.as_of else datetime.now(timezone.utc)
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
