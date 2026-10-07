---json
{
  "schema_version": "policy-document/v1",
  "document_id": "CF-D-EVIDENCE",
  "policy_id": "CF-P-EVIDENCE",
  "title": "Evidence standard",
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
      "event_id": "CF-E-PRIMARY",
      "section_id": "primary",
      "rule_key": "primary_evidence",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": null,
      "target": null,
      "affected_components": [
        "primary_fields"
      ],
      "components": [
        {
          "key": "primary_fields",
          "value": [
            "member_id",
            "member_name",
            "provider_id",
            "receipt_id",
            "service_event_id",
            "service_date",
            "issue_date",
            "benefit_code",
            "amount_paid",
            "currency"
          ]
        }
      ]
    },
    {
      "event_id": "CF-E-SUPPORT",
      "section_id": "support_common",
      "rule_key": "support_common",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": null,
      "target": null,
      "affected_components": [
        "support_fields"
      ],
      "components": [
        {
          "key": "support_fields",
          "value": [
            "document_id",
            "member_id",
            "receipt_id",
            "service_event_id",
            "issue_date"
          ]
        }
      ]
    },
    {
      "event_id": "CF-E-ATTEND",
      "section_id": "learn_support",
      "rule_key": "learn_support",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": "CF-LEARN",
      "target": null,
      "affected_components": [
        "required_support"
      ],
      "components": [
        {
          "key": "required_support",
          "value": "attendance_record"
        }
      ]
    },
    {
      "event_id": "CF-E-TOOL-DOC",
      "section_id": "tool_support",
      "rule_key": "tool_support",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": "CF-TOOL",
      "target": null,
      "affected_components": [
        "required_support"
      ],
      "components": [
        {
          "key": "required_support",
          "value": "tool_use_statement"
        }
      ]
    },
    {
      "event_id": "CF-E-ADAPT-DOC",
      "section_id": "adapt_support",
      "rule_key": "adapt_support",
      "action": "BASE",
      "effective_from": "2032-02-17",
      "effective_to": null,
      "plan": null,
      "benefit": "CF-ADAPT",
      "target": null,
      "affected_components": [
        "required_support"
      ],
      "components": [
        {
          "key": "required_support",
          "value": "adaptation_note"
        }
      ]
    }
  ]
}
---
# Evidence standard

SYNTHETIC — Velmora Cooperative / LumenKit. Authored public corpus.

## primary
A primary receipt must identify the member ID and registered name, synthetic
provider ID, receipt ID, service event ID, service date, issue date, one covered
benefit code, positive decimal paid amount and XCU currency. Conflicting dates or
unreadable mandatory fields require clarification. Issue date must not precede
service date. Reused receipt identifiers require duplicate review.
## support_common
Every support artifact names its own ID, member ID, primary receipt ID, service
event ID and issue date. Its identity and linkage must be verified independently.
Support issued before the service event cannot attest completion.
## learn_support
A learning claim needs an attendance record identifying the completed session.
## tool_support
A tool claim needs a tool-use statement identifying its workshop purpose.
## adapt_support
An adaptation claim needs an adaptation note identifying the workbench change.
No health information or diagnosis is requested.
