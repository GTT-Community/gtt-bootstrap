#!/usr/bin/env python3
"""GTT Sonar - the prompt of the page (order sonar-power, section 2): you write to the agent, see what it says and does, decide in its cards.

  python3 .gtt/tests/sonar-agent.py

A fake server stands for the real one (which is the CLI's) and streams what an agent does; headless Chrome loads the served page and a script
drives it. Writes nothing in this repository. Skipped, and said, when Chrome is not installed."""
import hashlib
import http.server
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

os.environ.setdefault("GTT_SONAR_NO_WATCH", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, ".gtt", "scripts"))
import gtt_sonar as gs  # noqa: E402

spec = importlib.util.spec_from_file_location("sonar_demo", os.path.join(HERE, "fixtures", "sonar-demo.py"))
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)
COUNT, FAILS = 0, []


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    print(f"  ok    {label}" if cond else f"  FAIL  {label} {detail}")
    if not cond:
        FAILS.append(label)


# What the agent "says": a text with an existing question, one that does not exist, markup that must stay text, a tool run, a refusal,
# a permission to ask, and the end.
EVIL = '<img src=x onerror="window.PWNED=1"><script>window.PWNED=2</script>'


class Fake(http.server.BaseHTTPRequestHandler):
    page = b""
    snapshot = b""
    etag = '"one"'
    seen = []            # what the page sent: (path, body)
    state = {"available": True, "why": "", "ade": "claude", "sessions": [{"id": "11111111-2222-3333-4444-555555555555", "title": "define STORY-003", "at": "2026-12-01T10:00:00Z"}],
             "busy": False, "other": "", "acts": [{"ref": "ASK-001", "text": "respondiste ASK-001 con la opción 1"}]}
    mode = "full"
    results = None
    ratified = []
    done = threading.Event()

    def log_message(self, *a):
        pass

    def reply(self, code, body, kind="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            return self.reply(200, self.page, "text/html; charset=utf-8")
        if self.path == "/__bump":                   # the snapshot changed: the page will repaint at its next tick
            Fake.etag = '"bumped-%d"' % time.time()
            return self.reply(200, b"{}")
        if self.path.startswith("/api/snapshot"):
            if self.headers.get("If-None-Match") == Fake.etag:
                return self.reply(304, b"")
            return self.reply(200, self.snapshot, extra={"ETag": Fake.etag})
        if self.path.startswith("/api/agent/state"):
            if Fake.mode == "none":
                return self.reply(404, b"{}")
            return self.reply(200, json.dumps(Fake.state).encode())
        self.reply(404, b"{}")

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        Fake.seen.append((self.path, json.loads(body or "{}")))
        if self.path == "/api/agent/send":
            sent = json.loads(body)
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.end_headers()
            events = [{"kind": "start", "session": "99999999-8888-7777-6666-555555555555"}]
            if not sent.get("notice_only"):
                events += [{"kind": "tool", "tool": "gtt_ready", "text": "STORY-021"}, {"kind": "tool", "tool": "gtt_story_set", "text": "STORY-021"},
                           {"kind": "message", "text": "Definí STORY-021. Falta una decisión tuya en ASK-001; ASK-099 no la inventé.\n\n" + EVIL},
                           {"kind": "permission_request", "id": "perm-1", "tool": "Bash", "text": "npm test"},
                           {"kind": "permission", "tool": "Write", "text": "gtt-domain/context/stack.md"}]
            try:
                for e in events:
                    self.wfile.write((json.dumps(e) + "\n").encode())
                    self.wfile.flush()
                    time.sleep(0.15)
                if Fake.mode == "full":
                    time.sleep(1.2)             # stays busy a while: the page can show it and offer to stop
                self.wfile.write((json.dumps({"kind": "end", "stopped": False}) + "\n").encode())
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        if self.path == "/__results":
            Fake.results = json.loads(body)
            Fake.done.set()
        if self.path == "/api/ratify":
            q = json.loads(body)
            if q.get("dry"):
                typed = "RUN-%03d" % int(q["args"]["run"])
                text = "%s - writes a file\nPlan fingerprint 1a2b3c4d5e6f\n(dry run - nothing was run)\n" % typed
                return self.reply(200, json.dumps({"ok": True, "output": text, "dry_sha": hashlib.sha256(text.encode()).hexdigest(), "typed": typed, "proof": True}).encode())
            Fake.ratified.append(q)
            if len(Fake.ratified) == 1:
                return self.reply(409, json.dumps({"ok": False, "error": "stale", "message": "lo que haría ya no es lo que viste: míralo de nuevo"}).encode())
            return self.reply(200, json.dumps({"ok": True, "output": "Approved"}).encode())
        self.reply(200, json.dumps({"ok": True, "output": "done"}).encode())


SCRIPT = r"""
<script>
(function () {
  var results = [];
  var sleep = function (ms) { return new Promise(function (ok) { setTimeout(ok, ms); }); };
  var wait = function (cond, ms) { return new Promise(function (ok) { var t0 = Date.now(); (function tick() { var v = false; try { v = cond(); } catch (e) {} if (v || Date.now() - t0 > (ms || 6000)) ok(!!v); else setTimeout(tick, 50); })(); }); };
  var q = function (s) { return document.querySelector(s); }, all = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };
  function note(label, ok, detail) { results.push([label, !!ok, String(detail || "").slice(0, 200)]); }
  function show() { if (window.__shown) return; window.__shown = true; fetch("/__results", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(results) }); }
  window.addEventListener("error", function (e) { note("no script error in the page", false, e.message + " @" + (e.lineno || "")); });
  window.addEventListener("unhandledrejection", function (e) { note("no unhandled rejection in the page", false, String(e.reason && (e.reason.stack || e.reason.message || e.reason))); });
  var stopBtn = function () { return q("#agent .aghead .btn:not(.ghost)"); };
  async function main() {
    note("the prompt is drawn once the server says it can", await wait(function () { var a = q("#agent"); return a && a.style.display !== "none" && q("#agent-input"); }));
    note("it is outside #app, so a repaint of the page cannot take it", !q("#app").contains(q("#agent")));
    note("the acts since the last message are said, with a button to tell claude", /respondiste ASK-001/.test(q("#agent .agacts").textContent) && q("#agent .agacts").style.display !== "none");
    var input = q("#agent-input"); input.value = "define STORY-021 y dime si falta algo"; input.dispatchEvent(new Event("input"));
    q("#agent .btn.go").click();
    await wait(function () { return all("#agent .agperm").length > 0 && all("#agent .agdo.den").length > 0; });
    note("what the person wrote is in the log as theirs", /define STORY-021/.test(q("#agent .agmsg.you").textContent));
    note("while it works, the head says so and offers to stop", /trabajando|working/.test(q("#agent .agst").textContent) && stopBtn().style.display !== "none", q("#agent .agst").textContent);
    note("and the send button waits", q("#agent .btn.go").disabled);
    var tools = all("#agent .agdo").map(function (e) { return e.textContent; }).filter(function (t) { return /gtt_ready/.test(t); });
    note("the tools it used are one line, not one each", tools.length === 1 && /gtt_story_set/.test(tools[0]), tools.join("|"));
    var claude = q("#agent .agmsg.claude");
    note("a reference that exists is a chip and a live card with its buttons", claude && claude.querySelectorAll(".agcard:not(.gone) button").length > 0 && /ASK-001/.test(claude.textContent));
    note("a reference that does not exist says so", claude && claude.querySelector(".agcard.gone") && /no existe|does not exist/.test(claude.querySelector(".agcard.gone").textContent));
    note("what the agent wrote is text, never markup", !window.PWNED && !claude.querySelector("img,script") && /<img src=x/.test(claude.textContent));
    note("a refusal is told", all("#agent .agdo.den").length === 1 && /stack\.md/.test(q("#agent .agdo.den").textContent));
    q("#agent .agperm .btn.pri").click();
    note("a permission is answered in the page", /permitido|allowed/.test(q("#agent .agperm").textContent) && !q("#agent .agperm .btn"));
    note("when it ends, the person can write again", await wait(function () { return stopBtn().style.display === "none" && !q("#agent .btn.go").disabled; }, 8000));
    var draft = q("#agent-input"); draft.value = "another thing I am typing"; draft.dispatchEvent(new Event("input"));
    q("#app").firstChild.setAttribute("data-mark", "old");
    await fetch("/__bump");
    var repainted = await wait(function () { return q("#app").firstChild && q("#app").firstChild.getAttribute("data-mark") !== "old"; }, 7000);
    note("the page was repainted", repainted);
    note("and the log and the draft were left alone", q("#agent-input").value === "another thing I am typing" && all("#agent .agmsg").length >= 2, q("#agent-input").value);
    note("the cards follow the snapshot after the repaint", q("#agent .agmsg.claude .agcard:not(.gone)") !== null);
    note("the conversation is kept in the tab: a reload does not lose it", Object.keys(sessionStorage).some(function (k) { return /^gtt-sonar-agent\|/.test(k); }));
    q("#agent .agacts .btn").click();
    await sleep(900);
    q("#agent .aghead .btn.ghost").click();
    note("the conversations are listed, with a new one first", /Nueva|New/.test(q("#agent .agconv .menu").textContent) && /define STORY-003/.test(q("#agent .agconv .menu").textContent));
  }
  main().catch(function (e) { note("the script ran to its end", false, e && e.message); }).then(show);
  setTimeout(show, 60000);
})();
</script>
"""


SCRIPT_ACTS = r"""
<script>
(function () {
  var results = [];
  var sleep = function (ms) { return new Promise(function (ok) { setTimeout(ok, ms); }); };
  var wait = function (cond, ms) { return new Promise(function (ok) { var t0 = Date.now(); (function tick() { var v = false; try { v = cond(); } catch (e) {} if (v || Date.now() - t0 > (ms || 8000)) ok(!!v); else setTimeout(tick, 50); })(); }); };
  var q = function (s) { return document.querySelector(s); }, all = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };
  function note(label, ok, detail) { results.push([label, !!ok, String(detail || "").slice(0, 200)]); }
  function show() { if (window.__shown) return; window.__shown = true; fetch("/__results", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(results) }); }
  window.addEventListener("error", function (e) { note("no script error in the page", false, e.message); });
  var byText = function (root, re, sel) { return all((root ? root + " " : "") + (sel || "button")).filter(function (b) { return re.test(b.textContent); }); };
  async function main() {
    await wait(function () { return q("#agent") && q("#agent").style.display !== "none"; });
    await wait(function () { return q("#card-IDEA-001"); });
    var card = "#card-IDEA-001";
    note("an entry of the inbox has its acts as buttons, not commands to copy", q(card) && byText(card, /^(Aparcar|Park)$/).length === 1 && byText(card, /^(Descartar|Drop)$/).length === 1, q(card) ? q(card).textContent.slice(0, 120) : "no card");
    var reason = q(card + " .pacts input[type=text]"); reason.value = "para despues"; reason.dispatchEvent(new Event("input"));
    byText(card, /^(Aparcar|Park)$/)[0].click();
    await sleep(900);
    byText(card, /^(Descartar|Drop)$/)[0].click();
    note("what discards asks first", byText(card, /^(Sí|Yes)$/).length === 1 && byText(card, /^No$/).length === 1);
    byText(card, /^No$/)[0].click();
    note("and no leaves it as it was", byText(card, /^(Descartar|Drop)$/).length === 1);
    byText(card, /^(Descartar|Drop)$/)[0].click(); byText(card, /^(Sí|Yes)$/)[0].click();
    await sleep(900);
    note("an ADR draft can be started from the page", byText("", /Empezar un borrador|Start an ADR draft/, "summary").length === 1);
    var adr = q(".adrform input[type=text]"); adr.value = "Use queues for the import"; adr.dispatchEvent(new Event("input"));
    byText(".adrform", /Empezar borrador|Start a draft/)[0].click();
    await sleep(900);
    location.hash = "#/view=plan";
    await wait(function () { return byText("", /pedir a claude|ask claude/).length > 0; }, 6000);
    var ask = byText("", /pedir a claude|ask claude/);
    note("what was a text to copy for the chat is now ask claude", ask.length > 0, "none: " + all("button").map(function (b) { return b.textContent; }).filter(function (t) { return /chat|claude/i.test(t); }).join("|").slice(0, 150));
    if (ask.length) {
      ask[0].click();
      var input = q("#agent-input");
      note("it writes the text in the prompt, open, for the person to read", input.value.length > 20 && q("#agent .agbox").className.indexOf("open") >= 0, input.value.slice(0, 60));
      q("#agent .btn.go").click();
      await wait(function () { return q("#agent .agmsg.you.machine"); }, 3000);
      note("sent as it is, it is marked as Sonar's text, not the person's words", !!q("#agent .agmsg.you.machine"));
      await wait(function () { return !q("#agent .btn.go").disabled; }, 8000);
      ask = byText("", /pedir a claude|ask claude/); ask[0].click(); input = q("#agent-input"); input.value = input.value + " (and check the cost too)"; input.dispatchEvent(new Event("input"));
      q("#agent .btn.go").click();
      await wait(function () { return all("#agent .agmsg.you").length >= 2; }, 3000);
      note("changed by the person, it is theirs", all("#agent .agmsg.you").length === 2 && !all("#agent .agmsg.you")[1].classList.contains("machine"));
    }
  }
  main().catch(function (e) { note("the script ran to its end", false, e && e.message); }).then(show);
  setTimeout(show, 50000);
})();
</script>
"""


SCRIPT_RAT = r"""
<script>
(function () {
  var results = [];
  var sleep = function (ms) { return new Promise(function (ok) { setTimeout(ok, ms); }); };
  var wait = function (cond, ms) { return new Promise(function (ok) { var t0 = Date.now(); (function tick() { var v = false; try { v = cond(); } catch (e) {} if (v || Date.now() - t0 > (ms || 8000)) ok(!!v); else setTimeout(tick, 50); })(); }); };
  var q = function (s) { return document.querySelector(s); }, all = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };
  function note(label, ok, detail) { results.push([label, !!ok, String(detail || "").slice(0, 200)]); }
  function show() { if (window.__shown) return; window.__shown = true; fetch("/__results", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(results) }); }
  window.addEventListener("error", function (e) { note("no script error in the page", false, e.message); });
  var rat = function () { return all("button.btn.pri").filter(function (b) { return /^(Correr|Run) RUN-\d+/.test(b.textContent); }); };
  async function main() {
    await wait(function () { return q("#agent") && q("#agent").style.display !== "none" && rat().length > 0; }, 10000);
    note("running a plan is a button that opens the dry run, not a command to copy", rat().length > 0, all("code").map(function (c) { return c.textContent; }).join("|").slice(0, 120));
    var btn = rat()[0]; var epic = /RUN-\d+/.exec(btn.textContent)[0];
    btn.click();
    await wait(function () { return q("#ratify .ratpre") && q("#ratify .ratpre").textContent.indexOf("dry run") >= 0; }, 5000);
    note("the dialog shows the whole dry run", /dry run/.test(q("#ratify .ratpre").textContent) && q("#ratify .ratpre").textContent.length > 40, q("#ratify .ratpre").textContent.slice(0, 80));
    var ok = q("#ratify .btn.pri");
    note("and the button waits: a click is not enough", ok.disabled);
    var typed = q("#rat-typed"); typed.value = "EPIC-999"; typed.dispatchEvent(new Event("input"));
    note("another reference does not unlock it", q("#ratify .btn.pri").disabled);
    note("where the project asks for the proof, so does the dialog", q("#rat-pass").parentNode.style.display !== "none");
    typed.value = epic; typed.dispatchEvent(new Event("input"));
    note("typing the reference is not yet enough: the passphrase too", q("#ratify .btn.pri").disabled);
    var pass = q("#rat-pass"); pass.value = "correct horse 7"; pass.dispatchEvent(new Event("input"));
    note("with both it is unlocked", !q("#ratify .btn.pri").disabled);
    window.__staleNext = true;
    q("#ratify .btn.pri").click();
    await wait(function () { return /lo que viste|you were shown/i.test(q("#ratify .ratmsg").textContent); }, 4000);
    note("if it changed meanwhile, it says so, empties the text and offers to look again", /lo que viste|you were shown/i.test(q("#ratify .ratmsg").textContent) && q("#ratify .ratpre").textContent === "" && /Mirar de nuevo|Look again/.test(q("#ratify").textContent));
    note("and the passphrase was not kept", q("#rat-pass").value === "");
    var again = all("#ratify button").filter(function (b) { return /Mirar de nuevo|Look again/.test(b.textContent); })[0]; again.click();
    await wait(function () { return q("#ratify .ratpre").textContent.length > 40; }, 4000);
    typed = q("#rat-typed"); typed.value = epic; typed.dispatchEvent(new Event("input")); pass = q("#rat-pass"); pass.value = "correct horse 7"; pass.dispatchEvent(new Event("input"));
    q("#ratify .btn.pri").click();
    await wait(function () { return !q("#ratify .ratbox"); }, 4000);
    note("what was shown again, and confirmed, closes the dialog", !q("#ratify .ratbox"));
  }
  main().catch(function (e) { note("the script ran to its end", false, e && e.message); }).then(show);
  setTimeout(show, 50000);
})();
</script>
"""


def run_chrome(url, wait_for=None, seconds=90):
    """Chrome in real time (the stream of the agent is network: virtual time would run past it). Done when the page says so, or after `seconds`."""
    import tempfile
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chrome")
    profile = tempfile.mkdtemp(prefix="gtt-chrome-")
    proc = subprocess.Popen([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}", url],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        (wait_for or Fake.done).wait(seconds)
    finally:
        try:
            os.killpg(proc.pid, 15)
        except OSError:
            pass
        proc.wait(timeout=30)
        shutil.rmtree(profile, ignore_errors=True)


def shots(server, repo_path, html_text, out_dir):
    """Screenshots of the prompt with a conversation in it, dark and light: GTT_SHOTS=<folder> python3 .gtt/tests/sonar-agent.py"""
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chrome")
    conversation = [
        {"k": "you", "text": "define STORY-021 y dime si EPIC-001 está lista para aprobar"},
        {"k": "tool", "text": "gtt_queue"}, {"k": "tool", "text": "gtt_ready STORY-021"}, {"k": "tool", "text": "gtt_story_set STORY-021"},
        {"k": "claude", "text": "Definí STORY-021: estimación 3 h y su «Done when» con la prueba del import.\n\nFalta una decisión tuya, en ASK-001. Con eso, EPIC-001 queda lista para revisar; no la apruebo yo."},
        {"k": "perm", "id": "p1", "tool": "Bash", "text": "pytest tests/test_import.py"},
        {"k": "denied", "text": "Write gtt-domain/context/stack.md"},
        {"k": "end", "stopped": False},
    ]
    seed = "<script>try{sessionStorage.setItem('gtt-sonar-agent|%s',%s)}catch(e){}</script>" % (repo_path, json.dumps(json.dumps({"session": None, "items": conversation, "open": True, "draft": ""})))
    for theme in ("dark", "light"):
        page = html_text.replace("<body>", "<body>" + seed + ("<script>try{localStorage.setItem('gtt-sonar-theme','light')}catch(e){}</script>" if theme == "light" else ""), 1)
        Fake.page = page.encode()
        profile = __import__("tempfile").mkdtemp(prefix="gtt-chrome-")
        target = os.path.join(out_dir, f"sonar-prompt-{theme}.png")
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", f"--user-data-dir={profile}", "--window-size=1360,900", "--hide-scrollbars",
                        "--virtual-time-budget=9000", f"--screenshot={target}", f"http://127.0.0.1:{server.server_address[1]}/#/view=plan"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        shutil.rmtree(profile, ignore_errors=True)
        print(f"  note  screenshot: {target}")


def main():
    if not (shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chrome")):
        print("  note  Chrome is not installed: the prompt was not driven")
        return 0
    project = demo.build()
    try:
        snap = json.loads(subprocess.run(["bash", ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json"], cwd=project, capture_output=True, text=True).stdout)
        for key in ("health", "degraded"):
            snap.pop(key, None)
        repo_path = snap["repo"]["path"]
        html = gs.page([{"snapshot": snap}], "/fonts", None, served=True)
        static = gs.page([{"snapshot": snap}], "/fonts", None, served=False)

        print("[page] the prompt belongs to the served page, and the script is the one the CSP allows")
        csp = re.search(r'Content-Security-Policy" content="([^"]*)"', html).group(1)
        script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
        digest = __import__("base64").b64encode(hashlib.sha256(script.encode()).digest()).decode()
        check(f"'sha256-{digest}'" in csp and "connect-src 'self'" in csp, "the hash of the CSP is the hash of the script with the prompt inside")
        check("agentStart()" in script and "/api/agent/send" in script and "textContent" in script, "the served page carries the prompt")
        check("agentStart" not in static and "/api/agent/" not in static and "agbox" not in static and "__AGENT" not in static, "the static page carries none of it")
        check("</script" not in script, "and no way out of the script element")
        check(not re.findall(r"\.innerHTML|insertAdjacentHTML|document\.write|eval\(|new Function", open(os.path.join(ROOT, ".gtt", "sonar", "agent.js"), encoding="utf-8").read()),
              "the prompt never makes markup: only text")

        print("[chrome] the page against a fake server")
        test_page = html.replace(csp, "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src 'self'; connect-src 'self'")
        Fake.page = test_page.replace("</body>", SCRIPT + "</body>").encode()
        Fake.snapshot = json.dumps({"schema": "sonar.page.v1", "generated_at": "2026-12-02T00:00:00Z", "mode": "served", "repos": [{"snapshot": snap}]}).encode()
        Fake.state["acts"] = [{"ref": "ASK-001", "text": "respondiste ASK-001 con la opción 1"}]
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        run_chrome(f"http://127.0.0.1:{server.server_address[1]}/#/view=plan")
        if Fake.results is None:
            check(False, "the page ran the script to its end")
        else:
            for label, ok, detail in Fake.results:
                check(ok, label, detail)
        sent = [b for p, b in Fake.seen if p == "/api/agent/send"]
        check(len(sent) == 2 and sent[0] == {"repo": repo_path, "text": "define STORY-021 y dime si falta algo", "session": None, "machine": False, "notice_only": False},
              "what was sent is what was typed, for this repo, as the person's", str(sent))
        check(len(sent) == 2 and sent[1]["notice_only"] is True and sent[1]["text"] == "" and sent[1]["session"] == "99999999-8888-7777-6666-555555555555",
              "\"Tell claude\" sends no text of the person's, and goes on in the same conversation", str(sent[1:]))
        check([b for p, b in Fake.seen if p == "/api/agent/permission"] == [{"repo": repo_path, "id": "perm-1", "allow": True}], "the permission answer reached the server")

        if os.environ.get("GTT_SHOTS"):
            os.makedirs(os.environ["GTT_SHOTS"], exist_ok=True)
            Fake.mode = "idle"
            shots(server, repo_path, test_page, os.environ["GTT_SHOTS"])
            Fake.mode = "full"
        print("[chrome] the person's acts and ask claude, in the Inbox")
        Fake.mode, Fake.seen, Fake.results = "idle", [], None
        Fake.done.clear()
        Fake.page = test_page.replace("</body>", SCRIPT_ACTS + "</body>").encode()
        run_chrome(f"http://127.0.0.1:{server.server_address[1]}/#/view=inbox")
        if Fake.results is None:
            check(False, "the page ran the script to its end")
        else:
            for label, ok, detail in Fake.results:
                check(ok, label, detail)
        acts = [(b["op"], b["args"]) for p, b in Fake.seen if p == "/api/act"]
        check(("inbox.park", {"ref": "IDEA-001", "reason": "para despues"}) in acts, "the park reached the server with its reason", str(acts))
        check([a for a in acts if a[0] == "inbox.drop"] == [("inbox.drop", {"ref": "IDEA-001", "reason": "para despues"})], "the drop reached it once, only after the yes", str(acts))
        check(("adr.new", {"title": "Use queues for the import"}) in acts, "the ADR draft reached it", str(acts))
        sent = [b for p, b in Fake.seen if p == "/api/agent/send"]
        check(len(sent) == 2 and sent[0]["machine"] is True and sent[1]["machine"] is False, "the server was told which text was Sonar's", str(sent))
        Fake.mode = "full"
        print("[chrome] ratifying: the whole dry run, the reference typed, the passphrase, and a change meanwhile")
        Fake.mode, Fake.seen, Fake.results, Fake.ratified = "idle", [], None, []
        Fake.done.clear()
        Fake.page = test_page.replace("</body>", SCRIPT_RAT + "</body>").encode()
        run_chrome(f"http://127.0.0.1:{server.server_address[1]}/#/view=plan")
        if Fake.results is None:
            check(False, "the page ran the script to its end")
        else:
            for label, ok, detail in Fake.results:
                check(ok, label, detail)
        dry_calls = [b for p, b in Fake.seen if p == "/api/ratify" and b.get("dry")]
        check(len(dry_calls) >= 2, "the dry run was read before confirming, and again after the change", str(len(dry_calls)))
        check(len(Fake.ratified) == 2 and all(r["dry_sha"] == hashlib.sha256(("%s - writes a file\nPlan fingerprint 1a2b3c4d5e6f\n(dry run - nothing was run)\n" % r["typed"]).encode()).hexdigest()
                                              and r["passphrase"] == "correct horse 7" and r["op"] == "run.execute" and r["typed"] == "RUN-001" for r in Fake.ratified),
              "each confirmation carried the sha of the text shown, the typed reference and the passphrase", str(Fake.ratified))
        Fake.mode = "full"
        print("[chrome] a server with no agent: the prompt is not drawn")
        Fake.mode, Fake.seen, Fake.results = "none", [], None
        Fake.done.clear()
        Fake.page = test_page.replace("</body>", """<script>setTimeout(function(){var a=document.getElementById("agent");fetch("/__results",{method:"POST",body:JSON.stringify([["the prompt stays hidden", !!a && (a.style.display==="none"||a.children.length===0 && !a.firstChild), a? a.style.display:"none"]])});},5000);</script></body>""").encode()
        run_chrome(f"http://127.0.0.1:{server.server_address[1]}/#/view=plan", seconds=40)
        for label, ok, detail in (Fake.results or [["the page answered", False, ""]]):
            check(ok, label, detail)
        server.shutdown()
    finally:
        shutil.rmtree(project, ignore_errors=True)
    print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
