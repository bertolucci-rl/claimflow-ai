---json
{
  "schema_version": "policy-document/v1",
  "document_id": "CF-D-TOOL-SHARE",
  "policy_id": "CF-P-TOOL-SHARE",
  "title": "Tool copay patch",
  "version": "3.0",
  "source_type": "NORMATIVE",
  "authority_level": 100,
  "issued_at": "2032-02-10",
  "effective_from": "2032-07-23",
  "effective_to": null,
  "synthetic": true,
  "origin": "independently-authored-public-p1-p3",
  "publication_intent": "public-synthetic-review",
  "events": [
    {
      "event_id": "CF-E-TOOL-SHARE",
      "section_id": "canopy_tool_copay",
      "rule_key": "plan_finances",
      "action": "PARTIAL_AMEND",
      "effective_from": "2032-07-23",
      "effective_to": null,
      "plan": "Canopy",
      "benefit": "CF-TOOL",
      "target": {
        "policy_id": "CF-P-CHARTER",
        "section_id": "finances",
        "event_id": "CF-E-CHARTER-CANOPY"
      },
      "affected_components": [
        "copay"
      ],
      "components": [
        {
          "key": "copay",
          "value": "0.047"
        }
      ]
    }
  ]
}
---
# Tool copay patch

SYNTHETIC — Velmora Cooperative / LumenKit. Authored public corpus.

## canopy_tool_copay
From 2032-07-23, Canopy CF-TOOL claims use a copay of 0.047. This specific board
rule overrides the general Canopy copay only for that benefit. Sprout copay,
other benefit copays, annual allowances and per-item caps are unchanged.
