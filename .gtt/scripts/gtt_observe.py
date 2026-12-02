#!/usr/bin/env python3
"""GTT - Observation engine (the Work plane).

Governance decides what the system is supposed to be; this engine reports what is actually
happening. It never approves work and never asks for approval: it compares the project with the
frozen governed state, turns each meaningful deviation into a signal, and keeps the signals in a
durable governance backlog so that nothing is lost and nothing is reported twice.

Facts are computed, never judged: Git, the filesystem, dependency manifests, the GTTGuard registry
and the freeze baseline. No model takes part. What a fact MEANS is decided by policy the human
ratified - the `gtt-boundaries` block of gtt-domain/context/stack.md - and, for the built-in
boundaries, by the method itself.

  observe             run every observer, update the backlog, print what is NEW (silent otherwise)
  check               the same, for CI, freeze and promotion: fail on what must stop
  backlog [--all]     the governance backlog: every observation still open
  show ID             one observation in full
  accept|reject|defer ID --by NAME [--note TEXT] [--apply]
                      a human decision on an observation (a dry run without --apply)
  baseline            the freeze baseline this project is observed against
  digest              the digest of the governed state as it is now
  boundaries          the declared boundaries, as parsed

Levels (graduated enforcement). Only BLOCKING interrupts work:

  NOTICE      recorded, never announced
  WARNING     announced once, recorded; work continues
  GOVERNANCE  announced once, recorded; work continues; a decision is needed before the next
              freeze (and before promotion where the selected Autonomy Profile says so)
  BLOCKING    announced every time; `check` fails; hook-capable ADEs deny the affected write

A boundary blocks only because the governed state says so: a rule declared BLOCKING in
`gtt-boundaries`, or an observation the human explicitly rejected. A detector that merely finds
something unusual never blocks.

Boundary rule, one per line:   ID | kind | match | LEVEL | what it guards

  path        a file matching the glob changed since the freeze baseline
  dependency  the manifest gained a dependency it did not have at the freeze baseline
  forbid      `glob :: regex` - a file matching the glob contains the pattern (current state)

Legacy `gtt-drift-signals` lines (`glob -> what it guards`) are read as path rules at WARNING.

Built in, with no rule, because the frozen design already states them: GTT-GOVERNED (the governed
state changed outside the change flow: BLOCKING), GTT-PROTECTED (a @GTTGuard artifact changed),
GTT-STACK (a backbone dependency the stack does not declare) and GTT-MODULES (code outside the
declared modules).

Exit 0 = nothing that must stop, 1 = a BLOCKING condition (or a failed check), 2 = cannot run.
"""

import argparse
import datetime
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import time

import gtt_human

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

SCHEMA = 1
FROZEN = "gtt-domain/.frozen"
STACK = "gtt-domain/context/stack.md"
LEDGER = "gtt-domain/governance-backlog.json"
REGISTRY = ".gtt/protection/registry.yaml"
GOVERNED_DIRS = ("gtt-domain/context", "gtt-domain/adr")
OWN = (".gtt/", "gtt-domain/", ".git/")
LEVELS = ("NOTICE", "WARNING", "GOVERNANCE", "BLOCKING")
KINDS = ("path", "dependency", "forbid")
OPEN_STATES = ("open", "deferred", "rejected")
NOTICE_TEXT = ("Governance backlog: observations GTT derived from the project against the frozen governed "
               "state, and the human decisions taken on them. Written only by .gtt/scripts/gtt-observe.sh; "
               "never hand-edited. An observation is a signal, never a decision and never authority.")
MAX_SCAN = 1_000_000

BLOCK = r"```{name}\r?\n(.*?)```"
RULE = re.compile(r"^\s*([A-Za-z][\w-]*)\s*\|\s*(\w+)\s*\|\s*(.+?)\s*\|\s*([A-Za-z]+)\s*\|\s*(.+?)\s*$")
LEGACY = re.compile(r"^\s*([^#\s][^\s]*)\s*->\s*(.+?)\s*$")


def die(message, code=2):
    print(f"gtt-observe: {message}", file=sys.stderr)
    sys.exit(code)


def read(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def digest(text):
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def git(*args):
    """stdout of a git command, or None when git cannot answer."""
    try:
        proc = subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return None
    return proc.stdout if proc.returncode == 0 else None


def match(path, glob):
    return fnmatch.fnmatch(path, glob) or (glob.startswith("**/") and fnmatch.fnmatch(path, glob[3:]))


# ----------------------------------------------------------------- governed state

def governed_digest(skip=()):
    """One hash of everything under the governed directories: the reference the baseline records. The ADR drafts of the
    architect (gtt-domain/adr/drafts/) are not governed: they are entries of the inbox, and `skip` leaves out files by path."""
    acc = hashlib.sha256()
    for base in GOVERNED_DIRS:
        for dirpath, dirnames, filenames in os.walk(base):
            if base == "gtt-domain/adr" and dirpath.replace("\\", "/") == base:
                dirnames[:] = [d for d in dirnames if d != "drafts"]
            dirnames.sort()
            for name in sorted(filenames):
                full = os.path.join(dirpath, name)
                if full.replace("\\", "/") in skip:
                    continue
                acc.update(full.replace("\\", "/").encode())
                with open(full, "rb") as handle:
                    acc.update(handle.read().replace(b"\r\n", b"\n"))
    return acc.hexdigest()


def baseline():
    """The freeze baseline: {frozen, at, commit, digest}. A freeze that predates baselines has neither
    commit nor digest; the observers that need them then report nothing rather than guess."""
    if not os.path.isfile(FROZEN):
        return {"frozen": False}
    lines = read(FROZEN).splitlines()
    out = {"frozen": True, "at": lines[0].strip() if lines else "", "commit": None, "digest": None}
    for line in lines:
        if line.startswith("#"):
            break                                           # earlier freezes follow; the first block is current
        key, _, value = line.partition(":")
        if key.strip() == "Baseline commit" and value.strip() not in ("", "none"):
            out["commit"] = value.strip()
        elif key.strip() == "Governed digest" and value.strip():
            out["digest"] = value.strip()
    return out


def boundaries():
    """Declared boundary rules, plus the problems found while parsing them."""
    rules, problems = [], []
    if not os.path.isfile(STACK):
        return rules, problems
    text = read(STACK)
    block = re.search(BLOCK.format(name="gtt-boundaries"), text, re.DOTALL)
    for number, line in enumerate((block.group(1) if block else "").splitlines(), 1):
        if not line.strip() or line.strip().startswith("#"):
            continue
        hit = RULE.match(line)
        if not hit:
            problems.append(f"gtt-boundaries line {number}: expected `ID | kind | match | LEVEL | what it guards`")
            continue
        rid, kind, target, level, guards = hit.groups()
        if kind not in KINDS:
            problems.append(f"{rid}: unknown kind `{kind}` (one of {', '.join(KINDS)})")
        elif level.upper() not in LEVELS:
            problems.append(f"{rid}: unknown level `{level}` (one of {', '.join(LEVELS)})")
        elif any(r["id"] == rid for r in rules):
            problems.append(f"{rid}: declared twice")
        elif kind == "forbid" and "::" not in target:
            problems.append(f"{rid}: a forbid rule is `glob :: regex`")
        else:
            rules.append({"id": rid, "kind": kind, "match": target, "level": level.upper(), "guards": guards})
    legacy = re.search(BLOCK.format(name="gtt-drift-signals"), text, re.DOTALL)
    for line in (legacy.group(1) if legacy else "").splitlines():
        hit = LEGACY.match(line) if line.strip() and not line.strip().startswith("#") else None
        if hit:
            rules.append({"id": "DS-" + digest(hit.group(1))[:6], "kind": "path", "match": hit.group(1),
                          "level": "WARNING", "guards": hit.group(2)})
    return rules, problems


# ---------------------------------------------------------------------- observers

def changed_since(commit):
    """Project-relative paths that differ from the baseline commit (committed, staged, unstaged,
    untracked), or None when Git cannot tell."""
    if not commit or git("cat-file", "-e", commit + "^{commit}") is None:
        return None
    diff, extra = git("diff", "--name-only", commit), git("ls-files", "--others", "--exclude-standard")
    if diff is None:
        return None
    return sorted({p for p in (diff + (extra or "")).splitlines() if p.strip()})


def tracked():
    out = git("ls-files", "--cached", "--others", "--exclude-standard")
    if out is not None:
        return [p for p in out.splitlines() if p.strip()]
    found = []
    for dirpath, dirnames, filenames in os.walk("."):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "__pycache__")]
        found += [os.path.relpath(os.path.join(dirpath, n), ".").replace("\\", "/") for n in filenames]
    return found


def own(path):
    return path.startswith(OWN)


def file_state(path):
    try:
        with open(path, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()[:16]
    except OSError:
        return "absent"


def dependencies(name, text):
    """Dependency names a manifest declares, or None when its format is not one this engine parses."""
    base = os.path.basename(name).lower()
    try:
        if base == "package.json":
            doc = json.loads(text)
            keys = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
            return {dep for key in keys for dep in (doc.get(key) or {})}
        if base.startswith("requirements") and base.endswith(".txt"):
            return {re.split(r"[\s<>=!~;\[@]", line.strip(), maxsplit=1)[0].lower() for line in text.splitlines()
                    if line.strip() and not line.strip().startswith(("#", "-"))}
        if base == "go.mod":
            return set(re.findall(r"^\s*(?:require\s+)?([\w.-]+\.[\w.-]+/[^\s]+)\s+v[\w.+-]+", text, re.M))
        if base == "pom.xml":
            return {f"{g.strip()}:{a.strip()}" for g, a in re.findall(
                r"<dependency>\s*(?:<!--.*?-->\s*)*<groupId>([^<]+)</groupId>\s*<artifactId>([^<]+)</artifactId>", text, re.S)}
        if base in ("build.gradle", "build.gradle.kts"):
            return {f"{g}:{a}" for g, a in re.findall(
                r"\b(?:implementation|api|compile|runtimeOnly|compileOnly)\s*\(?\s*[\"']([^:\"'\s]+):([^:\"'\s]+)", text)}
        if base.endswith(".csproj"):
            return set(re.findall(r'<PackageReference\s+Include="([^"]+)"', text, re.I))
        if base in ("pyproject.toml", "cargo.toml"):
            import tomllib
            doc = tomllib.loads(text)
            if base == "cargo.toml":
                return {dep for key in ("dependencies", "dev-dependencies", "build-dependencies") for dep in (doc.get(key) or {})}
            listed = list((doc.get("project") or {}).get("dependencies") or [])
            for group in ((doc.get("project") or {}).get("optional-dependencies") or {}).values():
                listed += list(group)
            return {re.split(r"[\s<>=!~;\[@]", dep.strip(), maxsplit=1)[0].lower() for dep in listed}
    except Exception:
        return None
    return None


def observe_rules(rules, base):
    signals, notes = [], []
    changed = changed_since(base.get("commit"))
    if changed is None and any(r["kind"] in ("path", "dependency") for r in rules):
        notes.append("the freeze baseline has no commit this repository can resolve: path and dependency "
                     "boundaries cannot be compared (re-freeze to record one)")
    files = None
    for rule in rules:
        if rule["kind"] == "path" and changed is not None:
            for path in changed:
                if not own(path) and match(path, rule["match"]):
                    signals.append(signal(rule, path, "changed since the freeze baseline", file_state(path)))
        elif rule["kind"] == "dependency" and changed is not None:
            for path in changed:
                if own(path) or not match(path, rule["match"]) or not os.path.isfile(path):
                    continue
                now = dependencies(path, read(path))
                before_text = git("show", f"{base['commit']}:{path}")
                before = dependencies(path, before_text) if before_text is not None else None
                if now is None or before_text is None or before is None:
                    reason = "is new since the freeze baseline" if before_text is None else "changed (format not parsed)"
                    signals.append(signal(rule, path, f"dependency manifest {reason}", file_state(path)))
                    continue
                for dep in sorted(now - before):
                    signals.append(signal(rule, f"{path}#{dep}", f"new dependency `{dep}`", "present"))
        elif rule["kind"] == "forbid":
            glob, _, pattern = (part.strip() for part in rule["match"].partition("::"))
            try:
                regex = re.compile(pattern)
            except re.error as exc:
                notes.append(f"{rule['id']}: invalid pattern ({exc})")
                continue
            files = tracked() if files is None else files
            for path in files:
                if own(path) or not match(path, glob) or not os.path.isfile(path) or os.path.getsize(path) > MAX_SCAN:
                    continue
                for number, line in enumerate(read(path).splitlines(), 1):
                    if regex.search(line):
                        signals.append(signal(rule, path, f"line {number}: {line.strip()[:120]}", file_state(path)))
                        break
    return signals, notes


def observe_governed(base):
    """The governed state moved outside the change flow. A promotion re-freezes by itself (gtt-promote.sh),
    so on the governed path the digest never differs from the freeze: when it does, someone wrote the
    frozen design directly. That is BLOCKING until it is reverted or the human ratifies it with a new
    freeze - the freeze itself is never refused for it (`check --for-freeze`).

    One exception: a NEW ADR written by hand in gtt-domain/adr/ (F5). It is a NOTICE, GTT-ADR-HAND, with the command that
    adopts it (`gtt adr adopt`); anything else that moved - the context, an ADR that already existed - is still BLOCKING."""
    if not base.get("digest") or governed_digest() == base["digest"]:
        return []
    hand = []
    try:
        import gtt_inbox_reconcile
        hand = gtt_inbox_reconcile.adr_hand()
    except Exception:
        hand = []
    out = []
    for item in hand:
        rule = {"id": "GTT-ADR-HAND", "kind": "governed", "level": "NOTICE",
                "guards": "a new ADR written by hand after the freeze is not part of the frozen design: the human adopts it as a draft (gtt adr adopt) "
                          "and it goes on as the architect's own, or ratifies it with a new freeze"}
        sig = signal(rule, item["path"], f"an ADR written by hand after the freeze - `{item['command']}` moves it to gtt-domain/adr/drafts/ "
                     "and leaves adr/ as the freeze left it", digest(item["path"])[:16])
        sig["command"] = item["command"]
        out.append(sig)
    if governed_digest(skip={h["path"] for h in hand}) == base["digest"]:
        return out
    changed = changed_since(base.get("commit")) or []
    which = [p for p in changed if p.startswith(tuple(d + "/" for d in GOVERNED_DIRS)) and p not in {h["path"] for h in hand}
             and not p.startswith("gtt-domain/adr/drafts/")]
    rule = {"id": "GTT-GOVERNED", "kind": "governed", "level": "BLOCKING",
            "guards": "the frozen governed state (gtt-domain/.frozen): it changes only through the change flow, "
                      "whose promotion records a new freeze"}
    return out + [signal(rule, "gtt-domain/context+adr", "governed context or ADRs changed outside the change flow"
                         + (": " + ", ".join(which[:6]) if which else "")
                         + " - revert it, or the human ratifies it with a new freeze (gtt freeze)", governed_digest(skip={h["path"] for h in hand})[:16])]


# Backbone technologies a dependency manifest can bring in, by the stack row that governs them. A new
# dependency of one of these kinds is compared with the governed stack: one the stack does not name is a
# design change (GOVERNANCE), whatever boundary rules the project wrote. Anything else is ordinary work.
# name (or Go module prefix) -> (kind, tokens that, found in the stack row, mean "this is the declared one")
BACKBONE = {
    # datastores and their drivers
    "pg": ("datastore", ("postgres", "pg")), "postgres": ("datastore", ("postgres",)), "pg-promise": ("datastore", ("postgres", "pg")),
    "psycopg": ("datastore", ("postgres",)), "psycopg2": ("datastore", ("postgres",)), "psycopg2-binary": ("datastore", ("postgres",)),
    "asyncpg": ("datastore", ("postgres",)), "github.com/jackc/pgx": ("datastore", ("postgres", "pgx")), "github.com/lib/pq": ("datastore", ("postgres",)),
    "mysql": ("datastore", ("mysql", "mariadb")), "mysql2": ("datastore", ("mysql", "mariadb")), "mariadb": ("datastore", ("mariadb", "mysql")),
    "pymysql": ("datastore", ("mysql", "mariadb")), "mysqlclient": ("datastore", ("mysql", "mariadb")),
    "github.com/go-sql-driver/mysql": ("datastore", ("mysql", "mariadb")),
    "mongodb": ("datastore", ("mongo",)), "mongoose": ("datastore", ("mongo",)), "pymongo": ("datastore", ("mongo",)), "motor": ("datastore", ("mongo",)),
    "go.mongodb.org/mongo-driver": ("datastore", ("mongo",)),
    "sqlite3": ("datastore", ("sqlite",)), "better-sqlite3": ("datastore", ("sqlite",)),
    "cassandra-driver": ("datastore", ("cassandra",)), "@elastic/elasticsearch": ("datastore", ("elastic", "opensearch")),
    "@aws-sdk/client-dynamodb": ("datastore", ("dynamo",)), "@google-cloud/firestore": ("datastore", ("firestore",)),
    # caches
    "redis": ("cache", ("redis", "valkey")), "ioredis": ("cache", ("redis", "valkey")), "github.com/redis/go-redis": ("cache", ("redis", "valkey")),
    "memcached": ("cache", ("memcache",)), "pymemcache": ("cache", ("memcache",)),
    # application frameworks
    "express": ("framework", ("express",)), "koa": ("framework", ("koa",)), "fastify": ("framework", ("fastify",)),
    "@nestjs/core": ("framework", ("nest",)), "@hapi/hapi": ("framework", ("hapi",)), "hapi": ("framework", ("hapi",)),
    "django": ("framework", ("django",)), "flask": ("framework", ("flask",)), "fastapi": ("framework", ("fastapi",)),
    "github.com/gin-gonic/gin": ("framework", ("gin",)), "github.com/labstack/echo": ("framework", ("echo",)),
    "github.com/gofiber/fiber": ("framework", ("fiber",)),
    # messaging
    "kafkajs": ("messaging", ("kafka",)), "kafka-python": ("messaging", ("kafka",)), "confluent-kafka": ("messaging", ("kafka",)),
    "github.com/segmentio/kafka-go": ("messaging", ("kafka",)), "amqplib": ("messaging", ("rabbit", "amqp")), "pika": ("messaging", ("rabbit", "amqp")),
    "nats": ("messaging", ("nats",)), "bullmq": ("messaging", ("bull", "redis")), "celery": ("messaging", ("celery",)),
    "@aws-sdk/client-sqs": ("messaging", ("sqs",)), "@google-cloud/pubsub": ("messaging", ("pubsub", "pub/sub")),
    # JVM (Maven / Gradle coordinates; a key ending in ":" is a whole group)
    "org.postgresql:postgresql": ("datastore", ("postgres",)), "com.mysql:mysql-connector-j": ("datastore", ("mysql", "mariadb")),
    "mysql:mysql-connector-java": ("datastore", ("mysql", "mariadb")), "org.mariadb.jdbc:mariadb-java-client": ("datastore", ("mariadb", "mysql")),
    "org.mongodb:": ("datastore", ("mongo",)), "org.springframework.boot:spring-boot-starter-data-mongodb": ("datastore", ("mongo",)),
    "com.microsoft.sqlserver:mssql-jdbc": ("datastore", ("sql server", "sqlserver", "mssql")),
    "org.springframework.boot:spring-boot-starter-data-redis": ("cache", ("redis", "valkey")), "redis.clients:jedis": ("cache", ("redis", "valkey")),
    "io.lettuce:lettuce-core": ("cache", ("redis", "valkey")),
    "org.springframework.boot:spring-boot-starter-web": ("framework", ("spring",)), "org.springframework.boot:spring-boot-starter-webflux": ("framework", ("spring",)),
    "io.quarkus:": ("framework", ("quarkus",)), "io.micronaut:": ("framework", ("micronaut",)),
    "org.apache.kafka:kafka-clients": ("messaging", ("kafka",)), "org.springframework.kafka:spring-kafka": ("messaging", ("kafka",)),
    "com.rabbitmq:amqp-client": ("messaging", ("rabbit", "amqp")), "org.springframework.boot:spring-boot-starter-amqp": ("messaging", ("rabbit", "amqp")),
    # .NET (NuGet package ids)
    "Npgsql": ("datastore", ("postgres",)), "Npgsql.EntityFrameworkCore.PostgreSQL": ("datastore", ("postgres",)),
    "MySqlConnector": ("datastore", ("mysql", "mariadb")), "MySql.Data": ("datastore", ("mysql", "mariadb")),
    "MongoDB.Driver": ("datastore", ("mongo",)), "Microsoft.Data.SqlClient": ("datastore", ("sql server", "sqlserver", "mssql")),
    "Microsoft.EntityFrameworkCore.SqlServer": ("datastore", ("sql server", "sqlserver", "mssql")),
    "StackExchange.Redis": ("cache", ("redis", "valkey")), "Confluent.Kafka": ("messaging", ("kafka",)),
    "RabbitMQ.Client": ("messaging", ("rabbit", "amqp")), "MassTransit": ("messaging", ("masstransit", "rabbit", "azure service bus")),
}
BACKBONE_ROWS = {"datastore": ("Datastore (primary)", "Datastore (cache)"), "cache": ("Datastore (cache)", "Datastore (primary)"),
                 "framework": ("Application framework",), "messaging": ("Messaging / events",)}
MANIFESTS = ("package.json", "go.mod", "pyproject.toml", "cargo.toml", "pom.xml", "build.gradle", "build.gradle.kts")
CODE = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".go", ".java", ".kt", ".cs", ".rb", ".php", ".rs", ".scala", ".swift")


def backbone(dep):
    if dep in BACKBONE:
        return BACKBONE[dep]
    for name, spec in BACKBONE.items():
        if "/" in name and "." in name.split("/")[0] and dep.startswith(name):
            return spec                                     # Go module path, any major version suffix
        if name.endswith(":") and dep.startswith(name):
            return spec                                     # a whole Maven group
    return None


def stack_rows():
    """{layer: technology} from the governed stack's *Stack at a glance* table."""
    rows = {}
    if os.path.isfile(STACK):
        for line in read(STACK).splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 2 and line.lstrip().startswith("|"):
                rows.setdefault(cells[0], cells[1])
    return rows


def observe_stack(base):
    """A new backbone dependency the governed stack does not declare: the design changed in the code."""
    changed = changed_since(base.get("commit"))
    if changed is None:
        return []
    rows = stack_rows()
    out = []
    for path in changed:
        name = os.path.basename(path).lower()
        if own(path) or "node_modules/" in path or not os.path.isfile(path) or not (
                name in MANIFESTS or name.endswith(".csproj") or (name.startswith("requirements") and name.endswith(".txt"))):
            continue
        now = dependencies(path, read(path))
        before_text = git("show", f"{base['commit']}:{path}")
        before = (dependencies(path, before_text) if before_text is not None else set()) or set()
        for dep in sorted((now or set()) - before):
            spec = backbone(dep)
            if not spec:
                continue
            kind, tokens = spec
            declared = [(layer, rows[layer]) for layer in BACKBONE_ROWS[kind] if rows.get(layer)]
            if not declared:
                continue                                    # the stack decides nothing here yet: nothing to compare
            text = " ".join(tech for _, tech in declared).lower()
            if any(token in text for token in tokens):
                continue
            rule = {"id": "GTT-STACK", "kind": "stack", "level": "GOVERNANCE",
                    "guards": "stack.md 1. Stack at a glance - a backbone technology changes through a change request and its ADR"}
            stated = "; ".join(f"{layer}: {tech}" for layer, tech in declared)
            out.append(signal(rule, f"{path}#{dep}", f"new {kind} technology `{dep}` the governed stack does not declare ({stated})", "present"))
    return out


def declared_modules():
    """Module paths declared in stack.md 5. Dependency rules (first column), as directory prefixes."""
    if not os.path.isfile(STACK):
        return []
    prefixes, inside = [], False
    for line in read(STACK).splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and cells and cells[0] == "Module" and len(cells) > 1 and cells[1].startswith("May depend"):
            inside = True
            continue
        if inside and not line.lstrip().startswith("|"):
            inside = False
        if inside and cells and "/" in cells[0] and not set(cells[0]) <= set("-: "):
            stem = re.split(r"[*?\[{<]", cells[0], maxsplit=1)[0].rstrip("/")
            if stem:
                prefixes.append(stem + "/")
    return prefixes


def observe_modules(base):
    """New code inside the code root that belongs to no module the governed design declares."""
    modules = declared_modules()
    changed = changed_since(base.get("commit")) if modules else None
    if not modules or changed is None:
        return []
    roots = {m.split("/", 1)[0] + "/" for m in modules}
    rule = {"id": "GTT-MODULES", "kind": "modules", "level": "GOVERNANCE",
            "guards": "stack.md 5. Dependency rules - the modules of the governed design; a new module is a design change"}
    out, seen = [], set()
    for path in changed:
        if own(path) or not path.endswith(CODE) or not path.startswith(tuple(roots)) or not os.path.isfile(path):
            continue
        if any(path.startswith(m) for m in modules):
            continue
        folder = path.rsplit("/", 1)[0] + "/"
        if folder in seen:
            continue
        seen.add(folder)
        out.append(signal(rule, folder, f"code outside every declared module ({', '.join(modules)}): {path}", "present"))
    return out


def observe_protected(base):
    """A GTTGuard-protected artifact changed since the freeze baseline."""
    changed = changed_since(base.get("commit"))
    if changed is None or not os.path.isfile(REGISTRY):
        return []
    try:
        import gtt_guard
        entries = [e for e in gtt_guard.parse_registry(read(REGISTRY)) if e.get("protection") == "HUMAN_APPROVAL"]
    except Exception:
        return []
    rule = {"id": "GTT-PROTECTED", "kind": "protected", "level": "GOVERNANCE",
            "guards": "a @GTTGuard marker (.gtt/protection/registry.yaml): changed only with the Solution Designer's approval"}
    out = []
    for entry in entries:
        artifact = entry["artifact"].replace("\\", "/")
        if artifact not in changed:
            continue
        symbol = entry.get("symbol") or ""
        if symbol and unchanged_symbol(gtt_guard, artifact, symbol, base["commit"]):
            continue
        target = f"{artifact}#{symbol}" if symbol else artifact
        out.append(signal(rule, target, "protected artifact changed since the freeze baseline", file_state(artifact)))
    return out


def observe_delivery(base):
    """Delivery Planning signals (DLV-*): time, budget, fronts. Computed by gtt_delivery.py; the level of each comes
    from the Autonomy Profile (profiles.json), the thresholds from the delivery contract."""
    try:
        import gtt_delivery
        found = gtt_delivery.signals()
    except Exception:
        return []
    return [signal({"id": s["rule"], "kind": "delivery", "level": s["level"],
                    "guards": "the delivery plan (.gtt/contract/delivery.json)"}, s["artifact"], s["detail"], s["state"]) for s in found]


def observe_depends(base):
    """GTT-DEPENDS: an import between modules that `stack.md` 5. Dependency rules does not allow. Computed by gtt_code.py (the last map its watcher left);
    it has the same registry and the same treatment as GTT-MODULES."""
    try:
        import gtt_code
        data = gtt_code.last_map()
    except Exception:
        return []
    rule = {"id": "GTT-DEPENDS", "kind": "depends", "level": "GOVERNANCE",
            "guards": "stack.md 5. Dependency rules - what each module may and must not depend on; a new dependency is a design change"}
    return [signal(rule, f"{e['from']}>{e['to']}", f"{e['from']} depends on {e['to']} ({e['count']} import(s), e.g. {e['example']}), which the governed design does not allow", "present")
            for e in (data or {}).get("edges", []) if e.get("allowed") is False]


def observe_commits():
    """With `convention: conventional` in gtt-domain/workflow.md: one NOTICE for each commit subject since
    the merge base with the default branch that is not a Conventional Commit. It informs and never blocks."""
    try:
        import gtt_flow
        values = gtt_flow.workflow()[0]
        start = gtt_flow.base_ref() if values["convention"] == "conventional" else None
    except Exception:
        return []
    log = git("log", "--no-merges", "--format=%h%x09%s", f"{start}..HEAD") if start else None
    rule = {"id": "GTT-COMMITS", "kind": "convention", "level": "NOTICE", "guards": "gtt-domain/workflow.md - convention: conventional"}
    out = []
    for entry in (log or "").splitlines():
        sha, _, subject = entry.partition("\t")
        if subject and not gtt_flow.CONVENTIONAL.match(subject):
            out.append(signal(rule, sha, f"commit subject is not a Conventional Commit: {subject[:80]}", subject))
    return out


def unchanged_symbol(guard, artifact, symbol, commit):
    """True only when the protected symbol's own text is provably the same as at the baseline."""
    import tempfile
    before = git("show", f"{commit}:{artifact}")
    if before is None or not os.path.isfile(artifact):
        return False
    with tempfile.TemporaryDirectory(prefix="gtt-observe-") as tmp:
        target = os.path.join(tmp, artifact)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8", newline="") as handle:
            handle.write(before)
        try:
            old, new = guard.resolve_symbol_span(tmp, artifact, symbol), guard.resolve_symbol_span(".", artifact, symbol)
        except Exception:
            return False
    if old is None or new is None:
        return False
    return before.splitlines()[old[0]:old[1] + 1] == read(artifact).splitlines()[new[0]:new[1] + 1]


def signal(rule, artifact, detail, state):
    return {"fingerprint": digest(rule["id"] + "\0" + artifact)[:16], "rule": rule["id"], "kind": rule["kind"],
            "level": rule["level"], "artifact": artifact, "guards": rule["guards"], "detail": detail, "state": state}


def collect():
    """(signals, notes, base). Before the first freeze nothing is ratified, so nothing is observed."""
    base = baseline()
    if not base["frozen"]:
        return [], ["not frozen yet: there is no governed state to observe against"], base
    rules, problems = boundaries()
    signals, notes = observe_rules(rules, base)
    signals += observe_governed(base) + observe_stack(base) + observe_modules(base) + observe_protected(base) + observe_delivery(base) + observe_commits() + observe_shadow() + observe_depends(base)
    seen, unique = set(), []
    for sig in signals:
        if sig["fingerprint"] not in seen:
            seen.add(sig["fingerprint"])
            unique.append(sig)
    return unique, problems + notes, base


# ------------------------------------------------------------------------- ledger

def load_ledger():
    if not os.path.isfile(LEDGER):
        return {"schema": SCHEMA, "notice": NOTICE_TEXT, "next": 1, "items": []}
    try:
        ledger = json.loads(read(LEDGER))
    except ValueError as exc:
        die(f"{LEDGER} is not valid JSON: {exc}")
    if ledger.get("schema") != SCHEMA:
        die(f"{LEDGER}: unsupported schema {ledger.get('schema')!r}")
    return ledger


def save_ledger(ledger, before):
    """Write only when something changed: observing the same state twice leaves no trace."""
    text = json.dumps(ledger, indent=2, sort_keys=True) + "\n"
    if text == before or (not ledger["items"] and not os.path.isfile(LEDGER)):
        return
    with open(LEDGER, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def correlate(ledger, signals):
    """Fold the current signals into the backlog. Returns the items that are NEW to the human: first
    seen, seen again after it had gone, or changed since the human decided on it."""
    today = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    by_print = {item["fingerprint"]: item for item in ledger["items"]}
    fresh, present = [], set()
    for sig in signals:
        present.add(sig["fingerprint"])
        item = by_print.get(sig["fingerprint"])
        if item is None:
            item = dict(sig, id=f"OBS-{ledger['next']:04d}", status="open", first_seen=today)
            ledger["next"] += 1
            ledger["items"].append(item)
            fresh.append(item)
            continue
        decided = (item.get("decision") or {}).get("state")
        if item["status"] == "resolved" or (item["status"] == "accepted" and decided != sig["state"]):
            item.update(status="open", reopened=today)
            item.pop("resolution", None)
            item.pop("resolved", None)          # an open observation never carries the date it was resolved
            fresh.append(item)
        item.update({k: sig[k] for k in ("level", "guards", "detail", "state", "rule", "kind", "artifact")})
    for item in ledger["items"]:
        if item["fingerprint"] not in present and item["status"] in OPEN_STATES:
            item.update(status="resolved", resolution="no longer observed", resolved=today)
    return fresh


def stops(item):
    """A reason this observation must stop the affected operation, or None. Both reasons are explicit
    governance: a boundary the human ratified as BLOCKING, or a deviation the human rejected."""
    if item["status"] == "rejected":
        return "rejected by " + (item.get("decision") or {}).get("by", "the human") + " and still present"
    if item["status"] == "open" and item["level"] == "BLOCKING":
        return "boundary declared BLOCKING in the governed state"
    return None


def plan_gate():
    """True when the selected Autonomy Profile makes an undecided GOVERNANCE observation fail `check`."""
    try:
        spec = json.loads(read(".gtt/contract/profiles.json"))
        chosen = json.loads(read(".gtt/methodology.json")).get("profile") if os.path.isfile(".gtt/methodology.json") else None
        gates = spec["profiles"][chosen or spec["default"]]["gates"]
        return bool(gates.get("governance_observation_fails_check"))
    except Exception:
        return False


# ----------------------------------------------------------------------- commands

MARK = {"NOTICE": "·", "WARNING": "⚠", "GOVERNANCE": "◆", "BLOCKING": "✗"}


def line(item):
    stop = stops(item)
    tail = f"STOP: {stop}" if stop else {"NOTICE": "recorded", "WARNING": "work continues",
                                         "GOVERNANCE": "work continues; decide before the next freeze"}.get(item["level"], "")
    status = "" if item["status"] == "open" else f" [{item['status']}]"
    return (f"{MARK[item['level']]} {item['id']} {item['level']:10} {item['rule']}  {item['artifact']}{status}\n"
            f"    {item['detail']}\n    guards: {item['guards']}\n    {tail}")


def run(args, checking):
    signals, notes, base = collect()
    ledger = load_ledger()
    before = json.dumps(ledger, indent=2, sort_keys=True) + "\n" if os.path.isfile(LEDGER) else None
    fresh = correlate(ledger, signals) if base["frozen"] else []
    if not args.dry_run:
        save_ledger(ledger, before)
    stopping = [i for i in ledger["items"] if stops(i)]
    pending = [i for i in ledger["items"] if i["status"] == "open" and i["level"] == "GOVERNANCE"]
    # The governed state having moved is the very reason for a new freeze: it never refuses one.
    failing = [i for i in stopping if not (getattr(args, "for_freeze", False) and i["rule"] == "GTT-GOVERNED")]
    if checking and (args.strict or plan_gate()):
        failing += [i for i in pending if i not in failing and not (args.for_freeze and i["rule"] == "GTT-GOVERNED")]
    announce = [i for i in fresh if i["level"] != "NOTICE" and i not in stopping] + stopping
    if checking:
        announce = failing + [i for i in announce if i not in failing]
        if getattr(args, "for_freeze", False):
            announce = list(failing)          # a freeze asks which observations hold IT: the others are noise on that screen
    if args.json:
        print(json.dumps({"schema": SCHEMA, "frozen": base["frozen"], "baseline": base, "notes": notes,
                          "new": [i["id"] for i in fresh], "stopping": [i["id"] for i in stopping],
                          "pending_governance": [i["id"] for i in pending],
                          "result": "fail" if (failing if checking else stopping) else "pass",
                          "items": [i for i in ledger["items"] if i["status"] in OPEN_STATES]}, indent=2, sort_keys=True))
    else:
        if announce:
            print("@gtt · Observation")
            print("\n".join(line(i) for i in announce))
            if checking and getattr(args, "for_freeze", False):
                others = sum(1 for i in ledger["items"] if i["status"] in OPEN_STATES) - len(announce)
                print(f"  {len(announce)} observation(s) hold this freeze; {max(others, 0)} other open one(s) do not and stay in the backlog.")
            print("  detail: bash .gtt/scripts/gtt-observe.sh backlog")
        elif args.verbose or checking:
            count = sum(1 for i in ledger["items"] if i["status"] in OPEN_STATES)
            print(f"gtt-observe: nothing to stop ({count} open observation(s) in the governance backlog).")
        if args.verbose:
            for note in notes:
                print(f"  note: {note}")
    if any(n.startswith("gtt-boundaries") or ": unknown" in n or "declared twice" in n or "forbid rule" in n
           or "invalid pattern" in n for n in notes):
        for note in notes:
            print(f"gtt-observe: {note}", file=sys.stderr)
        return 1 if checking else 0
    return 1 if (failing if checking else stopping) else 0


def debounced(seconds):
    """True when an observation ran for this project less than `seconds` ago. A hook that fires after
    every write asks for this, so a burst of edits costs one observation and not one per edit. Nothing
    is lost: what a skipped run would have seen is seen by the next one, at commit, in validation and at
    session start. The stamp lives in the system's temp directory, never in the project."""
    stamp = os.path.join(tempfile.gettempdir(), "gtt-observe-" + hashlib.sha1(os.getcwd().encode("utf-8")).hexdigest()[:16])
    try:
        if time.time() - os.path.getmtime(stamp) < seconds:
            return True
    except OSError:
        pass
    try:
        with open(stamp, "w", encoding="utf-8"):
            pass
    except OSError:
        pass
    return False


def cmd_observe(args):
    if getattr(args, "debounce", 0) and debounced(args.debounce):
        return 0
    return run(args, False)


def cmd_check(args):
    return run(args, True)


def cmd_backlog(args):
    ledger = load_ledger()
    items = [i for i in ledger["items"] if args.all or i["status"] in OPEN_STATES]
    if args.json:
        print(json.dumps({"schema": SCHEMA, "items": items}, indent=2, sort_keys=True))
        return 0
    if not items:
        print("Governance backlog: empty.")
        return 0
    print(f"Governance backlog - {len(items)} observation(s)" + ("" if args.all else " open"))
    print("\n".join(line(i) for i in sorted(items, key=lambda i: (-LEVELS.index(i["level"]), i["id"]))))
    return 0


def cmd_summary(args):
    ledger = load_ledger()
    open_items = [i for i in ledger["items"] if i["status"] in OPEN_STATES]
    counts = {level: sum(1 for i in open_items if i["level"] == level and i["status"] == "open") for level in LEVELS}
    deferred = sum(1 for i in open_items if i["status"] == "deferred")
    rejected = sum(1 for i in open_items if i["status"] == "rejected")
    print(f"open: BLOCKING {counts['BLOCKING']}, GOVERNANCE {counts['GOVERNANCE']}, WARNING {counts['WARNING']}, "
          f"NOTICE {counts['NOTICE']}; deferred {deferred}; rejected and still present {rejected}")
    return 0


def find(ledger, ident):
    for item in ledger["items"]:
        if item["id"].lower() == ident.lower():
            return item
    die(f"no observation `{ident}` in {LEDGER}", 1)


def cmd_show(args):
    print(json.dumps(find(load_ledger(), args.id), indent=2, sort_keys=True))
    return 0


def cmd_decide(args):
    ledger = load_ledger()
    before = json.dumps(ledger, indent=2, sort_keys=True) + "\n"
    item = find(ledger, args.id)
    status = {"accept": "accepted", "reject": "rejected", "defer": "deferred"}[args.command]
    if item["status"] == "resolved":
        die(f"{item['id']} is resolved (no longer observed); there is nothing to decide.", 1)
    print(f"{item['id']} {item['level']} {item['rule']} {item['artifact']}: {item['status']} -> {status} (by {args.by})")
    if status == "accepted":
        print("  accepted: this deviation stands. If it means the governed design itself changes, that still goes\n"
              "  through a request to the inbox (`gtt idea add`) and a new freeze - accepting an observation ratifies nothing.")
    elif status == "rejected":
        print("  rejected: `check` fails for as long as this is still observed.")
    if not args.apply:
        print("(dry run - nothing written; re-run with --apply)")
        return 0
    gtt_human.require(f"governance.{args.command}", bind={"id": args.id})
    item.update(status=status, decision={"by": args.by, "date": datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
                                         "note": args.note or "", "state": item["state"]})
    save_ledger(ledger, before)
    print(f"gtt-observe: recorded in {LEDGER}.")
    return 0


def cmd_baseline(args):
    base = baseline()
    base["governed_digest_now"] = governed_digest()
    base["head"] = (git("rev-parse", "HEAD") or "").strip() or None
    if args.json:
        print(json.dumps(base, indent=2, sort_keys=True))
    elif not base["frozen"]:
        print("not frozen: no baseline yet.")
    else:
        moved = base["digest"] is not None and base["digest"] != base["governed_digest_now"]
        print(f"frozen: {base['at']}\nbaseline commit: {base['commit'] or 'not recorded'}\n"
              f"governed digest: {base['digest'] or 'not recorded'}"
              + ("\ngoverned state has moved since the freeze: a new freeze is needed" if moved else ""))
    return 0


def cmd_boundaries(args):
    rules, problems = boundaries()
    if args.json:
        print(json.dumps({"schema": SCHEMA, "rules": rules, "problems": problems}, indent=2, sort_keys=True))
    else:
        for rule in rules:
            print(f"{rule['id']:12} {rule['kind']:10} {rule['level']:10} {rule['match']}   -> {rule['guards']}")
        for problem in problems:
            print(f"problem: {problem}", file=sys.stderr)
        if not rules:
            print("no boundaries declared (gtt-boundaries block of gtt-domain/context/stack.md).")
    return 1 if problems else 0


def blocking_path(path):
    """For a pre-write hook: (rule id, what it guards) of a BLOCKING path boundary this project-relative
    path falls under, once frozen - or None. Nothing else is ever blocked before it happens."""
    if not os.path.isfile(FROZEN) or own(path):
        return None
    for rule in boundaries()[0]:
        if rule["kind"] == "path" and rule["level"] == "BLOCKING" and match(path, rule["match"]):
            return rule["id"], rule["guards"]
    return None


def blocking_content(path, text):
    """For a pre-write hook: (rule id, what it guards, the offending line) of a `forbid` boundary declared
    BLOCKING that `text`, written to this project-relative path, would violate - or None."""
    if not os.path.isfile(FROZEN) or own(path):
        return None
    for rule in boundaries()[0]:
        if rule["kind"] != "forbid" or rule["level"] != "BLOCKING":
            continue
        glob, _, pattern = (part.strip() for part in rule["match"].partition("::"))
        if not match(path, glob):
            continue
        try:
            regex = re.compile(pattern)
        except re.error:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if regex.search(line):
                return rule["id"], rule["guards"], f"line {number}: {line.strip()[:120]}"
    return None


SHADOW_REF = re.compile(r"\b(?:STORY|EPIC|ASK)-\d+\b")


def shadow_files():
    """[(path, mtime)] of the parallel state: a file whose name says questions, board, decisions or tasks outside `gtt-domain/` and `.gtt/`
    (or a `BACKLOG.md` anywhere but `gtt-domain/`), and a `.md` in `docs/` that cites three or more Stories, Epics or questions beside words of state.
    The names, the folders, the words and the days are data in `.gtt/contract/findings.json`; the content of a file is read here and never leaves."""
    try:
        cfg = json.loads(read(".gtt/contract/findings.json"))["shadow"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    names = {n.lower() for n in cfg["names"]}
    skip, deepest = set(cfg["skip"]), int(cfg.get("max_depth", 3))
    docs, doc_skip = cfg.get("doc_dir", "docs"), set(cfg.get("doc_skip", []))
    words = tuple(w.lower() for w in cfg.get("status_words", []))
    found = {}
    for here, dirs, files in os.walk("."):
        depth = 0 if here == "." else here.count(os.sep)
        rel = os.path.normpath(here).replace(os.sep, "/")
        dirs[:] = sorted(d for d in dirs if d not in skip and not d.startswith(".")) if depth < deepest else []
        in_docs = rel == docs or rel.startswith(docs + "/")
        for name in sorted(files):
            path = os.path.normpath(os.path.join(here, name)).replace(os.sep, "/")
            if name.lower() in names or (name.lower() == cfg.get("backlog_name", "BACKLOG.md").lower()):
                found[path] = os.path.getmtime(path)
            elif in_docs and name.lower().endswith(".md") and not any(part in doc_skip for part in rel.split("/")[1:]):
                text = (read(path) or "")
                if len(set(SHADOW_REF.findall(text))) >= int(cfg.get("doc_ref_min", 3)) and any(w in text.lower() for w in words):
                    found[path] = os.path.getmtime(path)
    return sorted(found.items())


def observe_shadow():
    """GTT-SHADOW-STATE: NOTICE; WARNING when the file changed in the last days. It informs and never blocks."""
    try:
        days = int(json.loads(read(".gtt/contract/findings.json"))["shadow"].get("recent_days", 7))
    except (OSError, ValueError, KeyError, TypeError):
        days = 7
    out = []
    for path, mtime in shadow_files():
        recent = (time.time() - mtime) < days * 86400
        rule = {"id": "GTT-SHADOW-STATE", "kind": "shadow", "level": "WARNING" if recent else "NOTICE",
                "guards": "gtt-domain/ is the one source of state: questions, board and decisions live there, not in a parallel file"}
        out.append(signal(rule, path, f"parallel state outside gtt-domain/: {path}", "present"))
    return out


def decision_acts(item, by):
    """The human's acts that would change this observation now, each as the command of .gtt/contract/handoff.json with its id and the person's name."""
    try:
        acts = json.loads(read(".gtt/contract/handoff.json"))["acts"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    same = {"deferred": "defer", "rejected": "reject"}.get(item.get("status"))
    return [{"act": name, "command": acts[name]["command"].format(observation=item["id"], by=by)}
            for name in ("accept", "reject", "defer") if name != same and name in acts]


def findings():
    """GOV-OBSERVATION for what the governance backlog (`gtt-domain/governance-backlog.json`) holds open, as it is (no recalculation),
    and GTT-SHADOW-STATE, which is computed live here (it needs no freeze)."""
    import gtt_findings as gf
    out = []
    try:
        ledger = load_ledger()
    except SystemExit:
        ledger = {"items": []}
    by = None
    for item in ledger.get("items", []):
        if item.get("status") not in OPEN_STATES or item.get("rule") in ("GTT-SHADOW-STATE", "GTT-DEPENDS") or str(item.get("rule", "")).startswith("DLV-"):
            continue
        finding = gf.make("GOV-OBSERVATION", item["artifact"], LEDGER, "gtt_observe", level="WARNING" if item["level"] in ("GOVERNANCE", "BLOCKING") else "NOTICE",
                          what=f"{item['rule']}: {item['detail']}")
        # Without its id the person cannot attend it: the id and the commands of the hand-off contract travel with the finding.
        if by is None:                        # asked of Git once, and only when there is an observation to attend
            import gtt_handoff
            by = gtt_handoff.who().replace('"', "")
        finding["observation"] = item["id"]
        finding["fix"]["acts"] = decision_acts(item, by)
        out.append(finding)
    for sig in observe_shadow():
        out.append(gf.make("GTT-SHADOW-STATE", sig["artifact"], sig["artifact"], "gtt_observe", level=sig["level"], path=sig["artifact"]))
    return out


def main(argv):
    if not os.path.isdir(".gtt"):
        die("run from the project root (no .gtt/ directory here)")
    parser = argparse.ArgumentParser(prog="gtt-observe.sh", description="GTT observation engine")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, func in (("observe", cmd_observe), ("check", cmd_check)):
        p = sub.add_parser(name)
        p.add_argument("--json", action="store_true")
        p.add_argument("--verbose", action="store_true")
        p.add_argument("--dry-run", action="store_true", help="do not update the governance backlog")
        p.add_argument("--strict", action="store_true", help="check: an undecided GOVERNANCE observation fails too")
        p.add_argument("--for-freeze", action="store_true", help="check: the governed state having moved is expected")
        p.add_argument("--debounce", type=int, default=0, metavar="SECONDS",
                       help="observe: do nothing if an observation ran less than SECONDS ago (for a hook that fires on every write)")
        p.set_defaults(func=func)
    p = sub.add_parser("backlog"); p.add_argument("--all", action="store_true"); p.add_argument("--json", action="store_true"); p.set_defaults(func=cmd_backlog)
    p = sub.add_parser("summary"); p.set_defaults(func=cmd_summary)
    p = sub.add_parser("show"); p.add_argument("id"); p.set_defaults(func=cmd_show)
    for name in ("accept", "reject", "defer"):
        p = sub.add_parser(name)
        p.add_argument("id")
        p.add_argument("--by", required=True, help="the person deciding")
        p.add_argument("--note")
        p.add_argument("--apply", action="store_true", help="write (default is a dry run)")
        p.set_defaults(func=cmd_decide)
    p = sub.add_parser("digest"); p.set_defaults(func=lambda a: print(governed_digest()) or 0)
    p = sub.add_parser("baseline"); p.add_argument("--json", action="store_true"); p.set_defaults(func=cmd_baseline)
    p = sub.add_parser("boundaries"); p.add_argument("--json", action="store_true"); p.set_defaults(func=cmd_boundaries)
    args = parser.parse_args(argv[1:])
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
