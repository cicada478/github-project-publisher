# Agent and development environment review

Review the candidate, including ignored-looking files already tracked. Do not search the user's home directory or read unrelated environment values. Apply the same content checks to examples and tests.

| Surface | Inspect | Disposition |
| --- | --- | --- |
| Agent and MCP | .codex, .claude, .cursor, .continue, MCP JSON, command arguments, headers, environment maps | Preserve portable project rules. Block credentials and private transcripts. Review local commands and service addresses |
| Development | .vscode, .idea, workspace files, virtual environments, .Renviron, .Rhistory, cloud profiles | Keep verified shared defaults. Remove individual state from the candidate with authorization |
| Network and paths | Drive and UNC paths, home directories, local hostnames, private addresses and interpreter paths | Verify ownership, exposure and portability. Prefer project-relative paths, environment references or documented discovery |
| Generated data | Notebook outputs, SQLite, CSV, spreadsheets, HAR, terminal logs, screenshots and archives | Inspect contents, metadata and embedded files with format-specific tools. Block unresolved private data or incomplete required review |

The scanner flags common names and selected local endpoints. The agent must assess context, including custom locations, assembled secrets and files the scanner cannot parse. Review non-text assets before upload. A matching digest only establishes byte identity.

Treat empty or clearly synthetic sample values separately from real credentials. A sample filename alone never exempts its contents. A lookup with a literal fallback still needs inspection. Verify exceptions per rule, location and exact content fingerprint. Record rationale privately and invalidate it on change. Never exclude an entire directory, suppress a failed scan or delete personal files to silence warnings.
