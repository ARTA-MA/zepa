//! `zepa new <name> --template <template>` — bundled-template scaffolding.
//!
//! Host-only (filesystem). Templates are embedded with `include_str!` from
//! `native/templates/<template>/`, copied from Zepa Studio
//! (ZepaLang-Dev/zepa-studio `templates/`). Behaviour contract:
//! docs/ZEPA_NEW_SPEC.md in Zepa Studio — slug names, overwrite refusal,
//! exit codes 0/1/2, stable error codes, one JSON document in `--json` mode.
//!
//! Compatibility: bare `zepa new <dir>` keeps its legacy meaning (complete
//! Web project, see `cli::create_web_project`). Template mode is entered
//! only when a new-style flag is present (`--template`, `--path`, `--list`,
//! `--json`, `--help`); in template mode the default template is `hello`.

use std::fs;
use std::path::{Path, PathBuf};

#[derive(Debug)]
pub struct Template {
    pub name: &'static str,
    pub description: &'static str,
    pub files: &'static [(&'static str, &'static str)],
}

macro_rules! template_files {
    ($name:literal) => {
        &[
            (
                "README.md",
                include_str!(concat!("../templates/", $name, "/README.md")),
            ),
            (
                "src/main.zp",
                include_str!(concat!("../templates/", $name, "/src/main.zp")),
            ),
            (
                "tests/main_test.zp",
                include_str!(concat!("../templates/", $name, "/tests/main_test.zp")),
            ),
            (
                "zepa.toml",
                include_str!(concat!("../templates/", $name, "/zepa.toml")),
            ),
        ]
    };
}

pub const TEMPLATES: &[Template] = &[
    Template {
        name: "hello",
        description: "Minimal hello-world program",
        files: template_files!("hello"),
    },
    Template {
        name: "cli",
        description: "Deterministic command-line task list",
        files: template_files!("cli"),
    },
    Template {
        name: "api",
        description: "JSON API route handler (host adapter required to serve)",
        files: template_files!("api"),
    },
    Template {
        name: "library",
        description: "Reusable functions with a demo",
        files: template_files!("library"),
    },
];

pub const MAX_NAME_LENGTH: usize = 64;

#[derive(Debug)]
pub struct ScaffoldError {
    pub code: &'static str,
    pub message: String,
    /// 1 = refused/failed, 2 = usage error.
    pub exit_code: i32,
}

impl ScaffoldError {
    fn refused(code: &'static str, message: String) -> Self {
        ScaffoldError {
            code,
            message,
            exit_code: 1,
        }
    }
    fn usage(message: String) -> Self {
        ScaffoldError {
            code: "USAGE",
            message,
            exit_code: 2,
        }
    }
}

/// Slug rule shared with Studio's tools/zepa-new.mjs:
/// `^[a-z0-9]+(?:-[a-z0-9]+)*$`, 1..=64 chars. Single-letter and
/// all-digit names are allowed.
pub fn validate_name(name: &str) -> Result<(), ScaffoldError> {
    let valid = !name.is_empty()
        && name.len() <= MAX_NAME_LENGTH
        && name.split('-').all(|part| {
            !part.is_empty()
                && part
                    .bytes()
                    .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit())
        });
    if valid {
        Ok(())
    } else {
        Err(ScaffoldError::refused(
            "INVALID_NAME",
            format!(
                "Invalid project name \"{name}\". Names are lowercase slugs: letters, digits and single hyphens, 1-{MAX_NAME_LENGTH} characters (for example \"my-app\")."
            ),
        ))
    }
}

pub fn find_template(name: &str) -> Result<&'static Template, ScaffoldError> {
    if name.starts_with("registry:") {
        // Registry templates are resolved by `scaffold_registry`, not
        // the bundled table; reaching here means a caller bypassed it.
        return Err(ScaffoldError::refused(
            "UNKNOWN_TEMPLATE",
            format!(
                "Registry template \"{name}\" must be scaffolded through the registry path. Bundled templates: {}.",
                template_names()
            ),
        ));
    }
    TEMPLATES.iter().find(|t| t.name == name).ok_or_else(|| {
        ScaffoldError::refused(
            "UNKNOWN_TEMPLATE",
            format!(
                "Unknown template \"{name}\". Available templates: {}.",
                template_names()
            ),
        )
    })
}

fn template_names() -> String {
    TEMPLATES
        .iter()
        .map(|t| t.name)
        .collect::<Vec<_>>()
        .join(", ")
}

#[derive(Debug, PartialEq)]
pub enum NewAction {
    Help,
    List {
        json: bool,
    },
    Create {
        name: String,
        template: String,
        path: Option<PathBuf>,
        registry: Option<String>,
        json: bool,
    },
}

/// True when args after `new` use template mode (vs legacy bare `<dir>`).
pub fn is_template_mode(args: &[String]) -> bool {
    // Any flag-like argument enters template mode, so an unknown flag is a
    // usage error instead of a legacy directory literally named "--bogus".
    // `zepa new registry:<package>` is template shorthand too.
    args.iter()
        .any(|a| a.starts_with('-') || a.starts_with("registry:"))
}

/// Parse `registry:<package>[@<version>]` template specs. The package
/// name uses the registry identity charset; the version, when present,
/// is an exact version (no ranges: a template must be reproducible).
pub fn parse_registry_template(spec: &str) -> Result<(String, Option<String>), ScaffoldError> {
    let rest = spec.strip_prefix("registry:").unwrap_or(spec);
    let (package, version) = match rest.split_once('@') {
        Some((package, version)) => (package, Some(version.to_string())),
        None => (rest, None),
    };
    let package_valid = !package.is_empty()
        && package.len() <= 64
        && package
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-' || b == b'_');
    let version_valid = version.as_ref().is_none_or(|version| {
        !version.is_empty()
            && version.len() <= 64
            && !version
                .chars()
                .any(|c| c.is_whitespace() || c.is_control() || c == '/' || c == '\\')
    });
    if !package_valid || !version_valid {
        return Err(ScaffoldError::refused(
            "INVALID_TEMPLATE",
            format!(
                "Invalid registry template \"{spec}\". Expected registry:<package> or registry:<package>@<version>."
            ),
        ));
    }
    Ok((package.to_string(), version))
}

/// Parse args after `zepa new` in template mode.
pub fn parse_new_args(args: &[String]) -> Result<NewAction, ScaffoldError> {
    let mut name: Option<String> = None;
    let mut template: Option<String> = None;
    let mut path: Option<PathBuf> = None;
    let mut registry: Option<String> = None;
    let mut json = false;
    let mut list = false;
    let mut i = 0;
    while i < args.len() {
        let arg = &args[i];
        let (flag, inline_value) = match arg.split_once('=') {
            Some((f, v)) if f.starts_with("--") => (f, Some(v.to_string())),
            _ => (arg.as_str(), None),
        };
        match flag {
            "--help" | "-h" => return Ok(NewAction::Help),
            "--list" => list = true,
            "--json" => json = true,
            "--template" | "--path" | "--registry" => {
                let value = match inline_value {
                    Some(v) if !v.is_empty() => v,
                    _ => {
                        i += 1;
                        args.get(i).cloned().ok_or_else(|| {
                            ScaffoldError::usage(format!("{flag} requires a value"))
                        })?
                    }
                };
                if flag == "--template" {
                    template = Some(value);
                } else if flag == "--registry" {
                    registry = Some(value);
                } else {
                    path = Some(PathBuf::from(value));
                }
            }
            value if value.starts_with('-') => {
                return Err(ScaffoldError::usage(format!(
                    "unknown option for `zepa new`: {value}"
                )));
            }
            value => {
                if name.is_some() {
                    return Err(ScaffoldError::usage(
                        "`zepa new` accepts exactly one project name".into(),
                    ));
                }
                name = Some(value.to_string());
            }
        }
        i += 1;
    }
    if list {
        if name.is_some() || template.is_some() || path.is_some() || registry.is_some() {
            return Err(ScaffoldError::usage(
                "`zepa new --list` takes no name, template or path".into(),
            ));
        }
        return Ok(NewAction::List { json });
    }
    let name = name.ok_or_else(|| {
        ScaffoldError::usage(
            "usage: zepa new <name> [--template hello|cli|api|library|registry:<package>[@<version>]] [--path <dir>] [--registry <url>] [--json]"
                .into(),
        )
    })?;
    // Shorthand: `zepa new registry:<package>[@<version>]` scaffolds
    // that template into a directory named after the package.
    let (name, template) = if template.is_none() && name.starts_with("registry:") {
        let (package, _) = parse_registry_template(&name)?;
        (package, name)
    } else {
        (name, template.unwrap_or_else(|| "hello".to_string()))
    };
    if registry.is_some() && !template.starts_with("registry:") {
        return Err(ScaffoldError::usage(
            "--registry only applies to registry: templates".into(),
        ));
    }
    Ok(NewAction::Create {
        name,
        template,
        path,
        registry,
        json,
    })
}

#[derive(Debug)]
pub struct ScaffoldReport {
    pub name: String,
    pub template: &'static str,
    pub path: PathBuf,
    pub files: Vec<&'static str>,
}

/// Scaffold `template` into `target` (default `./<name>`), substituting
/// `{{name}}`. Refuses existing files and non-empty directories; an
/// existing empty directory is used. On I/O failure mid-write, files this
/// call created are removed best-effort.
pub fn scaffold(
    name: &str,
    template_name: &str,
    target: Option<&Path>,
) -> Result<ScaffoldReport, ScaffoldError> {
    validate_name(name)?;
    let template = find_template(template_name)?;
    let target = target
        .map(Path::to_path_buf)
        .unwrap_or_else(|| PathBuf::from(name));
    check_target(&target)?;
    fs::create_dir_all(&target).map_err(|e| io_error(&target, &e))?;
    let mut created: Vec<PathBuf> = Vec::new();
    let mut files = Vec::new();
    for (relative, content) in template.files {
        let dest = target.join(relative);
        let result = (|| -> Result<(), ScaffoldError> {
            if let Some(parent) = dest.parent() {
                fs::create_dir_all(parent).map_err(|e| io_error(parent, &e))?;
            }
            fs::write(&dest, content.replace("{{name}}", name)).map_err(|e| io_error(&dest, &e))
        })();
        if let Err(error) = result {
            for path in &created {
                let _ = fs::remove_file(path);
            }
            return Err(error);
        }
        created.push(dest);
        files.push(*relative);
    }
    Ok(ScaffoldReport {
        name: name.to_string(),
        template: template.name,
        path: target,
        files,
    })
}

/// Refuse file / non-empty-directory targets; an existing empty
/// directory is accepted. Shared by bundled and registry templates,
/// and checked before any network fetch.
fn check_target(target: &Path) -> Result<(), ScaffoldError> {
    if target.is_file() {
        return Err(ScaffoldError::refused(
            "TARGET_EXISTS",
            format!(
                "Target \"{}\" already exists and is a file. Refusing to overwrite it.",
                target.display()
            ),
        ));
    }
    if target.is_dir() {
        let mut entries = fs::read_dir(target).map_err(|e| io_error(target, &e))?;
        if entries.next().is_some() {
            return Err(ScaffoldError::refused(
                "TARGET_NOT_EMPTY",
                format!(
                    "Target directory \"{}\" already exists and is not empty. Refusing to overwrite existing files.",
                    target.display()
                ),
            ));
        }
    }
    Ok(())
}

#[derive(Debug)]
pub struct RegistryScaffoldReport {
    pub name: String,
    pub package: String,
    pub version: String,
    pub checksum: String,
    pub permissions: Vec<String>,
    pub path: PathBuf,
    pub files: Vec<String>,
}

/// Scaffold a registry template package: resolve the latest
/// non-yanked version (or the exact `@version`), fetch through the
/// trusted-origin + credential policy, verify the index checksum,
/// extract with the same ustar guards as dependency install, then
/// substitute `{{name}}` in text files. Template code is never
/// executed. Declared permissions are reported, not granted.
pub fn scaffold_registry(
    name: &str,
    spec: &str,
    registry: Option<&str>,
    target: Option<&Path>,
) -> Result<RegistryScaffoldReport, ScaffoldError> {
    validate_name(name)?;
    let (package_name, version) = parse_registry_template(spec)?;
    let target = target
        .map(Path::to_path_buf)
        .unwrap_or_else(|| PathBuf::from(name));
    check_target(&target)?;
    let refused = |message: String| ScaffoldError::refused("REGISTRY_TEMPLATE", message);
    let source = crate::registry::registry_index_source(registry);
    let index = crate::project::fetch_registry_index(&source).map_err(refused)?;
    let package = match &version {
        Some(version) => {
            crate::registry::find_package(&index, &package_name, version).map_err(refused)?
        }
        None => {
            crate::registry::latest_registry_package(&index, &package_name).ok_or_else(|| {
                refused(format!(
                "registry template not found: {package_name} (no non-yanked version in {source})"
            ))
            })?
        }
    };
    if package.source.starts_with("http://") || package.source.starts_with("https://") {
        crate::registry::load_effective_trusted_registry_policy()
            .and_then(|policy| policy.require_trusted(&package.source))
            .map_err(refused)?;
    }
    let credentials = crate::registry::load_registry_credentials().map_err(refused)?;
    // Stage beside the target so the final rename stays on one
    // filesystem; always clean the staging tree up.
    let parent = target
        .parent()
        .filter(|parent| !parent.as_os_str().is_empty())
        .map(Path::to_path_buf)
        .unwrap_or_else(|| PathBuf::from("."));
    fs::create_dir_all(&parent).map_err(|e| io_error(&parent, &e))?;
    // Unique per call: parallel scaffolds of the same package in
    // one process must not share (or delete) one staging tree.
    static STAGING_COUNTER: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    let staging = parent.join(format!(
        ".zepa-new-{}-{}-{}",
        std::process::id(),
        package.checksum.get(..8).unwrap_or("template"),
        STAGING_COUNTER.fetch_add(1, std::sync::atomic::Ordering::Relaxed)
    ));
    if staging.exists() {
        return Err(refused(format!(
            "staging directory already exists: {}",
            staging.display()
        )));
    }
    let result = (|| -> Result<RegistryScaffoldReport, ScaffoldError> {
        fs::create_dir_all(&staging).map_err(|e| io_error(&staging, &e))?;
        let cached = crate::registry::cache_package_source_with_credentials(
            &package.source,
            &staging.join("cache"),
            &package,
            &credentials,
        )
        .map_err(refused)?;
        let archive = fs::read(&cached).map_err(|e| io_error(&cached, &e))?;
        let installed = crate::project::extract_package_archive(
            &staging,
            &package.name,
            &package.version,
            &package.checksum,
            &archive,
        )
        .map_err(refused)?;
        let mut files = Vec::new();
        substitute_name(&installed, &installed, name, &mut files)?;
        files.sort();
        // Re-check: the target may have been filled while fetching.
        check_target(&target)?;
        if target.is_dir() {
            fs::remove_dir(&target).map_err(|e| io_error(&target, &e))?;
        }
        fs::rename(&installed, &target).map_err(|e| io_error(&target, &e))?;
        Ok(RegistryScaffoldReport {
            name: name.to_string(),
            package: package.name.clone(),
            version: package.version.clone(),
            checksum: package.checksum.clone(),
            permissions: package.permissions.clone(),
            path: target.clone(),
            files,
        })
    })();
    let _ = fs::remove_dir_all(&staging);
    result
}

fn substitute_name(
    root: &Path,
    dir: &Path,
    name: &str,
    files: &mut Vec<String>,
) -> Result<(), ScaffoldError> {
    let mut entries: Vec<PathBuf> = fs::read_dir(dir)
        .map_err(|e| io_error(dir, &e))?
        .map(|entry| entry.map(|entry| entry.path()))
        .collect::<Result<_, _>>()
        .map_err(|e| io_error(dir, &e))?;
    entries.sort();
    for entry in entries {
        if entry.is_dir() {
            substitute_name(root, &entry, name, files)?;
        } else {
            if let Ok(text) = fs::read_to_string(&entry) {
                if text.contains("{{name}}") {
                    fs::write(&entry, text.replace("{{name}}", name))
                        .map_err(|e| io_error(&entry, &e))?;
                }
            }
            let relative = entry
                .strip_prefix(root)
                .unwrap_or(&entry)
                .to_string_lossy()
                .replace('\\', "/");
            files.push(relative);
        }
    }
    Ok(())
}

fn io_error(path: &Path, error: &std::io::Error) -> ScaffoldError {
    ScaffoldError::refused(
        "IO_ERROR",
        format!("cannot write {}: {error}", path.display()),
    )
}

fn json_escape(value: &str) -> String {
    let mut out = String::with_capacity(value.len());
    for ch in value.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out
}

pub const NEW_HELP: &str = "\
Create a new Zepa project from a bundled or registry template.

Usage:
  zepa new <dir>                         Create a complete Zepa Web project (legacy)
  zepa new <name> [--template <t>] [--path <dir>] [--json]
                                         Scaffold a bundled template (default: hello)
  zepa new <name> --template registry:<package>[@<version>]
             [--registry <url>] [--path <dir>] [--json]
                                         Scaffold a registry template package
  zepa new registry:<package>[@<version>] [--registry <url>] [--json]
                                         Same, named after the package
  zepa new --list [--json]               List bundled templates
  zepa new --help                        Show this help

Templates: hello, cli, api, library, registry:<package>[@<version>]
Names are lowercase slugs (letters, digits, single hyphens, 1-64 chars).
Existing non-empty targets are never overwritten.";

/// Run template-mode `zepa new`; returns the process exit code.
pub fn run_new_command(args: &[String]) -> i32 {
    let json_requested = args.iter().any(|a| a == "--json");
    match parse_new_args(args) {
        Ok(NewAction::Help) => {
            println!("{NEW_HELP}");
            0
        }
        Ok(NewAction::List { json }) => {
            if json {
                let items: Vec<String> = TEMPLATES
                    .iter()
                    .map(|t| {
                        format!(
                            "{{\"name\":\"{}\",\"description\":\"{}\"}}",
                            t.name,
                            json_escape(t.description)
                        )
                    })
                    .collect();
                println!(
                    "{{\"ok\":true,\"schema\":\"zepa.new\",\"schema_version\":1,\"command\":\"new\",\"templates\":[{}]}}",
                    items.join(",")
                );
            } else {
                println!("Available templates:");
                for t in TEMPLATES {
                    println!("  {:<8} {}", t.name, t.description);
                }
            }
            0
        }
        Ok(NewAction::Create {
            name,
            template,
            path,
            registry,
            json,
        }) => {
            if template.starts_with("registry:") {
                return match scaffold_registry(
                    &name,
                    &template,
                    registry.as_deref(),
                    path.as_deref(),
                ) {
                    Ok(report) => {
                        let path_text = report.path.display().to_string();
                        if json {
                            let files: Vec<String> = report
                                .files
                                .iter()
                                .map(|f| format!("\"{}\"", json_escape(f)))
                                .collect();
                            let permissions: Vec<String> = report
                                .permissions
                                .iter()
                                .map(|p| format!("\"{}\"", json_escape(p)))
                                .collect();
                            println!(
                                "{{\"ok\":true,\"schema\":\"zepa.new\",\"schema_version\":1,\"command\":\"new\",\"template\":\"registry:{}\",\"template_package\":\"{} {}\",\"checksum\":\"{}\",\"permissions\":[{}],\"name\":\"{}\",\"path\":\"{}\",\"files\":[{}]}}",
                                json_escape(&report.package),
                                json_escape(&report.package),
                                json_escape(&report.version),
                                json_escape(&report.checksum),
                                permissions.join(","),
                                json_escape(&report.name),
                                json_escape(&path_text),
                                files.join(",")
                            );
                        } else {
                            println!(
                                "Created {} from registry template {} {}:",
                                report.name, report.package, report.version
                            );
                            for file in &report.files {
                                println!("  {file}");
                            }
                            if !report.permissions.is_empty() {
                                println!(
                                    "Template declares permissions: {} (not granted automatically)",
                                    report.permissions.join(", ")
                                );
                            }
                            println!("\nNext steps:\n  cd {path_text}");
                        }
                        0
                    }
                    Err(error) => report_error(&error, json),
                };
            }
            match scaffold(&name, &template, path.as_deref()) {
                Ok(report) => {
                    let path_text = report.path.display().to_string();
                    if json {
                        let files: Vec<String> =
                            report.files.iter().map(|f| format!("\"{f}\"")).collect();
                        println!(
                        "{{\"ok\":true,\"schema\":\"zepa.new\",\"schema_version\":1,\"command\":\"new\",\"template\":\"{}\",\"name\":\"{}\",\"path\":\"{}\",\"files\":[{}],\"next_steps\":[\"cd {}\",\"zepa run src/main.zp\",\"zepa run tests/main_test.zp\"]}}",
                        report.template,
                        json_escape(&report.name),
                        json_escape(&path_text),
                        files.join(","),
                        json_escape(&path_text)
                    );
                    } else {
                        println!(
                            "Created {} from the \"{}\" template:",
                            report.name, report.template
                        );
                        for file in &report.files {
                            println!("  {file}");
                        }
                        println!("\nNext steps:");
                        println!("  cd {path_text}");
                        println!("  zepa run src/main.zp");
                        println!("  zepa run tests/main_test.zp");
                    }
                    0
                }
                Err(error) => report_error(&error, json),
            }
        }
        Err(error) => report_error(&error, json_requested),
    }
}

fn report_error(error: &ScaffoldError, json: bool) -> i32 {
    if json {
        println!(
            "{{\"ok\":false,\"schema\":\"zepa.new\",\"schema_version\":1,\"command\":\"new\",\"error\":{{\"code\":\"{}\",\"message\":\"{}\"}}}}",
            error.code,
            json_escape(&error.message)
        );
    } else {
        eprintln!("Zepa new error: {}", error.message);
    }
    error.exit_code
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_dir(tag: &str) -> PathBuf {
        // Unique per call, not just per process+tag: parallel tests
        // sharing a tag (both registry-template tests) otherwise
        // remove_dir_all each other's tree mid-scaffold, which on
        // Windows surfaces as os error 3 (PATH_NOT_FOUND).
        use std::sync::atomic::{AtomicU64, Ordering};
        static COUNTER: AtomicU64 = AtomicU64::new(0);
        let dir = std::env::temp_dir().join(format!(
            "zepa-new-test-{}-{}-{}",
            std::process::id(),
            tag,
            COUNTER.fetch_add(1, Ordering::Relaxed)
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    #[test]
    fn slug_validation_matches_stopgap() {
        for ok in ["a", "123", "my-app", "app2", &"a".repeat(64)] {
            assert!(validate_name(ok).is_ok(), "{ok}");
        }
        for bad in [
            "",
            "My-App",
            "-app",
            "app-",
            "a--b",
            "my_app",
            "my app",
            &"a".repeat(65),
        ] {
            let err = validate_name(bad).unwrap_err();
            assert_eq!(err.code, "INVALID_NAME", "{bad}");
            assert_eq!(err.exit_code, 1);
        }
    }

    #[test]
    fn unknown_and_registry_templates_refused() {
        assert_eq!(find_template("nope").unwrap_err().code, "UNKNOWN_TEMPLATE");
        let err = find_template("registry:me-tpl").unwrap_err();
        assert_eq!(err.code, "UNKNOWN_TEMPLATE");
        assert!(err.message.contains("registry path"));
    }

    #[test]
    fn parse_defaults_and_flags() {
        let args: Vec<String> = ["my-app", "--json"].iter().map(|s| s.to_string()).collect();
        assert!(is_template_mode(&args));
        assert_eq!(
            parse_new_args(&args).unwrap(),
            NewAction::Create {
                name: "my-app".into(),
                template: "hello".into(),
                path: None,
                registry: None,
                json: true
            }
        );
        let args: Vec<String> = ["x", "--template=cli", "--path", "svc/x"]
            .iter()
            .map(|s| s.to_string())
            .collect();
        assert_eq!(
            parse_new_args(&args).unwrap(),
            NewAction::Create {
                name: "x".into(),
                template: "cli".into(),
                path: Some(PathBuf::from("svc/x")),
                registry: None,
                json: false
            }
        );
        assert!(!is_template_mode(&["some-dir".to_string()]));
        assert_eq!(
            parse_new_args(&["--template".into()])
                .unwrap_err()
                .exit_code,
            2
        );
        assert_eq!(
            parse_new_args(&["--bogus".into()]).unwrap_err().code,
            "USAGE"
        );
    }

    #[test]
    fn registry_template_specs_and_shorthand_parse() {
        assert_eq!(
            parse_registry_template("registry:my-tpl").unwrap(),
            ("my-tpl".to_string(), None)
        );
        assert_eq!(
            parse_registry_template("registry:my-tpl@1.2.0").unwrap(),
            ("my-tpl".to_string(), Some("1.2.0".to_string()))
        );
        for bad in [
            "registry:",
            "registry:Bad",
            "registry:a/b",
            "registry:a@",
            "registry:a@1 2",
        ] {
            assert!(parse_registry_template(bad).is_err(), "{bad}");
        }
        // Shorthand names the project after the package.
        let args: Vec<String> = ["registry:my-tpl@1.2.0", "--json"]
            .iter()
            .map(|s| s.to_string())
            .collect();
        assert!(is_template_mode(&args));
        assert_eq!(
            parse_new_args(&args).unwrap(),
            NewAction::Create {
                name: "my-tpl".into(),
                template: "registry:my-tpl@1.2.0".into(),
                path: None,
                registry: None,
                json: true
            }
        );
        // --registry without a registry template is a usage error.
        let args: Vec<String> = ["app", "--registry", "https://example.com/index.json"]
            .iter()
            .map(|s| s.to_string())
            .collect();
        assert_eq!(parse_new_args(&args).unwrap_err().exit_code, 2);
    }

    #[test]
    fn registry_template_scaffolds_from_local_index() {
        // Build a template .pkg with the deterministic packer, serve
        // it from a local index file, and scaffold end to end.
        let base = temp_dir("registry-template");
        let files = vec![
            (
                "zepa.toml".to_string(),
                b"[package]\nname = \"{{name}}\"\nversion = \"0.1.0\"\n".to_vec(),
            ),
            ("src/main.zp".to_string(), b"say \"{{name}}\"\n".to_vec()),
            ("LICENSE".to_string(), b"MIT\n".to_vec()),
        ];
        let archive = crate::project::build_pkg("my-tpl", "1.2.0", &files).unwrap();
        let checksum = crate::registry::sha256_hex(&archive);
        let archive_path = base.join("my-tpl-1.2.0.pkg");
        fs::write(&archive_path, &archive).unwrap();
        // serde_json escapes the path: a raw Windows path (C:\\Users\\...)
        // interpolated into JSON text is an invalid escape sequence.
        let index = serde_json::json!({
            "packages": [{
                "name": "my-tpl",
                "version": "1.2.0",
                "source": format!("file://{}", archive_path.display()),
                "checksum": checksum,
                "permissions": ["network"],
            }]
        })
        .to_string();
        let index_path = base.join("index.json");
        fs::write(&index_path, index).unwrap();
        let target = base.join("demo-app");
        let report = scaffold_registry(
            "demo-app",
            "registry:my-tpl",
            Some(index_path.to_str().unwrap()),
            Some(&target),
        )
        .unwrap();
        assert_eq!(report.version, "1.2.0");
        assert_eq!(report.permissions, vec!["network".to_string()]);
        assert!(report.files.contains(&"src/main.zp".to_string()));
        let manifest = fs::read_to_string(target.join("zepa.toml")).unwrap();
        assert!(manifest.contains("name = \"demo-app\""), "{manifest}");
        // Non-empty target is refused before fetching.
        let err = scaffold_registry(
            "demo-app",
            "registry:my-tpl",
            Some(index_path.to_str().unwrap()),
            Some(&target),
        )
        .unwrap_err();
        assert_eq!(err.code, "TARGET_NOT_EMPTY");
        // Unknown package and yanked-only package fail closed.
        let err = scaffold_registry(
            "other-app",
            "registry:nope",
            Some(index_path.to_str().unwrap()),
            Some(&base.join("other-app")),
        )
        .unwrap_err();
        assert_eq!(err.code, "REGISTRY_TEMPLATE");
        let _ = fs::remove_dir_all(&base);
    }

    #[test]
    fn scaffolds_every_template_with_substitution() {
        for template in TEMPLATES {
            let base = temp_dir(template.name);
            let target = base.join("demo-app");
            let report = scaffold("demo-app", template.name, Some(&target)).unwrap();
            assert_eq!(report.files.len(), 4);
            for file in &report.files {
                let text = fs::read_to_string(target.join(file)).unwrap();
                assert!(!text.contains("{{name}}"), "{} {file}", template.name);
            }
            let manifest = fs::read_to_string(target.join("zepa.toml")).unwrap();
            assert!(
                manifest.contains("name = \"demo-app\""),
                "{}",
                template.name
            );
            let _ = fs::remove_dir_all(&base);
        }
    }

    #[test]
    fn refuses_non_empty_and_file_targets() {
        let base = temp_dir("refuse");
        let target = base.join("demo-app");
        scaffold("demo-app", "hello", Some(&target)).unwrap();
        let err = scaffold("demo-app", "hello", Some(&target)).unwrap_err();
        assert_eq!(err.code, "TARGET_NOT_EMPTY");
        let file = base.join("a-file");
        fs::write(&file, "x").unwrap();
        let err = scaffold("demo-app", "hello", Some(&file)).unwrap_err();
        assert_eq!(err.code, "TARGET_EXISTS");
        // Existing empty directory is accepted.
        let empty = base.join("empty");
        fs::create_dir_all(&empty).unwrap();
        assert!(scaffold("demo-app", "hello", Some(&empty)).is_ok());
        let _ = fs::remove_dir_all(&base);
    }
}
