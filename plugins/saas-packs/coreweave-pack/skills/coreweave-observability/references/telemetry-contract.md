# GPU gauge telemetry contract

Community-contributed; not affiliated with, endorsed by, or sponsored by CoreWeave, Inc.

This helper reviews an existing, supplied query snapshot. It does not collect,
authenticate or execute it. All fixtures are synthetic; keep real evidence and
its origin/approval record private. Native Prometheus JSON may contain tenant
identities even though the report does not repeat them.

## Inputs

One JSON file, at most 4 MB, using `schema: coreweave-evidence/v1`:

| Field | Meaning |
| --- | --- |
| `captured_at`, `snapshot_complete` | UTC collection time and completeness assertion. Capture must be within the preceding five minutes, with no future date. |
| `context`, `expected_context`, `namespace`, `expected_namespace` | Explicit observed/approved scope; no default fallback. These assertions do not independently prove account identity. |
| `expected_pod`, `expected_pod_uid`, `expected_container` | Exact workload incarnation. A same-name replacement Pod is different evidence. |
| `expected_datasource`, `response_sources` | Non-secret approved datasource reference and one matching reference for each of the three responses. Matching labels cannot prove actual origin. |
| `expected_metric`, `metric_metadata` | Gauge name plus supplied `name`, `type: gauge`, `unit`, `source`, `valid_min`, `valid_max`. Review the real field semantics/version before supplying this contract. |
| `window` | Numeric UNIX seconds `start`, `end`, `step_seconds`. Positive step, at most one hour and 3–3,601 evaluation points; end must be within the preceding five minutes. |
| `max_sample_age_seconds` | Explicit positive bound up to 300 seconds for source age at each evaluation point; a review policy, not a vendor guarantee. |
| `scope_mode` | `full_gpu` only. Shared/MIG attribution is unsupported and remains incomplete. This assertion is not proof of exclusive GPU ownership. |
| `label_map` | Seven distinct non-reserved native label names for `uuid`, `namespace`, `pod`, `pod_uid`, `container`, `job`, `instance`. Discover actual labels; do not invent missing ones or use metric metadata labels as identity. |
| `assignments` | Nonempty inventory of those seven identities plus UTC `valid_from`/`valid_until`, covering the whole reviewed window. One reviewed assignment per GPU. |
| `value_response` | Existing native HTTP API success response with `data.resultType: matrix`, expected metric name and scoped float gauge series. |
| `timestamp_response` | Paired native range response for `timestamp` of the same raw selector, with the same datasource/filter/range/step; sample values are source timestamps in UNIX seconds. This supported expression drops the raw metric-name label. |
| `up_response` | Native range response for the selected exporters' `up` series, matched through job/instance; every supplied state must be zero or one. |

The helper does not run or parse PromQL. Preserve the actual queries, datasource,
request parameters and source provenance in the private collection record. Do
not substitute `time()` or the range query's evaluation timestamps for the paired
source values. Counter rates, aggregates, native histograms, arbitrary MCP wrappers
and instant vectors need another contract; they are not silently converted.

Every response must have complete expected cardinality, without foreign or
duplicate series. All float pairs are `[numeric_evaluation_time, "value"]` on
the exact requested grid, unique and ordered. Missing points or unsupported
histogram content are gaps, not zero. Query errors, warnings and informational
annotations need review and their fields must be string lists; successfully
returned partial data is not enough.

## Units and timestamps are separate evidence

Supported unit labels are `percent`, `ratio`, `bytes`, `MiB`, `celsius`, `watts`
and `seconds`. Percent uses domain 0–100 and ratio 0–1; other domains must be
explicit, finite and appropriate to the reviewed field. Byte/memory/power/time
domains cannot begin below zero. No unit conversion, counter derivative,
sentinel replacement or clamping occurs. Non-finite or out-of-domain samples
are refused. These bounds describe valid data, not service alert thresholds.

The unit and domain come from supplied reviewed metadata. The helper cannot
prove that a collector's declared type/unit is physically correct. NVIDIA's
exporter can use configured types without validating their field semantics;
names and aliases are not an independent unit authority. An empty/unknown unit
must stay unknown until the owner reviews the applicable field/source version.

Range-query evaluation time is not source-sample time. The paired source values
must be no later than evaluation time, no older than the explicit sample-age
bound, monotonic, and within the assignment's validity interval. Labels, grids
and datasource references must agree before samples are interpreted.
Repeated source timestamps are allowed only with the same raw gauge value;
conflicting pairs need recollection rather than an invented merged observation.

Fresh Prometheus samples still do not establish fresh underlying GPU measurement:
an exporter can scrape a cached DCGM value. This report always leaves
`measurement_cache_freshness` unestablished. Establish deeper field/watch/cache
evidence separately before relying on the value for a hardware or workload claim.

## Results and failure boundaries

For a complete supported window the report emits one row per assignment: private
source pointers, sample count, minimum/maximum/mean, supplied unit and reported
zero count. It does not average different GPUs. A reported-zero series means
the supplied values at the reviewed points were zero; it does not establish
idle allocation, no work between samples, healthy hardware or avoidable charges.
`sample_count` and the mean describe query evaluation points;
`distinct_source_samples` counts their distinct Prometheus source timestamps.
Neither count establishes independent physical measurements or fresh DCGM values.

Any scope/coverage/age/metadata gap suppresses all coverage statistics, including
zero totals. A cleanly scoped `up=0` observation can report collector failure;
it is not a GPU failure verdict. Workload health and savings are always
`not established`. Exit 0 is a bounded contract pass, never production approval.
Malformed/deep/duplicate-key/non-finite/oversized JSON is refused without echoing
input. The only intentional input read is the explicit file; fields naming
other files, credentials or commands are untrusted data and never followed.

Keep underlying inputs, hashes and actual collection results private. Source
pointers and matching caller labels do not authenticate provenance, owners,
permissions or actual backend identity. Python-prefix permissions alone are not
a universal runtime sandbox; execute only the packaged reviewer.

## Sources and requirement trace

Public primary references checked 2026-12-01; original implementation, no
proprietary CoreWeave skill text, scripts or Terraform copied:

- [Prometheus HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): native range matrices, timestamp/string-value pairs, query errors and annotations.
- [Prometheus staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness): evaluation times and lookback selection differ from source-sample time.
- [Prometheus timestamp function](https://prometheus.io/docs/prometheus/latest/querying/functions/#timestamp): source timestamps rather than query evaluation time.
- [NVIDIA exporter metrics](https://docs.nvidia.com/datacenter/dcgm/latest/reference/dcgm-exporter-metrics.html): field/version/type/alias and runtime-emission boundaries.
- [NVIDIA fields and watches](https://docs.nvidia.com/datacenter/dcgm/latest/learn/core-services/fields-and-watches.html): watched fields/cache evidence remains distinct from a scrape.
- [CoreWeave Mission Control tools](https://docs.coreweave.com/observability/mission-control-mcp/reference/tools): discover the actual datasource and bounded authorized reads; no connector is invoked here.

| Requirement | Added evidence / remaining limit |
| --- | --- |
| REQ-CW-S16-1 | Scoped datasource/GPU/workload/exporter inventory, source pointers, time-grid/assignment and freshness checks; caller provenance is not authenticated. |
| REQ-CW-S16-2 | Per-GPU usable query coverage, observed collector failure or unknown; complete hardware/measurement/alert health is not established. Broader acceptance remains partial. |
| REQ-CW-S16-3 | Separate empty, missing, reported-zero, stale-source/fresh-evaluation, wrong-GPU/UID, duplicate, sentinel and non-finite fixtures. |
| REQ-CW-S16-4 | No client, network fetch, process launch, collector installation or mutation; actual CLI side-effect tests. |
| REQ-CW-S16-5 | Self-contained common module, installed-skill test and reference checks; runtime agent permission enforcement remains unverified. |

Model judgments, live compatibility, alert delivery/restoration, deeper cache
freshness and a whole-platform monitoring verdict are NOT RUN/unproved. The
parent acceptance issue remains open; fixtures do not close these criteria.
