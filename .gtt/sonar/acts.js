/* ===== the person's own acts, done in the page (served only) =============================================================================
   Each one is an operation the project's Bootstrap offers to the door of Sonar (`doors: ["sonar"]` in its catalog): the same operation the
   terminal runs, with the person's proof added by the server. Nothing here ratifies: approving, promoting, running, undoing and freezing are
   not on this list. Text only, never markup. The static page has none of this and keeps its commands to copy. */
function pclear(el) { while (el.firstChild) el.removeChild(el.firstChild); }

/* One act as a button. `o.confirm` makes it ask once ("are you sure? yes / no") before it runs: for what discards. */
function personAct(label, op, args, o) {
  o = o || {};
  var wrap = h("span", { class: "pact" }), msg = h("span", { class: "small", text: "" });
  var key = "pact|" + op + "|" + label + "|" + JSON.stringify(typeof args === "function" ? "" : args);
  function idle() {
    pclear(wrap);
    wrap.appendChild(h("button", { type: "button", class: "btn " + (o.cls || "ghost"), title: o.title || "", text: label, on: { click: o.confirm ? sure : run } }));
    wrap.appendChild(msg);
  }
  function sure() {
    pclear(wrap);
    wrap.appendChild(h("span", { class: "small", text: o.confirm + " " }));
    wrap.appendChild(h("button", { type: "button", class: "btn pri", text: L("Sí", "Yes"), on: { click: run } }));
    wrap.appendChild(h("button", { type: "button", class: "btn ghost", text: "No", on: { click: idle } }));
  }
  function run() {
    if (BUSY[key]) return; BUSY[key] = true;
    var a = typeof args === "function" ? args() : args;
    pclear(wrap); wrap.appendChild(h("span", { class: "small", text: "…" }));
    ACT(op, a).then(function (r) {
      BUSY[key] = false; msg.textContent = r.ok ? (o.done || L("hecho", "done")) : ((r.body && r.body.error) || L("no se pudo", "could not")) ; msg.className = "small" + (r.ok ? "" : " bad");
      idle(); if (r.ok) poll2();
    });
  }
  idle();
  return wrap;
}
function snapMe() { var s = currentSnap(); return s && s.me ? String(s.me) : ""; }

/* An entry of the inbox: park it, reopen it, drop an idea or reject a proposal (asks first), change its priority, withdraw the package waiting for you. */
function inboxActs(snap, r) {
  if (!editable(snap) || !r || !r.ref || !/^[A-Z]+-\d+$/.test(r.ref)) return null;
  var box = h("div", { class: "pacts" }), live = ["new", "review", "accepted", "ratify", "work"].indexOf(r.stage) >= 0, isIdea = /^IDEA-/.test(r.ref);
  var rk = "reason|" + r.ref, reason = h("input", { type: "text", maxlength: "200", placeholder: L("motivo (opcional)", "reason (optional)"), "aria-label": L("motivo de lo que hagas con ", "reason for what you do with ") + r.ref });
  reason.value = DRAFTS[rk] || ""; reason.addEventListener("input", function () { DRAFTS[rk] = reason.value; });
  var withReason = function () { var a = { ref: r.ref }; if (reason.value.trim()) a.reason = reason.value.trim(); return a; };
  if (r.stage === "parked") box.appendChild(personAct(L("Reabrir", "Reopen"), "inbox.reopen", { ref: r.ref }));
  else if (live) {
    box.appendChild(reason);
    box.appendChild(personAct(L("Aparcar", "Park"), "inbox.park", withReason, { title: L("Queda pausada hasta que la reabras", "It is paused until you reopen it") }));
    box.appendChild(isIdea ? personAct(L("Descartar", "Drop"), "inbox.drop", withReason, { confirm: L("¿Descartar la idea?", "Drop the idea?") })
                           : personAct(L("Rechazar", "Reject"), "inbox.reject", withReason, { confirm: L("¿Rechazar la propuesta?", "Reject the proposal?") }));
  }
  if (r.stage === "accepted" || r.stage === "ratify") {
    var sel = h("select", { "aria-label": L("prioridad de ", "priority of ") + r.ref });
    [["urgent", L("urgente", "urgent")], ["normal", "normal"], ["low", L("baja", "low")]].forEach(function (p) { sel.appendChild(h("option", { value: p[0], text: p[1] })); });
    sel.value = r.priority || "normal";
    sel.addEventListener("change", function () { ACT("inbox.priority", { ref: r.ref, priority: sel.value }).then(function (res) { if (res.ok) poll2(); }); });
    box.appendChild(h("span", { class: "small", text: L("prioridad", "priority") })); box.appendChild(sel);
  }
  if (r.stage === "ratify" && r.command) {
    var m = /gtt promote ([A-Za-z0-9._-]+)/.exec(r.command);
    if (m) box.appendChild(personAct(L("Retirar el paquete", "Withdraw the package"), "proposal.withdraw", { proposal: m[1] }, { confirm: L("¿Retirar el paquete? Se archiva, no se borra.", "Withdraw the package? It is archived, not deleted.") }));
  }
  return box.childNodes.length ? box : null;
}

/* An observation: accept it (it is intended), reject it (it must be undone) or defer it, with your own words if you like. */
function observationButtons(f, acts) {
  var snap = currentSnap(); if (!editable(snap) || !f.observation || !/^OBS-\d+$/.test(f.observation)) return null;
  var box = h("details", { class: "obsacts", open: "open" }, h("summary", { text: L("Atender ", "Attend ") + f.observation }));
  var nk = "note|" + f.observation, note = h("input", { type: "text", maxlength: "300", placeholder: L("tu motivo (opcional)", "your reason (optional)"), "aria-label": L("motivo para ", "reason for ") + f.observation });
  note.value = DRAFTS[nk] || ""; note.addEventListener("input", function () { DRAFTS[nk] = note.value; });
  var args = function () { var a = { id: f.observation, by: snapMe() }; if (note.value.trim()) a.note = note.value.trim(); return a; };
  var words = { accept: L("Aceptar (es intencional): se va", "Accept (it is intended): it leaves"), reject: L("Rechazar (hay que deshacerlo): frena lo afectado", "Reject (it must be undone): stops the affected work"), defer: L("Diferir: sigue en la lista", "Defer: it stays listed") };
  box.appendChild(note);
  (acts || []).forEach(function (a) {
    if (!words[a.act]) return;
    box.appendChild(h("div", { class: "obsact" }, h("span", { class: "small", text: words[a.act] }),
      personAct({ accept: L("Aceptar", "Accept"), reject: L("Rechazar", "Reject"), defer: L("Diferir", "Defer") }[a.act], "governance." + a.act, args,
        { cls: a.act === "accept" ? "pri" : "ghost", confirm: a.act === "reject" ? L("¿Rechazarla? Frena el trabajo afectado.", "Reject it? It stops the affected work.") : null })));
  });
  return box;
}

/* A draft of an ADR: only its title; the agent and you write the rest. */
function adrForm(snap) {
  if (!editable(snap)) return null;
  var key = "adr|title", input = h("input", { type: "text", maxlength: "120", placeholder: L("título de la decisión", "title of the decision"), "aria-label": L("título del borrador de ADR", "title of the ADR draft") });
  input.value = DRAFTS[key] || ""; input.addEventListener("input", function () { DRAFTS[key] = input.value; });
  var go = personAct(L("Empezar borrador", "Start a draft"), "adr.new", function () { return { title: input.value.trim() }; }, { cls: "go", done: L("creado: míralo en la Bandeja", "created: see it in the Inbox") });
  return h("details", { class: "adrform" }, h("summary", { text: L("Empezar un borrador de ADR", "Start an ADR draft") }), h("div", { class: "row" }, input, go));
}

/* The consultation thread: forget it, or take it as up to date with today's design. */
function consultButtons(snap) {
  if (!editable(snap) || !snap.consult || !(snap.consult.thread && snap.consult.thread.url)) return null;
  return h("span", { class: "pacts" },
    personAct(L("Dar por al día", "Mark up to date"), "consult.seen", {}, { title: L("Toma el hilo como al día con el diseño de hoy", "Takes the thread as up to date with today's design") }),
    personAct(L("Olvidar el hilo", "Forget the thread"), "consult.clear", {}, { confirm: L("¿Olvidar el hilo?", "Forget the thread?") }));
}

/* "Ask claude": writes the text in the prompt so that you read it, change it or send it as it is. Null when the prompt is not there: the page then copies it. */
function servedAsk(text) {
  if (!(typeof agentAsk === "function" && AG && AG.state && AG.state.available)) return null;
  return h("button", { type: "button", class: "btn go", title: L("Lo escribe en el prompt: lo revisas y lo envías", "Writes it in the prompt: you read it and send it"), text: L("pedir a claude", "ask claude"),
    on: { click: function (ev) { ev.stopPropagation(); agentAsk(text); } } });
}

/* ===== ratifying, in a page that shows what it ratifies ===================================================================================
   Approving, promoting and running are the person's. Here they are done only after seeing the WHOLE dry run (the text the terminal shows),
   typing the reference, and - where the project asks for it - the passphrase. What is confirmed carries the sha256 of the text that was shown:
   if what the act would do changed meanwhile, the Bootstrap refuses it and nothing is written. The passphrase is sent once and not kept. */
var RAT = { root: null };
function ratPad(n) { n = String(parseInt(n, 10)); while (n.length < 3) n = "0" + n; return n; }
function ratifySpec(command) {
  var c = shortCmd(String(command || "")).trim(), m;
  if ((m = /^gtt approve (EPIC-\d{1,6})$/.exec(c))) return { op: "epic.approve", args: { epic: m[1] }, title: L("Aprobar ", "Approve ") + m[1] };
  if ((m = /^gtt promote ([A-Za-z0-9][A-Za-z0-9._-]*)$/.exec(c))) return { op: "promotion.apply", args: { set: m[1] }, title: L("Promover ", "Promote ") + m[1] };
  if ((m = /^gtt run (\d{1,6})$/.exec(c))) return { op: "run.execute", args: { run: m[1] }, title: L("Correr ", "Run ") + "RUN-" + ratPad(m[1]) };
  if ((m = /^gtt adr adopt (gtt-domain\/adr\/[A-Za-z0-9][A-Za-z0-9._-]*\.md)$/.exec(c))) return { op: "adr.adopt", args: { file: m[1] }, title: L("Adoptar ", "Adopt ") + m[1].split("/").pop() };
  return null;
}
function ratifyNode(command) {
  var snap = currentSnap(); if (!editable(snap)) return null;
  var spec = ratifySpec(command); if (!spec) return null;
  return h("span", { class: "rat" },
    h("button", { type: "button", class: "btn pri", title: L("Muestra lo que se aplicará y pide tu confirmación", "Shows what will be applied and asks for your confirmation"), text: spec.title + "…", on: { click: function () { ratifyOpen(spec); } } }),
    copyButton(command));
}
function ratPost(body) {
  var snap = currentSnap();
  return fetch("/api/ratify", { method: "POST", headers: { "Content-Type": "application/json", "X-GTT-Sonar": "1" }, body: JSON.stringify(Object.assign({ repo: snap ? snap.repo.path : null }, body)) })
    .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, status: r.status, body: j || {} }; }, function () { return { ok: r.ok, status: r.status, body: {} }; }); })
    .catch(function () { return { ok: false, status: 0, body: { error: L("sin conexión con Sonar", "no connection to Sonar") } }; });
}
function ratifyClose() { if (RAT.root) { pclear(RAT.root); RAT.root.style.display = "none"; } document.removeEventListener("keydown", ratKey); }
function ratKey(ev) { if (ev.key === "Escape") ratifyClose(); }
function ratifyOpen(spec) {
  if (!RAT.root) { RAT.root = h("div", { id: "ratify" }); document.body.appendChild(RAT.root); }
  var root = RAT.root; pclear(root); root.style.display = "";
  document.addEventListener("keydown", ratKey);
  var state = { sha: "", typed: "", proof: false }, busy = false;
  var msg = h("div", { class: "ratmsg small", text: L("Leyendo lo que se aplicará…", "Reading what will be applied…") });
  var pre = h("pre", { class: "ratpre", tabindex: "0", "aria-label": L("Lo que se aplicará", "What will be applied") });
  var typed = h("input", { type: "text", id: "rat-typed", autocomplete: "off", spellcheck: "false", "aria-label": L("Escribe la referencia para confirmar", "Type the reference to confirm") });
  var pass = h("input", { type: "password", id: "rat-pass", autocomplete: "off", "aria-label": L("Tu clave de GTT", "Your GTT passphrase"), placeholder: L("tu clave de GTT", "your GTT passphrase") });
  var passRow = h("div", { class: "ratrow" }, pass); passRow.style.display = "none";
  var ok = h("button", { type: "button", class: "btn pri", text: L("Ratificar", "Ratify"), disabled: "disabled" });
  var again = h("button", { type: "button", class: "btn", text: L("Mirar de nuevo", "Look again") }); again.style.display = "none";
  var cancel = h("button", { type: "button", class: "btn ghost", text: L("Cancelar", "Cancel"), on: { click: ratifyClose } });
  var hint = h("div", { class: "small" });
  function ready() { ok.disabled = busy || !state.sha || typed.value.trim() !== state.typed || (state.proof && !pass.value); if (ok.disabled) ok.setAttribute("disabled", "disabled"); else ok.removeAttribute("disabled"); }
  typed.addEventListener("input", ready); pass.addEventListener("input", ready);
  function load() {
    state.sha = ""; ok.setAttribute("disabled", "disabled"); again.style.display = "none"; pre.textContent = ""; msg.className = "ratmsg small"; msg.textContent = L("Leyendo lo que se aplicará…", "Reading what will be applied…");
    ratPost({ op: spec.op, args: spec.args, dry: true }).then(function (r) {
      if (!r.ok) { msg.className = "ratmsg small bad"; msg.textContent = (r.body && r.body.error) || L("no se pudo leer", "could not be read"); return; }
      state.sha = r.body.dry_sha; state.typed = r.body.typed; state.proof = !!r.body.proof;
      pre.textContent = r.body.output || "";
      msg.textContent = L("Esto es lo que se aplicará. Si no es lo que ves aquí, no se aplica.", "This is what will be applied. If it is not what you see here, it is not applied.");
      hint.textContent = L("Para confirmar, escribe ", "To confirm, type ") + state.typed + (state.proof ? L(" y tu clave.", " and your passphrase.") : ".");
      passRow.style.display = state.proof ? "" : "none"; ready(); typed.focus();
    });
  }
  again.addEventListener("click", load);
  ok.addEventListener("click", function () {
    if (ok.disabled || busy) return; busy = true; ready(); msg.className = "ratmsg small"; msg.textContent = "…";
    var secret = pass.value; pass.value = "";
    ratPost({ op: spec.op, args: spec.args, dry_sha: state.sha, typed: typed.value.trim(), passphrase: secret }).then(function (r) {
      busy = false; secret = "";
      if (r.ok) { ratifyClose(); poll2(); return; }
      msg.className = "ratmsg small bad";
      if (r.status === 409) { msg.textContent = (r.body && r.body.message) || L("Cambió desde que lo viste.", "It changed since you saw it."); again.style.display = ""; pre.textContent = ""; state.sha = ""; }
      else msg.textContent = (r.body && r.body.error) || L("no se pudo", "could not"); ready();
    });
  });
  root.appendChild(h("div", { class: "ratback", on: { click: ratifyClose } }));
  root.appendChild(h("div", { class: "ratbox", role: "dialog", "aria-modal": "true", "aria-label": spec.title },
    h("h2", { text: spec.title }), msg, pre, hint, h("div", { class: "ratrow" }, typed), passRow, h("div", { class: "ratrow" }, ok, again, cancel)));
  load();
}
