"""Generate runnable, watermarked P4 fixtures from the authored synthetic seeds."""

import json
from pathlib import Path

from app.documents.lifecycle import DocumentSource
from app.integrations.contracts import SyntheticDataset

DATA = Path(__file__).resolve().parents[1] / "synthetic_data"


def write(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def main() -> None:
    members = json.loads((DATA / "members.json").read_text(encoding="utf-8"))["members"]
    history = json.loads((DATA / "history.json").read_text(encoding="utf-8"))
    unavailable = set(history["unavailable_history_members"])
    dataset = {
        "schema_version": "synthetic-integrations/v1",
        "synthetic": True,
        "origin": "independently-authored-public-p1-p4",
        "publication_intent": "public-synthetic-review",
        "members": [
            {
                k: v
                for k, v in member.items()
                if k not in {"synthetic", "registry_version", "scenario_role"}
            }
            for member in members
        ],
        "histories": [],
    }
    histories = []
    for member in members:
        member_id = member["member_id"]
        entries = []
        for entry in history["entries"]:
            if entry["member_id"] == member_id:
                data = {k: v for k, v in entry.items() if k not in {"member_id", "claim_ref"}}
                entries.append({"claim_id": entry["claim_ref"], **data})
        if not entries and member_id not in unavailable | set(
            history["complete_empty_history_members"]
        ):
            raise ValueError("Missing history seed")
        histories.append(
            {
                "member_id": member_id,
                "benefit_year": history["benefit_year"],
                "available": member_id not in unavailable,
                "complete": member_id not in unavailable,
                "entries": entries,
            }
        )
    dataset["histories"] = histories
    SyntheticDataset.model_validate_json(json.dumps(dataset))
    write(DATA / "integrations.json", dataset)

    plan = json.loads((DATA / "documents.plan.json").read_text(encoding="utf-8"))
    target = DATA / "documents"
    target.mkdir(exist_ok=True)
    for artifact in plan["artifacts"]:
        source = {
            "schema_version": "synthetic-document/v1",
            "synthetic": True,
            "watermark": "SYNTHETIC - CLAIMFLOW AI",
            "origin": "independently-authored-p4",
            "publication_intent": "public-synthetic-review",
            **artifact,
        }
        # The support seed attests attendance by its document kind and explicit links.
        source.pop("attested_fact", None)
        if artifact["kind"] == "PRIMARY_RECEIPT":
            source["kind"] = "PURCHASE_RECEIPT"
            source["fields"] = [
                {"field": field, "text": source.pop(field)}
                for field in ("service_date", "benefit_code", "amount_paid", "purpose")
            ]
        DocumentSource.model_validate_json(json.dumps(source))
        write(target / (artifact["document_id"] + ".json"), source)


if __name__ == "__main__":
    main()
