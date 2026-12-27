#!/usr/bin/env bash
# Await/async + explicit generic call parity (mega-10 frontend):
# - Owned parser (bootstrap/b1/parser.zp) sliced the function name
#   at offset 3 unconditionally, so `async fn main():` produced
#   name "nc fn main" with is_async=false, and `await future`
#   fell through to a name node. Rust and the Python host already
#   agreed on {"kind":"await"} + is_async=true.
# - Rust reference parsed `identity<number>(42)` as comparisons
#   while the owned parser/typechecker already carried type_args.
# All surfaces must now agree.
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"
ZEPA_BIN="${ZEPA_BIN_OVERRIDE:-${ZAP_BIN_OVERRIDE:-${ZEPA_BIN:-${ZAP_BIN:-native/target/release/zepa}}}}"
if [[ ! -x "$ZEPA_BIN" ]]; then
  if [[ -x native/target/debug/zepa ]]; then
    ZEPA_BIN=native/target/debug/zepa
  else
    printf 'await/generic parity gate: no zepa binary (build native first)\n' >&2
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

AWAIT = (
    "async fn main():\n"
    "    let future = 1\n"
    "    let value = await future\n"
)
GENERIC = (
    "fn identity<T>(value: T) -> T:\n"
    "    return value\n"
    "say identity<number>(42)\n"
)

result = run_zepa(["run"], GENERIC)
check(
    "rust run explicit generic call",
    result.returncode == 0 and result.stdout == "42\n",
    result.stdout + result.stderr,
)
result = run_zepa(["check", "--json"], AWAIT)
check("rust check accepts async/await", result.returncode == 0, result.stdout + result.stderr)
# Comparison shape without call parens stays a comparison.
result = run_zepa(["run"], "let left = 1\nlet right = 2\nsay left < right\n")
check(
    "rust comparison unchanged",
    result.returncode == 0 and result.stdout == "true\n",
    result.stdout + result.stderr,
)

# Owned parser AST shape via the reference runner.
runner = (
    'import "bootstrap/b1/parser.zp"\n'
    "say parse_general(%s, \"await.zp\")\n"
    "say parse_general(%s, \"generic.zp\")\n"
) % (json.dumps(AWAIT), json.dumps(GENERIC))
result = run_zepa(["run"], runner)
check(
    "owned async fn name/is_async",
    result.returncode == 0
    and '"name":"main"' in result.stdout
    and '"is_async":true' in result.stdout
    and "nc fn main" not in result.stdout,
    result.stdout[:300] + result.stderr,
)
check(
    "owned await node",
    '"kind":"await"' in result.stdout,
    result.stdout[:300] + result.stderr,
)
check(
    "owned explicit type_args",
    '"type_args":["number"]' in result.stdout,
    result.stdout[-300:] + result.stderr,
)

# Python host AST JSON agrees on await/async.
spec = importlib.util.spec_from_file_location(
    "parser_host", os.path.join(ROOT, "host/zepa-parser-host/parser.py")
)
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)
try:
    payload = host.parse_ast(AWAIT, "await.zp")
    text = payload if isinstance(payload, str) else json.dumps(payload)
except Exception as error:  # noqa: BLE001 - report as gate failure
    text = f"error: {error}"
check(
    "python host await/async",
    '"kind":"await"' in text and '"is_async":true' in text,
    text[:300],
)

if failures:
    print(f"await/generic parity gate: {failures} failure(s)")
    sys.exit(1)
print("await/generic parity gate passed: Rust/owned/Python agree")
PYEOF
