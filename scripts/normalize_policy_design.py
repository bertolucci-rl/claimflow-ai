"""Reproduce P2 fixtures from the authored P1 registry; no free-text inference."""

import hashlib
import json
from pathlib import Path


def build(root: Path) -> None:
    plan = json.loads((root / "policies/registry.plan.json").read_text(encoding="utf-8"))
    docs = {d["policy_id"]: d for d in plan["documents"]}
    output = []
    for e in plan["events"]:
        pid = e["policy_id"]
        source = root / "policies" / docs[pid]["path"]
        base = {
            "event_id": e["event_id"],
            "policy_id": pid,
            "section_id": e["section_id"],
            "source_sha256": hashlib.sha256(
                source.read_text(encoding="utf-8").encode()
            ).hexdigest(),
            "rule_key": e["rule_key"],
            "authority": e["authority_level"],
            "source_type": e["source_type"],
            "action": e["action"],
            "effective_from": e["effective_from"],
            "effective_to": e["effective_to"],
            "published_at": e["published_at"],
            "plan": None,
            "benefit": None,
            "target": next(
                (
                    v
                    for relation in ("amends", "replaces", "revokes", "restores")
                    for v in e[relation]
                ),
                None,
            ),
        }
        c = e["components"]
        eid = e["event_id"]
        if eid == "CF-E-CHARTER":
            for name in ("Sprout", "Canopy"):
                output.append(
                    {
                        **base,
                        "event_id": eid + "-" + name.upper(),
                        "plan": name,
                        "components": [
                            {"key": "copay", "value": c[name]["copay"]},
                            {"key": "annual_cap", "value": c[name]["annual_cap"]},
                        ],
                    }
                )
            output.append(
                {
                    **base,
                    "event_id": "CF-E-ROUND",
                    "rule_key": "rounding",
                    "components": [{"key": "rounding", "value": c["rounding"]}],
                }
            )
            continue
        if eid == "CF-E-MEMBER":
            components = {
                "membership_required": "true" if c["requires_active_at_service"] else "false"
            }
        elif eid == "CF-E-DELEGATION":
            components = {"delegated_authority": str(c["schedule_and_evidence_authority"])}
        elif eid == "CF-E-REVIEW":
            components = {"review_threshold": c["paid_above"], "review_benefit": c["benefit"]}
        elif eid in {"CF-E-LEARN", "CF-E-TOOL", "CF-E-ADAPT"}:
            base["benefit"] = "CF-" + eid.removeprefix("CF-E-")
            components = {"item_cap": c["cap"], "covered_plans": c["plans"]}
        elif eid == "CF-E-PRIMARY":
            components = {"primary_fields": c["required"]}
        elif eid == "CF-E-SUPPORT":
            components = {"support_fields": c["required"]}
        elif eid == "CF-E-EXCLUDE":
            components = {"excluded_purposes": c["purposes"]}
        elif eid == "CF-E-LEARN-UP":
            base["benefit"] = "CF-LEARN"
            components = {"item_cap": c["cap"]}
        elif eid == "CF-E-TOOL-SHARE":
            base.update(
                plan="Canopy",
                benefit="CF-TOOL",
                target="CF-E-CHARTER-CANOPY",
                action="PARTIAL_AMEND",
            )
            components = {"copay": c["Canopy.CF-TOOL.copay"]}
        else:
            base["benefit"] = (
                "CF-LEARN"
                if eid == "CF-E-ATTEND"
                else "CF-ADAPT"
                if eid == "CF-E-ADAPT-DOC"
                else "CF-TOOL"
            )
            components = {"required_support": c["kind"]} if "kind" in c else {}
        output.append(
            {**base, "components": [{"key": k, "value": v} for k, v in components.items()]}
        )
    guide = root / "policies/drafts/guide.md"
    output.append(
        {
            "event_id": "CF-E-GUIDE",
            "policy_id": "CF-P-GUIDE",
            "section_id": "historical_tool_answer",
            "source_sha256": hashlib.sha256(guide.read_text(encoding="utf-8").encode()).hexdigest(),
            "rule_key": "tool_support",
            "authority": 0,
            "source_type": "INFORMATIONAL",
            "action": "BASE",
            "effective_from": "2032-02-17",
            "published_at": "2032-02-10",
            "benefit": "CF-TOOL",
            "components": [{"key": "required_support", "value": "tool_use_statement"}],
        }
    )
    target = root / "policies/normalized.json"
    target.write_text(
        json.dumps(
            {"corpus_version": "lumenkit-normalized-v1", "synthetic": True, "events": output},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1])
