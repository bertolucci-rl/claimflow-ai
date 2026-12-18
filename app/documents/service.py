"""UNBOUND intake and explicit scope/identity/link validation before P2 promotion."""

from dataclasses import replace
from datetime import date
from typing import Literal

from pydantic import ValidationError

from app.documents.contracts import DocumentInput
from app.documents.lifecycle import (
    DocumentRole,
    DocumentSession,
    DocumentSource,
    DocumentValidationReceipt,
    Extractor,
    FixtureExtractor,
    SafeDocumentView,
    SessionRef,
    StoredDocument,
)
from app.documents.validation import validate_candidate
from app.domain.context import (
    CandidateFact,
    ClaimScope,
    VerifiedFact,
    canonical_name,
    match_identity,
)
from app.domain.failures import BoundaryFailure, FailureDisposition
from app.domain.types import FactField, IdentityStatus, SafetyError
from app.domain.values import fingerprint
from app.rag.codec import digest
from app.runtime.core import ClaimCore


class DocumentService:
    def __init__(self, core: ClaimCore, extractor: Extractor | None = None) -> None:
        self.core = core
        self.extractor = extractor or FixtureExtractor()

    def _key(self, owner: SessionRef) -> str:
        return "documents/" + digest(owner)

    def _session(self, owner: SessionRef) -> DocumentSession:
        raw = self.core.repository._db.resources.get(self._key(owner))
        session = (
            DocumentSession(owner=owner)
            if raw is None
            else DocumentSession.model_validate_json(raw)
        )
        if session.owner != owner:
            raise SafetyError("Foreign document session")
        return session

    def _save(self, session: DocumentSession, doc: StoredDocument) -> None:
        if doc in session.documents:
            return
        updated = session.model_copy(
            update={
                "version": session.version + 1,
                "documents": tuple(
                    d for d in session.documents if d.source.document_id != doc.source.document_id
                )
                + (doc,),
            }
        )
        repo = self.core.repository
        repo._publish(
            replace(
                repo._db,
                resources={
                    **repo._db.resources,
                    self._key(session.owner): updated.model_dump_json(),
                },
            )
        )

    def intake(self, owner: SessionRef, raw: bytes) -> str:
        owner = SessionRef.model_validate(owner.model_dump())
        if len(raw) > 65536:
            raise BoundaryFailure("INVALID_DOCUMENT_SIZE", FailureDisposition.NON_RETRYABLE)
        try:
            source = DocumentSource.model_validate_json(raw)
        except ValidationError as error:
            raise BoundaryFailure(
                "INVALID_DOCUMENT", FailureDisposition.USER_ACTION_REQUIRED
            ) from error
        if len({f.field for f in source.fields}) != len(source.fields):
            raise SafetyError("Duplicate document field")
        normalized = source.model_dump(mode="json")
        normalized.pop("document_id")
        content = digest(normalized)
        version = digest(source)
        candidates = self.extractor.extract(source, version)
        repo = self.core.repository
        with repo.lock:
            session = self._session(owner)
            if any(
                d.source.document_id == source.document_id and d.source_fingerprint != version
                for d in session.documents
            ):
                raise SafetyError("Document ID reused with changed content")
            for previous in session.documents:
                if previous.content_fingerprint == content:
                    return previous.source.document_id
            doc = StoredDocument(
                source=source,
                source_fingerprint=version,
                content_fingerprint=content,
                candidates=candidates,
            )
            self._save(session, doc)
        return source.document_id

    def link(
        self, owner: SessionRef, support_id: str, primary_id: str, expected_version: int
    ) -> None:
        repo = self.core.repository
        with repo.lock:
            session = self._session(owner)
            if session.version != expected_version:
                raise SafetyError("Stale document session version")
            docs = {d.source.document_id: d for d in session.documents}
            if support_id == primary_id or support_id not in docs or primary_id not in docs:
                raise SafetyError("Missing target or self-support")
            support, primary = docs[support_id], docs[primary_id]
            if (
                support.source.role != DocumentRole.SUPPORTING
                or primary.source.role != DocumentRole.PRIMARY
            ):
                raise SafetyError(
                    "Only support -> primary relationships are allowed; cycles forbidden"
                )
            if support.bound_claim is not None:
                raise SafetyError("Unbind before changing a bound link")
            if (
                not support.source.member_id
                or support.source.member_id != primary.source.member_id
                or not support.source.receipt_id
                or not support.source.service_event_id
                or (support.source.receipt_id, support.source.service_event_id)
                != (primary.source.receipt_id, primary.source.service_event_id)
            ):
                raise SafetyError("Support member, receipt or service event mismatch")
            self._save(session, support.model_copy(update={"supports": primary_id}))

    def session_version(self, owner: SessionRef) -> int:
        with self.core.repository.lock:
            return self._session(owner).version

    def _input(self, doc: StoredDocument) -> DocumentInput:
        source = doc.source
        if not all(
            (source.receipt_id, source.service_event_id, source.provider_id, source.issue_date)
        ):
            raise BoundaryFailure(
                "MISSING_DOCUMENT_FIELDS", FailureDisposition.USER_ACTION_REQUIRED
            )
        assert (
            source.receipt_id
            and source.service_event_id
            and source.provider_id
            and source.issue_date
        )
        return DocumentInput(
            document_id=source.document_id,
            version=doc.source_fingerprint,
            member_id=source.member_id or "",
            member_name=source.member_name or "",
            receipt_id=source.receipt_id,
            service_event_id=source.service_event_id,
            provider_id=source.provider_id,
            issue_date=source.issue_date,
            kind="PRIMARY_RECEIPT"
            if source.role == DocumentRole.PRIMARY
            else source.kind.value.lower(),
            currency=source.currency,
            fields=source.fields,
        )

    def bind(
        self,
        owner: SessionRef,
        document_id: str,
        scope: ClaimScope,
        expected_revision: int,
        *,
        primary: bool = False,
    ) -> DocumentValidationReceipt:
        if (owner.principal_id, owner.session_id) != (scope.principal_id, scope.session_id):
            raise SafetyError("Document session does not own claim")
        repo = self.core.repository
        with repo.transaction():
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            session = self._session(owner)
            doc = next((d for d in session.documents if d.source.document_id == document_id), None)
            if doc is None or (doc.bound_claim is not None and doc.bound_claim != scope.claim_id):
                raise SafetyError("Unknown or foreign claim document")
            if doc.source.role in {DocumentRole.UNKNOWN, DocumentRole.INFORMATIONAL}:
                raise BoundaryFailure("NON_CLAIM_DOCUMENT", FailureDisposition.USER_ACTION_REQUIRED)
            if primary != (doc.source.role == DocumentRole.PRIMARY):
                raise SafetyError(
                    "Explicit primary selection required; supporting cannot replace primary"
                )
            if primary and state.primary_id not in {None, document_id}:
                raise SafetyError("Unbind the current primary before replacing it")
            data = self._input(doc)
            identity = match_identity(state.member, data.to_evidence())
            status: Literal["VALID", "INCOMPLETE", "INVALID"]
            if identity == IdentityStatus.MATCH:
                status = "VALID"
            elif identity == IdentityStatus.MISMATCH:
                status = "INVALID"
            else:
                status = "INCOMPLETE"
            checks = ["SCHEMA_VALID", identity.value]
            if primary and identity == IdentityStatus.MATCH:
                if {f.field for f in doc.source.fields} != set(FactField):
                    status = "INCOMPLETE"
                    checks.append("MISSING_CANDIDATE_FIELDS")
                else:
                    try:
                        for item in doc.source.fields:
                            validate_candidate(
                                CandidateFact(
                                    "source-check",
                                    item.field,
                                    item.text,
                                    document_id,
                                    doc.source_fingerprint,
                                    item.page,
                                    "source-validation/v1",
                                    state.evidence_revision,
                                ),
                                data.to_evidence(),
                                state.member,
                            )
                    except SafetyError:
                        status = "INVALID"
                        checks.append("INVALID_SOURCE_FIELD")
            if doc.source.role == DocumentRole.SUPPORTING and identity == IdentityStatus.MATCH:
                target = next(
                    (d for d in session.documents if d.source.document_id == doc.supports), None
                )
                if (
                    target is None
                    or target.bound_claim != scope.claim_id
                    or state.primary_id != doc.supports
                    or target.receipt is None
                    or target.receipt.member_fingerprint != fingerprint(state.member)
                ):
                    raise SafetyError("Support must explicitly target this claim's current primary")
                if (doc.source.receipt_id, doc.source.service_event_id) != (
                    target.source.receipt_id,
                    target.source.service_event_id,
                ):
                    raise SafetyError("Support receipt/event linkage mismatch")
                service = date.fromisoformat(
                    next(f.text for f in target.source.fields if f.field == FactField.SERVICE_DATE)
                )
                if data.issue_date < service:
                    raise SafetyError("Support predates verified service")
                checks.append("PRIMARY_LINK_VALID")
            receipt = DocumentValidationReceipt(
                receipt_id="document-validation-"
                + digest(
                    (
                        doc.source_fingerprint,
                        scope,
                        fingerprint(state.member),
                        doc.supports,
                        tuple(checks),
                    )
                ),
                document_id=document_id,
                source_fingerprint=doc.source_fingerprint,
                member_fingerprint=fingerprint(state.member),
                claim_id=scope.claim_id,
                identity=identity,
                status=status,
                checks=tuple(checks),
            )
            if identity == IdentityStatus.MATCH and status == "VALID":
                if primary:
                    receipt_key = "primary-receipt/" + digest((data.provider_id, data.receipt_id))
                    previous = repo._db.resources.get(receipt_key)
                    claim_binding = fingerprint(scope)
                    if previous is not None and previous != claim_binding:
                        raise BoundaryFailure(
                            "DUPLICATE_RECEIPT", FailureDisposition.ESCALATION_REQUIRED
                        )
                    if previous is None:
                        repo._publish(
                            replace(
                                repo._db,
                                resources={**repo._db.resources, receipt_key: claim_binding},
                            )
                        )
                self.core.attach(
                    scope,
                    data,
                    state.evidence_revision,
                    primary=primary,
                    support_target=doc.supports,
                )
                if primary:
                    for candidate in doc.candidates:
                        self.core.propose(scope, candidate)
            bound = doc.model_copy(
                update={
                    "receipt": receipt,
                    "bound_claim": scope.claim_id
                    if identity == IdentityStatus.MATCH and status == "VALID"
                    else None,
                }
            )
            self._save(session, bound)
            return receipt

    def reconcile(
        self, owner: SessionRef, scope: ClaimScope, expected_revision: int
    ) -> tuple[DocumentValidationReceipt, ...]:
        """Revisit quarantined uploads after identity evidence arrives."""
        if (owner.principal_id, owner.session_id) != (scope.principal_id, scope.session_id):
            raise SafetyError("Foreign owner")
        repo = self.core.repository
        with repo.transaction():
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            if state.member is None:
                return ()
            docs = self._session(owner).documents
            primaries = [
                d
                for d in docs
                if d.source.role == DocumentRole.PRIMARY
                and d.bound_claim in {None, scope.claim_id}
                and (state.primary_id is None or d.source.document_id == state.primary_id)
                and not (
                    d.receipt is not None
                    and d.receipt.status != "VALID"
                    and d.receipt.claim_id == scope.claim_id
                    and d.receipt.member_fingerprint == fingerprint(state.member)
                )
                and d.source.member_id == state.member.member_id
                and d.source.member_name
                and canonical_name(d.source.member_name) == canonical_name(state.member.name)
            ]
            if len(primaries) > 1:
                raise BoundaryFailure("AMBIGUOUS_PRIMARY", FailureDisposition.USER_ACTION_REQUIRED)
            if not primaries:
                return ()
            source = primaries[0].source
            primary = self.bind(owner, source.document_id, scope, expected_revision, primary=True)
            receipts = [primary]
            if primary.status != "VALID":
                return tuple(receipts)
            service = date.fromisoformat(
                next(f.text for f in source.fields if f.field == FactField.SERVICE_DATE)
            )
            for doc in docs:
                candidate = doc.source
                if (
                    candidate.role != DocumentRole.SUPPORTING
                    or doc.bound_claim not in {None, scope.claim_id}
                    or doc.supports not in {None, source.document_id}
                    or (candidate.member_id, candidate.receipt_id, candidate.service_event_id)
                    != (source.member_id, source.receipt_id, source.service_event_id)
                    or candidate.issue_date is None
                    or candidate.issue_date < service
                    or not candidate.provider_id
                    or not candidate.member_name
                    or canonical_name(candidate.member_name) != canonical_name(state.member.name)
                ):
                    continue
                if doc.supports is None:
                    self.link(
                        owner,
                        candidate.document_id,
                        source.document_id,
                        self._session(owner).version,
                    )
                receipts.append(
                    self.bind(
                        owner, candidate.document_id, scope, repo._claim(scope).evidence_revision
                    )
                )
            return tuple(receipts)

    def replace_primary(
        self, owner: SessionRef, scope: ClaimScope, document_id: str, expected_revision: int
    ) -> DocumentValidationReceipt:
        """Replace and promote an explicitly selected document as a single transaction."""
        repo = self.core.repository
        with repo.transaction():
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            if state.primary_id is not None and state.primary_id != document_id:
                self.unbind(owner, scope, state.primary_id, expected_revision)
            receipt = self.bind(
                owner, document_id, scope, repo._claim(scope).evidence_revision, primary=True
            )
            if receipt.status != "VALID":
                code = (
                    "IDENTITY_MISMATCH"
                    if receipt.identity == IdentityStatus.MISMATCH
                    else "INVALID_DOCUMENT"
                )
                raise BoundaryFailure(code, FailureDisposition.USER_ACTION_REQUIRED)
            self.promote(owner, scope, document_id, repo._claim(scope).evidence_revision)
            return receipt

    def promote(
        self, owner: SessionRef, scope: ClaimScope, document_id: str, expected_revision: int
    ) -> tuple[VerifiedFact, ...]:
        repo = self.core.repository
        with repo.transaction():
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            if (owner.principal_id, owner.session_id) != (scope.principal_id, scope.session_id):
                raise SafetyError("Foreign owner")
            doc = next(
                (d for d in self._session(owner).documents if d.source.document_id == document_id),
                None,
            )
            if (
                doc is None
                or doc.bound_claim != scope.claim_id
                or state.primary_id != document_id
                or doc.receipt is None
                or doc.receipt.identity != IdentityStatus.MATCH
                or doc.receipt.status != "VALID"
                or doc.receipt.member_fingerprint != fingerprint(state.member)
            ):
                raise SafetyError("Current validated identity binding required")
            if (
                len(doc.candidates) != len(FactField)
                or {c.field for c in doc.candidates} != set(FactField)
                or any(
                    (c.document_id, c.document_version) != (document_id, doc.source_fingerprint)
                    for c in doc.candidates
                )
            ):
                raise SafetyError("Complete primary candidate set required")
            return tuple(
                self.core.promote(scope, c.candidate_id, repo._claim(scope).evidence_revision)
                for c in doc.candidates
            )

    def unbind(
        self, owner: SessionRef, scope: ClaimScope, document_id: str, expected_revision: int
    ) -> None:
        if (owner.principal_id, owner.session_id) != (scope.principal_id, scope.session_id):
            raise SafetyError("Foreign owner")
        repo = self.core.repository
        with repo.transaction():
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            session = self._session(owner)
            doc = next(
                (
                    d
                    for d in session.documents
                    if d.source.document_id == document_id and d.bound_claim == scope.claim_id
                ),
                None,
            )
            if doc is None:
                raise SafetyError("Document not bound here")
            detached = {document_id}
            if state.primary_id == document_id:
                detached.update(
                    d.source.document_id
                    for d in session.documents
                    if d.supports == document_id and d.bound_claim == scope.claim_id
                )
            repo._material(
                state,
                replace(
                    state,
                    documents=tuple(d for d in state.documents if d.document_id not in detached),
                    primary_id=None if state.primary_id == document_id else state.primary_id,
                ),
                tuple("document:" + item for item in sorted(detached))
                + (("primary",) if state.primary_id == document_id else ()),
            )
            for item in session.documents:
                if item.source.document_id in detached:
                    self._save(
                        self._session(owner),
                        item.model_copy(update={"bound_claim": None, "receipt": None}),
                    )

    def views(self, owner: SessionRef) -> tuple[SafeDocumentView, ...]:
        repo = self.core.repository
        with repo.lock:
            views = []
            for doc in self._session(owner).documents:
                state = repo._db.claims.get(
                    doc.bound_claim or (doc.receipt.claim_id if doc.receipt else "")
                )
                current = (
                    state is not None
                    and (state.scope.principal_id, state.scope.session_id)
                    == (owner.principal_id, owner.session_id)
                    and doc.receipt is not None
                    and doc.receipt.member_fingerprint == fingerprint(state.member)
                    and (
                        doc.bound_claim is None
                        or any(
                            (d.document_id, d.version)
                            == (doc.source.document_id, doc.source_fingerprint)
                            for d in state.documents
                        )
                    )
                )
                views.append(
                    SafeDocumentView(
                        document_id=doc.source.document_id,
                        role=doc.source.role,
                        kind=doc.source.kind,
                        lifecycle="UNBOUND"
                        if doc.bound_claim is None
                        else "BOUND"
                        if current
                        else "STALE",
                        source_fingerprint=doc.source_fingerprint,
                        candidate_fields=tuple(c.field for c in doc.candidates),
                        verified_fact_ids=tuple(
                            f.fact_id
                            for f in state.facts
                            if f.document_id == doc.source.document_id
                        )
                        if current and state
                        else (),
                        supports=doc.supports,
                        identity=doc.receipt.identity
                        if current and doc.receipt
                        else IdentityStatus.UNKNOWN,
                        validation_receipt_id=doc.receipt.receipt_id
                        if current and doc.receipt
                        else None,
                    )
                )
            return tuple(views)
