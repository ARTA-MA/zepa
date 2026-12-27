#!/usr/bin/env bash
# Owned LSP core + registry search pure slices, plus the owned stdio
# loop end to end (framing, lifecycle, incremental didChange,
# yanked-aware search). Mirrors native/src/lsp.rs and registry.rs
# selection rules; Rust remains the shipped server/CLI.
set -euo pipefail
ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$ROOT_DIR"
ZEPA_BIN="${ZEPA_BIN:-}"
if [[ -z "$ZEPA_BIN" ]]; then
  for candidate in bin/zepa native/target/release/zepa native/target/debug/zepa; do
    if [[ -x "$candidate" ]]; then ZEPA_BIN="$candidate"; break; fi
  done
fi
run_zepa() {
  if [[ -n "$ZEPA_BIN" ]]; then
    "$ZEPA_BIN" "$@"
  else
    cargo run --quiet --release --locked --manifest-path native/Cargo.toml -- "$@"
  fi
}
runner=$(mktemp "$ROOT_DIR/.zepa-pkg-lsp-core.XXXXXX.zp")
server=$(mktemp "$ROOT_DIR/.zepa-pkg-lsp-server.XXXXXX.zp")
out=$(mktemp)
trap 'rm -f "$runner" "$server" "$out"' EXIT
cat >"$runner" <<'ZP'
import "bootstrap/b4/lsp_core.zp"
import "bootstrap/b3/registry_search.zp"
say utf8_byte_len("héllo")
say utf16_unit_len("héllo")
let frame = frame_encode({"id": 1, "jsonrpc": "2.0", "method": "initialize"})
say frame
let decoded = frame_decode(frame + frame)
say decoded["ok"]
say decoded["message"]["method"]
say len(decoded["rest"]) > 0
let partial = frame_decode(substring(frame, 0, 10))
say partial["error"]
let state = new_state()
let init = handle(state, {"id": 1, "method": "initialize", "params": {"capabilities": {"general": {"positionEncodings": ["utf-8", "utf-16"]}}}})
say init["response"]["result"]["positionEncoding"]
say init["response"]["result"]["capabilities"]["hoverProvider"]
let opened = handle(state, {"method": "textDocument/didOpen", "params": {"textDocument": {"text": "say 1", "uri": "file:///a.zp", "version": 1}}})
say opened["response"]["method"]
state = opened["state"]
say state["documents"]["file:///a.zp"]["text"]
let changed = handle(state, {"method": "textDocument/didChange", "params": {"contentChanges": [{"range": {"end": {"character": 5, "line": 0}, "start": {"character": 4, "line": 0}}, "text": "2"}], "textDocument": {"uri": "file:///a.zp", "version": 2}}})
state = changed["state"]
say state["documents"]["file:///a.zp"]["text"]
let stale = handle(state, {"method": "textDocument/didChange", "params": {"contentChanges": [{"text": "say 9"}], "textDocument": {"uri": "file:///a.zp", "version": 2}}})
say stale["response"]
say position_to_offset("a😀b", 0, 2, "utf-16")
say position_to_offset("a😀b", 0, 3, "utf-16")
say apply_content_changes("say 1", [{"rangeLength": 1, "text": "x"}], "utf-16")
let hover = handle(state, {"id": 2, "method": "textDocument/hover", "params": {}})
say hover["unimplemented"]
say hover["response"]["error"]["code"]
let unknown = handle(state, {"id": 3, "method": "bogus/method"})
say unknown["unimplemented"]
let shut = handle(state, {"id": 4, "method": "shutdown"})
say shut["response"]["result"]
state = shut["state"]
let after = handle(state, {"id": 5, "method": "initialize", "params": {}})
say after["response"]["error"]["code"]
say exit_code(state)
say accepts_document_version(2, 2)
say accepts_document_version(none, none)
let index = [{"checksum": "a", "dependencies": [], "description": "JSON helpers", "keywords": ["json"], "name": "json", "official": true, "source": "registry", "version": "0.1.0"}, {"checksum": "b", "dependencies": [], "name": "json", "source": "registry", "version": "0.2.0", "yanked": true}, {"checksum": "c", "dependencies": [], "description": "test runner", "name": "test", "official": true, "source": "registry", "version": "0.1.0"}]
say latest_package(index, "json")["version"]
say find_package(index, "json", "0.2.0")["error"]
say find_package(index, "nope", "1.0.0")["error"]
let hits = search_index(index, "json")
say len(hits)
say hits[0]["name"]
say len(search_index(index, ""))
say package_versions(index, "json")[0]["version"]
ZP
run_zepa "$(basename "$runner")" >"$out"
normalized="$(tr -d '\r' <"$out")"
expected='6
5
Content-Length: 46

{"id":1,"jsonrpc":"2.0","method":"initialize"}
true
initialize
true
incomplete
utf-8
true
textDocument/publishDiagnostics
say 1
say 2
none
-1
2
none
true
-32601
false
none
-32600
0
false
true
0.1.0
registry package is yanked: json 0.2.0
registry package not found: nope 1.0.0
1
json
2
0.2.0'
if [[ "$normalized" != "$expected" ]]; then
  echo "unexpected pkg/lsp owned-core output:" >&2
  printf '%s\n' "$normalized" >&2
  exit 1
fi
# Owned stdio loop: initialize + shutdown + exit over real pipes.
cat >"$server" <<'ZP'
import "bootstrap/b4/lsp_core.zp"
say serve_stdio()
ZP
python3 - "$(basename "$server")" "$ZEPA_BIN" <<'PY'
import json, subprocess, sys
server, zepa = sys.argv[1], sys.argv[2]
cmd = [zepa, server] if zepa else ["cargo", "run", "--quiet", "--release", "--locked",
                                     "--manifest-path", "native/Cargo.toml", "--", server]
def frame(obj):
    body = json.dumps(obj).encode()
    return b"Content-Length: %d\r\n\r\n" % len(body) + body
wire = b"".join([
    frame({"id": 1, "jsonrpc": "2.0", "method": "initialize", "params": {}}),
    frame({"id": 2, "jsonrpc": "2.0", "method": "shutdown"}),
    frame({"jsonrpc": "2.0", "method": "exit"}),
])
proc = subprocess.run(cmd, input=wire, capture_output=True, timeout=120)
out = proc.stdout
assert proc.returncode == 0, (proc.returncode, proc.stderr)
assert b'"positionEncoding":"utf-16"' in out, out
assert b'"id":2' in out and b'"result":null' in out, out
assert out.rstrip().endswith(b"0"), out  # serve_stdio() exit code via say
print("owned stdio loop ok")
PY
printf 'pkg/lsp owned-core gate passed: framing, lifecycle, incremental sync, yanked-aware search, stdio loop\n'
