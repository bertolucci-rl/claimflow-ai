const identify = {type: "message", body: {confirm_member: true}, label: "Confirmando membro"};
const receipt = {type: "document", fixture: "receipt", label: "Enviando comprovante principal"};
const support = {type: "document", fixture: "support", label: "Enviando comprovante de presença"};

export const scenarios = [
  {id: "approval", title: "Solicitação aprovada", icon: "✓", detail: "Documentação completa",
    steps: [identify, receipt, support]},
  {id: "quarantine", title: "Documento antes da identidade", icon: "↥", detail: "Anexo em quarentena",
    steps: [receipt]},
  {id: "incomplete", title: "Evidência incompleta", icon: "≡", detail: "Complemento pendente",
    steps: [identify, receipt]},
  {id: "review", title: "Revisão humana", icon: "◇", detail: "Encaminhamento confirmado",
    member: "CF-MEMBER-WELO",
    steps: [identify, {...receipt, fixture: "adaptation"}, {...support, fixture: "adaptation-note", label: "Enviando nota de adaptação"}]},
  {id: "policy", title: "Consulta normativa", icon: "§", detail: "Regra vigente e fonte",
    steps: [{type: "message", body: {message: "Qual é a política de coparticipação de Canopy para ferramentas em 2032-09-11?"}, label: "Consultando política"}]},
  {id: "correction", title: "Evidência substituída", icon: "↺", detail: "Invalidação de decisão",
    steps: [identify, receipt, support,
      {...receipt, fixture: "correction", replace: true, label: "Substituindo o comprovante"}]},
];

export async function scenarioDocument(fixture, sessionId) {
  const supporting = fixture === "support" || fixture === "adaptation-note";
  const name = supporting ? "CF-DOC-VEXA-ATTEND.json" : "CF-DOC-VEXA-RECEIPT.json";
  const result = await fetch(`/fixtures/${name}`, {credentials: "same-origin"});
  if (!result.ok) throw new Error("O documento sintético deste cenário está indisponível.");
  const data = await result.json();
  // Fixture namespaces keep this synthetic receipt distinct from prior browser sessions.
  const scope = sessionId.replace(/[^a-z0-9]/gi, "").toUpperCase();
  const type = fixture.toUpperCase();
  data.document_id = `CF-DOC-${scope}-${type}`;
  data.receipt_id = `CF-RECEIPT-${scope}`;
  data.service_event_id = `CF-SERVICE-${scope}`;
  if (fixture === "adaptation" || fixture === "adaptation-note") {
    data.member_id = "CF-MEMBER-WELO";
    data.member_name = "Synthetic Member Welo";
  }
  if (fixture === "adaptation-note") data.kind = "ADAPTATION_NOTE";
  if (fixture === "adaptation" || fixture === "correction") {
    for (const field of data.fields ?? []) {
      if (field.field === "amount_paid") field.text = fixture === "adaptation" ? "627.55" : "113.41";
      if (field.field === "benefit_code" && fixture === "adaptation") field.text = "CF-ADAPT";
    }
  }
  return JSON.stringify(data);
}
