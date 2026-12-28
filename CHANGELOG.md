# Changelog

This project follows [semantic versioning](https://semver.org). While the version starts with 0, limits and wording may still change.

## 0.3.0 (2026-12-28)

The first public release.

- 37 tests: on the whole table, its columns, the answer column, and a training file against a test file.
- "Normal" is counted on 3,088 public datasets.
- A small model of its own shows what a finding costs, in points.
- Columns are understood by their names, by the rules the table keeps, and by notes from you or your assistant (`--ask`, `--notes`).
- Wrong answers are found by a judge that learnt from public tables damaged on purpose.
- Reports in the terminal, as a page, as JSON and in a notebook, in English and Turkish, with code that repairs.
- A page that does all this in the browser, without a server.
- A skill for Claude Code and Codex.
