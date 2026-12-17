#!/usr/bin/env python3
"""GTT - the proof that a person is acting.

  gtt_human.py setup            create your key and your passphrase for this working copy (you type them)
  gtt_human.py status           whether this working copy asks for the proof
  gtt_human.py disable          stop asking (asks your passphrase)
  gtt_human.py require OP [name=value ...]     what a shell script calls before it writes for the person

Until `setup` is run in a working copy nothing changes there. After it, no human act writes anything without one of:

  * your passphrase, typed on your terminal (or sent by the `gtt` command or Sonar in GTT_HUMAN_PASS). It is what
    ratifies: approving, promoting, running, adopting, undoing and freezing take nothing else.
  * for every other act, a token that the `gtt` command or Sonar signs with your key (~/.gtt/human/key) for that one
    act and its arguments, good for two minutes and once (GTT_HUMAN_PROOF).

Nothing here signs a token: this engine only verifies. What the working copy keeps (.gtt/local/human-proof.json) is
which key is yours and the verifier of your passphrase - so another HOME with another key proves nothing here.

The limit, said plainly: the agent runs as your system user. Your passphrase is not on disk; your key is, and it is
kept from the agent by the protection of the instruction plane. This is a control, not a safe.
"""
import base64
import getpass
import hashlib
import hmac
import json
import os
import secrets
import sys
import time

MARKER = os.path.join(".gtt", "local", "human-proof.json")
NONCES = os.path.join(".gtt", "local", "human-nonces")
CATALOG = os.path.join(".gtt", "contract", "operations.json")
PASS_ENV, TOKEN_ENV = "GTT_HUMAN_PASS", "GTT_HUMAN_PROOF"
EXIT_HUMAN = 4
TTL = 120
ROUNDS = 600_000
MIN_PASS = 6

# Taken out of the environment as soon as this module is loaded: what a script starts afterwards - the steps of a run
# plan, which an agent writes - never inherits the proof. `child_env` gives it back to GTT's own freeze only.
_passphrase = os.environ.pop(PASS_ENV, None) or None          # set and empty says nothing
_token = os.environ.pop(TOKEN_ENV, None) or None
_proven = {}


def key_path():
    return os.path.join(os.path.expanduser("~"), ".gtt", "human", "key")


def read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def marker():
    """The record of this working copy, or None. A record that is there and cannot be read still asks for the proof."""
    if not os.path.exists(MARKER):
        return None
    data = read_json(MARKER)
    return data if isinstance(data, dict) else {}


def enabled():
    return os.path.exists(MARKER)


def ratifies(op):
    entry = ((read_json(CATALOG) or {}).get("operations") or {}).get(op)
    return entry is None or entry.get("effect") == "ratify"       # what is not declared is held to the stronger proof


def project_id():
    return hashlib.sha256(os.path.realpath(os.getcwd()).encode("utf-8")).hexdigest()[:16]


def load_key():
    try:
        with open(key_path(), encoding="utf-8") as handle:
            return bytes.fromhex(handle.read().strip())
    except (OSError, ValueError):
        return None


def key_id(key):
    return hashlib.sha256(key).hexdigest()[:16]


def verifier(passphrase, salt, rounds):
    return hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), bytes.fromhex(salt), rounds).hex()


def passphrase_ok(passphrase, record):
    kept = (record or {}).get("pass") or {}
    try:
        return bool(passphrase) and hmac.compare_digest(verifier(passphrase, kept["salt"], int(kept["rounds"])), kept["hash"])
    except (KeyError, TypeError, ValueError):
        return False


def token_payload(token, record):
    """(payload, None) when the token is signed with the key of this working copy and is still good; else (None, why)."""
    parts = (token or "").split(".")
    if len(parts) != 3 or parts[0] != "v1":
        return None, "it is not a GTT proof"
    key = load_key()
    if key is None or key_id(key) != (record or {}).get("key_id"):
        return None, f"the key in {key_path()} is not the one this working copy was set up with"
    if not hmac.compare_digest(hmac.new(key, parts[1].encode("ascii", "replace"), hashlib.sha256).hexdigest(), parts[2]):
        return None, "its signature does not hold"
    try:
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
        age = time.time() - float(payload["at"])
        payload["args"], payload["nonce"], payload["op"]
    except (ValueError, KeyError, TypeError):
        return None, "it cannot be read"
    if not -10 <= age <= TTL:
        return None, "it is no longer good (a proof lasts two minutes)"
    if payload.get("project") != project_id():
        return None, "it was made for another project"
    return payload, None


def spend(nonce):
    """True the first time a token is used to write."""
    try:
        with open(NONCES, encoding="utf-8") as handle:
            rows = [r.split() for r in handle if r.strip()]
    except OSError:
        rows = []
    now = time.time()
    rows = [r for r in rows if len(r) == 2 and now - float(r[1]) < 2 * TTL]
    if any(r[0] == nonce for r in rows):
        return False
    rows.append([nonce, str(int(now))])
    os.makedirs(os.path.dirname(NONCES), exist_ok=True)
    with open(NONCES, "w", encoding="utf-8") as handle:
        handle.write("".join(f"{a} {b}\n" for a, b in rows))
    return True


def token_problem(ops, bind, record):
    """Why the token does not prove this act, or None. `bind` is what the act writes: the token must say the same."""
    payload, why = token_payload(_token, record)
    if payload is None:
        return why
    if payload["op"] not in ops:
        return f"it was made for `{payload['op']}`, not for this act"
    if ratifies(payload["op"]):
        return "this act ratifies: only your passphrase proves it"
    said = payload.get("args") or {}
    for name, value in (bind or {}).items():
        names = name if isinstance(name, tuple) else (name,)          # one value, two declared argument names (idea / ref)
        if value is not None and str(value) not in [str(said.get(n)) for n in names]:
            return f"it was made for another `{names[0]}`"
    if not spend(str(payload["nonce"])):
        return "it was already used"
    return None


def refuse(op, why):
    print(f"gtt: requires a person: `{op}` writes for you and your proof is missing ({why}). Nothing was written.\n"
          "     Do it with `gtt` or in Sonar, or run it on your own terminal and type your passphrase.", file=sys.stderr)
    raise SystemExit(EXIT_HUMAN)


def require(*ops, bind=None):
    """Call it right before writing for the person. `ops` are the declared operations that reach this write (the first
    names it). Returns when proven or when this working copy never asked; otherwise it ends the process with 4."""
    if not enabled():
        return
    record, name = marker(), ops[0]
    if _proven.get("pass") or _proven.get(name):
        return
    global _passphrase
    if _passphrase is not None:
        if passphrase_ok(_passphrase, record):
            _proven["pass"] = True
            return
        refuse(name, "the passphrase is not the right one")
    why = "no proof was given"
    if _token is not None and not all(ratifies(o) for o in ops):
        why = token_problem(ops, bind, record)
        if why is None:
            for each in ops:              # one proof, one act: every operation it reaches is proven (a registration that opens its request)
                _proven[each] = True
            return
    elif _token is not None:
        why = "this act ratifies: only your passphrase proves it"
    if sys.stdin is not None and sys.stdin.isatty():
        typed = getpass.getpass(f"Your GTT passphrase, to {name}: ")
        if passphrase_ok(typed, record):
            _passphrase = typed
            _proven["pass"] = True
            return
        why = "the passphrase is not the right one"
    refuse(name, why)


def child_env():
    """The environment for GTT's own freeze, which the same act runs: it carries the passphrase that proved the act."""
    env = dict(os.environ)
    if _proven.get("pass") and _passphrase is not None:
        env[PASS_ENV] = _passphrase
    return env


# ------------------------------------------------------------------------------------------------------------- the person's commands

def ask_twice():
    first = getpass.getpass("New GTT passphrase (what you type to approve, promote, run and freeze): ")
    if len(first) < MIN_PASS:
        print(f"gtt-human: at least {MIN_PASS} characters. Nothing was changed.", file=sys.stderr)
        return None
    if getpass.getpass("Again: ") != first:
        print("gtt-human: the two are not the same. Nothing was changed.", file=sys.stderr)
        return None
    return first


def cmd_setup():
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("gtt-human: setup is yours: run it on your own terminal. Nothing was changed.", file=sys.stderr)
        return EXIT_HUMAN
    if enabled() and not passphrase_ok(getpass.getpass("Your current GTT passphrase: "), marker()):
        print("gtt-human: that is not the passphrase of this working copy. Nothing was changed.", file=sys.stderr)
        return EXIT_HUMAN
    chosen = ask_twice()
    if chosen is None:
        return 1
    key = load_key()
    if key is None:
        key = secrets.token_bytes(32)
        os.makedirs(os.path.dirname(key_path()), mode=0o700, exist_ok=True)
        handle = os.open(key_path(), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            out.write(key.hex() + "\n")
    salt = secrets.token_hex(16)
    record = {"schema": 1, "key_id": key_id(key), "pass": {"kdf": "pbkdf2-sha256", "rounds": ROUNDS, "salt": salt,
                                                          "hash": verifier(chosen, salt, ROUNDS)}}
    os.makedirs(os.path.dirname(MARKER), exist_ok=True)
    with open(MARKER, "w", encoding="utf-8") as out:
        json.dump(record, out, indent=2)
        out.write("\n")
    print("gtt-human: done. From now on every act of yours in this working copy asks for your proof.\n"
          "           Keep the passphrase: it is written nowhere. To stop: gtt-human.sh disable")
    return 0


def cmd_status():
    print("gtt-human: this working copy asks for your proof." if enabled()
          else "gtt-human: this working copy does not ask for a proof yet (bash .gtt/scripts/gtt-human.sh setup).")
    return 0


def cmd_disable():
    if not enabled():
        print("gtt-human: this working copy does not ask for a proof.")
        return 0
    typed = _passphrase or (getpass.getpass("Your GTT passphrase: ") if sys.stdin.isatty() else None)
    if not passphrase_ok(typed, marker()):
        print("gtt-human: requires a person: that is not the passphrase. Nothing was changed.", file=sys.stderr)
        return EXIT_HUMAN
    os.remove(MARKER)
    print("gtt-human: this working copy no longer asks for a proof.")
    return 0


def main(argv):
    if not os.path.isdir(".gtt"):
        print("gtt-human: run from the project root (no .gtt/ directory here)", file=sys.stderr)
        return 2
    command, rest = (argv[1], argv[2:]) if len(argv) > 1 else ("status", [])
    if command == "require" and rest:
        bind = dict(item.split("=", 1) for item in rest[1:] if "=" in item)
        require(*rest[0].split(","), bind=bind)
        return 0
    actions = {"setup": cmd_setup, "status": cmd_status, "disable": cmd_disable}
    if command not in actions or rest:
        print("usage: gtt-human.sh setup | status | disable", file=sys.stderr)
        return 2
    return actions[command]()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
