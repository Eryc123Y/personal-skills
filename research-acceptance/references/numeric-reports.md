# Reproducible numbers in research reports

Applies when preparing or revising quantitative evidence. Use the project's own equivalent workflow when available. Keep project-specific scripts, source mappings and receipts in the permitted project evidence location. This is reporting work only. It does not authorize new runs, manuscript edits, extra reviewers, or publication.

## From original data to reader

1. Fix input identity from the recorded run, pinned raw inventory and plan. Record the hash, stable sample/variant/method keys, exact metric or JSON path, unit, sign, denominator, inclusion set, weighting order, rounding and missing-value policy. Use names for joins. Check the expected key set and uniqueness before aggregation. Never source a number from a previous report, screenshot or model reply. If the source is unavailable, omit the claim or mark it unavailable with a reason.
2. Materialize a single set of factual records. Preserve exact raw observations separately from derived quantities and interpretation. Compute paired differences on matched IDs at original precision. Round only at display. Preserve observed zeros. Distinguish unavailable, not applicable, failed and true zero. Missing required inputs, non-finite values, unexpected duplicates, empty denominators and unexplained exclusions block the affected comparison. Never default a missing check to success.
3. Generate Markdown cells, prose substitutions, CSV columns, relevant JSON manifest fields and a short chat excerpt from those records. Give every number a stable field ID. Generate blocks for human prose with explicit boundaries and keep the rest untouched. For externally shared summaries, use the generated excerpt or link the verified report. Do not retype or reformat numbers by hand. Record factual labels independently of values. An observed error difference cannot classify the code path that caused it. Use independently checked method metadata for path labels.
4. Rebuild from pinned raw sources in memory or a fresh authorized evidence location and compare **the actual deliverables**, including the final assembled files after any merge, rounding, correction or export. Detect omitted and extra rows, changed labels, sign, units, precision, source drift, inconsistent aliases and unbound quantitative claims. Compare stable IDs as well as counts. Validate any non-generated factual text or omit it. Never refresh expected hashes from edited outputs to silence an error. Do not overwrite originals in check mode.
5. Return a check receipt with exact reproducible command, generator and spec hashes, raw inventory, run and evidence IDs, outputs and hashes, checked fields/rows versus expected, discrepancies and any uncovered items. Non-zero exit or unresolved coverage prevents delivery of affected numbers. Fix the mapping or generator and regenerate. Run this again after the last edit. When a manifest references a payload commit, keep its own final commit and verification receipt separate to avoid circular hashes.

During the existing independent read-only audit, trace representative and decision-changing cells to raw inputs using a separate calculation. Verify labels, path selection, plan deviations, actual sample support, units, contrasts, estimands and missing-data handling. Reproduce aggregates or reject their interpretation. File equality cannot detect a shared wrong formula. Reviewers inspect scripts before running any permitted read-only checks. Do not execute arbitrary project code, modify evidence or launch experiments for verification.

## Detect a generator that reproduces its own errors

- Derive measured values and threshold decisions from observations, including results repeated in prose. Remove redundant copies when possible. List static design constants and identifiers separately with their sources. Label raw summary imports as reported until independently recalculated. Preserve the raw placeholder and separately state whether a measurement was actually recorded.
- Enumerate the actual final table IDs, row keys, columns, narrative claims and manifest fields independently of the renderer. Reconcile these against the intended inventory and source bindings. Distinguish file equality, field verification and independent recalculation in the receipt. Counts from a rendering loop cannot supply both numerator and denominator. Resolve outputs relative to the pinned evidence bundle, never a moving checkout.
- For custom generators, test both directions. Alter a final value in memory and require the check to reject it. Separately change a synthetic observation in an isolated fixture and verify the exact expected change in dependent cells and verdicts, with unrelated fields unchanged. A changed hash alone does not demonstrate this. Never edit or repin real evidence. Check one example per distinct calculation or decision rule and disclose the scope.
- Check provenance identities, values, status consistency and artifact hashes with a separate read-only step. Include that command in the receipt. Hash coverage alone cannot establish field accuracy. If a field is unsupported, remove the claim or label its limit before returning the report.

## Small JSON sources

The bundled Python 3.9+ helper uses the standard library. For larger or nested data, use a versioned project adapter or equivalent generator and checker. The helper covers **only** files it emits, and cannot certify surrounding prose or infer experimental semantics. For reproducibility, keep a copy or pin the exact script hash with the evidence.

```sh
python3 report_numbers.py build spec.json raw generated
python3 report_numbers.py check spec.json raw generated
python3 -B test_report_numbers.py
```

Use a new destination under the evidence scope for build. Check mode reads only. Use the script directory next to this guide under `../scripts/`. Run fixture tests in a writable copy. The spec's source hashes come from the pinned run inventory. For a raw file mapping scene IDs to objects with numeric error fields, a spec looks like this:

```json
{
  "sources": {"metrics.json": "<SHA-256 from the run inventory>"},
  "groups": {"scenes": ["oak", "pine"]},
  "fields": {
    "gain": {
      "source": "metrics.json", "group": "scenes",
      "path": ["baseline", "error"], "minus": ["candidate", "error"],
      "unit": "mean absolute RGB error, zero to one"
    },
    "oak_error": {
      "source": "metrics.json", "path": ["oak", "candidate", "error"],
      "unit": "mean absolute RGB error, zero to one"
    }
  },
  "outputs": {
    "summary.md": "Mean error reduction {{gain:6}}",
    "metrics.csv": "gain,oak_error\n{{gain:6}},{{oak_error:6}}\n",
    "fields.json": "{\"gain\":{{gain}},\"oak_error\":{{oak_error}}}"
  }
}
```

A field without a group reads a single number. Paths use object keys or zero-based array indices. Groups require the exact top-level key set. They compute an equally weighted mean, subtracting the paired `minus` value first when present. Numeric output slots support full decimal or a fixed number of decimal places with ties to even. Templates are numeric fragments with no literal digits, including digits in labels. Use project-specific rendering for labels with digits, richer tables, custom weighting or nonnumeric states. The generated `numbers.lock.json` tracks the mappings, sources, precision via the pinned spec, field values, counts and output hashes. A modified spec or generator requires review along with the changed outputs.
