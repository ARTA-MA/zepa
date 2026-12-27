# Parser fuzz corpus

Release line: v2.13.0

## 1. Contract
For any source bytes, `zepa check --json <project>` terminates
promptly, never panics, crashes, or hangs, and answers with JSON whose
`ok` agrees with the exit code (0 = `ok:true`, 1 = `ok:false` with a
non-empty message). Malformed input is a diagnostic, never a crash.

## 2. Corpus tiers
Accept pins (tricky valid), reject pins (malformed), deterministic
seeded mutations of valid programs (seed 20261220, 120 cases), and
stress shapes (deep nesting, long chains, huge literals, NUL and
invalid-UTF-8 bytes). Mutation and stress outcomes are unpinned; only
the contract above is asserted, plus byte-identical repeat output on
sampled mutations.

## 3. Running
`scripts/bootstrap/verify_parser_fuzz.sh` with `ZEPA_BIN` set.

The libFuzzer targets under `native/fuzz/` (`parser_fuzz`, `json_fuzz`,
`lockfile_fuzz`, `registry_fuzz`, `stdlib_fuzz`) are **not** run by CI:
they need nightly Rust + `cargo-fuzz`, which the pinned 1.89 CI toolchain
does not provide. Seed inputs live in `native/fuzz/corpus/<target>/` (contract-checked by
`scripts/test_fuzz_seed_corpus.sh`: >=2 non-empty seeds per target).
`stdlib_fuzz` forces `ZEPA_UNTRUSTED=1` before executing fuzz input.
Until a nightly fuzz job exists, the deterministic corpus above is the
gate; do not claim continuous fuzzing.
`ZEPA_FUZZ_MUTATIONS`, `ZEPA_FUZZ_TIMEOUT`, `ZEPA_FUZZ_SEED` override
defaults for local exploration; CI uses the defaults. Checking never
executes mutated code.

## 4. Failures
A failure prints the tier, case name (mutation seed and index), the
contract violation, and an escaped source excerpt — enough to
reproduce exactly. Fix the parser or deliberately re-pin with
justification; never weaken the gate silently.
