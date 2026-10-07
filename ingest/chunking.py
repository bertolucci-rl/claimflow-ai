"""Section-boundary chunks with bounded word windows; never normalize rules here."""

from app.rag.codec import digest
from app.rag.contracts import Chunk, EventPeriod
from ingest.parser import ParsedDocument

CHUNKING_VERSION = "section-words-v1:120:20"


def chunk_documents(documents: tuple[ParsedDocument, ...]) -> tuple[Chunk, ...]:
    chunks: list[Chunk] = []
    for d in documents:
        m = d.metadata
        for s in d.sections:
            events = tuple(e for e in m.events if e.section_id == s.section_id)
            words = s.text.split()
            for start in range(0, len(words), 100):
                body = " ".join(words[start : start + 120])
                text = f"{m.policy_id} {m.title} / {s.section_id}\n{body}"
                key = f"{m.policy_id}/{s.section_id}@{start}"
                data = dict(
                    document_id=m.document_id,
                    policy_id=m.policy_id,
                    section_id=s.section_id,
                    chunk_id=key,
                    text=text,
                    source_type=m.source_type,
                    authority_level=m.authority_level,
                    issued_at=m.issued_at,
                    effective_from=min(
                        (e.effective_from for e in events), default=m.effective_from
                    ),
                    effective_to=events[0].effective_to if len(events) == 1 else m.effective_to,
                    source_path=d.source_path,
                    document_fingerprint=d.fingerprint,
                    section_fingerprint=s.fingerprint,
                    event_ids=tuple(sorted(e.event_id for e in events)),
                    event_periods=tuple(
                        EventPeriod(
                            event_id=e.event_id,
                            effective_from=e.effective_from,
                            effective_to=e.effective_to,
                        )
                        for e in sorted(events, key=lambda e: e.event_id)
                    ),
                    component_ids=tuple(sorted({c for e in events for c in e.affected_components})),
                )
                chunks.append(Chunk.model_validate({**data, "fingerprint": digest(data)}))
                if start + 120 >= len(words):
                    break
    return tuple(sorted(chunks, key=lambda c: c.chunk_id))
