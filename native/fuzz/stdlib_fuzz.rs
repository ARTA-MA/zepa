#![no_main]
use libfuzzer_sys::fuzz_target;
use std::sync::Once;
use zepa_native::{execute_ast_program_with_context, parse_program, ExecutionContext};

static RESTRICT: Once = Once::new();

fuzz_target!(|data: &[u8]| {
    // Fuzz input is untrusted code: deny fs/env/process/network builtins
    // before any execution, otherwise a corpus entry could touch the host.
    RESTRICT.call_once(|| std::env::set_var("ZEPA_UNTRUSTED", "1"));
    if let Ok(source) = std::str::from_utf8(data) {
        if let Ok(program) = parse_program(source) {
            let mut context = ExecutionContext::new();
            let _ = execute_ast_program_with_context(&program, &mut context);
        }
    }
});
