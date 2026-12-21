# codira-in-codira

Phase-1 spike: a Codira lexer (`codira-lex`) written in Codira, verified differentially against the official Rust lexer (`codira_syntax::tokenize`) via `tools/ref-lex`.

## Project Layout

- `codira.toml` — Codira package manifest (`codira_lex`)
- `src/mod.code` — CLI entrypoint, file reading, and token output formatting
- `src/token.code` — `Token` struct, single-character symbol mapping, and keyword table
- `src/lexer.code` — Codira port of `codira_syntax::parsing::lexer`
- `tools/ref-lex/` — Reference Rust dumper using `codira_syntax::tokenize`
- `tools/compare.py` — Differential test runner comparing `codira-lex` and `ref-lex`
- `tests/` — Synthetic edge-case `.code` files (empty, CRLF, Unicode whitespace, unclosed comments/strings, number suffixes, ranges, tuple indices)
- `FINDINGS.md` — Language, compiler, and standard library issues/friction hit during the spike

## Token Output Format

Both `codira-lex` and `ref-lex` print one token per line using byte offsets:

```text
KIND start..end "escaped_text"
```

Control characters and quotes inside `"escaped_text"` are escaped (`\\`, `\"`, `\n`, `\r`, `\t`, `\0`, and `\xHH` for other ASCII control bytes) so every token occupies exactly one line.

## Build & Run

### 1. Build `codira-lex` (Codira 26.12)

```bash
CODIRA_STD_PATH=/root/projects/FOSS/Codira/std \
  /root/projects/FOSS/codira-releases/2612/codira-26.12-linux-x86_64-fedora44/codira \
  build --exe -o target/codira-lex

./target/codira-lex /path/to/file.code
```

### 2. Build `ref-lex` (Rust reference dumper)

```bash
cd tools/ref-lex
cargo build --release --offline
./target/release/ref-lex /path/to/file.code
```

### 3. Run Differential Comparison

```bash
# Default corpus: /root/projects/FOSS/Codira/examples and /root/projects/FOSS/Codira/std
python3 tools/compare.py

# Synthetic edge cases
python3 tools/compare.py tests

# Full upstream repository
python3 tools/compare.py /root/projects/FOSS/Codira
```

## Current Match Rate

- **`examples/` + `std/` (target corpus):** `152 / 152` identical (`0` differing, `0` crashes/errors)
- **Full `/root/projects/FOSS/Codira` repository:** `442 / 442` identical (`0` differing, `0` crashes/errors)
- **Synthetic edge-case suite (`tests/`):** `6 / 6` identical (`0` differing, `0` crashes/errors)

## Limitations

1. **ASCII identifier classification (`UnicodeXID`)**: `codira-lex` matches Rust's `is_ident_start` and `is_ident_continue` on ASCII (`a-z`, `A-Z`, `0-9`, `_`) and decodes UTF-8 codepoints for Unicode whitespace (`char::is_whitespace`), comments, strings, and `ERROR` tokens, but does not embed `unicode-xid` tables for non-ASCII identifiers. (In the 442-file upstream corpus, 0 non-ASCII characters appear outside `COMMENT` and `STRING` tokens.)
2. **Whole-file UTF-8 read**: `codira-lex` reads the entire input file into memory via `std.fs.fs` + `codira_fs_open` and validates UTF-8 via `string_from_utf8` before tokenizing.
3. **Standard library workaround**: Due to a Z3 verification failure in `std.cmp.cmp` under Codira 26.12 (see `FINDINGS.md`), `codira-lex` avoids `Result`, `std.fs.file`, `std.collections.map`, and all prelude names, using `std.fs.fs` + `codira_fs_open` and length/byte-prefix keyword dispatch instead.
