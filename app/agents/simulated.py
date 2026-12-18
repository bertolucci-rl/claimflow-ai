"""Deterministic demo provider and scripted wire-level test double."""

import json
import re
import unicodedata
from collections import deque
from collections.abc import Iterable

from app.agents.provider import ModelReply, Task
from app.domain.failures import BoundaryFailure


def normalize(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)
    )


class SimulatedProvider:
    name = "simulated"

    def complete(
        self, task: Task, context: dict[str, object], schema: dict[str, object]
    ) -> ModelReply:
        message = normalize(str(context.get("message", "")))
        result: dict[str, object]
        if task == "intent":
            result = {"intent": self._intent(message, context)}
        elif task == "policy_question":
            result = self._question(message)
        elif task == "document_candidates":
            result = {"fields": context["fields"]}
        else:
            result = {"blocks": context["recommended"]}
        return ModelReply(json.dumps(result))

    @staticmethod
    def _intent(message: str, context: dict[str, object]) -> str:
        if re.search(r"outro membr|de terceiro|other member", message):
            return "foreign"
        if re.search(r"encaminha|revisao|protocolo|review", message):
            return "review_status"
        if re.search(r"corrig|corr[eai]|alter[ae]|retific|trocar", message):
            return "correction"
        if context["attachment_count"] and not re.search(r"politica|hipotet|regra geral", message):
            return "support" if re.search(r"complement|presenca|certific", message) else "attach"
        if re.search(r"por que|porque|why", message) and re.search(
            r"integral|valor|menos|descont", message
        ):
            return "explain_amount"
        if re.search(r"falta|penden|proximo passo|situacao|andamento", message):
            return "pending"
        if re.search(
            r"meu caso|meu plano|meu comprovante|minha solicitacao", message
        ) and re.search(r"regra|politica|vigente|aplicavel|exig", message):
            return "contextual_policy"
        if re.search(
            r"politica|regra|coparticipacao|hipotet|sprout|canopy|limite anual|lumenkit", message
        ):
            return "knowledge"
        if re.search(r"quanto|receberei|valor|how much", message):
            return "amount"
        if context["member_confirmed"] or re.search(r"identifi|sou membr|cadastro", message):
            return "identify"
        if re.search(r"retom|continu|processe|prossig|conclu|reaval", message):
            return "continue"
        if re.search(r"solicit|reembolso|iniciar|abrir|pedido", message):
            return "start"
        return "outside"

    @staticmethod
    def _question(message: str) -> dict[str, object]:
        when = re.search(r"\b\d{4}-\d{2}-\d{2}\b", message)
        choices = {
            "CF-LEARN": r"cf-learn|aprendiz|curso|aula",
            "CF-TOOL": r"cf-tool|ferrament",
            "CF-ADAPT": r"cf-adapt|adapt",
        }
        topics = {
            "documents": r"document|comprov|certifica|presenca",
            "copay": r"coparticip|percentual|descont",
            "limits": r"teto|limite|franquia",
            "coverage": r"elegib|cobertura|cobert",
        }
        return {
            "reference_date": when[0] if when else None,
            "plan": next((p for p in ("Sprout", "Canopy") if p.lower() in message), None),
            "benefit": next(
                (key for key, pattern in choices.items() if re.search(pattern, message)), None
            ),
            "topic": next(
                (key for key, pattern in topics.items() if re.search(pattern, message)), "overview"
            ),
        }


class ScriptedProvider:
    name = "scripted"

    def __init__(self, replies: Iterable[tuple[Task, ModelReply | BoundaryFailure]]) -> None:
        self.pending = deque(replies)
        self.calls: list[Task] = []

    def complete(
        self, task: Task, context: dict[str, object], schema: dict[str, object]
    ) -> ModelReply:
        self.calls.append(task)
        expected, reply = self.pending.popleft()
        if task != expected:
            raise AssertionError(f"Unexpected model operation {task}, expected {expected}")
        if isinstance(reply, BoundaryFailure):
            raise reply
        return reply
