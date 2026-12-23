# Token-efficient AI development

- Start with `git status --short`, `git diff --stat` and targeted searches (`rg -n`, `rg --files`). Read only relevant files and line ranges; expand when evidence is insufficient.
- Prefer concise test output (e.g. `pytest -q`), targeted tests during iteration, and the required full suite before declaring completion. Preserve exit status, failures, warnings and relevant stack traces.
- RTK is optional. If a reviewed, trusted local Rust Token Killer version is already installed, use explicit `rtk git status`, `rtk git diff --stat` or `rtk git log -5` for non-sensitive inspection; fall back to the original command for missing details or if RTK is absent. Do not automatically install RTK, register hooks, enable telemetry or route API requests through a proxy.
- Never send credentials, environment files, database URLs, access tokens, personal records or sensitive output through RTK. Use raw output for security, migrations, data integrity checks and ambiguous failures. Do not weaken existing approval or sandbox settings.
- Avoid repeated scans/reads unless files changed. Keep tool output bounded without losing evidence; retain concise decisions, changed paths, test results and next steps in handoffs.
- Do not trade correctness for token savings. Never suppress errors or skip required verification; report uncertainty and untested paths.

Reference: https://github.com/rtk-ai/rtk
