# Support

- **Questions, ideas, show-and-tell:** [Discussions](https://github.com/hidecard/zepa/discussions)
  (welcome, roadmap, and show-and-tell threads are pinned there).
- **Bugs:** open an issue with the bug report template — include
  `zepa --version`, platform/architecture, install method, a minimal
  `.zp` reproduction, and expected vs actual behavior.
- **Feature / language proposals:** feature request template; language
  syntax/semantics changes start from `RFC_TEMPLATE.md` (see
  [CONTRIBUTING.md](CONTRIBUTING.md)).
- **Security:** follow [SECURITY.md](SECURITY.md) — never a public issue.
- **Docs:** [Zepa Docs](https://zepalang-dev.github.io/Zepa-Docs/) and
  the [documentation hub](docs/DOCUMENTATION_NAVIGATION_EN.md).
- **VS Code:** [ZepaLang for VS Code](https://marketplace.visualstudio.com/items?itemName=ArkarYan.zaplang-support)
  (0.1.1; extension ID unchanged from the Zap era).

Please note the current boundary: the shipped CLI is the Rust
reference (`self_hosted=false`); B4 certification covers the
acceptance contract earned under the former Zap name, with
post-rename evidence being re-earned in CI.

## Community

- **Roadmap:** [Discussion #28](https://github.com/hidecard/zepa/discussions/28)
- **Contributors:** [CONTRIBUTORS.md](CONTRIBUTORS.md)
- **Contributing:** [CONTRIBUTING.md](CONTRIBUTING.md) · **Code of conduct:** [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- **Organization:** [ZepaLang-Dev](https://github.com/ZepaLang-Dev)

## Funding

GitHub Sponsors profiles are listed in [.github/FUNDING.yml](.github/FUNDING.yml) (`ZepaLang-Dev`, `hidecard`); sponsorship approval may still be pending review, so the sponsor links may not be active yet.

## Status note (2026-12-27)

Master includes the B4 seed-try fix + mega-8, mega-9 self-host M1, the while-else fixture fix, and the seed CLI usage fix. The last fully green scheduled CI run was #1303 (2026-12-26), which predates those changes; runs #1305-#1308 did not pass, so the newer test claims are not yet CI-verified. B4 certification remains the acceptance contract earned under the former Zap name, with post-rename evidence being re-earned in CI.
