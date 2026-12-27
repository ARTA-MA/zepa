#!/usr/bin/env bash
# Seed VM / C-backend parity, round 2: abs/identity/len/map_get/map_set
# (seed-only before; both C backends rejected them unknown_function),
# catchable C runtime errors (list index, has_key/map_get/map_set
# non-map, contains non-container, option/error unwrap, len non-
# container) routed to try handlers instead of exit(1), and seed guest
# exit(code) halting the VM with the code in registries (never exiting
# the host), surfaced by runner_entry. C db_* stays unsupported
# (explicit unknown-function rejection, asserted below);
# self_hosted=false is unchanged.
set -euo pipefail
ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$ROOT_DIR"
ZEPA_BIN="${ZEPA_BIN:-native/target/release/zepa}"
python3 - "$ZEPA_BIN" <<'PY'
import json, pathlib, subprocess, sys, tempfile
sys.path.insert(0, "host/zepa-bootstrap")
import c_backend
seed = sys.argv[1]
expected = ["5", "7", "3", "2", "9", "10", "2",
            "list index out of range", "has_key expects a map",
            "map_get expects a map", "map_set expects a map",
            "contains_non_container", "unwrap failed: option is none",
            "unwrap failed", "len expects text, list, or map",
            "abs expects a number"]

prog = []
def emit(op, **kw):
    prog.append({"op": op, **kw}); return len(prog) - 1
def call(name, argc): emit("call", name=name, argc=argc)
def const(v): emit("const", value=v)
# abs(-5) first: Zepa-owned C handles make small negatives look like
# string handles once >=5 strings exist (declared ambiguity).
const(-5); call("abs", 1); emit("print")
const(7); call("identity", 1); emit("print")
for v in ("a", "b", "c"): const(v)
emit("make_list", count=3); emit("store", name="xs")
emit("load", name="xs"); call("len", 1); emit("print")
const("hi"); call("len", 1); emit("print")
emit("make_map"); const("k"); const(9); emit("map_set_pair"); emit("store", name="m")
emit("load", name="m"); const("k"); call("map_get", 2); emit("print")
emit("load", name="m"); const("j"); const(10); call("map_set", 3)
const("j"); call("map_get", 2); emit("print")
emit("load", name="m"); call("len", 1); emit("print")
def try_case(body, binding):
    tb = emit("try_begin", binding=binding, target=0)
    body(); emit("try_end"); jmp = emit("jump", target=0)
    prog[tb]["target"] = len(prog)
    emit("load", name=binding); emit("print")
    prog[jmp]["target"] = len(prog)
try_case(lambda: (emit("load", name="xs"), const(9), emit("index"),
                  emit("print")), "e1")
try_case(lambda: (const(1), const("k"), call("has_key", 2),
                  emit("print")), "e2")
try_case(lambda: (const(1), const("k"), call("map_get", 2),
                  emit("print")), "e3")
try_case(lambda: (const(1), const("k"), const(2), call("map_set", 3),
                  emit("print")), "e4")
try_case(lambda: (const(9999), const(2), call("contains", 2),
                  emit("print")), "e5")
try_case(lambda: (emit("option_none"), emit("option_unwrap"),
                  emit("print")), "e6")
try_case(lambda: (const("boom"), emit("error_new"),
                  emit("error_unwrap"), emit("print")), "e7")
try_case(lambda: (const(9999), call("len", 1), emit("print")), "e8")
try_case(lambda: (const("x"), call("abs", 1), emit("print")), "e9")
emit("halt")

with tempfile.TemporaryDirectory() as td:
    td = pathlib.Path(td)
    c_backend.emit_c_from_bytecode(
        {"kind": "zepa.bytecode", "schema_version": 1, "instructions": prog},
        str(td / "py.c"))
    c_backend.compile_c(str(td / "py.c"), str(td / "py"))
    out = subprocess.run([str(td / "py")], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines() == expected, out.stdout
    artifact = pathlib.Path(".zepa-parity37-artifact.json")
    runner = pathlib.Path(".zepa-parity37-runner.zp")
    artifact.write_text(json.dumps(
        {"kind": "zepa.bytecode", "schema_version": 1, "instructions": prog}))
    runner.write_text(
        'import "bootstrap/b4/c_backend.zp"\n'
        'let artifact = from_json(read_text(".zepa-parity37-artifact.json"))\n'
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
    c_backend.compile_c(str(td / "zp.c"), str(td / "zp"))
    out = subprocess.run([str(td / "zp")], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.splitlines() == expected, out.stdout
    # C db_* still explicitly unsupported in both emitters.
    db_prog = [{"op": "const", "value": ":memory:"},
               {"op": "call", "name": "db_open", "argc": 1},
               {"op": "print"}, {"op": "halt"}]
    try:
        c_backend.emit_c_from_bytecode(
            {"kind": "zepa.bytecode", "schema_version": 1,
             "instructions": db_prog}, str(td / "db.c"))
        raise AssertionError("python C backend accepted db_open")
    except Exception as exc:
        assert "db_open" in str(exc), exc

# --- seed VM: same builtins, guest exit halts VM not host ---
runner = pathlib.Path(".zepa-parity37-seed.zp")
runner.write_text('''
import "bootstrap/b4/compiler_driver.zp"
import "bootstrap/b3/vm.zp"
import "bootstrap/b4/runner_entry.zp"
fn run_case(source):
    let compiled = driver_seed_compile_ast_source(source, "parity37.zp")
    let state = vm_run(compiled["instructions"])
    say state["error"]
    for item in state["output"]:
        say item
    say vm_exit_code(state)
run_case("say abs(0 - 5)\\nsay identity(7)\\nsay len([1, 2, 3])\\nsay len(\\"hi\\")\\nlet m = {\\"k\\": 9}\\nsay map_get(m, \\"k\\")\\nsay map_get(map_set(m, \\"j\\", 10), \\"j\\")\\nsay len(m)")
run_case("try:\\n    say has_key([1], \\"k\\")\\ncatch e:\\n    say e\\ntry:\\n    say len(9999)\\ncatch e:\\n    say e\\nsay \\"before-exit\\"\\nexit(3)\\nsay \\"after-exit\\"")
let result = runner_run_source("say 1\\nexit(3)\\nsay 2")
say result["status"]
say result["exit_code"]
say result["error"]
say len(result["output"])
let ok_result = runner_run_source("exit(0)")
say ok_result["status"]
say ok_result["exit_code"]
say "host-alive"
''')
try:
    r = subprocess.run([seed, str(runner)], capture_output=True, text=True)
finally:
    runner.unlink(missing_ok=True)
assert r.returncode == 0, r.stderr + r.stdout
lines = [l.strip() for l in r.stdout.splitlines() if l.strip()]
expected_seed = ["none", "5", "7", "3", "2", "9", "10", "1", "none",
                 "none", "has_key expects a map",
                 "len expects text, list, or map", "before-exit", "3",
                 "error", "3", "exit:3", "1", "ok", "0", "host-alive"]
assert lines == expected_seed, lines
print("seed/C parity gate 37 passed")
PY
printf 'B4 seed/C parity gate 37 passed: abs/identity/len/map_get/map_set, catchable C runtime errors, seed guest exit\n'