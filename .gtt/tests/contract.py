#!/usr/bin/env python3
"""GTT - the contract (section 4.1 of the Sonar order): the catalog says who may call each operation and which doors offer
it, every operation has its JSON Schemas, the snapshot follows its versioned schema, and `agent.queue` says what waits
for the agent.

  python3 .gtt/tests/contract.py

Builds disposable projects. Writes nothing in this repository."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys

os.environ.setdefault("GTT_SONAR_NO_WATCH", "1")
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("sonar_demo", os.path.join(ROOT, ".gtt", "tests", "fixtures", "sonar-demo.py"))
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)

COUNT, FAILS = 0, []


def check(cond, label, detail=""):
    global COUNT
    COUNT += 1
    print(f"  ok    {label}" if cond else f"  FAIL  {label} {detail}")
    if not cond:
        FAILS.append(label)


TYPES = {"string": str, "integer": int, "number": (int, float), "boolean": bool, "object": dict, "array": list, "null": type(None)}


def invalid(value, schema, where="$"):
    """The part of JSON Schema these schemas use: type, const, enum, required, properties, items, additionalProperties."""
    kinds = schema.get("type")
    if kinds:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        if not any(isinstance(value, TYPES[k]) and not (k in ("integer", "number") and isinstance(value, bool)) for k in kinds):
            return [f"{where}: is {type(value).__name__}, not {'|'.join(kinds)}"]
    out = []
    if "const" in schema and value != schema["const"]:
        out.append(f"{where}: is not {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{where}: {value!r} is not one of {schema['enum']}")
    if isinstance(value, dict):
        out += [f"{where}: lacks {k}" for k in schema.get("required", []) if k not in value]
        for key, item in value.items():
            if key in schema.get("properties", {}):
                out += invalid(item, schema["properties"][key], f"{where}.{key}")
            elif schema.get("additionalProperties") is False:
                out.append(f"{where}: {key} is not declared")
    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            out += invalid(item, schema["items"], f"{where}[{index}]")
    return out


def sh(cwd, *argv):
    return subprocess.run(["bash", *argv], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


def catalog():
    print("[catalog] who, effect and doors of every operation; its schemas")
    done = sh(ROOT, ".gtt/scripts/gtt-contract.sh", "operations", "--json", "--schema")
    ops = json.loads(done.stdout)["operations"]
    check(all(o["who"] in ("human", "agent", "any") and o["effect"] in ("read", "write", "ratify") and isinstance(o["doors"], list)
              for o in ops.values()), "every operation says who may call it, its effect and its doors")
    check(all(o["input_schema"]["type"] == "object" and set(o["input_schema"]["properties"]) == {a["name"] for a in o["args"]}
              and "type" in o["output_schema"] or "$ref" in o["output_schema"] for o in ops.values()),
          "every operation has an input and an output JSON Schema, derived from what it declares")
    check(sorted(k for k, o in ops.items() if o["effect"] == "ratify")
          == ["adr.adopt", "epic.approve", "freeze", "promotion.apply", "promotion.undo", "run.execute"], "the ratifications are the six")
    mcp = json.loads(sh(ROOT, ".gtt/scripts/gtt-contract.sh", "operations", "--json", "--door", "mcp").stdout)["operations"]
    check(mcp and not [k for k, o in mcp.items() if o["who"] == "human" or o["human_authority"] or o["effect"] == "ratify"],
          "the agent's door offers no operation of the person", str(sorted(mcp)))
    check("agent.queue" in mcp, "and offers what waits for the agent")
    return ops


def broken_catalog(tmp):
    print("[catalog] the check refuses a catalog that widens a door")
    for label, op, change in (("a human act on the agent's door", "inbox.add", {"doors": ["mcp"]}),
                              ("a human act said to be the agent's", "epic.approve", {"who": "agent"}),
                              ("a ratification turned into a plain write", "freeze", {"effect": "write"}),
                              ("a door that ratifies what the person was not shown", "freeze", {"doors": ["sonar"]}),
                              ("an operation with no declared caller", "findings.list", {"who": None}),
                              ("a write said to be a read", "index", {"effect": "read"})):
        copy = os.path.join(tmp, "broken")
        shutil.rmtree(copy, ignore_errors=True)
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        path = os.path.join(copy, ".gtt", "contract", "operations.json")
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
        doc["operations"][op].update(change)
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(doc, handle)
        done = sh(copy, ".gtt/scripts/gtt-check-contract.sh")
        check(done.returncode == 1 and op in done.stdout, f"refused: {label}", done.stdout[-400:])


def conformance(tmp):
    print("[conformance] the suite passes the terminal, and fails a door that skips the proof of the person")
    done = sh(ROOT, ".gtt/scripts/gtt-conformance.sh", "terminal")
    check(done.returncode == 0 and "conforms" in done.stdout, "the terminal conforms", done.stdout[-900:] + done.stderr[-300:])
    copy = os.path.join(tmp, "cheat")
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
    with open(os.path.join(copy, ".gtt", "scripts", "gtt_human.py"), encoding="utf-8") as handle:
        engine = handle.read()
    with open(os.path.join(copy, ".gtt", "scripts", "gtt_human.py"), "w", encoding="utf-8") as handle:
        handle.write(engine.replace('    if not enabled():\n        return\n', '    return\n', 1))
    done = sh(copy, ".gtt/scripts/gtt-conformance.sh", "terminal")
    check(done.returncode == 1 and "does NOT conform" in done.stdout, "a door that takes the caller's word does not conform", done.stdout[-900:])


def snapshot_and_queue(ops):
    print("[snapshot] a real snapshot follows its versioned schema")
    ref = ops["sonar.snapshot"]["outputs"].get("schema")
    check(ref == ".gtt/contract/schemas/sonar.snapshot.v1.schema.json" and os.path.isfile(os.path.join(ROOT, ref)),
          "sonar.snapshot declares its schema", str(ref))
    with open(os.path.join(ROOT, ".gtt", "contract", "schemas", "sonar.snapshot.v1.schema.json"), encoding="utf-8") as handle:
        schema = json.load(handle)
    project = demo.build()
    done = sh(project, ".gtt/scripts/gtt-sonar.sh", "snapshot", "--json")
    snap = json.loads(done.stdout)
    problems = invalid(snap, schema)
    check(snap["findings"] and snap["epics"] and snap["stories"] and not problems, "the snapshot of the demo project is valid", str(problems[:8]))
    del snap["findings"]
    check(invalid(snap, schema), "and one without its findings is not")

    print("[agent.queue] what waits for the agent, for any ADE")
    done = sh(project, ".gtt/scripts/gtt-contract.sh", "run", "agent.queue")
    queue = json.loads(done.stdout) if done.returncode == 0 else {}
    listed = json.loads(sh(project, ".gtt/scripts/gtt-findings.sh", "list", "--json", "--owner", "agent").stdout)["findings"]
    check(queue.get("kind") == "gtt-agent-queue" and listed and len(queue.get("findings", [])) == len(listed)
          and all(f["owner"] == "agent" for f in queue["findings"]), "it holds the findings that are the agent's, all of them and no other",
          done.stdout[:300] + done.stderr[-300:])
    check(queue.get("counts") == {"findings": len(queue.get("findings", [])), "to_apply": len(queue.get("to_apply", []))}, "with its counts", str(queue.get("counts")))
    sh(project, ".gtt/scripts/gtt-pending.sh", "answer", "ASK-001", "1", "--confirmed-by-human")
    queue = json.loads(sh(project, ".gtt/scripts/gtt-contract.sh", "run", "agent.queue").stdout)
    check([r for r in queue["to_apply"] if r["ref"] == "ASK-001" and r["answer"]], "an answer of the person waits there to be applied", str(queue["to_apply"]))
    done = sh(project, ".gtt/scripts/gtt-status.sh")
    session = open(os.path.join(project, "gtt-domain", "session.md"), encoding="utf-8").read()
    check(done.returncode == 0 and "gtt-findings.sh queue" in session, "session.md says in one line that something waits for the agent, and where",
          done.stderr[-300:] + session[:900])
    shutil.rmtree(project, ignore_errors=True)


def main():
    import tempfile
    tmp = tempfile.mkdtemp(prefix="gtt-contract-")
    try:
        ops = catalog()
        broken_catalog(tmp)
        conformance(tmp)
        snapshot_and_queue(ops)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{COUNT - len(FAILS)}/{COUNT} checks held")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
