---json
{
  "schema_version": "policy-document/v1",
  "document_id": "CF-D-CATALOG",
  "policy_id": "CF-P-CATALOG",
  "title": "Benefit schedule",
  "version": "3.0",
  "source_type": "NORMATIVE",
  "authority_level": 60,
  "issued_at": "2032-02-10",
  "effective_from": "2032-02-17",
  "effective_to": null,
  "synthetic": true,
  "origin": "independently-authored-public-p1-p3",
  "publication_intent": "public-synthetic-review",
  "events": [
    {
      "event_id": "CF-E-LEARN",
      "section_id": "learn",
      "rule_key": "benefit.CF-LEARN",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": "CF-LEARN",
      "target": null,
      "affected_components": [
        "item_cap",
        "covered_plans"
      ],
      "components": [
        {
          "key": "item_cap",
          "value": "137.25"
        },
        {
          "key": "covered_plans",
          "value": [
            "Sprout",
            "Canopy"
          ]
        }
      ]
    },
    {
      "event_id": "CF-E-TOOL",
      "section_id": "tool",
      "rule_key": "benefit.CF-TOOL",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": "CF-TOOL",
      "target": null,
      "affected_components": [
        "item_cap",
        "covered_plans"
      ],
      "components": [
        {
          "key": "item_cap",
          "value": "286.35"
        },
        {
          "key": "covered_plans",
          "value": [
            "Sprout",
            "Canopy"
          ]
        }
      ]
    },
    {
      "event_id": "CF-E-ADAPT",
      "section_id": "adapt",
      "rule_key": "benefit.CF-ADAPT",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": "CF-ADAPT",
      "target": null,
      "affected_components": [
        "item_cap",
        "covered_plans"
      ],
      "components": [
        {
          "key": "item_cap",
          "value": "418.65"
        },
        {
          "key": "covered_plans",
          "value": [
            "Canopy"
          ]
        }
      ]
    }
  ]
}
---
# Benefit schedule

SYNTHETIC — Velmora Cooperative / LumenKit. Authored public corpus.

## learn
CF-LEARN covers an attended practical learning session under either plan, with a
per-item cap of 137.25 XCU. It requires an attendance record linked to the receipt.
## tool
CF-TOOL covers a reusable workshop tool under either plan, with a per-item cap of
286.35 XCU. Its support requirements come from the evidence standard.
## adapt
CF-ADAPT covers a workbench adaptation service for Canopy only, with a per-item
cap of 418.65 XCU and an adaptation note. It is not a clinical service.
