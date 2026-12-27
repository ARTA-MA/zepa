#!/usr/bin/env bash
# Contract for the libFuzzer seed corpus. The targets themselves need
# nightly + cargo-fuzz and are NOT run by CI (see docs/PARSER_FUZZ_EN.md);
# this gate only guarantees the corpus/targets cannot silently rot:
# every [[fuzz]] target has >=2 non-empty seeds, the stdlib target still
# forces untrusted mode, and no seed is oversized.
set -euo pipefail
ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
fail() { printf 'fuzz seed corpus: %s\n' "$1" >&2; exit 1; }
targets=$(awk '/^\[\[fuzz\]\]/{f=1;next} f&&/^name = /{gsub(/[" ]/,"",$3);print $3;f=0}' "$ROOT_DIR/native/Cargo.toml")
[[ -n "$targets" ]] || fail 'no [[fuzz]] targets found in native/Cargo.toml'
for target in $targets; do
  [[ -f "$ROOT_DIR/native/fuzz/$target.rs" ]] || fail "missing target source native/fuzz/$target.rs"
  dir="$ROOT_DIR/native/fuzz/corpus/$target"
  [[ -d "$dir" ]] || fail "missing corpus dir for $target"
  count=$(find "$dir" -type f | wc -l)
  [[ "$count" -ge 2 ]] || fail "$target has $count seed(s), need >= 2"
  while IFS= read -r seed; do
    [[ -s "$seed" ]] || fail "empty seed: $seed"
    size=$(wc -c <"$seed")
    [[ "$size" -le 65536 ]] || fail "oversized seed ($size bytes): $seed"
  done < <(find "$dir" -type f)
done
grep -q 'ZEPA_UNTRUSTED' "$ROOT_DIR/native/fuzz/stdlib_fuzz.rs" \
  || fail 'stdlib_fuzz no longer forces ZEPA_UNTRUSTED=1'
grep -q 'seed-hostile' <(ls "$ROOT_DIR/native/fuzz/corpus/stdlib_fuzz") \
  || fail 'stdlib_fuzz hostile seed missing'
printf 'fuzz seed corpus contract passed (%s targets)\n' "$(printf '%s\n' "$targets" | wc -l)"
