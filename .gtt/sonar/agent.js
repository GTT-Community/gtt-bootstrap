/* ===== the prompt of Sonar: you talk to the agent here, and decide where it asks =====================================================
   Part of the served page only (the static one has no server to talk to). It lives OUTSIDE #app, so that a repaint of the page never
   takes away what is being typed or said. Everything is painted with textContent (h()); nothing the agent writes is ever markup.

   The server it talks to (internal/app/sonaragent.go, behind the same cookie as /api/act):
     GET  /api/agent/state?repo=P   -> {available, why, ade, sessions: [{id, title, at}], busy, other, acts: [{ref, text}]}
     POST /api/agent/send           {repo, text, session, machine, notice_only}  -> one JSON event per line (ndjson):
                                    start{session} message{text} tool{tool,text} file{path} permission{tool,text} (denied)
                                    permission_request{id,tool,text} end{stopped} error{text}
     POST /api/agent/stop           {repo}
     POST /api/agent/permission     {repo, id, allow}
   A server that has none of it answers 404 to the state: the prompt is not drawn at all. */
var AG = { repo: null, cur: null, state: null, el: null, busy: false, prefill: "", menu: false, timer: null };
var AG_REF = /\b(?:ASK|DEC|REV|RUN|EPIC|STORY|PROP|IDEA|GAP|ADR|OBS)-\d+\b/g;

function agKey(repo) { return "gtt-sonar-agent|" + repo; }
function agLoad(repo) {
  try { var raw = sessionStorage.getItem(agKey(repo)); if (raw) { var o = JSON.parse(raw); if (o && Array.isArray(o.items)) return o; } } catch (e) {}
  return { session: null, items: [], open: false, draft: "" };
}
function agSave() {
  if (!AG.cur || !AG.repo) return;
  try { sessionStorage.setItem(agKey(AG.repo), JSON.stringify({ session: AG.cur.session, items: AG.cur.items.slice(-200), open: AG.cur.open, draft: AG.cur.draft })); } catch (e) {}
}
function agRepo() { var s = currentSnap(); return s && s.repo ? s.repo.path : null; }
function agPost(path, body) {
  return fetch(path, { method: "POST", headers: { "Content-Type": "application/json", "X-GTT-Sonar": "1" }, body: JSON.stringify(body) });
}

/* ---------- what the references in a message are, seen from the snapshot: never from what the agent said ---------- */
function agIndex(snap) {
  var ix = {};
  function put(ref, kind, title, state, item) { if (ref && !ix[ref]) ix[ref] = { kind: kind, title: title || "", state: state || "", item: item || null }; }
  (snap.needs_you || []).forEach(function (n) { put(n.ref, "need", n.title, "yours", n); });
  (snap.epics || []).forEach(function (e) { put(e.ref, "epic", e.title, e.raw_status || e.status, e); });
  (snap.stories || []).forEach(function (s) { put(s.ref, "story", s.title, s.status, s); });
  (snap.inbox || []).forEach(function (r) { put(r.ref, "inbox", r.title, r.stage, r); });
  (snap.decisions || []).forEach(function (d) { put(d.ref, "decision", d.title, "told", d); });
  (snap.adrs || []).forEach(function (a) { put(a.ref, "adr", a.title, a.status || a.state, a); });
  Object.keys(snap.asked || {}).forEach(function (ref) { put(ref, "asked", "", "answered", null); });
  return ix;
}
function agStateWord(info) {
  if (info.kind === "need") return L("te toca", "yours");
  if (info.kind === "asked") return L("respondida", "answered");
  if (info.kind === "decision") return L("dicha", "told");
  return info.state || "";
}
function agCard(ref) {
  var snap = currentSnap(); if (!snap) return null;
  var info = agIndex(snap)[ref];
  if (!info) return h("div", { class: "agcard gone" }, h("div", { class: "ct" }, h("b", { text: ref }), h("span", { text: L("no existe en este proyecto", "does not exist in this project") })));
  var mine = info.kind === "need";
  var card = h("div", { class: "agcard" + (mine ? "" : " done") },
    h("div", { class: "ct" }, h("b", { text: ref }), h("span", { text: info.title }), h("span", { class: "cs", text: agStateWord(info) })));
  if (mine) card.appendChild(actNode(snap, info.item, true));
  else if (info.kind === "epic" || info.kind === "story") card.appendChild(h("a", { class: "small", href: "#/view=backlog&q=" + encodeURIComponent(ref), text: L("ver en el Backlog", "see in the Backlog") }));
  return card;
}

/* ---------- a message: paragraphs, its references as chips, and under it a live card for each (at most four) ---------- */
function agText(text) {
  var out = [], seen = [];
  String(text).split(/\n{2,}/).forEach(function (para) {
    var p = h("p"), last = 0, m;
    AG_REF.lastIndex = 0;
    while ((m = AG_REF.exec(para))) {
      if (m.index > last) p.appendChild(document.createTextNode(para.slice(last, m.index)));
      var known = !!agIndex(currentSnap() || { })[m[0]];
      p.appendChild(h("span", { class: "agref" + (known ? "" : " gone"), text: m[0], title: known ? "" : L("no existe", "does not exist") }));
      if (seen.indexOf(m[0]) < 0) seen.push(m[0]);
      last = m.index + m[0].length;
    }
    if (last < para.length) p.appendChild(document.createTextNode(para.slice(last)));
    out.push(p);
  });
  return { paragraphs: out, refs: seen.slice(0, 4) };
}
function agPaintItem(it, group) {
  if (it.k === "you") {
    var you = h("div", { class: "agmsg you" + (it.machine ? " machine" : "") }, h("span", { class: "who", text: L("tú", "you"), "data-note": L("texto de Sonar, sin cambios", "text from Sonar, unchanged") }));
    String(it.text).split(/\n{2,}/).forEach(function (t) { you.appendChild(h("p", { text: t })); });
    return you;
  }
  if (it.k === "claude") {
    var made = agText(it.text), box = h("div", { class: "agmsg claude" }, h("span", { class: "who", text: "claude" }), made.paragraphs);
    made.refs.forEach(function (r) { var c = agCard(r); if (c) box.appendChild(c); });
    return box;
  }
  if (it.k === "tool") return h("div", { class: "agdo", text: L("usó: ", "used: ") + it.text });
  if (it.k === "file") return h("div", { class: "agdo", text: L("tocó: ", "touched: ") + it.text });
  if (it.k === "denied") return h("div", { class: "agdo den", text: L("no tuvo permiso para: ", "was not allowed to: ") + it.text });
  if (it.k === "err") return h("div", { class: "agdo err", text: it.text });
  if (it.k === "end") return h("div", { class: "agdo", text: it.stopped ? L("detenido", "stopped") : "" });
  if (it.k === "perm") return agPermission(it);
  return null;
}
function agPermission(it) {
  var box = h("div", { class: "agperm" }, h("div", { text: L("claude pide permiso para usar ", "claude asks to use ") + it.tool }), it.text ? h("code", { text: it.text }) : null);
  if (it.answered) { box.appendChild(h("div", { class: "small", text: it.answered === "allow" ? L("permitido", "allowed") : L("negado", "denied") })); return box; }
  var row = h("div", { class: "row" });
  [["allow", L("Permitir", "Allow"), "btn pri"], ["deny", L("Negar", "Deny"), "btn"]].forEach(function (b) {
    row.appendChild(h("button", { type: "button", class: b[2], text: b[1], on: { click: function () {
      if (it.answered) return; it.answered = b[0]; agPaintLog(); agSave();
      agPost("/api/agent/permission", { repo: AG.repo, id: it.id, allow: b[0] === "allow" }).catch(function () {});
    } } }));
  });
  box.appendChild(row);
  return box;
}
function agPaintLog() {
  if (!AG.el || !AG.cur) return;
  var log = AG.el.log, near = log.scrollHeight - log.scrollTop - log.clientHeight < 60;
  while (log.firstChild) log.removeChild(log.firstChild);
  var toolsRun = [];
  function flush() { if (toolsRun.length) { log.appendChild(h("div", { class: "agdo", text: L("usó: ", "used: ") + toolsRun.join(" · ") })); toolsRun = []; } }
  AG.cur.items.forEach(function (it) {
    if (it.k === "tool") { if (toolsRun.indexOf(it.text) < 0) toolsRun.push(it.text); return; }
    flush();
    var node = agPaintItem(it); if (node && (it.k !== "end" || it.stopped)) log.appendChild(node);
  });
  flush();
  if (near) log.scrollTop = log.scrollHeight;
}

/* ---------- the head: who, doing what, the conversations ---------- */
function agPaintHead() {
  if (!AG.el) return;
  var st = AG.state || {}, e = AG.el;
  var snap = currentSnap(), working = snap && snap.working_now && snap.working_now[0] ? snap.working_now[0].ref : "";
  var text, cls = "agst";
  if (!st.available) { text = st.why || L("no disponible", "not available"); cls += " warn"; }
  else if (AG.busy) { text = L("claude trabajando", "claude working") + (working ? " · " + working : ""); cls += " busy"; }
  else if (st.other) { text = st.other; cls += " warn"; }
  else text = L("listo", "ready");
  e.status.className = cls; e.status.textContent = text;
  e.stop.style.display = AG.busy ? "" : "none";
  e.send.disabled = !st.available || AG.busy;
  e.input.disabled = !st.available;
  e.box.className = "agbox" + (AG.cur && AG.cur.open ? " open" : "");
  e.toggle.textContent = AG.cur && AG.cur.open ? L("ocultar", "hide") : L("ver", "show");
  var n = (st.acts || []).length;
  e.acts.style.display = n && !AG.busy ? "" : "none";
  e.actsText.textContent = n ? L("Desde tu último mensaje: ", "Since your last message: ") + st.acts.map(function (a) { return a.text; }).join(" · ") : "";
}
function agPaintMenu() {
  var menu = AG.el.menu; while (menu.firstChild) menu.removeChild(menu.firstChild);
  menu.style.display = AG.menu ? "" : "none";
  if (!AG.menu) return;
  var sessions = (AG.state && AG.state.sessions) || [];
  menu.appendChild(h("button", { type: "button", on: { click: function () { agNew(); } } }, h("span", { text: L("Nueva conversación", "New conversation") })));
  sessions.forEach(function (s) {
    menu.appendChild(h("button", { type: "button", on: { click: function () { agResume(s.id); } } }, h("span", { text: s.title || s.id.slice(0, 8) }), h("small", { text: s.at ? ago(s.at) : "" })));
  });
  if (!sessions.length) menu.appendChild(h("div", { class: "small", text: L("Aún no hay conversaciones de este proyecto.", "No conversations of this project yet.") }));
}
function agNew() { AG.menu = false; AG.cur.session = null; AG.cur.items = []; agSave(); agPaintAll(); }
function agResume(id) {
  AG.menu = false; AG.cur.session = id; AG.cur.items = [{ k: "end", stopped: false }];
  AG.cur.items = [{ k: "err", text: L("Conversación retomada: claude recuerda lo que hablaron; aquí empiezas de nuevo la pantalla.", "Conversation resumed: claude remembers what you said; this screen starts empty.") }];
  AG.cur.open = true; agSave(); agPaintAll();
}

/* ---------- sending, and the stream of what happens ---------- */
function agEvent(ev) {
  var it = AG.cur.items;
  if (ev.kind === "start") AG.cur.session = ev.session || AG.cur.session;
  else if (ev.kind === "message") it.push({ k: "claude", text: ev.text });
  else if (ev.kind === "tool") it.push({ k: "tool", text: ev.tool + (ev.text ? " " + String(ev.text).slice(0, 80) : "") });
  else if (ev.kind === "file") it.push({ k: "file", text: ev.path });
  else if (ev.kind === "permission") it.push({ k: "denied", text: ev.tool + (ev.text ? " " + ev.text : "") });
  else if (ev.kind === "permission_request") it.push({ k: "perm", id: ev.id, tool: ev.tool, text: ev.text || "" });
  else if (ev.kind === "error") { it.push({ k: "err", text: ev.text || L("falló", "failed") }); AG.busy = false; }
  else if (ev.kind === "end") { it.push({ k: "end", stopped: !!ev.stopped }); AG.busy = false; }
  agSave(); agPaintLog(); agPaintHead();
}
function agSend(text, noticeOnly) {
  if (AG.busy || !AG.cur) return;
  text = String(text || "").trim();
  if (!text && !noticeOnly) return;
  var machine = !noticeOnly && !!AG.prefill && text === AG.prefill;
  AG.prefill = ""; AG.cur.draft = ""; AG.el.input.value = "";
  if (!noticeOnly) AG.cur.items.push({ k: "you", text: text, machine: machine });
  AG.cur.open = true; AG.busy = true; agSave(); agPaintAll();
  var repo = AG.repo, cur = AG.cur;
  agPost("/api/agent/send", { repo: repo, text: text, session: cur.session, machine: machine, notice_only: !!noticeOnly }).then(function (r) {
    if (!r.ok) return r.json().then(function (j) { agEvent({ kind: "error", text: (j && j.error) || L("no se pudo enviar", "could not send") }); }, function () { agEvent({ kind: "error", text: L("no se pudo enviar", "could not send") }); });
    var reader = r.body.getReader(), dec = new TextDecoder(), buf = "";
    function pump() {
      return reader.read().then(function (x) {
        if (x.value) buf += dec.decode(x.value, { stream: true });
        var lines = buf.split("\n"); buf = lines.pop();
        lines.forEach(function (l) { if (!l.trim() || AG.cur !== cur) return; try { agEvent(JSON.parse(l)); } catch (e) {} });
        if (x.done) { if (AG.busy && AG.cur === cur) agEvent({ kind: "end", stopped: false }); agFetchState(); return null; }
        return pump();
      });
    }
    return pump();
  }).catch(function () { if (AG.cur === cur) agEvent({ kind: "error", text: L("se cortó la conexión con Sonar", "the connection to Sonar was lost") }); });
}
function agStop() { if (AG.busy) agPost("/api/agent/stop", { repo: AG.repo }).catch(function () {}); }

/* ---------- state from the server, and the page around it ---------- */
function agFetchState() {
  var repo = AG.repo; if (!repo) return;
  fetch("/api/agent/state?repo=" + encodeURIComponent(repo), { headers: { "X-GTT-Sonar": "1" } }).then(function (r) {
    if (r.status === 404) return null; return r.ok ? r.json() : null;
  }).then(function (st) {
    if (!st || repo !== AG.repo) { if (!st && AG.el) AG.el.root.style.display = "none"; return; }
    var was = !!(AG.state && AG.state.available);
    AG.state = st; if (st.busy && !AG.busy) AG.busy = true;
    AG.el.root.style.display = ""; document.body.classList.add("hasagent");
    agPaintHead(); if (AG.menu) agPaintMenu();
    if (was !== !!st.available) render();             /* the "ask claude" buttons of the page appear (or go back to copying) */
  }).catch(function () {});
}
function agPaintAll() { agPaintHead(); agPaintMenu(); agPaintLog(); }
function agBuild() {
  var root = document.getElementById("agent");
  if (!root) { root = h("div", { id: "agent" }); document.body.appendChild(root); }
  var status = h("span", { class: "agst" }), toggle = h("button", { type: "button", class: "btn ghost", on: { click: function () { AG.cur.open = !AG.cur.open; agSave(); agPaintHead(); agPaintLog(); } } });
  var menu = h("div", { class: "menu" }), conv = h("div", { class: "agconv" },
    h("button", { type: "button", class: "btn ghost", text: L("Conversaciones", "Conversations"), on: { click: function () { AG.menu = !AG.menu; agPaintMenu(); } } }), menu);
  var stop = h("button", { type: "button", class: "btn", text: L("Detener", "Stop"), on: { click: agStop } });
  var log = h("div", { class: "aglog", "aria-live": "polite" });
  var actsText = h("span"), acts = h("div", { class: "agacts" }, actsText, h("button", { type: "button", class: "btn", text: L("Avisar a claude", "Tell claude"), on: { click: function () { agSend("", true); } } }));
  var input = h("textarea", { id: "agent-input", rows: "1", maxlength: "4000", "aria-label": L("Escríbele a claude", "Write to claude"), placeholder: L("Escríbele a claude… (Enter envía, Shift+Enter salta de línea)", "Write to claude… (Enter sends, Shift+Enter for a new line)") });
  input.addEventListener("input", function () { AG.cur.draft = input.value; agSave(); });
  input.addEventListener("keydown", function (ev) { if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); agSend(input.value); } });
  var send = h("button", { type: "button", class: "btn go", text: L("Enviar", "Send"), on: { click: function () { agSend(input.value); } } });
  var box = h("div", { class: "agbox" }, h("div", { class: "aghead" }, h("b", { text: "claude" }), status, h("span", { class: "grow" }), conv, toggle, stop), log, acts, h("div", { class: "agcomp" }, input, send));
  root.appendChild(box); root.style.display = "none";
  AG.el = { root: root, box: box, status: status, toggle: toggle, menu: menu, stop: stop, log: log, acts: acts, actsText: actsText, input: input, send: send };
}
/* the page was repainted: the cards under the messages follow the snapshot, and the prompt follows the repo being looked at */
function agentAfterRender() {
  var repo = agRepo(); if (!AG.el) return;
  if (repo !== AG.repo) { AG.repo = repo; AG.cur = repo ? agLoad(repo) : null; AG.busy = false; AG.state = null; AG.menu = false; if (AG.cur) AG.el.input.value = AG.cur.draft || ""; agFetchState(); }
  if (AG.cur) agPaintLog();
}
function agentAsk(text) {            /* the "ask claude" buttons write here: the person reads it, changes it or sends it as it is */
  if (!AG.el || !AG.cur) return false;
  AG.prefill = String(text || ""); AG.el.input.value = AG.prefill; AG.cur.draft = AG.prefill; AG.cur.open = true; agSave(); agPaintAll(); AG.el.input.focus(); return true;
}
function agentStart() {
  agBuild();
  AG.repo = agRepo(); AG.cur = AG.repo ? agLoad(AG.repo) : null;
  if (AG.cur) AG.el.input.value = AG.cur.draft || "";
  agFetchState(); agPaintAll();
  AG.timer = setInterval(function () { if (!AG.busy) agFetchState(); }, 3000);
}
