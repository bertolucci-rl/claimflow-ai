# Synthetic policy corpus plan

Eight short authored drafts in `policies/drafts/` form the P1 specification. They
are not imported documents and are not yet machine-executable policies. P2 will
expand their component records and review consistency between prose and JSON.
No PDFs, document images, embeddings or production indexes are generated in P1.

| ID | Draft | Events and purpose |
| --- | --- | --- |
| CF-P-CHARTER | Benefit charter | BASE: plans, membership, annual cap, copay, calculation and review |
| CF-P-CATALOG | Benefit schedule | BASE: three procedure caps and plan coverage |
| CF-P-EVIDENCE | Evidence standard | BASE: primary/support fields and document linkage |
| CF-P-EXCLUSIONS | Exclusions | BASE: explicit excluded purposes and denial obligations |
| CF-P-LEARNING-UPDATE | Learning cap update | AMEND: learning cap only from 2032-05-09 |
| CF-P-TOOL-SHARE | Tool copay patch | AMEND: Canopy tool copay only from 2032-07-23 |
| CF-P-EVIDENCE-CYCLE | Evidence transition register | REPLACE, REVOKE and explicit RESTORE of tool support requirement |
| CF-P-GUIDE | Member guide | INFORMATIONAL FAQ; cannot establish eligibility or override policy |

## Provenance schema

Each event has `event_id`, `policy_id`, `section_id`, `rule_key`, `action`,
`effective_from`, nullable `effective_to`, `published_at`, `authority_level`,
`source_type`, `scope`, `components`, `amends`, `replaces`, `revokes`, `restores`.
Relations target event IDs, not filenames. P2 adds `source_sha256`, section text
span, reviewed event version, registry version and normalized payload digest.
The P1 registry stores section IDs and authored source paths; content hashes are
recorded in the P1 file manifest. The effective result must cite the specific
source event for each inherited or replaced component, not just one winning file.

## Temporal semantics

Intervals are half-open: effective_from <= service_date < effective_to. Null end
means open-ended, not an unknown start. Publication and effectiveness are separate.
The demo corpus has no retrospective publication: published_at must not be later
than effective_from. A replay pins both the corpus version and service date.
Backdated policy corrections are out of scope until a separate recorded-time
model is designed. All dates use UTC dates; no server-local date fallback.

BASE establishes a scoped rule. AMEND changes only named component paths and
inherits the rest. REPLACE supersedes the complete named rule scope; omitted
required components make the new version invalid. REVOKE withdraws a targeted
event prospectively and does not revive its predecessor. RESTORE explicitly names
the exact historical component snapshot to restore and starts a new interval.
Other independent amendments survive restoration of a different component.

Board authority is 100; delegated schedule/document authority is 60; informational
authority is 0. Delegated changes can amend only the named delegation scope.
First apply source validity and explicit event relationships. Then resolve
declared specific scope over general scope within authorized delegation. Different
components can coexist. Contradictory active candidates with equal authority and
scope and no explicit supersession are a CONFLICT; file order or semantic score
cannot break the tie. An event cycle, missing target, missing date or incomplete
closure blocks claim decisions. Shadowed events remain in the audit timeline with
their reason and effective intervals.

## Boundary oracle plan

- 2032-05-08 vs 2032-05-09: CF-LEARN cap changes from 137.25 to 163.85; plan copay is unchanged.
- 2032-07-22 vs 2032-07-23: Canopy CF-TOOL copay changes from 0.07 to 0.047; Sprout stays at 0.13 and caps stay unchanged.
- 2032-09-10 vs 2032-09-11: tool-use statement is replaced by tool completion certificate.
- 2032-10-19 through 2032-11-26: revoked replacement leaves a tool support-policy gap; escalate, never infer that no document is needed.
- From 2032-11-27: explicit restoration permits the original tool-use statement; the independent copay amendment remains effective.
- Before 2032-02-17: no effective policy, so no final claim decision.

An adversarial evaluation variant introduces an equal-authority conflicting event
at the same effective instant. It belongs in test fixtures, not the canonical
corpus. Informational sources may be retrieved for explanation but cannot satisfy
a normative proof obligation.

## P2 normalization and resolver choices

`normalized.json` is now executable structured input to the deterministic resolver.
The source drafts and P1 registry remain unchanged. A deterministic script maps
their component paths, plan scopes and relationships; a reproducibility test checks
the exact output and LF-normalized source digests. Each event records a source
policy/section reference. Full source spans remain a later ingestion concern.

Normative authority is constrained to this synthetic corpus: board 100, delegated
schedule/evidence 60. Delegated components cannot set copay, annual allowance or
other charter rules. Informational events never enter authoritative closure.
Malformed values, unknown component semantics, invalid targets, inconsistent
intervals and cycles produce INVALID; competing equal-precedence events produce
CONFLICT. Both block finalization. No rule number or array position resolves ties.

An expired transformation conservatively leaves its affected components unresolved;
it does not silently resurrect an earlier version. This extends the explicit
non-resurrection choice used for REVOKE. RESTORE must target the exact historical
snapshot; independently amended components survive. Future temporary amendments
that automatically revert would need a separately specified, tested policy action.
