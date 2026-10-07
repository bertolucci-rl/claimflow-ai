---json
{
  "schema_version": "policy-document/v1",
  "document_id": "CF-D-CHARTER",
  "policy_id": "CF-P-CHARTER",
  "title": "Benefit charter",
  "version": "3.0",
  "source_type": "NORMATIVE",
  "authority_level": 100,
  "issued_at": "2032-02-10",
  "effective_from": "2032-02-17",
  "effective_to": null,
  "synthetic": true,
  "origin": "independently-authored-public-p1-p3",
  "publication_intent": "public-synthetic-review",
  "events": [
    {
      "event_id": "CF-E-CHARTER-SPROUT",
      "section_id": "finances",
      "rule_key": "plan_finances",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": "Sprout",
      "benefit": null,
      "target": null,
      "affected_components": [
        "copay",
        "annual_cap"
      ],
      "components": [
        {
          "key": "copay",
          "value": "0.13"
        },
        {
          "key": "annual_cap",
          "value": "1743.85"
        }
      ]
    },
    {
      "event_id": "CF-E-CHARTER-CANOPY",
      "section_id": "finances",
      "rule_key": "plan_finances",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": "Canopy",
      "benefit": null,
      "target": null,
      "affected_components": [
        "copay",
        "annual_cap"
      ],
      "components": [
        {
          "key": "copay",
          "value": "0.07"
        },
        {
          "key": "annual_cap",
          "value": "2967.45"
        }
      ]
    },
    {
      "event_id": "CF-E-ROUND",
      "section_id": "finances",
      "rule_key": "rounding",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": null,
      "target": null,
      "affected_components": [
        "rounding"
      ],
      "components": [
        {
          "key": "rounding",
          "value": "ROUND_HALF_EVEN"
        }
      ]
    },
    {
      "event_id": "CF-E-MEMBER",
      "section_id": "membership",
      "rule_key": "membership",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": null,
      "target": null,
      "affected_components": [
        "membership_required"
      ],
      "components": [
        {
          "key": "membership_required",
          "value": "true"
        }
      ]
    },
    {
      "event_id": "CF-E-DELEGATION",
      "section_id": "evidence",
      "rule_key": "delegation",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": null,
      "target": null,
      "affected_components": [
        "delegated_authority"
      ],
      "components": [
        {
          "key": "delegated_authority",
          "value": "60"
        }
      ]
    },
    {
      "event_id": "CF-E-REVIEW",
      "section_id": "review",
      "rule_key": "review",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": null,
      "target": null,
      "affected_components": [
        "review_threshold",
        "review_benefit"
      ],
      "components": [
        {
          "key": "review_threshold",
          "value": "613.45"
        },
        {
          "key": "review_benefit",
          "value": "CF-ADAPT"
        }
      ]
    }
  ]
}
---
# Benefit charter

SYNTHETIC — Velmora Cooperative / LumenKit. Authored public corpus.

## membership
The LumenKit benefit applies to a member whose registry interval includes the
service date. Sprout and Canopy are separate plans. Unknown membership is unresolved.
## finances
Sprout contributes a copay of 0.13 and has an annual reimbursement allowance of
1743.85 XCU. Canopy contributes 0.07 and has an allowance of 2967.45 XCU. Apply
the per-item cap, then copay, then remaining allowance, with only final rounding
to two decimals using ROUND_HALF_EVEN. Complete usage includes settled claims and
active reservations in the service-date UTC calendar year, excluding this claim.
No remaining allowance is a proved denial, not an integration default.
## evidence
The evidence standard is delegated authority to define documents. The catalog is
delegated authority to define benefit codes, caps and plan scope. Neither can
alter annual allowances or general copay. Every final decision must cite proof.
## review
A CF-ADAPT expense above 613.45 XCU requires review before final assessment.
Unresolved policy conflict or a missing normative requirement also requires review.
