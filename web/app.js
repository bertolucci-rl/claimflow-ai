import {scenarioDocument, scenarios} from "./scenarios.js";
import {badge, claimStatus, el, evidence, memberName, overview, trace} from "./view.js";

const $ = id => document.getElementById(id);
const state = {sessions: [], session: null, tab: "overview", trace: [], traceId: null, busy: false};
const maxDocumentSize = 65_536;

async function api(url, {method = "GET", body} = {}) {
  const response = await fetch(url, {
    method, credentials: "same-origin",
    headers: body === undefined ? {} : {"Content-Type": "application/json"},
    body,
  });
  const result = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = result?.detail;
    const message = detail?.message ?? (typeof detail === "string" ? detail : null);
    const error = new Error(message ?? "Não foi possível concluir a solicitação. Tente novamente.");
    error.status = response.status;
    throw error;
  }
  return result;
}

function sessionPath(suffix = "") {
  return `/sessions/${encodeURIComponent(state.session.session_id)}${suffix}`;
}

function say(message) {
  $("request-status").textContent = message;
  $("request-status").hidden = !message;
}

function showError(message) {
  $("error-message").textContent = message ?? "";
  $("error").hidden = !message;
}

function setBusy(busy) {
  state.busy = busy;
  const controls = document.querySelectorAll(
    "#new-session, .side-button, #message-form button, #message, #identify, #continue, #upload-form button"
  );
  for (const control of controls) control.disabled = busy;
}

async function action(message, work) {
  if (state.busy) return;
  showError();
  setBusy(true);
  say(message);
  try {
    await work();
  } catch (error) {
    showError(error.message === "Failed to fetch"
      ? "A conexão com a aplicação foi interrompida. Tente novamente."
      : error.message);
  } finally {
    setBusy(false);
    say("");
  }
}

function sideButton(icon, title, detail, action, selected = false) {
  const button = el("button", "side-button");
  button.type = "button";
  button.disabled = state.busy;
  if (selected) button.setAttribute("aria-current", "true");
  const symbol = el("span", "side-symbol", icon);
  symbol.setAttribute("aria-hidden", "true");
  const heading = el("span");
  heading.append(el("strong", "", title), el("small", "", detail));
  const arrow = el("span", "chevron", "›");
  arrow.setAttribute("aria-hidden", "true");
  button.append(symbol, heading, arrow);
  button.addEventListener("click", action);
  return button;
}

function renderSidebar() {
  $("session-count").textContent = String(state.sessions.length);
  const buttons = state.sessions.map(session => {
    const name = memberName(session.member_id);
    const active = session.session_id === state.session?.session_id;
    const item = sideButton("▤", `Sessão ${name}`, `${session.session_id.slice(0, 8)} · Revisão ${session.revision}`,
      () => action("Abrindo sessão", () => openSession(session.session_id, true)), active);
    item.setAttribute("aria-label", `Sessão ${name} ${session.session_id.slice(0, 8)}`);
    return item;
  });
  const items = buttons.length ? buttons : [el("p", "side-empty", "Nenhuma sessão aberta.")];
  $("session-list").replaceChildren(...items);
}

function renderScenarios() {
  const items = scenarios.map(scenario => {
    const button = sideButton(scenario.icon, scenario.title, scenario.detail, () => runScenario(scenario));
    button.dataset.scenario = scenario.id;
    return button;
  });
  $("scenarios").replaceChildren(...items);
}

function emptyTranscript(hasSession) {
  const empty = el("section", "conversation-empty");
  const icon = el("span", "empty-illustration", "▤");
  icon.setAttribute("aria-hidden", "true");
  empty.append(icon);
  if (hasSession) {
    empty.append(el("h2", "", "Primeiro contato"),
      el("p", "", "Confirme o membro, anexe um documento sintético ou consulte uma regra do benefício."));
  } else {
    empty.append(el("h2", "", "Inicie um atendimento"),
      el("p", "", "Crie uma sessão ou selecione um cenário sintético para acompanhar a análise."));
    const start = el("button", "button button-primary", "Criar sessão");
    start.type = "button";
    start.addEventListener("click", openDialog);
    empty.append(start);
  }
  return empty;
}

function bubble(role, text, options = {}) {
  const root = el("div", `chat-line ${role}${options.stale ? " stale" : ""}`);
  if (role === "assistant") {
    const avatar = el("span", "chat-avatar", "CF");
    avatar.setAttribute("aria-hidden", "true");
    root.append(avatar);
  }
  const box = el("div", "bubble");
  box.append(el("strong", "bubble-meta", role === "user" ? "Você"
    : options.stale ? `Resposta histórica · revisão ${options.revision}` : "ClaimFlow AI"),
  el("p", "", text));
  if (options.citations?.length) {
    const sources = el("div", "source-chips");
    for (const source of options.citations) sources.append(el("span", "", source));
    box.append(sources);
  }
  root.append(box);
  return root;
}

function renderSession(scroll = false) {
  const current = state.session;
  const currentMessages = current?.messages ?? [];
  const [status, style] = claimStatus(current);
  const caseBadge = badge(status, style);
  caseBadge.id = "case-status";
  $("case-status").replaceWith(caseBadge);
  $("case-title").textContent = current ? `Solicitação de ${memberName(current.member_id)}` : "Atendimento";
  $("case-subtitle").textContent = current ? `LumenKit · Sessão ${current.session_id.slice(0, 8)}`
    : "Velmora Cooperative · LumenKit";
  $("revision").textContent = current ? `Revisão de evidência ${current.revision}` : "Sem revisão de evidência";
  $("composer").hidden = !current;
  $("identify").hidden = Boolean(current?.member_confirmed);
  $("continue").hidden = !current?.member_confirmed;
  $("message-count").textContent = `${currentMessages.length} ${currentMessages.length === 1 ? "turno" : "turnos"}`;
  const transcript = $("transcript");
  const turns = currentMessages.map(turn => {
    const item = el("article", "turn");
    item.append(bubble("user", turn.request),
      bubble("assistant", turn.answer, {stale: turn.stale, revision: turn.revision, citations: turn.citations}));
    return item;
  });
  const items = turns.length ? turns : [emptyTranscript(Boolean(current))];
  transcript.replaceChildren(...items);
  if (scroll) transcript.scrollTop = transcript.scrollHeight;
  overview($("panel-overview"), current);
  evidence($("panel-evidence"), current);
  renderSidebar();
}

function renderTrace() {
  trace($("panel-trace"), state.trace, state.traceId, id => {
    state.traceId = id;
    renderTrace();
    $("panel-trace").querySelector("select")?.focus();
  });
}

async function refreshTrace() {
  if (!state.session) return renderTrace();
  const id = state.session.session_id;
  const result = await api(sessionPath("/trace"));
  if (id !== state.session?.session_id) return;
  state.trace = result.turns;
  renderTrace();
}

async function acceptSession(session, scroll = false) {
  const changed = state.session?.session_id !== session.session_id;
  state.session = session;
  const known = state.sessions.find(s => s.session_id === session.session_id);
  if (known) Object.assign(known, {revision: session.revision});
  else {
    const {session_id, member_id, created_at, revision} = session;
    state.sessions.unshift({session_id, member_id, created_at, revision});
  }
  if (changed) {
    state.trace = [];
    state.traceId = null;
    resetUpload();
    $("message").value = "";
    localStorage.setItem("claimflow-current-session", session.session_id);
    renderTrace();
  }
  renderSession(scroll);
  if (state.tab === "trace") {
    try { await refreshTrace(); }
    catch { showError("A sessão foi atualizada, mas o percurso não pôde ser carregado."); }
  }
}

async function openSession(id, jump = false) {
  const session = await api(`/sessions/${encodeURIComponent(id)}`);
  await acceptSession(session, true);
  if (jump) focusConversation();
}

function focusConversation() {
  if (window.matchMedia("(max-width: 570px)").matches) $("conversation").scrollIntoView();
}

async function createSession(memberId) {
  const session = await api("/sessions", {method: "POST", body: JSON.stringify({member_id: memberId})});
  await acceptSession(session);
  focusConversation();
}

async function sendMessage(payload) {
  const result = await api(sessionPath("/messages"), {method: "POST", body: JSON.stringify(payload)});
  await acceptSession(result.session, true);
}

async function upload(body, replace = false) {
  const result = await api(sessionPath(`/documents${replace ? "?replace_primary=true" : ""}`), {method: "POST", body});
  await acceptSession(result.session, true);
}

function runScenario(scenario) {
  return action("Criando sessão do cenário", async () => {
    await createSession(scenario.member ?? "CF-MEMBER-VEXA");
    for (const step of scenario.steps) {
      say(step.label);
      if (step.type === "message") await sendMessage(step.body);
      else await upload(await scenarioDocument(step.fixture, state.session.session_id), step.replace);
    }
  });
}

function openDialog() {
  if (!state.busy && !$("session-dialog").open) $("session-dialog").showModal();
}

function resetUpload() {
  $("file").value = "";
  $("upload-form").hidden = true;
  $("replace-primary").checked = false;
}

async function selectTab(tab) {
  state.tab = tab;
  for (const button of document.querySelectorAll("[data-tab]")) {
    const selected = button.dataset.tab === tab;
    button.setAttribute("aria-selected", String(selected));
    button.tabIndex = selected ? 0 : -1;
    $(`panel-${button.dataset.tab}`).hidden = !selected;
  }
  if (tab === "trace" && !state.busy) await action("Carregando percurso", refreshTrace);
}

function wireEvents() {
  $("new-session").addEventListener("click", openDialog);
  $("close-dialog").addEventListener("click", () => $("session-dialog").close());
  $("session-form").addEventListener("submit", event => {
    event.preventDefault();
    $("session-dialog").close();
    action("Criando sessão", () => createSession($("member-id").value));
  });
  $("clear-error").addEventListener("click", () => showError());
  $("identify").addEventListener("click", () => action("Consultando cadastro do membro",
    () => sendMessage({confirm_member: true})));
  $("continue").addEventListener("click", () => action("Retomando solicitação",
    () => sendMessage({continue_claim: true})));
  $("message-form").addEventListener("submit", event => {
    event.preventDefault();
    const message = $("message").value.trim();
    if (!message) return;
    action("Analisando mensagem", async () => {
      await sendMessage({message});
      $("message").value = "";
    });
  });
  $("choose-file").addEventListener("click", () => $("file").click());
  $("file").addEventListener("change", () => {
    const file = $("file").files[0];
    if (!file) return resetUpload();
    if (!file.name.toLowerCase().endsWith(".json") || file.size > maxDocumentSize || file.size === 0) {
      resetUpload();
      showError("Selecione um documento sintético JSON de até 64 KiB.");
      return;
    }
    showError();
    $("filename").textContent = file.name;
    $("upload-form").hidden = false;
  });
  $("cancel-upload").addEventListener("click", resetUpload);
  $("upload-form").addEventListener("submit", event => {
    event.preventDefault();
    const file = $("file").files[0];
    if (!file) return;
    action("Validando documento", async () => {
      await upload(file, $("replace-primary").checked);
      resetUpload();
    });
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && state.session && !state.busy) {
      void action("Atualizando revisão", async () => acceptSession(await api(sessionPath())));
    }
  });
  const tabs = [...document.querySelectorAll("[data-tab]")];
  for (const [index, tab] of tabs.entries()) {
    tab.addEventListener("click", () => selectTab(tab.dataset.tab));
    tab.addEventListener("keydown", event => {
      const targets = {ArrowLeft: -1, ArrowRight: 1};
      const delta = targets[event.key];
      if (delta == null && event.key !== "Home" && event.key !== "End") return;
      event.preventDefault();
      const target = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1
        : (index + delta + tabs.length) % tabs.length;
      tabs[target].focus();
      selectTab(tabs[target].dataset.tab);
    });
  }
}

async function refreshReady() {
  const status = $("service-status");
  try {
    const runtime = await api("/ready");
    status.dataset.health = "ready";
    status.lastChild.textContent = " Serviço disponível";
    $("runtime-mode").textContent = runtime.mode === "real" ? "LLM real" : "Offline · Simulado";
    const embedding = runtime.retrieval ?? "";
    $("retrieval-mode").textContent = embedding.toLowerCase().includes("minilm")
      ? "Busca híbrida · MiniLM local" : "Busca híbrida · Embeddings simulados";
  } catch {
    status.dataset.health = "error";
    status.lastChild.textContent = " Serviço indisponível";
    $("retrieval-mode").textContent = "Aguardando dependências";
  }
}

async function loadMembers() {
  try {
    const data = await api("/members");
    if (!data.members?.length) return;
    const select = $("member-id");
    const selected = select.value;
    const options = data.members.map(id => {
      const option = el("option", "", memberName(id));
      option.value = id;
      return option;
    });
    select.replaceChildren(...options);
    if (data.members.includes(selected)) select.value = selected;
  } catch {
    // Two built-in synthetic choices keep the local form useful when discovery is unavailable.
  }
}

async function start() {
  wireEvents();
  renderScenarios();
  renderSession();
  renderTrace();
  void refreshReady();
  await action("Carregando sessões", async () => {
    const payload = await api("/sessions");
    state.sessions = payload.sessions;
    renderSidebar();
    const previous = localStorage.getItem("claimflow-current-session");
    const selected = state.sessions.find(s => s.session_id === previous) ?? state.sessions[0];
    if (selected) await openSession(selected.session_id);
  });
  void loadMembers();
}

void start();
