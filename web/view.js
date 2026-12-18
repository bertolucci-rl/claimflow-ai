export const labels = {
  amount_paid: "Valor pago", service_date: "Data do serviço", benefit_code: "Benefício",
  purpose: "Finalidade", annual_cap: "Teto anual", item_cap: "Teto por item",
  copay: "Coparticipação", required_support: "Complemento exigido",
  covered_plans: "Planos cobertos", primary_fields: "Campos do comprovante principal",
  support_fields: "Campos do complemento", membership_required: "Associação exigida",
  excluded_purpose: "Finalidade excluída", excluded_purposes: "Finalidades excluídas",
  review_threshold: "Valor para revisão", review_benefit: "Benefício sujeito a revisão",
  rounding: "Arredondamento", personal_workshop: "Oficina pessoal", commercial_use: "Uso comercial",
  APPROVED: "Aprovada", LIMITED: "Aprovada com limite", DENIED: "Negada",
  ELIGIBLE: "Elegível", INELIGIBLE: "Inelegível", REVIEW_REQUIRED: "Revisão necessária",
  VERIFIED: "Verificado", INCOMPLETE: "Incompleto", CONFLICT: "Conflito",
  COMPLETE: "Completa", INVALID: "Inválido", STALE: "Obsoleto",
  QUARANTINED: "Em quarentena", UNBOUND: "Em quarentena", BOUND: "Vinculado",
  UNKNOWN: "A confirmar", MATCH: "Compatível", MISMATCH: "Incompatível", INCONCLUSIVE: "Inconclusiva",
  PURCHASE_RECEIPT: "Comprovante de compra", INVOICE: "Nota fiscal",
  ATTENDANCE_RECORD: "Comprovante de presença", ADAPTATION_NOTE: "Nota de adaptação",
  TOOL_USE_STATEMENT: "Declaração de uso", TOOL_COMPLETION_CERTIFICATE: "Certificado de conclusão",
  attendance_record: "Comprovante de presença", tool_use_statement: "Declaração de uso",
  tool_completion_certificate: "Certificado de conclusão", adaptation_note: "Nota de adaptação",
  ok: "Concluída", unavailable: "Indisponível",
  true: "Sim", false: "Não",
};

const nodes = {
  interpret: "Interpretar solicitação", intake: "Receber anexos", identify: "Confirmar identidade",
  documents: "Validar documentos", history: "Consultar histórico MCP", policy: "Resolver política",
  assess: "Avaliar elegibilidade", calculate: "Calcular valor", gate: "Gate de autorização",
  write: "Registrar decisão", review: "Encaminhar para revisão", knowledge: "Consultar política",
  respond: "Compor resposta", validate: "Validar resposta", __end__: "Fim do turno",
};

export function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function label(value) {
  if (value == null || value === "") return "—";
  if (Array.isArray(value)) return value.map(label).join(", ");
  return labels[value] ?? String(value);
}

export function badge(text, style = "neutral") {
  return el("span", `badge badge-${style}`, text);
}

export function memberName(id) {
  const value = id?.split("-").at(-1)?.toLowerCase() ?? "";
  return value.charAt(0).toUpperCase() + value.slice(1);
}

export function claimStatus(session) {
  if (!session) return ["Sem sessão", "neutral"];
  if (session.decision) {
    const outcome = session.decision.outcome;
    return [label(outcome), outcome === "DENIED" ? "error" : "good"];
  }
  if (session.review_ref || session.assessment?.verdict === "REVIEW_REQUIRED") return ["Em revisão", "warn"];
  if (session.superseded_decisions > 0) return ["Reavaliação pendente", "warn"];
  return session.member_confirmed ? ["Em análise", "neutral"] : ["Identificação pendente", "warn"];
}

function card(title, className = "") {
  const node = el("section", `inspect-card ${className}`);
  node.append(el("h3", "", title));
  return node;
}

function row(parent, name, value) {
  const dl = el("dl", "data-row");
  dl.append(el("dt", "", name), el("dd", "", label(value)));
  parent.append(dl);
}

function paragraphs(node, text) {
  node.append(el("p", "", text));
}

function currency(amount, currencyName = "XCU") {
  return amount == null ? "—" : `${String(amount).replace(".", ",")} ${currencyName}`;
}

export function overview(root, session) {
  const decisionCard = card("Decisão vigente", `decision-card ${session?.decision ? "active" : ""}`);
  if (session?.decision) {
    const decision = session.decision;
    decisionCard.append(badge(label(decision.outcome), decision.outcome === "DENIED" ? "error" : "good"));
    if (decision.amount != null) {
      const amount = el("strong", "claim-amount", String(decision.amount).replace(".", ","));
      amount.append(el("small", "", decision.currency));
      decisionCard.append(amount);
    }
  } else {
    paragraphs(decisionCard, "Nenhuma decisão vigente.");
  }
  if (session?.superseded_decisions > 0) {
    const count = session.superseded_decisions;
    decisionCard.append(badge(`${count} ${count === 1 ? "decisão obsoleta" : "decisões obsoletas"}`, "warn"));
  }

  const assessment = card("Avaliação de elegibilidade");
  if (session?.assessment) {
    const a = session.assessment;
    if (a.verdict) row(assessment, "Parecer", a.verdict);
    row(assessment, "Verificação", a.status);
    if (a.reasons?.length) {
      const list = el("ul");
      for (const reason of a.reasons) list.append(el("li", "", label(reason)));
      assessment.append(list);
    }
  } else {
    paragraphs(assessment, "Aguardando evidências para avaliação.");
  }
  if (session?.review_ref) row(assessment, "Protocolo de revisão", session.review_ref);

  const calculation = card("Cálculo financeiro");
  if (session?.calculation) {
    const c = session.calculation;
    row(calculation, "Base elegível", currency(c.eligible_amount, c.currency));
    row(calculation, "Coparticipação", currency(c.copay_reduction, c.currency));
    row(calculation, "Limite disponível", currency(c.allowance_before, c.currency));
    row(calculation, "Valor calculado", currency(c.final_amount, c.currency));
  } else {
    paragraphs(calculation, "Nenhum cálculo disponível nesta revisão.");
  }
  root.replaceChildren(decisionCard, assessment, calculation);
}

export function evidence(root, session) {
  const facts = card("Fatos verificados");
  if (session?.facts?.length) {
    for (const fact of session.facts) {
      const value = fact.field === "amount_paid" ? currency(fact.value) : fact.value;
      row(facts, label(fact.field), value);
    }
  } else {
    paragraphs(facts, "Nenhum fato verificado.");
  }

  const documents = card("Documentos");
  if (session?.documents?.length) {
    for (const doc of session.documents) {
      const item = el("article", "document");
      item.append(el("strong", "", label(doc.kind)), el("p", "", doc.document_id));
      item.append(badge(label(doc.lifecycle), doc.lifecycle === "BOUND" ? "good" : "warn"));
      if (doc.lifecycle !== "BOUND" && doc.identity && doc.identity !== "UNKNOWN") {
        row(item, "Identidade", doc.identity);
      }
      const verified = doc.verified_fields ?? [];
      const candidates = (doc.candidate_fields ?? []).filter(field => !verified.includes(field));
      if (candidates.length) row(item, "Campos candidatos", candidates);
      if (verified.length) row(item, "Campos verificados", verified);
      if (doc.supports) row(item, "Complementa", doc.supports);
      documents.append(item);
    }
  } else {
    paragraphs(documents, "Nenhum documento recebido.");
  }

  const policy = card("Política e fontes");
  if (session?.policy) {
    const p = session.policy;
    policy.append(badge(label(p.status), p.status === "COMPLETE" ? "good" : "warn"));
    row(policy, "Data de referência", p.reference_date);
    row(policy, "Plano", p.plan);
    row(policy, "Benefício", p.benefit);
    for (const component of p.components ?? []) {
      const item = el("article", "policy-component");
      item.append(el("strong", "", label(component.key)), el("p", "", label(component.value)));
      for (const source of component.sources ?? []) {
        item.append(el("p", "", `${source.policy_id} / ${source.section_id}`));
        if (source.event_id) item.append(el("p", "", source.event_id));
      }
      policy.append(item);
    }
  } else {
    paragraphs(policy, "A política aparece após a resolução normativa.");
  }
  root.replaceChildren(facts, documents, policy);
}

function millis(value) {
  return Number.isFinite(value) ? `${Math.round(value).toLocaleString("pt-BR")} ms` : "—";
}

export function trace(root, turns, selectedId, onSelect) {
  if (!turns.length) {
    const blank = card("Percurso do grafo");
    paragraphs(blank, "Nenhum turno disponível para inspeção.");
    root.replaceChildren(blank);
    return;
  }
  const selected = turns.find(x => x.turn_id === selectedId) ?? turns.at(-1);
  const select = el("select", "trace-select");
  select.setAttribute("aria-label", "Turno do trace");
  for (const [index, turn] of turns.entries()) {
    const option = el("option", "", `Turno ${index + 1} · Revisão ${turn.revision}`);
    option.value = turn.turn_id;
    select.append(option);
  }
  select.value = selected.turn_id;
  select.addEventListener("change", () => onSelect(select.value));
  const list = el("ol", "trace-list");
  for (const stage of selected.stages ?? []) {
    const descriptions = stage.reasons ?? [];
    const invalidated = stage.invalidated ?? [];
    const warned = invalidated.length || descriptions.some(reason => /falha|bloque|inváli|rejei|tempo limite|erro/i.test(reason));
    const item = el("li", `trace-stage${warned ? " warning" : ""}${stage.node === "gate" ? " gate" : ""}`);
    const box = el("div");
    const heading = el("h3", "", nodes[stage.node] ?? stage.node);
    heading.append(el("time", "", millis(stage.latency_ms)));
    box.append(heading);
    const revision = stage.revision_before === stage.revision_after ? stage.revision_after
      : `${stage.revision_before} → ${stage.revision_after}`;
    box.append(el("p", "", `Revisão ${revision} · ${nodes[stage.next_node] ?? stage.next_node}`));
    for (const detail of descriptions) box.append(el("p", warned ? "warning-text" : "", detail));
    for (const detail of invalidated) box.append(el("p", "warning-text", `Invalidado: ${detail}`));
    item.append(box);
    list.append(item);
  }
  const summary = el("p", "trace-summary", `${selected.stages?.length ?? 0} etapas · ${millis(selected.elapsed_ms)}`);
  root.replaceChildren(select, summary, list);
  if (selected.model_calls?.length) {
    const calls = card("Chamadas ao modelo");
    for (const call of selected.model_calls) {
      const name = {intent: "Interpretação", policy_question: "Consulta normativa", document_candidates: "Extração", answer: "Resposta"};
      const tokens = call.input_tokens != null || call.output_tokens != null
        ? ` · ${call.input_tokens ?? "—"} entrada / ${call.output_tokens ?? "—"} saída` : "";
      const result = call.outcome === "ok" ? "Concluída" : "Falha";
      row(calls, name[call.operation] ?? "Operação", `${result} · ${call.provider} · ${millis(call.latency_ms)}${tokens}`);
    }
    root.append(calls);
  }
  if (selected.mcp_calls?.length) {
    const calls = card("Consultas ao MCP");
    const methods = {get_member: "Cadastro", get_claim_history: "Histórico", open_review_case: "Revisão humana"};
    for (const call of selected.mcp_calls) {
      row(calls, methods[call.operation] ?? "Operação", `${label(call.outcome)} · ${millis(call.latency_ms)}`);
    }
    root.append(calls);
  }
}
