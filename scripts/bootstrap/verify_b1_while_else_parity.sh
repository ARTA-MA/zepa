#!/usr/bin/env bash
# While/else parity (LANG-021): owned parser (bootstrap/b1/parser.zp),
# seed lowering, and Python host always accepted `while ... else:`
# (else runs when the condition goes false, `break` jumps past it),
# but the Rust reference rejected it as unexpected 'else:'. All
# surfaces must now agree: Rust run/check, owned parse_general AST
# shape, Python host AST JSON, and the break-in-else diagnostic.
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"
ZEPA_BIN="${ZEPA_BIN_OVERRIDE:-${ZAP_BIN_OVERRIDE:-${ZEPA_BIN:-${ZAP_BIN:-native/target/release/zepa}}}}"
if [[ ! -x "$ZEPA_BIN" ]]; then
  if [[ -x native/target/debug/zepa ]]; then
    ZEPA_BIN=native/target/debug/zepa
  else
    printf 'while/else parity gate: no zepa binary (build native first)\n' >&2
    exit 1
  fi
fi
ZEPA_BIN="$ZEPA_BIN" python3 - <<'PYEOF'
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.getcwd()
BIN = os.environ["ZEPA_BIN"]
failures = 0

def check(name, ok, detail=""):
    global failures
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok:
        failures += 1

def run_zepa(args, source=None):
    path = None
    try:
        if source is not None:
            with tempfile.NamedTemporaryFile(
                "w", suffix=".zp", dir=ROOT, delete=False
            ) as handle:
                handle.write(source)
                path = handle.name
            args = args + [os.path.basename(path)]
        return subprocess.run([BIN] + args, cwd=ROOT, capture_output=True, text=True)
    finally:
        if path:
            os.unlink(path)

DONE = 'let count = 0\nwhile count < 3:\n    count = count + 1\nelse:\n    say "done"\nsay count\n'
BREAK = 'let count = 0\nwhile count < 3:\n    count = count + 1\n    break\nelse:\n    say "done"\nsay count\n'

result = run_zepa(["run"], DONE)
check("rust run else on condition-false", result.returncode == 0 and result.stdout == "done\n3\n", result.stdout + result.stderr)
result = run_zepa(["run"], BREAK)
check("rust run break skips else", result.returncode == 0 and result.stdout == "1\n", result.stdout + result.stderr)
result = run_zepa(["check", "--json"], DONE)
check("rust check accepts while/else", result.returncode == 0, result.stdout + result.stderr)
result = run_zepa(["check", "--json"], "while true:\n    break\nelse:\n    break\n")
check(
    "rust break-in-else diagnostic",
    result.returncode != 0 and "break is not allowed outside a loop" in result.stdout,
    result.stdout + result.stderr,
)
result = run_zepa(["check", "--json"], "while true:\n    break\nelse:\nsay \"x\"\n")
check(
    "rust else requires indented block",
    result.returncode != 0 and "else requires an indented block" in result.stdout,
    result.stdout + result.stderr,
)

# Owned parser AST shape.
BAD_ELSE = 'let count = 0\nwhile count < 3:\n    count = count + 1\nelse:\n    let label: number = "done"\n'
runner = (
    'import "bootstrap/b1/parser.zp"\n'
    'import "bootstrap/b2/typecheck_engine.zp"\n'
    "say parse_general(%s, \"we.zp\")\n"
    "let good = from_json(parse_general(%s, \"we.zp\"))\n"
    'say b2c_check_program(good["ast"], "we.zp")["ok"]\n'
    "let bad = from_json(parse_general(%s, \"we.zp\"))\n"
    'say b2c_check_program(bad["ast"], "we.zp")["ok"]\n'
) % (json.dumps(DONE), json.dumps(DONE), json.dumps(BAD_ELSE))
result = run_zepa(["run"], runner)
lines = result.stdout.strip().split("\n")
check(
    "owned parse_general else_branch",
    result.returncode == 0 and '"else_branch"' in result.stdout and '"done"' in result.stdout,
    result.stdout[:200] + result.stderr,
)
check(
    "owned typecheck engine checks else body",
    len(lines) >= 3 and lines[-2] == "true" and lines[-1] == "false",
    result.stdout[-200:] + result.stderr,
)

# Python host AST JSON must not drop else_branch.
spec = importlib.util.spec_from_file_location(
    "parser_host", os.path.join(ROOT, "host/zepa-parser-host/parser.py")
)
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)
try:
    payload = host.parse_ast(DONE, "we.zp")
    text = payload if isinstance(payload, str) else json.dumps(payload)
except Exception as error:  # noqa: BLE001 - report as gate failure
    text = f"error: {error}"
check("python host else_branch", '"else_branch"' in text and '"done"' in text, text[:200])

if failures:
    print(f"while/else parity gate: {failures} failure(s)")
    sys.exit(1)
print("while/else parity gate passed: Rust/owned/Python agree (else on condition-false, break skips else)")
PYEOF
