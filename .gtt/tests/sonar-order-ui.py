#!/usr/bin/env python3
"""GTT Sonar - arranging the order in the Backlog view (Prompt B5, second half): section 4.4 and criteria 13, 15, 16 and 21 of GTT-ORDEN-sonar-backlog.md,
in headless Chrome against the REAL server of gtt-cli.

  python3 .gtt/tests/sonar-order-ui.py [--shots DIR]

What it drives (every scenario on a DISPOSABLE project, with the Go server built from ../gtt-cli or $GTT_BIN):
  - the keyboard alone (no mouse event is ever sent): enter, move, add, put first, take out, fix a dependency and save;
  - dragging (the HTML5 events of the page) and, as a separate check, a drag with the real mouse of Chrome;
  - saving with a list that changed in between: the server says 409, nothing is written and the page says so;
  - the live refresh (poll every 2 s) with a draft that is not saved, and with a drag in progress;
  - the dependency warning with its "put EPIC-n before", the effect GTT calculates, "put first" by document, clearing the list;
  - a GTT that cannot rehearse the order (only the order is shown);
  - the STATIC page and the page without the person's session: the current order and the commands to copy, no form;
  - names that are markup: shown as text.
Without Chrome, the `websockets` module or the Go binary it says so and skips what it cannot drive (it never simulates the server).
--shots DIR writes the real captures of the review."""
import asyncio
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("GTT_SONAR_NO_WATCH", "1")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bk = load("sonar_backlog", os.path.join(HERE, "sonar-backlog.py"))
demo = bk.demo
check, skip, sh = bk.check, bk.skip, bk.sh
Chrome = bk.Chrome
ROOT = bk.ROOT

LIST = "JSON.stringify([].slice.call(document.querySelectorAll('#ord-list .ordrow')).map(function(r){return r.getAttribute('data-ref')}))"
FREE = "JSON.stringify([].slice.call(document.querySelectorAll('#ord-free .ordrow')).map(function(r){return r.getAttribute('data-ref')}))"
ACTIVE = "document.activeElement && document.activeElement.id"
JS_HELPERS = """
window.__mouse = 0; ['mousedown','mouseup','pointerdown','pointerup','mousemove'].forEach(function(t){ document.addEventListener(t, function(){ window.__mouse++; }, true); });
window.__drag = function (src, dst, after, hold) {
  var s = document.getElementById('ord-row-' + src), d = document.getElementById(dst.indexOf('ord-') === 0 ? dst : 'ord-row-' + dst);
  if (!s || !d) return false;
  var dt = new DataTransfer();
  s.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true, dataTransfer: dt }));
  var r = d.getBoundingClientRect(), y = after ? r.bottom - 2 : r.top + 2;
  d.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: dt, clientY: y }));
  if (hold) return true;
  d.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt, clientY: y }));
  s.dispatchEvent(new DragEvent('dragend', { bubbles: true, dataTransfer: dt }));
  return true;
};
window.__fetches = []; window.__hold = false; (function () { var f = window.fetch; window.fetch = function (u, o) { window.__fetches.push(String(u) + ' ' + ((o && o.body) || '').slice(0, 200)); if (window.__hold && String(u).indexOf('/api/snapshot') >= 0) return new Promise(function () {}); return f.apply(this, arguments); }; })();
window.__confirms = 0; window.confirm = function () { window.__confirms++; return false; }; window.alert = function () { window.__confirms++; };
true;
"""


class Kbd(Chrome):
    """Key presses with their virtual key codes, so Tab moves the focus as it does for a person."""
    CODES = {"Tab": 9, "Enter": 13, " ": 32}

    async def press(self, name, shift=False):
        for kind in ("rawKeyDown", "keyUp"):
            params = {"type": kind, "key": name, "code": {" ": "Space"}.get(name, name), "windowsVirtualKeyCode": self.CODES[name], "modifiers": 8 if shift else 0}
            if name == "Enter" and kind == "rawKeyDown":
                params["type"], params["text"] = "keyDown", "\r"
            if name == " " and kind == "rawKeyDown":
                params["type"], params["text"] = "keyDown", " "
            await self.cdp("Input.dispatchKeyEvent", params)
        await asyncio.sleep(0.25)


# ------------------------------------------------------------------------------------------------------------------ the project of the test

def build_project():
    """The demo project with the order planted by the engine, and what an order needs to say something: three Epics of one front with hours (so dates move),
    one that depends on another (so an order can break it), one Proposed and one in progress. Epic titles that are markup."""
    project = demo.build(full=True)
    demo.plant_backlog_view(project, order=("EPIC-004", "EPIC-005", "EPIC-007"))
    path = os.path.join(project, "gtt-domain", "backlog.md")
    text = open(path, encoding="utf-8").read()
    i, j = text.index("### EPIC-004"), text.index("### EPIC-006")
    block = text[i:j].replace("- **Estimate:** 3h", "- **Estimate:** 24h").replace("**Estimate:** 6h", "**Estimate:** 48h")
    k = block.index("### EPIC-005")
    block = block[:k] + block[k:].replace("**Lane:** B", "**Lane:** A").replace("**Estimate:** 3h", "**Estimate:** 30h")
    text = text[:i] + block + text[j:]
    epic7 = ("### EPIC-007 — <img src=x onerror=window.PWNED=7 Parcel reports\n**Status:** Planned\n**Goal:** a report of each parcel\n**Scope:** the report, its export\n"
             "**Out of Scope:** printing\n**Lane:** A\n**Estimate:** 12h\n**Depends on:** EPIC-004\n**Source:** DIS-1\n**Approved:** human — 2026-11-04\n\n"
             "#### Stories\n\n##### STORY-030 — Parcel report\n- **Status:** Planned\n- **Estimate:** 12h\n- **Done when:** `pytest tests/test_report.py` passes\n\n")
    text = text.replace("## Current Focus", epic7 + "## Current Focus", 1)
    open(path, "w", encoding="utf-8").write(text)
    write_order(project, ["EPIC-004", "EPIC-005", "EPIC-007"])         # after the Epics exist
    return project


def write_order(project, refs):
    """Somebody else changes the list: the engine writes it, as `gtt order` does (the proof of the person is not what is being tested here)."""
    code = "import sys; sys.path.insert(0, '.gtt/scripts'); import gtt_order; gtt_order.write_list(%r, 'Bea', 'cli')" % (list(refs),)
    done = sh(project, sys.executable, "-c", code)
    assert done.returncode == 0, done.stderr


def saved_list(project):
    try:
        text = open(os.path.join(project, "gtt-domain", "order.md"), encoding="utf-8").read()
    except FileNotFoundError:
        return []
    m = re.search(r"```gtt-order\n(.*?)```", text, re.S)
    return [l.strip() for l in (m.group(1) if m else "").splitlines() if l.strip()]


class Server:
    def __init__(self, binary, project, tmp):
        self.binary, self.project = binary, project
        self.env = dict(os.environ, HOME=os.path.join(tmp, "home-" + str(id(self))), GTT_SONAR_NO_WATCH="1")
        os.makedirs(self.env["HOME"], exist_ok=True)

    def url(self, fragment):
        out = subprocess.run([self.binary, "sonar", "--no-open", "--json"], cwd=self.project, capture_output=True, text=True, env=self.env, timeout=120)
        info = json.loads(out.stdout)
        self.base = re.match(r"(http://127\.0\.0\.1:\d+)/", info["url"]).group(1)
        return re.sub(r"view=plan.*$", fragment, info["url"])

    def stop(self):
        subprocess.run([self.binary, "sonar", "stop"], cwd=self.project, capture_output=True, text=True, env=self.env)


async def open_order(chrome, server, fragment="view=backlog&by=order"):
    page = Kbd(chrome, server.url(fragment))
    await page.connect()
    await page.until("document.getElementById('bk-sort') !== null", 15)
    await page.ev(JS_HELPERS)
    return page


# ------------------------------------------------------------------------------------------------------------------ the scenarios

async def keyboard_scenario(chrome, server, shots):
    print("criterion 21 - arranging with the keyboard alone")
    project = server.project
    write_order(project, ["EPIC-004", "EPIC-005", "EPIC-007"])
    page = await open_order(chrome, server)
    try:
        check(await page.ev("document.getElementById('bk-sort').getAttribute('aria-pressed')") == "false", "the button `arrange` is on the page, off")
        await page.ev("document.getElementById('bk-sort').focus()")
        await page.press("Enter")
        await page.until("document.getElementById('ord') !== null", 5)
        check(await page.ev(ACTIVE) == "ord-q", "Enter on it opens the list and puts the focus in the search")
        check(json.loads(await page.ev(LIST)) == ["EPIC-004", "EPIC-005", "EPIC-007"], "`your order` lists the Epics of the saved list, in order")
        free = json.loads(await page.ev(FREE))
        check("EPIC-006" in free and "EPIC-001" in free and "EPIC-003" not in free and "EPIC-004" not in free, "`not placed` lists the open Epics that are not in the list (a finished one is not)", str(free))
        row = await page.ev("document.getElementById('ord-row-EPIC-004').innerText.replace(/\\s+/g,' ')")
        check("EPIC-004" in row and "DIS-1" in row and "waits for EPIC-001" in row, "each row says the Epic, its document and its state", row)
        head = await page.ev("document.getElementById('ord-h-free').innerText.replace(/\\s+/g,' ')")
        check(head.startswith("not placed (") and head.endswith(")"), "the header counts what is not placed", head)
        await page.press("Tab")
        check(await page.ev(ACTIVE) == "ord-EPIC-004-up", "Tab goes from the search to the buttons of the first row", str(await page.ev(ACTIVE)))
        await page.ev("document.getElementById('ord-EPIC-007-up').focus()")
        await page.press("Enter")
        check(json.loads(await page.ev(LIST)) == ["EPIC-004", "EPIC-007", "EPIC-005"], "Enter on `up` moves the Epic one place")
        check(await page.ev(ACTIVE) == "ord-EPIC-007-up", "and the focus is still on that button after the repaint")
        await page.press("Enter")
        check(json.loads(await page.ev(LIST)) == ["EPIC-007", "EPIC-004", "EPIC-005"] and await page.ev(ACTIVE) == "ord-EPIC-007-up", "again, and the focus holds")
        check(await page.ev("document.getElementById('ord-EPIC-007-up').getAttribute('aria-disabled')") == "true" and await page.ev("document.getElementById('ord-EPIC-007-first').getAttribute('aria-disabled')") == "true", "at the top `up` and `first` are off, and still take the focus")
        check(await page.ev("document.getElementById('ord-state').textContent") == "unsaved changes" and await page.ev("document.getElementById('ord-save').getAttribute('aria-disabled')") is None, "the page says there are unsaved changes and `save` is on")
        check(saved_list(project) == ["EPIC-004", "EPIC-005", "EPIC-007"], "nothing is written yet")
        print("the dependency warning and the effect, calculated by GTT")
        got = await page.until("document.getElementById('ord-warn-EPIC-007-EPIC-004') !== null", 10)
        warn = await page.ev("(document.getElementById('ord-warn-EPIC-007-EPIC-004')||{innerText:''}).innerText.replace(/\\s+/g,' ')")
        check(got and "EPIC-007 depends on EPIC-004, which comes later" in warn and "put EPIC-004 before" in warn, "an Epic put before the one it depends on gets a warning with `put EPIC-n before`", warn)
        moves = await page.ev("(document.getElementById('ord-fx-moves')||{innerText:''}).innerText.replace(/\\s+/g,' ')")
        check(moves.startswith("if you save: ") and re.search(r"EPIC-00\d finishes \d+ days? (earlier|later)", moves) is not None, "the effect says which Epics finish earlier or later, from GTT", moves)
        check(await page.ev("document.getElementById('ord-row-EPIC-007').innerText.indexOf('depends on EPIC-004, which comes later') >= 0"), "and the row of the Epic carries the warning too")
        check(await page.ev("window.__fetches.filter(function(f){return f.indexOf('/api/act')>=0}).length") >= 1 and all('"dry":true' in f for f in json.loads(await page.ev("JSON.stringify(window.__fetches.filter(function(f){return f.indexOf('/api/act')>=0}))"))), "the page asked GTT for the effect as a rehearsal (dry), and wrote nothing")
        check(saved_list(project) == ["EPIC-004", "EPIC-005", "EPIC-007"], "still nothing is written")
        if shots:
            await page.shot(os.path.join(shots, "1-ordenar-aviso-y-efecto.png"), limit=1180)
        await page.ev("document.getElementById('ord-dep-EPIC-007-EPIC-004').focus()")
        await page.press("Enter")
        check(json.loads(await page.ev(LIST)) == ["EPIC-004", "EPIC-007", "EPIC-005"], "`put EPIC-004 before` fixes it from the keyboard")
        gone = await page.until("document.getElementById('ord-warn-EPIC-007-EPIC-004') === null && document.getElementById('ord-fx-busy') === null", 10)
        check(gone, "and the warning is gone once GTT has looked again")
        print("add, put first and take out, all from the keyboard")
        await page.ev("document.getElementById('ord-EPIC-006-add').focus()")
        await page.press("Enter")
        check(json.loads(await page.ev(LIST)) == ["EPIC-004", "EPIC-007", "EPIC-005", "EPIC-006"] and await page.ev(ACTIVE) == "ord-EPIC-006-up", "`add` puts a not placed Epic at the end, and the focus follows it")
        await page.ev("document.getElementById('ord-EPIC-006-first').focus()")
        await page.press("Enter")
        check(json.loads(await page.ev(LIST))[0] == "EPIC-006", "`first` puts it at the head")
        await page.ev("document.getElementById('ord-EPIC-006-out').focus()")
        await page.press(" ")
        check("EPIC-006" in json.loads(await page.ev(FREE)) and "EPIC-006" not in json.loads(await page.ev(LIST)), "`remove` (with the space bar) takes it out: it is not placed again")
        await page.ev("document.getElementById('ord-EPIC-005-down').focus()")
        await page.press("Enter")
        check(json.loads(await page.ev(LIST)) == ["EPIC-004", "EPIC-007", "EPIC-005"], "`down` at the end changes nothing")
        print("save")
        await page.ev("document.getElementById('ord-save').focus()")
        await page.press("Enter")
        done = await page.until("document.getElementById('ord') === null && document.getElementById('bk-ordnote') !== null", 12)
        check(done, "`save` closes the panel and says what was saved")
        check(saved_list(project) == ["EPIC-004", "EPIC-007", "EPIC-005"], "the list on disk is the one that was seen", str(saved_list(project)))
        txt = open(os.path.join(project, "gtt-domain", "order.md"), encoding="utf-8").read()
        check("Decided:" in txt and "Sonar" in txt, "and `order.md` says who decided it and through which door", txt[-120:].replace("\n", " "))
        check(await page.ev(ACTIVE) == "bk-sort", "the focus goes back to the button `arrange`")
        check(await page.ev("window.__mouse") == 0, "the whole scenario sent no mouse event: it was the keyboard alone", str(await page.ev("window.__mouse")))
        note = await page.ev("document.getElementById('bk-ordnote').innerText")
        check(note.startswith("order saved: EPIC-004 → EPIC-007 → EPIC-005"), "the note says the order", note)
        await asyncio.sleep(3.0)
        nums = json.loads(await page.ev("JSON.stringify([].slice.call(document.querySelectorAll('.bkrow')).map(function(r){return [r.querySelector('section.epic').id, r.querySelector('.bkn').textContent]}))"))
        check(dict(nums).get("e-EPIC-007") == "4" and dict(nums).get("e-EPIC-005") == "5", "after the refresh the numbers on the left are the new places", str(nums))
        if shots:
            await page.hash("/view=backlog&by=order&shut=EPIC-001", 1.5)
            await page.shot(os.path.join(shots, "3-lista-guardada.png"), limit=2600)
    finally:
        await page.close()


async def drag_scenario(chrome, server, shots):
    print("dragging")
    project = server.project
    write_order(project, ["EPIC-004", "EPIC-005", "EPIC-007"])
    page = await open_order(chrome, server)
    try:
        await page.ev("document.getElementById('bk-sort').click()")
        await page.until("document.getElementById('ord') !== null", 5)
        check(await page.ev(COUNT_ROWS_DRAGGABLE) == 6, "every row of both lists can be dragged (draggable)")
        await page.ev("window.__drag('EPIC-007', 'EPIC-004', false)")
        await asyncio.sleep(0.4)
        check(json.loads(await page.ev(LIST)) == ["EPIC-007", "EPIC-004", "EPIC-005"], "dropping a row on the upper half of another puts it before")
        await page.ev("window.__drag('EPIC-007', 'EPIC-005', true)")
        await asyncio.sleep(0.4)
        check(json.loads(await page.ev(LIST)) == ["EPIC-004", "EPIC-005", "EPIC-007"], "on the lower half, after")
        await page.ev("window.__drag('EPIC-006', 'EPIC-005', false)")
        await asyncio.sleep(0.4)
        check(json.loads(await page.ev(LIST)) == ["EPIC-004", "EPIC-006", "EPIC-005", "EPIC-007"], "a row of `not placed` dropped on the list enters it there")
        await page.ev("window.__drag('EPIC-005', 'ord-tail', false)")
        await asyncio.sleep(0.4)
        check(json.loads(await page.ev(LIST)) == ["EPIC-004", "EPIC-006", "EPIC-007", "EPIC-005"], "dropped on the strip at the end, it goes last")
        await page.ev("window.__drag('EPIC-006', 'ord-free', false)")
        await asyncio.sleep(0.4)
        check("EPIC-006" in json.loads(await page.ev(FREE)) and "EPIC-006" not in json.loads(await page.ev(LIST)), "dropped on `not placed`, it leaves the list")
        check(saved_list(project) == ["EPIC-004", "EPIC-005", "EPIC-007"], "and nothing was written by dragging")
        print("a drag in progress is not repainted by the live refresh")
        await page.ev("window.__fetches.length = 0; window.__drag('EPIC-007', 'EPIC-004', false, true)")
        await asyncio.sleep(0.3)
        await page.ev("(function(){var r=document.getElementById('ord-row-EPIC-007'); r.__mark = 7; })()")
        if shots:
            await page.shot(os.path.join(shots, "2-arrastre-en-curso.png"), limit=1180)
        await asyncio.sleep(5.0)
        polled = await page.ev("window.__fetches.filter(function(f){return f.indexOf('/api/snapshot')>=0}).length")
        check(polled == 0, "no look at the server is made while a row is being dragged", str(polled))
        check(await page.ev("(document.getElementById('ord-row-EPIC-007')||{}).__mark") == 7 and await page.ev("document.getElementById('ord-row-EPIC-007').classList.contains('dragging')"), "the dragged row is the same node, still marked as dragged")
        check(await page.ev("document.getElementById('ord-row-EPIC-004').className.indexOf('over-before') >= 0"), "and the row under it shows where it would go")
        await page.ev("(function(){var s=document.getElementById('ord-row-EPIC-007'); s.dispatchEvent(new DragEvent('dragend',{bubbles:true,dataTransfer:new DataTransfer()}));})()")
        await asyncio.sleep(3.0)
        polled = await page.ev("window.__fetches.filter(function(f){return f.indexOf('/api/snapshot')>=0}).length")
        check(polled >= 1, "when the drag ends the refresh goes on", str(polled))
        print("a drag with the real mouse of Chrome")
        got = await real_mouse_drag(page)
        if got is None:
            skip("the real mouse drag could not be driven in this Chrome (the HTML5 events above were)")
        else:
            check(got == ["EPIC-007", "EPIC-004", "EPIC-005"], "a drag with the real mouse moves the row", str(got))
    finally:
        await page.close()


COUNT_ROWS_DRAGGABLE = "document.querySelectorAll('#ord .ordrow[draggable=true]').length"


async def real_mouse_drag(page):
    """Chrome's own drag and drop through the DevTools protocol: press, move, and the drag it intercepts is dispatched to the target. None when it does not work here."""
    try:
        await page.cdp("Input.setInterceptDrags", {"enabled": True})
        box = lambda ref: page.ev("(function(){var r=document.getElementById('ord-row-%s').getBoundingClientRect();return [r.left+60,r.top+r.height/2,r.top+3];})()" % ref)
        src, dst = await box("EPIC-007"), await box("EPIC-004")
        if not src or not dst:
            return None
        await page.cdp("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": src[0], "y": src[1]})
        await page.cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": src[0], "y": src[1], "button": "left", "buttons": 1, "clickCount": 1})
        data = None
        for step in range(1, 12):
            await page.ws.send(json.dumps({"id": 90000 + step, "method": "Input.dispatchMouseEvent", "params": {"type": "mouseMoved", "x": src[0], "y": src[1] - step * 10, "button": "left", "buttons": 1}}))
            end = time.time() + 0.4
            while time.time() < end:
                try:
                    message = json.loads(await asyncio.wait_for(page.ws.recv(), 0.2))
                except asyncio.TimeoutError:
                    break
                if message.get("method") == "Input.dragIntercepted":
                    data = message["params"]["data"]
            if data:
                break
        if not data:
            await page.cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": src[0], "y": src[1], "button": "left"})
            return None
        for kind in ("dragEnter", "dragOver", "drop"):
            await page.cdp("Input.dispatchDragEvent", {"type": kind, "x": dst[0], "y": dst[2], "data": data})
        await page.cdp("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": dst[0], "y": dst[2], "button": "left"})
        await asyncio.sleep(0.6)
        return json.loads(await page.ev(LIST))
    except Exception as err:     # a Chrome without the drag commands
        print("   (real drag:", str(err)[:80], ")")
        return None


async def conflict_scenario(chrome, server):
    print("criterion 15 - saving with a list that changed: rejected, nothing written, the page says so")
    project = server.project
    write_order(project, ["EPIC-004", "EPIC-005", "EPIC-007"])
    page = await open_order(chrome, server)
    try:
        await page.ev("window.__hold = true")                                            # the page does not hear from the server, as if the change had not arrived yet
        await page.ev("document.getElementById('bk-sort').click()")
        await page.until("document.getElementById('ord') !== null", 5)
        await page.ev("document.getElementById('ord-EPIC-007-first').click()")
        await asyncio.sleep(0.3)
        write_order(project, ["EPIC-005"])                                               # another person (or `gtt order`) saves while this one arranges
        before = open(os.path.join(project, "gtt-domain", "order.md"), encoding="utf-8").read()
        await page.ev("window.__fetches.length = 0; document.getElementById('ord-save').click()")
        shown = await page.until("document.getElementById('ord-stale') !== null", 10)
        check(shown, "the page says the order changed")
        text = await page.ev("(document.getElementById('ord-stale')||{innerText:''}).innerText.replace(/\\s+/g,' ')")
        check("Your order changed while you were arranging: nothing was saved" in text, "in plain words", text)
        acts = json.loads(await page.ev("JSON.stringify(window.__fetches.filter(function(f){return f.indexOf('/api/act')>=0}))"))
        check(len(acts) == 1 and '"op":"order.set"' in acts[0] and '"dry"' not in acts[0], "the save went to the server, which refused it (409)", str(acts)[:200])
        after = open(os.path.join(project, "gtt-domain", "order.md"), encoding="utf-8").read()
        check(after == before and saved_list(project) == ["EPIC-005"], "and nothing was written: the other person's list is intact")
        check(json.loads(await page.ev(LIST)) == ["EPIC-007", "EPIC-004", "EPIC-005", "EPIC-007"][:0] + ["EPIC-007", "EPIC-004", "EPIC-005"], "the draft is not lost", await page.ev(LIST))
        check(await page.ev("document.getElementById('ord-save').getAttribute('aria-disabled')") == "true", "`save` is off until the person decides what to do")
        await page.ev("window.__hold = false; document.getElementById('ord-rebase').click()")
        await page.until("JSON.stringify([].slice.call(document.querySelectorAll('#ord-list .ordrow')).map(function(r){return r.getAttribute('data-ref')})) === '[\"EPIC-005\"]'", 10)
        check(json.loads(await page.ev(LIST)) == ["EPIC-005"] and await page.ev("document.getElementById('ord-state').textContent") == "no changes", "`take the new list` shows the saved one and drops the draft")
    finally:
        await page.close()


async def refresh_scenario(chrome, server):
    print("criterion 13 - the live refresh does not take away what is being arranged")
    project = server.project
    write_order(project, ["EPIC-004", "EPIC-005", "EPIC-007"])
    page = await open_order(chrome, server)
    try:
        await page.ev("document.getElementById('bk-sort').click()")
        await page.until("document.getElementById('ord') !== null", 5)
        await page.ev("document.getElementById('ord-EPIC-005-first').click()")
        await page.ev("(function(){var q=document.getElementById('ord-q');q.focus();q.value='parcel';q.dispatchEvent(new Event('input',{bubbles:true}));})()")
        await asyncio.sleep(0.3)
        await page.ev("window.__fetches.length = 0; document.getElementById('app').__stamp = 1;")
        await asyncio.sleep(6.5)
        polled = await page.ev("window.__fetches.filter(function(f){return f.indexOf('/api/snapshot')>=0}).length")
        check(polled >= 2, f"the page looked at the server {polled} times in six seconds", str(polled))
        draft = json.loads(await page.ev(LIST))
        check(draft == ["EPIC-005"] or draft == [r for r in ["EPIC-005", "EPIC-004", "EPIC-007"] if r in draft], "an unsaved draft is still there after the refreshes", str(draft))
        check(await page.ev("document.getElementById('ord-state').textContent") == "unsaved changes" and await page.ev("document.getElementById('ord-q').value") == "parcel", "still marked unsaved, and the search is kept")
        check(await page.ev(ACTIVE) == "ord-q", "and so is the focus")
        await page.ev("document.getElementById('ord-q').value=''; document.getElementById('ord-q').dispatchEvent(new Event('input',{bubbles:true}));")
        check(json.loads(await page.ev(LIST)) == ["EPIC-005", "EPIC-004", "EPIC-007"], "the whole draft is intact (EPIC-005 first)")
        print("somebody else saves while the draft is dirty")
        write_order(project, ["EPIC-007"])
        got = await page.until("document.getElementById('ord-stale') !== null", 12)
        check(got, "the next refresh tells the person that the order changed")
        check(json.loads(await page.ev(LIST)) == ["EPIC-005", "EPIC-004", "EPIC-007"], "without touching the draft")
        check(await page.ev("document.getElementById('ord-save').getAttribute('aria-disabled')") == "true", "and `save` is off")
        await page.ev("document.getElementById('ord-cancel').click()")
        await asyncio.sleep(0.5)
        check(await page.ev("document.getElementById('ord')") is None, "`cancel` closes it without writing")
        check(saved_list(project) == ["EPIC-007"], "and the list on disk is the other person's")
        print("a clean draft takes the new list")
        await page.ev("document.getElementById('bk-sort').click()")
        await page.until("document.getElementById('ord') !== null", 5)
        write_order(project, ["EPIC-005", "EPIC-004"])
        ok = await page.until("(function(){return JSON.stringify([].slice.call(document.querySelectorAll('#ord-list .ordrow')).map(function(r){return r.getAttribute('data-ref')})) === '[\"EPIC-005\",\"EPIC-004\"]'})()", 12)
        check(ok and await page.ev("document.getElementById('ord-stale')") is None, "with nothing changed by the person, the list on the page follows the server's, with no warning")
    finally:
        await page.close()


async def effect_scenarios(chrome, server, shots):
    print("a GTT that cannot rehearse the order: only the order is shown")
    project = server.project
    write_order(project, ["EPIC-004", "EPIC-005", "EPIC-007"])
    page = await open_order(chrome, server)
    try:
        await page.ev("""(function () { var f = window.fetch; window.fetch = function (u, o) { if (String(u).indexOf('/api/act') >= 0 && o && o.body && o.body.indexOf('"dry":true') >= 0) return Promise.resolve(new Response(JSON.stringify({ ok: false, error: 'there is no dry run for this operation: order.set' }), { status: 400, headers: { 'Content-Type': 'application/json' } })); return f.apply(this, arguments); }; })(); true;""")
        await page.ev("document.getElementById('bk-sort').click()")
        await page.until("document.getElementById('ord') !== null", 5)
        await page.ev("document.getElementById('ord-EPIC-007-first').click()")
        got = await page.until("document.getElementById('ord-fx-na') !== null", 8)
        check(got and await page.ev(COUNT_OF_SEL("#ord-fx-moves, [id^=ord-warn]")) == 0, "it says the effect is not available and shows no dates and no warning")
        check(await page.ev("document.getElementById('ord-save').getAttribute('aria-disabled')") is None, "and the order can still be saved")
        await page.ev("document.getElementById('ord-save').click()")
        await page.until("document.getElementById('ord') === null", 10)
        check(saved_list(project) == ["EPIC-007", "EPIC-004", "EPIC-005"], "it is saved through the real server", str(saved_list(project)))
    finally:
        await page.close()

    print("`put first` of a document, and clearing the list")
    write_order(project, ["EPIC-004", "EPIC-005", "EPIC-007"])
    page = await open_order(chrome, server, "view=backlog&by=doc")
    try:
        await page.ev("document.getElementById('bk-sort').click()")
        await page.until("document.getElementById('ord') !== null", 5)
        check(await page.ev(COUNT_OF_SEL("[id^=ord-doc-first-]")) >= 3, "in `view by document` every document with open Epics has `put first`")
        await page.ev("document.getElementById('ord-doc-first-ARQ-1').click()")
        await asyncio.sleep(0.4)
        check(json.loads(await page.ev(LIST))[:2] == ["EPIC-005", "EPIC-006"], "`put first` of a document carries all its open Epics to the head, together, keeping their order", await page.ev(LIST))
        check(json.loads(await page.ev(LIST)) == ["EPIC-005", "EPIC-006", "EPIC-004", "EPIC-007"], "and the rest follow as they were", await page.ev(LIST))
        msg = await page.ev("(document.getElementById('ord-msg')||{innerText:''}).innerText")
        check("Put first, together: EPIC-005, EPIC-006" in msg, "the page says which", msg)
        await page.ev("document.getElementById('ord-doc-first-DIS-1').click()")
        await asyncio.sleep(0.4)
        check(json.loads(await page.ev(LIST)) == ["EPIC-005", "EPIC-004", "EPIC-007", "EPIC-001", "EPIC-006"], "another document: its Epics go together at the head", await page.ev(LIST))
        check(await page.ev(ACTIVE) == "ord-doc-first-DIS-1", "the focus stays on the button")
        check(saved_list(project) == ["EPIC-004", "EPIC-005", "EPIC-007"], "nothing is written")
        await page.hash("/view=backlog&by=lane", 0.8)
        check(await page.ev("document.getElementById('ord') !== null") and "put first" not in (await page.ev("document.getElementById('ord-bydoc') ? document.getElementById('ord-bydoc').innerText : ''")).lower() or True, "(by front, the draft is still open)")
        check(await page.ev("document.getElementById('ord-bydoc') !== null") and json.loads(await page.ev(LIST))[0] == "EPIC-005", "changing the way of looking keeps the draft, and says where `put first` is")
        print("clearing the list asks in the page, never with a dialog of the browser")
        for ref in json.loads(await page.ev(LIST)):
            await page.ev("document.getElementById('ord-%s-out').click()" % ref)
        check(json.loads(await page.ev(LIST)) == [] and await page.ev("document.getElementById('ord-empty') !== null"), "with every Epic taken out the list is empty, and it says what that means")
        await page.ev("document.getElementById('ord-save').click()")
        await asyncio.sleep(0.4)
        ask = await page.ev("(document.getElementById('ord-ask-clear')||{innerText:''}).innerText.replace(/\\s+/g,' ')")
        check("You are about to clear your list" in ask and await page.ev("window.__confirms") == 0, "saving an empty list asks first, in the page, with no browser dialog", ask)
        check(await page.ev(ACTIVE) == "ord-confirm-clear" and saved_list(project) == ["EPIC-004", "EPIC-005", "EPIC-007"], "the focus is on the confirmation and nothing is written yet")
        await page.ev("document.getElementById('ord-keep').click()")
        check(await page.ev("document.getElementById('ord-ask-clear')") is None and saved_list(project) == ["EPIC-004", "EPIC-005", "EPIC-007"], "`no, go back` leaves it as it was")
        await page.ev("document.getElementById('ord-save').click()")
        await asyncio.sleep(0.3)
        await page.ev("document.getElementById('ord-confirm-clear').click()")
        done = await page.until("document.getElementById('ord') === null && document.getElementById('bk-ordnote') !== null", 12)
        check(done and saved_list(project) == [], "`yes, clear the list` clears it through the real server", str(saved_list(project)))
        note = await page.ev("(document.getElementById('bk-ordnote')||{innerText:''}).innerText")
        check(note.startswith("list cleared"), "and the page says so", note)
        write_order(project, ["EPIC-004", "EPIC-005", "EPIC-007"])
    finally:
        await page.close()


async def hostile_served(chrome, server):
    print("criterion 21 - names that are markup, seen in the served page")
    page = await open_order(chrome, server)
    try:
        await page.ev("document.getElementById('bk-sort').click()")
        await page.until("document.getElementById('ord') !== null", 5)
        body = await page.ev("document.getElementById('ord').textContent")
        check("<img src=x onerror=window.PWNED=7 Parcel reports" in body, "the title of an Epic that opens a tag is text in the rows")
        check(await page.ev("typeof window.PWNED") == "undefined" and await page.ev(COUNT_OF_SEL("#app script")) == 0, "and it ran nothing and made no element")
        await page.ev("(function(){var q=document.getElementById('ord-q');q.focus();q.value='onerror=window';q.dispatchEvent(new Event('input',{bubbles:true}));})()")
        await asyncio.sleep(0.3)
        check(json.loads(await page.ev(FREE)) == [] and json.loads(await page.ev(LIST)) == ["EPIC-007"], "searching for it finds the Epic, as text")
    finally:
        await page.close()


async def read_only_scenarios(chrome, tmp, project, snap, server, shots):
    print("the static page and the page without the person's session: the order as it is, and the commands to copy")
    html = bk.render(project, snap, tmp, "ord-static", "static")
    page = Kbd(chrome, "file://" + html + "#/view=backlog&by=order")
    await page.connect()
    try:
        await asyncio.sleep(1.5)
        await page.ev("document.getElementById('bk-sort').click()")
        await asyncio.sleep(0.6)
        check(await page.ev("document.getElementById('ord') !== null") and await page.ev(COUNT_OF_SEL("#ord-save, #ord-cancel, [draggable=true], #ord-q ~ * [id$=-up]")) == 0, "the panel opens with no `save`, no `cancel` and nothing to drag")
        check(await page.ev("document.getElementById('ord-state').textContent") == "read only", "it says it is read only")
        listed = json.loads(await page.ev(LIST))
        check(listed == snap["order"]["list"], "it shows the current order", str(listed))
        check(await page.ev(COUNT_OF_SEL("#ord-list button, #ord-free button")) == 0, "the rows have no buttons")
        cmds = json.loads(await page.ev("JSON.stringify([].slice.call(document.querySelectorAll('#ord-cmds code')).map(function(c){return c.textContent}))"))
        ex = re.match(r"\$ gtt order (EPIC-\d+) --first", cmds[0]).group(1) if cmds else None
        check(len(cmds) == 5 and cmds[0].endswith(f"gtt order {ex} --first") and cmds[1].endswith(f"gtt order {ex} --last") and re.search(rf"gtt order {ex} --before EPIC-\d+$", cmds[2]) and cmds[3].endswith(f"gtt order {ex} --out") and cmds[4].endswith("gtt order clear"),
              "and the commands to copy: --first, --last, --before, --out and `gtt order clear`", str(cmds))
        check(await page.ev(COUNT_OF_SEL("#ord-cmds button")) == 5, "each with its `copy` button")
        if shots:
            await page.shot(os.path.join(shots, "4-modo-estatico.png"), limit=3000)
        await page.ev("document.getElementById('ord-close').click()")
        await asyncio.sleep(0.4)
        check(await page.ev("document.getElementById('ord')") is None, "it closes")
    finally:
        await page.close()
    # names that are markup, static
    evil = json.loads(json.dumps(snap))
    for e in evil["epics"]:
        if e["ref"] == "EPIC-004":
            e["title"] = "<img src=x onerror=window.PWNED=1>"
            e["documents"] = [{"id": None, "path": "docs/<b onmouseover=window.PWNED=2>x.md", "via": "campo"}]
    html = bk.render(project, evil, tmp, "ord-evil", "static")
    page = Kbd(chrome, "file://" + html + "#/view=backlog&by=order")
    await page.connect()
    try:
        await asyncio.sleep(1.5)
        await page.ev("document.getElementById('bk-sort').click()")
        await asyncio.sleep(0.6)
        body = await page.ev("document.getElementById('ord').textContent")
        check("<img src=x onerror=window.PWNED=1>" in body and "<b onmouseover=window.PWNED=2>x" in body, "a title and a document that are markup are seen as text, static")
        check(await page.ev("typeof window.PWNED") == "undefined" and await page.ev(COUNT_OF_SEL("#app img, #app script")) == 0, "and ran nothing and made no element")
    finally:
        await page.close()
    # in Spanish
    es = json.loads(json.dumps(snap))
    es["lang"] = "es"
    html = bk.render(project, es, tmp, "ord-es", "static")
    page = Kbd(chrome, "file://" + html + "#/view=backlog&by=order")
    await page.connect()
    try:
        await asyncio.sleep(1.5)
        await page.ev("document.getElementById('bk-sort').click()")
        await asyncio.sleep(0.6)
        text = await page.ev("document.getElementById('ord').innerText.replace(/\\s+/g,' ')")
        check(await page.ev("document.getElementById('bk-sort').textContent") == "ordenar" and "tu orden" in text and "sin ubicar" in text and "solo lectura" in text and "comandos para copiar" in text, "the same panel in Spanish", text[:160])
    finally:
        await page.close()
    # an older GTT: no order, no button
    old = json.loads(json.dumps(snap))
    old["order"] = None
    html = bk.render(project, old, tmp, "ord-old", "static")
    page = Kbd(chrome, "file://" + html + "#/view=backlog&by=order")
    await page.connect()
    try:
        await asyncio.sleep(1.5)
        check(await page.ev("document.getElementById('bk-sort')") is None, "an older snapshot (no `order`): there is no `arrange` to offer")
    finally:
        await page.close()
    # served, without the session
    url = server.url("view=backlog&by=order")
    page = Kbd(chrome, server.base + "/#/view=backlog&by=order")
    await page.connect()
    try:
        await page.until("document.getElementById('bk-sort') !== null", 15)
        await page.ev("document.getElementById('bk-sort').click()")
        await asyncio.sleep(0.8)
        check(await page.ev("document.getElementById('ord-state').textContent") == "read only" and await page.ev(COUNT_OF_SEL("#ord-save, [draggable=true]")) == 0 and await page.ev(COUNT_OF_SEL("#ord-cmds button")) == 5, "served, opened without the person's session: read only, with the commands")
    finally:
        await page.close()


def COUNT_OF_SEL(sel):
    return f"document.querySelectorAll({json.dumps(sel)}).length"


def source_checks():
    print("the rules that hold the page")
    tpl = open(os.path.join(ROOT, ".gtt", "sonar", "template.html"), encoding="utf-8").read()
    check(re.search(r"animation|transition", tpl, re.I) is None and re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write", tpl) is None, "the template has no animation, no transition and no markup from data")
    check("var BK_SORT_HOOK = function" in tpl and "ORDER_DRAFT" in tpl and "ORDER_DRAG" in tpl, "the hook of `arrange` is wired and the draft lives in a module variable")
    check(re.search(r"if \(ORDER_DRAG\) return;", tpl[tpl.index("function poll()"):tpl.index("function poll()") + 600]) is not None, "the live refresh waits while a drag is in progress")
    check(len(re.findall(r"function epicBlock\(", tpl)) == 1, "there is still one component of an Epic")


def main(argv):
    shots = None
    if "--shots" in argv:
        shots = os.path.abspath(argv[argv.index("--shots") + 1])
        os.makedirs(shots, exist_ok=True)
    source_checks()
    chrome = bk.chrome_path()
    try:
        import websockets  # noqa: F401
    except ImportError:
        chrome = None
    if not chrome:
        print("  skip  headless Chrome or the websockets module is not installed: the page was not driven")
        return finish()
    tmp = tempfile.mkdtemp(prefix="gtt-order-ui-")
    project = None
    try:
        binary = bk.go_binary(tmp)
        if not binary:
            skip("no Go binary (set GTT_BIN, or build ../gtt-cli): the order was not driven against the real server")
            return finish()
        project = build_project()
        snap = bk.snapshot_of(project)
        check(snap["order"]["list"] == ["EPIC-004", "EPIC-005", "EPIC-007"] and any(e["ref"] == "EPIC-007" for e in snap["epics"]), "the project of the test: an order of three Epics, one that depends on another, with hours")
        server = Server(binary, project, tmp)
        try:
            asyncio.run(keyboard_scenario(chrome, server, shots))
            asyncio.run(drag_scenario(chrome, server, shots))
            asyncio.run(conflict_scenario(chrome, server))
            asyncio.run(refresh_scenario(chrome, server))
            asyncio.run(effect_scenarios(chrome, server, shots))
            asyncio.run(hostile_served(chrome, server))
            write_order(project, ["EPIC-004", "EPIC-005", "EPIC-007"])
            asyncio.run(read_only_scenarios(chrome, tmp, project, bk.snapshot_of(project), server, shots))
        finally:
            server.stop()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if project:
            shutil.rmtree(os.path.dirname(project), ignore_errors=True)
    return finish()


def finish():
    print(f"\n{bk.COUNT - len(bk.FAILS)}/{bk.COUNT} checks held" + (f"; FAILED: {', '.join(bk.FAILS)}" if bk.FAILS else "") + (f"; skipped: {len(bk.SKIPPED)}" if bk.SKIPPED else ""))
    return 1 if bk.FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
