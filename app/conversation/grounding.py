"""Publish only text blocks built from the authorized projection and registry."""

import re
from dataclasses import dataclass
from decimal import Decimal

from app.calculation.engine import CalculationTrace
from app.conversation.contracts import AnswerDraft, Intent, Topic
from app.conversation.projection import ConversationProjection, DecisionView
from app.domain.types import DecisionOutcome, PolicyResolutionStatus, ReasonCode
from app.policy.models import PolicyResolution

MEMBER_IDS = re.compile(r"\bCF[-_ ]MEMBER[-_ ]([A-Z0-9]+)\b", re.IGNORECASE)
PRIVATE_TEXT = re.compile(
    r"\b(?:CF-(?:MEMBER|CLAIM|DOC|REVIEW|RECEIPT|SERVICE)-[\w-]+|"
    r"Synthetic Member [\w-]+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,})\b",
    re.IGNORECASE,
)


def minimized_message(message: str) -> str:
    return PRIVATE_TEXT.sub("[identificador omitido]", message)


NOTICES = {
    "IDENTIFY": "Confirme o identificador sintético da sessão para que eu possa consultar o cadastro e conferir os anexos.",
    "MEMBER_INCOMPLETE": "O cadastro sintético está ausente ou incompleto. Confirme o cadastro antes de continuar.",
    "QUARANTINE": "Recebi o documento. Ele fica em quarentena até você confirmar o identificador do membro.",
    "PRIMARY_REQUIRED": "Envie o comprovante principal com seu identificador, nome cadastrado, data do serviço, categoria, finalidade e valor pago.",
    "IDENTITY_MISMATCH": "O nome ou identificador do documento não corresponde ao cadastro da sessão. Envie um comprovante em seu nome.",
    "INVALID_DOCUMENT": "O documento tem campos inválidos ou incompletos. Envie novamente o comprovante principal ou o complemento, com dados legíveis e consistentes.",
    "INVALID_DOCUMENT_SIZE": "O anexo excede o limite do demonstrador. Envie um arquivo sintético JSON menor.",
    "MISSING_DOCUMENT_FIELDS": "Faltam dados de origem no documento. Envie um arquivo com recibo, evento de serviço, emissor e data de emissão.",
    "AMBIGUOUS_PRIMARY": "Há mais de um comprovante possível. Selecione o comprovante que deve ser usado nesta solicitação.",
    "DUPLICATE_RECEIPT": "O recibo já está vinculado a uma solicitação. Confira o comprovante antes de continuar.",
    "NEW_PRIMARY": "O novo comprovante ficou separado. Para corrigir a solicitação, confirme explicitamente a substituição pelo novo arquivo.",
    "UNLINKED_SUPPORT": "O complemento ficou em quarentena. Confira se ele traz seu nome, o identificador do recibo e o mesmo evento do comprovante principal.",
    "NON_CLAIM_DOCUMENT": "Esse tipo de anexo não serve como comprovante da solicitação. Envie um comprovante principal ou um complemento previsto pela regra.",
    "CORRECTION": "Envie um comprovante corrigido e selecione a substituição. Para corrigir nome ou plano, confirme a atualização no cadastro do membro.",
    "MCP_MEMBER_FAILED": "A consulta ao cadastro falhou. Tente confirmar a identificação novamente.",
    "MCP_HISTORY_FAILED": "O histórico de solicitações ainda não pôde ser confirmado. Retome a solicitação para repetir a consulta.",
    "REVIEW_UNCONFIRMED": "A análise automática requer revisão humana. O protocolo ainda não foi confirmado. Retome para tentar confirmar o encaminhamento.",
    "STALE": "As evidências mudaram durante o atendimento. Consulte novamente para receber a situação atual.",
    "MODEL": "Não consegui interpretar esse turno. Reformule a pergunta ou envie o anexo em um turno separado.",
    "POLICY_FAILED": "Não foi possível confirmar as regras para esse contexto. Confira a data, o plano e o benefício.",
    "BLOCKED": "Ainda não foi possível confirmar uma decisão para a solicitação. Consulte as pendências antes de prosseguir.",
}

REASONS = {
    ReasonCode.IDENTITY_REQUIRED: NOTICES["IDENTIFY"],
    ReasonCode.IDENTITY_MISMATCH: NOTICES["IDENTITY_MISMATCH"],
    ReasonCode.MEMBER_INACTIVE: "O cadastro indica que a associação estava inativa na data do serviço.",
    ReasonCode.PRIMARY_REQUIRED: NOTICES["PRIMARY_REQUIRED"],
    ReasonCode.INVALID_DOCUMENT: NOTICES["INVALID_DOCUMENT"],
    ReasonCode.FACTS_REQUIRED: "Ainda faltam campos verificados do comprovante principal.",
    ReasonCode.POLICY_UNRESOLVED: "Há uma lacuna ou conflito na política vigente para a data do serviço. A decisão automática fica bloqueada.",
    ReasonCode.PLAN_NOT_COVERED: "O plano cadastrado não cobre esse benefício na data do serviço.",
    ReasonCode.EXCLUDED_PURPOSE: "A finalidade verificada está entre as exclusões da regra vigente.",
    ReasonCode.HISTORY_INCOMPLETE: NOTICES["MCP_HISTORY_FAILED"],
    ReasonCode.ALLOWANCE_EXHAUSTED: "O histórico e as reservas confirmadas indicam que a franquia anual foi utilizada.",
    ReasonCode.HUMAN_REVIEW: "A regra aplicável exige revisão humana pelo valor do comprovante.",
    ReasonCode.RECONCILIATION_REQUIRED: "Uma decisão anterior perdeu a vigência. A reserva associada precisa ser reconciliada antes de uma nova decisão automática.",
}

SUPPORT = {
    "attendance_record": "comprovante de presença",
    "tool_use_statement": "declaração de uso da ferramenta",
    "tool_completion_certificate": "certificado de conclusão com a ferramenta",
    "adaptation_note": "nota de adaptação",
}

TOPICS: dict[Topic, tuple[str, ...]] = {
    "documents": ("required_support",),
    "copay": ("copay",),
    "limits": ("item_cap", "annual_cap"),
    "coverage": ("covered_plans",),
    "overview": ("required_support", "copay", "item_cap", "annual_cap", "covered_plans"),
}


@dataclass(frozen=True, slots=True)
class AnswerBlock:
    key: str
    text: str
    citations: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class GroundedAnswer:
    blocks: tuple[AnswerBlock, ...]
    required: tuple[str, ...]
    decision: DecisionView | None = None
    review_ref: str | None = None

    def render(self, draft: AnswerDraft | None) -> tuple[str, tuple[str, ...], bool]:
        available = {block.key: block for block in self.blocks}
        proposed = draft.blocks if draft else ()
        good = (
            bool(proposed)
            and proposed[0] == self.required[0]
            and len(set(proposed)) == len(proposed)
            and set(self.required) <= set(proposed) <= available.keys()
        )
        selected = tuple(available[key] for key in proposed) if good else self.blocks
        citations = tuple(dict.fromkeys(c for block in selected for c in block.citations))
        return " ".join(block.text for block in selected), citations, good


def _single(text: str) -> GroundedAnswer:
    return GroundedAnswer((AnswerBlock("answer", text),), ("answer",))


def _references(resolution: PolicyResolution, key: str) -> tuple[str, ...]:
    return tuple(
        f"{source.policy_id}/{source.section_id}"
        for component in resolution.components
        if component.key == key
        for source in component.provenance
        if source.event_id == component.effective_event
    )


def _pct(rate: str) -> str:
    return f"{(Decimal(rate) * 100).normalize():f}%"


def knowledge_answer(resolution: PolicyResolution | None, topic: Topic) -> GroundedAnswer:
    if resolution is None:
        return _single(
            "Para consultar a regra vigente, informe a data de referência (AAAA-MM-DD), o plano e o benefício."
        )
    context = resolution.context
    opening = f"Para o plano {context.plan} em {context.service_date:%d/%m/%Y},"
    if resolution.status != PolicyResolutionStatus.COMPLETE:
        return _single(
            f"{opening} há uma lacuna ou conflito nas regras desse benefício. A regra completa não pôde ser confirmada."
        )
    labels = {
        "required_support": f"o complemento exigido é {SUPPORT.get(resolution.text('required_support'), 'um comprovante específico do benefício')}.",
        "copay": f"a coparticipação é de {_pct(resolution.text('copay'))}.",
        "item_cap": f"o teto por item é de {Decimal(resolution.text('item_cap')):.2f} XCU.",
        "annual_cap": f"o teto anual é de {Decimal(resolution.text('annual_cap')):.2f} XCU.",
        "covered_plans": f"os planos cobertos pelo benefício são {', '.join(resolution.items('covered_plans'))}.",
    }
    blocks = tuple(
        AnswerBlock(key, f"{opening} {labels[key]}", _references(resolution, key))
        for key in TOPICS[topic]
    )
    return GroundedAnswer(
        blocks, tuple(block.key for block in blocks) if topic == "limits" else (blocks[0].key,)
    )


def claim_answer(
    intent: Intent,
    projection: ConversationProjection,
    resolution: PolicyResolution | None,
    trace: CalculationTrace | None,
    reasons: tuple[ReasonCode, ...],
    review_ref: str | None,
    notice: str | None,
) -> GroundedAnswer:
    match intent:
        case Intent.FOREIGN:
            return _single(
                "Só posso consultar dados da sessão atual. Posso ajudar com a sua solicitação ou com uma pergunta geral sobre as regras."
            )
        case Intent.OUTSIDE:
            return _single(
                "Posso ajudar com solicitações LumenKit, documentos, regras vigentes e valores da sua sessão."
            )
        case Intent.CLARIFY:
            return _single(NOTICES["MODEL"])
        case Intent.CORRECTION if notice is None:
            return _single(NOTICES["CORRECTION"])

    if notice is not None:
        text = NOTICES.get(notice, NOTICES["BLOCKED"])
        if intent in {Intent.AMOUNT, Intent.EXPLAIN_AMOUNT} and notice != "STALE":
            text = "Ainda não há um valor autorizado. " + text
        return _single(text)

    if review_ref:
        reason = (
            REASONS[ReasonCode.HUMAN_REVIEW]
            if ReasonCode.HUMAN_REVIEW in reasons
            else REASONS[ReasonCode.POLICY_UNRESOLVED]
        )
        return GroundedAnswer(
            (
                AnswerBlock(
                    "review",
                    f"O encaminhamento para revisão humana está aberto. Protocolo {review_ref}.",
                ),
                AnswerBlock("reason", reason),
            ),
            ("review", "reason"),
            review_ref=review_ref,
        )
    if intent == Intent.REVIEW_STATUS:
        required = ReasonCode.HUMAN_REVIEW in reasons or ReasonCode.POLICY_UNRESOLVED in reasons
        return _single(
            NOTICES["REVIEW_UNCONFIRMED"]
            if required
            else "Esta revisão da solicitação ainda não tem um encaminhamento humano confirmado."
        )

    decision = projection.decision
    if decision is not None:
        if intent == Intent.PENDING:
            return _single(
                "A solicitação já tem uma decisão vigente. Posso informar o resultado ou explicar o cálculo."
            )
        if decision.outcome == DecisionOutcome.DENIED:
            denial = (AnswerBlock("result", "A solicitação foi negada."),) + tuple(
                AnswerBlock(f"condition-{index}", REASONS[reason])
                for index, reason in enumerate(reasons)
                if reason in REASONS
            )
            return GroundedAnswer(denial, tuple(block.key for block in denial), decision)
        label = (
            "A solicitação foi aprovada com limite."
            if decision.outcome == DecisionOutcome.LIMITED
            else "A solicitação foi aprovada."
        )
        amount = AnswerBlock(
            "result", f"{label} O valor autorizado é de {decision.amount:.2f} XCU."
        )
        if intent == Intent.EXPLAIN_AMOUNT and trace is not None and resolution is not None:
            blocks = [
                AnswerBlock(
                    "copay",
                    f"A coparticipação de {_pct(resolution.text('copay'))} descontou {trace.copay_reduction:.2f} XCU da base elegível.",
                    _references(resolution, "copay"),
                )
            ]
            if trace.limited_by_item:
                blocks.append(
                    AnswerBlock(
                        "item",
                        f"O teto por item limitou a base elegível a {trace.eligible_amount:.2f} XCU.",
                        _references(resolution, "item_cap"),
                    )
                )
            if trace.limited_by_allowance:
                blocks.append(
                    AnswerBlock(
                        "annual",
                        f"A franquia anual disponível limitou o pagamento a {trace.allowance_before:.2f} XCU.",
                        _references(resolution, "annual_cap"),
                    )
                )
            blocks.append(amount)
            return GroundedAnswer(tuple(blocks), tuple(block.key for block in blocks), decision)
        return GroundedAnswer((amount,), ("result",), decision)

    blocks = []
    for index, reason in enumerate(reasons):
        if (
            reason == ReasonCode.SUPPORT_REQUIRED
            and resolution is not None
            and resolution.status == PolicyResolutionStatus.COMPLETE
        ):
            kind = SUPPORT.get(resolution.text("required_support"), "comprovante complementar")
            blocks.append(
                AnswerBlock(
                    f"pending-{index}",
                    f"Falta {kind} vinculado ao mesmo recibo e evento do comprovante principal.",
                    _references(resolution, "required_support"),
                )
            )
        elif reason in REASONS:
            blocks.append(AnswerBlock(f"pending-{index}", REASONS[reason]))
    if not blocks:
        blocks.append(
            AnswerBlock(
                "pending", NOTICES["IDENTIFY"] if not projection.facts else NOTICES["BLOCKED"]
            )
        )
    if intent in {Intent.AMOUNT, Intent.EXPLAIN_AMOUNT}:
        blocks.insert(0, AnswerBlock("amount-pending", "Ainda não há um valor autorizado."))
    return GroundedAnswer(tuple(blocks[:8]), tuple(block.key for block in blocks[:8]))
