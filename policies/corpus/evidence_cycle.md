---json
{
  "schema_version": "policy-document/v1",
  "document_id": "CF-D-EVIDENCE-CYCLE",
  "policy_id": "CF-P-EVIDENCE-CYCLE",
  "title": "Evidence transition register",
  "version": "3.0",
  "source_type": "NORMATIVE",
  "authority_level": 60,
  "issued_at": "2032-02-10",
  "effective_from": "2032-09-11",
  "effective_to": null,
  "synthetic": true,
  "origin": "independently-authored-public-p1-p3",
  "publication_intent": "public-synthetic-review",
  "events": [
    {
      "event_id": "CF-E-TOOL-REPLACE",
      "section_id": "replace_tool_support",
      "rule_key": "tool_support",
      "action": "REPLACE",
      "effective_from": "2032-09-11",
      "effective_to": null,
      "plan": null,
      "benefit": "CF-TOOL",
      "target": {
        "policy_id": "CF-P-EVIDENCE",
        "section_id": "tool_support",
        "event_id": "CF-E-TOOL-DOC"
      },
      "affected_components": [
        "required_support"
      ],
      "components": [
        {
          "key": "required_support",
          "value": "tool_completion_certificate"
        }
      ]
    },
    {
      "event_id": "CF-E-TOOL-REVOKE",
      "section_id": "revoke_tool_replacement",
      "rule_key": "tool_support",
      "action": "REVOKE",
      "effective_from": "2032-10-19",
      "effective_to": null,
      "plan": null,
      "benefit": "CF-TOOL",
      "target": {
        "policy_id": "CF-P-EVIDENCE-CYCLE",
        "section_id": "replace_tool_support",
        "event_id": "CF-E-TOOL-REPLACE"
      },
      "affected_components": [
        "required_support"
      ],
      "components": []
    },
    {
      "event_id": "CF-E-TOOL-RESTORE",
      "section_id": "restore_tool_support",
      "rule_key": "tool_support",
      "action": "RESTORE",
      "effective_from": "2032-11-27",
      "effective_to": null,
      "plan": null,
      "benefit": "CF-TOOL",
      "target": {
        "policy_id": "CF-P-EVIDENCE",
        "section_id": "tool_support",
        "event_id": "CF-E-TOOL-DOC"
      },
      "affected_components": [
        "required_support"
      ],
      "components": [
        {
          "key": "required_support",
          "value": "tool_use_statement"
        }
      ]
    }
  ]
}
---
# Evidence transition register

SYNTHETIC — Velmora Cooperative / LumenKit. Authored public corpus.

## replace_tool_support
From 2032-09-11, replace the complete tool-specific support requirement with a
tool completion certificate identifying the completed workshop setup. The common
support identity/linkage fields remain mandatory under their separate rule.
## revoke_tool_replacement
From 2032-10-19, withdraw the replacement requirement. This withdrawal does not
revive an earlier version. Until an explicit restoration becomes effective,
tool claims have an unresolved support-policy gap and must enter review.
## restore_tool_support
From 2032-11-27, restore the exact original tool-use-statement requirement from
CF-P-EVIDENCE/tool_support. This restoration does not affect common document
rules or the independent Canopy tool copay change.
