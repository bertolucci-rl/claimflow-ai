"""Optional model-backed extractor, still subject to P4 source checks."""

from app.agents.provider import ModelProvider, propose
from app.conversation.contracts import DocumentCandidates, TurnTrace
from app.documents.contracts import CandidateInput
from app.documents.lifecycle import DocumentRole, DocumentSource
from app.rag.codec import digest


class ModelExtractor:
    def __init__(self, provider: ModelProvider, trace: TurnTrace) -> None:
        self.provider, self.trace = provider, trace

    def extract(self, source: DocumentSource, version: str) -> tuple[CandidateInput, ...]:
        if source.role != DocumentRole.PRIMARY:
            return ()
        candidates = propose(
            self.provider,
            "document_candidates",
            {"fields": [f.model_dump(mode="json") for f in source.fields]},
            DocumentCandidates,
            self.trace,
        )
        return tuple(
            CandidateInput(
                candidate_id="candidate-" + digest((source.document_id, version, f.field)),
                field=f.field,
                raw_value=f.text,
                document_id=source.document_id,
                document_version=version,
                page=f.page,
                extraction_method="model-candidate/v1",
            )
            for f in candidates.fields
        )
