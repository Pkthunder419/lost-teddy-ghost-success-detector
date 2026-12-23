# Ghost Success Detector — public alpha

An offline reconciliation CLI for asking **did “success” actually happen before we said it did?** Independent business-operation evidence is compared with the success claim. A transfer UI might report "completed" even when the recipient never connected or the credit ledger never committed. HTTP 200s, retry counts and green builds cannot alone establish the intended business outcome.

## Run

Python 3.10+, standard library only. No installations, HTTP requests, databases, credentials, or production adapters.

```sh
python ghost_success.py fixtures/example.json
python -m unittest discover -s tests -v
```

The example is entirely synthetic and intentionally fails: the buyer-connected receipt predates the UI success, but the ledger receipt commits ten seconds afterward.

Exit codes: 0 supported by supplied evidence; 1 definite policy violation conditional on the supplied evidence; 2 malformed input; 3 ambiguous or incomplete evidence. Output is deterministic JSON.

### GitHub Actions (Linux runner)

The local composite action has no dependencies, writes nothing, and uses no network or credentials itself. CI checks out this repository with read-only permissions and runs the tests and the actual local action using the supported synthetic fixture.

To try the action in a workflow in this repository:

```yaml
permissions:
  contents: read
jobs:
  example:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
        with:
          persist-credentials: false
      - uses: ./
        with:
          manifest: fixtures/supported.json
```

For another repository, pin this action to its reviewed full commit SHA after publication. The manifest path must resolve to a regular file beneath the workspace. The action prints the report to the workflow log and fails on exit 1, 2 or 3. Supply only synthetic or carefully sanitized labels; never run raw customer data or secrets through CI. Do not grant write privileges or use this action from a privileged `pull_request_target` workflow that runs untrusted PR content.

## Evidence manifest v1

- `policies`: per named operation, exactly one claim source and one or more required receipt kinds, each with its own independently asserted source. Claim source cannot also be receipt source.
- `claims`: stable claim ID, source, operation, tenant, correlation ID, start and claimed-at times.
- `receipts`: source, operation, tenant, correlation, kind, stable effect ID and durable commit time. Exact repeat records collapse; distinct effect IDs are considered multiple effects for that kind. Conflicting reuse of an effect ID within source/kind is invalid. Only exact scoped receipts qualify.
- `coverage`: explicit assertion from data preparer of complete receipt extraction for a source+tenant+operation over inclusive time range. Missing, narrower or wrong-tenant coverage is inconclusive.
- `version`: integer 1. Times must include a timezone; identifiers are case-sensitive strings. IDs must be pseudonymous safe synthetic labels. Duplicate JSON keys, unknown fields, missing required fields, invalid timestamps and unsupported versions fail closed.

See `fixtures/example.json` for the literal format. Review flags include a correlated receipt in another tenant (possible legitimate scoped correlation reuse), or a receipt from before the operation started. Missing receipt is reported only when the relevant coverage asserts completeness. A late receipt following a complete, unsupported success window is premature success. This alpha tests each required kind for exactly one effect, within start to claimed-at; it does not support legitimately repeated effects within one kind, amount reconciliation or ordering dependencies between kinds.

## Boundaries

This tool is a consistency check, not a proof of actual execution or evidence authenticity. It cannot verify that logs were complete, clocks synchronized, receipts independently produced, coverage claims true, or source-specific receipt semantics durable. It cannot distinguish fraud from bugs, nor does matching evidence establish authorization, correctness of payload or customer intent. It audits supplied *claims*, not omitted claims or unreported effects. Duplicate records with distinct IDs are treated as distinct effects only under the exporter’s stable ID contract. Coverage and IDs should come from separately trusted exports; no network adapters or production data are included. Do not feed it real customer information, secrets or raw logs. Effects after the claim are checked only as far as observed in the supplied manifest, not forever. Avoid clock skew and reuse of correlation IDs; normalize receipt commit time, not export arrival time. A `SUPPORTED` result is conditional and is not an attestation.

## Positioning

Complementary to [OpenTelemetry tracing](https://opentelemetry.io/docs/concepts/signals/traces/) and its [missing telemetry guidance](https://opentelemetry.io/docs/concepts/instrumentation/telemetry-completeness/), [Pact interface verification](https://docs.pact.io/implementation_guides/javascript/docs/provider), and payment-specific [Clearinghouse](https://github.com/bowenzhu21/clearinghouse). This is a small cross-domain, offline check for independently sourced **business outcome claims**. It does not generate, replay, capture or transmit webhooks; it does not validate integration schemas or deploys. No claim of global novelty; before broad distribution, evaluate existing reconciliation tooling and actual buyer adoption.

MIT license. Public alpha: synthetic fixtures only; no production connectors or authenticated evidence. The software is provided as-is.
