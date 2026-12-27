#!/usr/bin/env bash
# Self-host roadmap M5: seed self-build gate (PREPARED, NOT PASSING).
#
# The real self-hosting test is: the seed binary compiles the seed
# program (bootstrap/b4/seed_main.zp import chain) to C, invokes a C
# compiler, and the resulting binary passes the same seed CLI gates
# (verify_b4_seed_cli_m2_m4.sh + B4 evidence) with no Python and no
# Rust in the loop. That is not achievable today, so this gate
# reports BLOCKED with the concrete missing pieces instead of
# faking a pass. self_hosted stays false until every step below is
# green on 3 platforms. Not CI-wired; exit 3 = blocked (distinct
# from 1 = regression) so a future wiring cannot silently pass.
#
# Missing pieces (verified against the mega-9 tree, 2026-12-27):
#  1. C emission in the seed chain: bootstrap/b4/c_backend.zp exists
#     (owned C emitter, manifest 56 builtins) but is NOT imported by
#     seed_main.zp; the seed binary is produced by Python
#     host/zepa-bootstrap/{compile,c_backend}.py. The seed cannot
#     emit C for any program, including itself.
#  2. Process execution primitive: no builtin to invoke `cc`
#     (no exec/spawn in seed VM or either C backend manifest).
#  3. Directory listing primitive: no list_dir in seed VM / C
#     backends (also blocks `zepa test <dir>` discovery, M4).
#  4. Guest assert() parity in C backends: assert landed in the
#     seed VM with M4; both C emitters still reject it
#     unknown_function (variable arity 1-2 needs spec work).
#  5. C db_* linkage (4 builtins) still absent in both C emitters.
#
# Landing sequence when 1-2 exist:
#  a. `zepa build <file.zp> [-o out]` in seed_dispatch: resolve
#     imports, seed_compile_program_checked, c_backend emit,
#     write_text .c, exec cc, propagate exit code.
#  b. This gate: seed1 = shipped seed; seed1 build seed_main.zp
#     -o seed2; seed2 --version/check/test smoke; seed2 build
#     seed_main.zp -o seed3; seed2/seed3 outputs byte-identical
#     on the M2-M4 gate corpus; then B4 full-evidence rerun.
#  c. Only then flip bootstrap/contracts/VERSIONS.toml
#     self_hosted and CURRENT_STATUS, with 3-platform evidence.
set -uo pipefail
ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$ROOT_DIR"

blocked=0
check_missing() {
    # $1 label, $2 grep pattern, $3 file(s)
    if grep -Fq "$2" $3; then
        echo "READY:   $1"
    else
        echo "BLOCKED: $1"
        blocked=1
    fi
}

echo "M5 seed self-build gate (prepared; honest status below)"
grep -Fq 'self_hosted = false' bootstrap/contracts/VERSIONS.toml \
    && echo "STATUS:  self_hosted=false (correct until this gate passes)" \
    || echo "STATUS:  self_hosted not false -- investigate before trusting any pass"
check_missing "c_backend.zp imported by seed chain" \
    'import "bootstrap/b4/c_backend.zp"' bootstrap/b4/seed_main.zp
check_missing "seed build command in dispatch" \
    'command == "build"' bootstrap/b4/seed_entry.zp
check_missing "process exec builtin in seed VM" \
    'name == "exec"' bootstrap/b3/vm.zp
check_missing "list_dir builtin in seed VM" \
    'name == "list_dir"' bootstrap/b3/vm.zp
check_missing "assert in owned C manifest" \
    '"assert"' bootstrap/b4/c_backend.zp

if [ "$blocked" -ne 0 ]; then
    echo "RESULT: BLOCKED (exit 3) -- seed cannot rebuild itself yet; see header for landing sequence"
    exit 3
fi
echo "RESULT: prerequisites present -- implement steps a-c in the header, then make this gate execute them"
exit 3
