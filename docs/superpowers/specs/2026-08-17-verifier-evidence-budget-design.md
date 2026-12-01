# Verifier Evidence Budget Design

## Goal

Keep confidence reproducible on the backend while preventing any insight from being published when the evidence package cannot retain its required scope and trace.

## Scope

The existing deterministic confidence formula and ten-row insufficient-data hard-stop remain unchanged. A new evidence builder receives verified measures plus trace and produces a bounded package with: summary metrics, scope, limitations, and a backend-retained trace reference.

## Budget and hard-stop

The builder accepts a maximum serialized evidence size. It first retains required summary, scope, limitations, and trace reference. If these required fields exceed the budget, it returns `EVIDENCE_UNAVAILABLE`; it must not truncate them. Optional evidence slices are included in stable input order only while they fit. `verify` returns no confidence/class for insufficient input and no publishable evidence for `EVIDENCE_UNAVAILABLE`.

## Publication boundary

Insight repositories continue accepting only `status == VERIFIED` with non-empty evidence. A caller receiving `EVIDENCE_UNAVAILABLE` cannot publish; the complete trace stays backend-owned and is available only through the existing audit path.

## Tests

- Identical inputs yield identical confidence and package ordering.
- Insufficient sample has neither confidence nor class.
- A constrained package retains required summary and trace reference, excludes optional slices deterministically, and remains verified.
- A budget below required evidence produces `EVIDENCE_UNAVAILABLE` and is rejected by insight publication.
