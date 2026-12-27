#!/usr/bin/env bash
# Seed VM / C-backend parity, round 3 (mega-10): db_* SQLite linkage.
# Both C backends (Python reference + Zepa-owned c_backend.zp) now emit
# a db_* runtime and link the system libsqlite3, but only for programs
# that call db_* (non-db emitted C carries no sqlite marker/dependency).
# Semantics mirror native stdlib_db.rs; declared divergences: native
# binaries confine file paths to a relative .db/.sqlite/.sqlite3 path
# without .. under the cwd (no workspace/capability gate), and the
# Zepa-owned long-handle backend cannot distinguish none/false/0 or
# true/1 (params bind as integers, NULL cells read back as 0) and keeps
# its small string/list/map caps. self_hosted=false is unchanged.
set -euo pipefail
ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$ROOT_DIR"
ZEPA_BIN="${ZEPA_BIN:-native/target/release/zepa}"
python3 - "$ZEPA_BIN" <<'PY'
import json, pathlib, subprocess, sys, tempfile
sys.path.insert(0, "host/zepa-bootstrap")
import c_backend
seed = sys.argv[1]

prog = []
def emit(op, **kw):
    prog.append({"op": op, **kw}); return len(prog) - 1
def call(name, argc): emit("call", name=name, argc=argc)
def const(v): emit("const", value=v)
def load(n): emit("load", name=n)
def store(n): emit("store", name=n)
def params(*vals):
    for v in vals: const(v)
    emit("make_list", count=len(vals))
def try_case(body, binding):
    tb = emit("try_begin", binding=binding, target=0)
    body(); emit("try_end"); jmp = emit("jump", target=0)
    prog[tb]["target"] = len(prog)
    load(binding); emit("print")
    prog[jmp]["target"] = len(prog)

const(":memory:"); call("db_open", 1); store("db")
load("db"); const("CREATE TABLE tasks (id INTEGER PRIMARY KEY, title TEXT, done INTEGER)"); params(); call("db_exec", 3); store("created")
load("created"); const("changes"); call("map_get", 2); emit("print")
load("db"); const("INSERT INTO tasks (title, done) VALUES (?, ?)"); params("learn zepa", False); call("db_exec", 3); store("ins")
load("ins"); const("changes"); call("map_get", 2); emit("print")
load("ins"); const("last_insert_id"); call("map_get", 2); emit("print")
load("db"); const("INSERT INTO tasks (title, done) VALUES (?, ?)"); params("second", True); call("db_exec", 3); emit("pop")
load("db"); const("SELECT id, title, done FROM tasks ORDER BY id"); params(); call("db_query", 3); store("rows")
load("rows"); call("len", 1); emit("print")
for idx, key in ((0, "title"), (0, "done"), (1, "title"), (1, "done")):
    load("rows"); const(idx); emit("index"); const(key); call("map_get", 2); emit("print")
# catchable semantic errors (exact messages, both C emitters)
try_case(lambda: (load("db"), const("INSERT INTO tasks (title) VALUES ('x')"), params(), call("db_query", 3), emit("print")), "e1")
try_case(lambda: (load("db"), const("SELECT id FROM tasks"), params(), call("db_exec", 3), emit("print")), "e2")
try_case(lambda: (load("db"), const("SELECT 1 AS x; SELECT 2 AS y"), params(), call("db_query", 3), emit("print")), "e3")
try_case(lambda: (load("db"), const("SELECT :named AS x"), params(1), call("db_query", 3), emit("print")), "e4")
try_case(lambda: (load("db"), const("SELECT 1.5 AS x"), params(), call("db_query", 3), emit("print")), "e5")
try_case(lambda: (load("db"), const("SELECT 1 AS x, 2 AS x"), params(), call("db_query", 3), emit("print")), "e6")
try_case(lambda: (const("../escape.db"), call("db_open", 1), emit("print")), "e7")
try_case(lambda: (const("notes.txt"), call("db_open", 1), emit("print")), "e8")
try_case(lambda: (load("db"), const("ATTACH 'other.db' AS other"), params(), call("db_exec", 3), emit("print")), "e9")
try_case(lambda: (load("db"), const("SELECT readfile('x') AS x"), params(), call("db_query", 3), emit("print")), "e10")
try_case(lambda: (load("db"), const("PRAGMA writable_schema = ON"), params(), call("db_exec", 3), emit("print")), "e11")
load("db"); call("db_close", 1); emit("print")
load("db"); call("db_close", 1); emit("print")
try_case(lambda: (load("db"), const("SELECT 1 AS x"), params(), call("db_query", 3), emit("print")), "e12")
# file database: relative path under cwd, persists across reopen
const("gate38.db"); call("db_open", 1); store("fdb")
load("fdb"); const("CREATE TABLE t (v TEXT)"); params(); call("db_exec", 3); emit("pop")
load("fdb"); const("INSERT INTO t VALUES (?)"); params("persisted"); call("db_exec", 3); emit("pop")
load("fdb"); call("db_close", 1); emit("pop")
const("gate38.db"); call("db_open", 1); store("fdb2")
load("fdb2"); const("SELECT v FROM t"); params(); call("db_query", 3); store("frows")
load("frows"); const(0); emit("index"); const("v"); call("map_get", 2); emit("print")
load("fdb2"); call("db_close", 1); emit("pop")
emit("halt")

expected_common = ["0", "1", "1", "2", "learn zepa", "0", "second", "1",
    "db_query failed: statement is not read-only; use db_exec for writes",
    "db_exec failed: statement returns rows; use db_query for SELECT (RETURNING is not supported)",
    "db_query failed: only one SQL statement per call",
    "db_query failed: named parameters are not supported; use positional ? parameters",
    "db_query failed: column `x` is REAL and Zepa has no float type; CAST it in SQL",
    "db_query failed: duplicate result column `x`; alias it in SQL",
    'db_open failed: database path must end in .db, .sqlite, or .sqlite3 (or be ":memory:") and stay relative without ..',
    'db_open failed: database path must end in .db, .sqlite, or .sqlite3 (or be ":memory:") and stay relative without ..']
# e9-e11: sqlite's own wording for authorizer denials (version-shaped),
# asserted by substring below; then close true/false (py) or 1/0 (zp),
# closed-handle error, persisted value.

def check_output(lines, close_words):
    assert lines[:len(expected_common)] == expected_common, list(zip(lines, expected_common))
    rest = lines[len(expected_common):]
    assert len(rest) == 7, lines
    assert "not authorized" in rest[0] or "authorization denied" in rest[0], rest
    assert "not authorized" in rest[1] or "authorization denied" in rest[1] or "no such function" in rest[1], repr(rest)
    assert "not authorized" in rest[2] or "authorization denied" in rest[2], rest
    assert rest[3:5] == close_words, rest
    assert rest[5] == "db_query failed: unknown or closed database handle", rest
    assert rest[6] == "persisted", rest

with tempfile.TemporaryDirectory() as td:
    td = pathlib.Path(td)
    # Python reference C backend
    c_backend.emit_c_from_bytecode(
        {"kind": "zepa.bytecode", "schema_version": 1, "instructions": prog},
        str(td / "py.c"))
    assert "ZEPA_DB_SQLITE_LINK" in (td / "py.c").read_text()
    assert c_backend._c_needs_sqlite(str(td / "py.c"))
    c_backend.compile_c(str(td / "py.c"), str(td / "py"))
    (td / "pyrun").mkdir(); out = subprocess.run([str(td / "py")], capture_output=True, text=True, cwd=td / "pyrun")
    assert out.returncode == 0, (out.stdout, out.stderr)
    check_output(out.stdout.splitlines(), ["true", "false"])
    # non-db program: no sqlite marker, no link dependency
    c_backend.emit_c_from_bytecode(
        {"kind": "zepa.bytecode", "schema_version": 1, "instructions": [
            {"op": "const", "value": 1}, {"op": "print"}, {"op": "halt"}]},
        str(td / "plain.c"))
    assert "ZEPA_DB_SQLITE_LINK" not in (td / "plain.c").read_text()
    assert not c_backend._c_needs_sqlite(str(td / "plain.c"))
    # Zepa-owned C backend via the seed binary
    artifact = pathlib.Path(".zepa-parity38-artifact.json")
    runner = pathlib.Path(".zepa-parity38-runner.zp")
    artifact.write_text(json.dumps(
        {"kind": "zepa.bytecode", "schema_version": 1, "instructions": prog}))
    runner.write_text(
        'import "bootstrap/b4/c_backend.zp"\n'
        'let artifact = from_json(read_text(".zepa-parity38-artifact.json"))\n'
        'let generated = c_backend_emit(artifact["instructions"])\n'
        'say "STATUS:" + generated["status"]\n'
        'for line in generated["lines"]:\n    say line\n')
    try:
        r = subprocess.run([seed, str(runner)], capture_output=True, text=True)
    finally:
        artifact.unlink(missing_ok=True); runner.unlink(missing_ok=True)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert lines and not lines[0].endswith("rejected"), lines[:1]
    (td / "zp.c").write_text("\n".join(lines[1:]) + "\n")
    assert "ZEPA_DB_SQLITE_LINK" in (td / "zp.c").read_text()
    c_backend.compile_c(str(td / "zp.c"), str(td / "zp"))
    (td / "zprun").mkdir(); out = subprocess.run([str(td / "zp")], capture_output=True, text=True, cwd=td / "zprun")
    assert out.returncode == 0, (out.stdout, out.stderr)
    check_output(out.stdout.splitlines(), ["1", "0"])

# --- seed VM: same db_* surface through the host dispatch ---
# Bytecode-level (not source): seed source lowering currently
# mis-splits call arguments on commas/parentheses inside string
# literals (reproduced: len("a, b") -> unknown_local, CREATE TABLE
# SQL -> unknown_local:title TEXT) -- declared residual; the C
# backends above cover comma/paren-bearing SQL from bytecode, and
# this section proves the seed VM db_* dispatch itself.
runner = pathlib.Path(".zepa-parity38-seed.zp")
runner.write_text('''
import "bootstrap/b3/vm.zp"
let instructions = [
    {"op": "const", "value": ":memory:"},
    {"op": "call", "name": "db_open", "argc": 1},
    {"op": "store", "name": "db"},
    {"op": "load", "name": "db"},
    {"op": "const", "value": "CREATE TABLE tasks (id INTEGER PRIMARY KEY, title TEXT, done INTEGER)"},
    {"op": "make_list", "count": 0},
    {"op": "call", "name": "db_exec", "argc": 3},
    {"op": "store", "name": "created"},
    {"op": "load", "name": "created"},
    {"op": "const", "value": "changes"},
    {"op": "call", "name": "map_get", "argc": 2},
    {"op": "print"},
    {"op": "load", "name": "db"},
    {"op": "const", "value": "INSERT INTO tasks (title, done) VALUES (?, ?)"},
    {"op": "const", "value": "learn zepa"},
    {"op": "const", "value": false},
    {"op": "make_list", "count": 2},
    {"op": "call", "name": "db_exec", "argc": 3},
    {"op": "store", "name": "ins"},
    {"op": "load", "name": "ins"},
    {"op": "const", "value": "last_insert_id"},
    {"op": "call", "name": "map_get", "argc": 2},
    {"op": "print"},
    {"op": "load", "name": "db"},
    {"op": "const", "value": "SELECT title, done FROM tasks"},
    {"op": "make_list", "count": 0},
    {"op": "call", "name": "db_query", "argc": 3},
    {"op": "store", "name": "rows"},
    {"op": "load", "name": "rows"},
    {"op": "call", "name": "len", "argc": 1},
    {"op": "print"},
    {"op": "load", "name": "rows"},
    {"op": "const", "value": 0},
    {"op": "index"},
    {"op": "const", "value": "title"},
    {"op": "call", "name": "map_get", "argc": 2},
    {"op": "print"},
    {"op": "load", "name": "db"},
    {"op": "call", "name": "db_close", "argc": 1},
    {"op": "print"},
    {"op": "load", "name": "db"},
    {"op": "call", "name": "db_close", "argc": 1},
    {"op": "print"},
    {"op": "halt"}
]
let state = vm_run(instructions)
say state["error"]
for item in state["output"]:
    say item
''')
try:
    r = subprocess.run([seed, str(runner)], capture_output=True, text=True)
finally:
    runner.unlink(missing_ok=True)
assert r.returncode == 0, r.stderr + r.stdout
lines = [l.strip() for l in r.stdout.splitlines() if l.strip()]
assert lines == ["none", "0", "1", "1", "learn zepa",
                 "true", "false"], lines
print("seed/C parity gate 38 passed")
PY
printf 'B4 seed/C parity gate 38 passed: db_* sqlite linkage in both C backends, catchable errors, seed VM parity\n'
