# Codira Phase-1 Spike Findings

All compiler, standard library, and language-surface issues encountered while implementing `codira-lex` with prebuilt Codira 26.12 (`/root/projects/FOSS/codira-releases/2612/codira-26.12-linux-x86_64-fedora44/codira`) against `/root/projects/FOSS/Codira/std`.

---

## 1. `std.cmp.cmp` fails Z3 verification in 26.12, breaking `Map`, `Set`, and every prelude name (`Result`, `Error`, `Iterator`, ...)

Whenever a program references any prelude name (`Result`, `Error`, `AnyError`, `Eq`, `Ord`, `From`, `Into`, `Iterator`) — even if explicitly imported — `std.core.prelude` is loaded, which re-exports `Eq` and `Ord` from `std.cmp.cmp`. In Codira 26.12, `std/cmp/cmp.code:56` (`same_bytes`) fails the verifier's `readable` check, preventing any program using `Result`, `Error`, `std.collections.map`, `std.collections.set`, or `std.fs.file` (with `Result` matching) from compiling.

- **Related upstream issue:** None found matching `std.cmp.cmp` / `same_bytes` (related std status tracking: `#163`).
- **Minimal reproducer (`src/mod.code`):**
  ```codira
  public func main() {
      let x: Result[i64, i64] = Result.Ok(1)
  }
  ```
- **Exact compiler command:**
  ```bash
  CODIRA_STD_PATH=/root/projects/FOSS/Codira/std \
    /root/projects/FOSS/codira-releases/2612/codira-26.12-linux-x86_64-fedora44/codira \
    build --exe --color disable
  ```
- **Expected output:** Compiles cleanly to an executable.
- **Actual output (exit 1):**
  ```text
  error: `load_u8(a + i)` might touch memory outside every region this function's `requires` declares `readable`/`writable`, or an address that is not aligned for the access (counterexample: same_bytes(a: 8366352818109345795, b: 855684620729974784, len: 7493989782768386050); at the failing point: addr = 15860342599600832516)
    --> std/cmp/cmp.code:56:12
     |
  56 |         if load_u8(a + i) != load_u8(b + i) {
     |            ^^^^^^^^^^^^^^ ...
  error: the standard-library module `std.cmp.cmp` (std/cmp/cmp.code) has 2 errors; the program imports it, directly or through another standard-library module, and only modules that check clean can be imported
  ```
- **Workaround:** Avoid all prelude names (`Result`, `Error`, `Eq`, `Ord`, `Iterator`, etc.) and `Map`/`Set`; use `std.fs.fs` directly and dispatch keywords via `match`/length+byte checks.

---

## 2. `std.fs.file` / `std.fs.fs` take `path: str`, making `std.sys.arg.argv()` paths unusable without `extern "C"`

`std.sys.arg.argv(i)` returns `String?`, while `std.fs.file.read_to_string(path: str)`, `read_file(path: str)`, and `std.fs.fs.fs_open(path: str, flags: u32)` all require `str` (static string slice). Because `String` does not coerce to `str` and there is no `String -> str` borrow conversion, a CLI tool cannot open a file path from `argv` using the documented `std.fs` APIs.

- **Related upstream issue:** None found.
- **Minimal reproducer (`src/mod.code`):**
  ```codira
  import std.sys.arg.{argv}
  import std.fs.file.{read_to_string}

  public func main() {
      let p = argv(1)!
      let _ = read_to_string(p)
  }
  ```
- **Exact compiler command:**
  ```bash
  CODIRA_STD_PATH=/root/projects/FOSS/Codira/std \
    /root/projects/FOSS/codira-releases/2612/codira-26.12-linux-x86_64-fedora44/codira \
    build --exe --color disable
  ```
- **Expected output:** Either `read_to_string` accepts `String` (like `String` methods and `println` accept `str`/`String`), or a conversion/overload exists so `argv(i)` paths can be opened directly.
- **Actual output (exit 1):**
  ```text
  error: expected `str`, found `String`
   --> mod.code:6:28
    |
  6 |     let _ = read_to_string(p)
    |                            ^ expected `str`, found `String`
  ```
- **Workaround:** Declare `extern "C" { func codira_fs_open(path_addr: usize, path_len: usize, flags: u32) -> i64; }` and `extern "codira-intrinsic" { func string_data(s: String) -> usize; }`, and call `codira_fs_open(string_data(path), path.len(), FS_READ())` directly.

---

## 3. Returning an array slice expression `return xs[0..n]` fails to coerce `[T]` to `[T]?`

Returning a local variable of type `[u8]` from a function returning `[u8]?` coerces implicitly to `Optional`, but returning a slice expression `xs[0..n]` directly does not.

- **Related upstream issue:** None found.
- **Minimal reproducer (`src/mod.code`):**
  ```codira
  func take_prefix(xs: [u8], n: usize) -> [u8]? {
      return xs[0..n]
  }
  public func main() {
      let _ = take_prefix([1u8, 2u8], 1)
  }
  ```
- **Exact compiler command:**
  ```bash
  /root/projects/FOSS/codira-releases/2612/codira-26.12-linux-x86_64-fedora44/codira \
    build --exe --color disable
  ```
- **Expected output:** `xs[0..n]` has type `[u8]` and coerces to `[u8]?` in `return` just like a local `[u8]` binding.
- **Actual output (exit 1):**
  ```text
  error: expected `[u8]?`, found `[u8]`
   --> mod.code:2:12
    |
  2 |     return xs[0..n]
    |            ^^ expected `[u8]?`, found `[u8]`
  ```
- **Workaround:** Bind to a typed local first: `let sub: [u8] = xs[0..n]; return sub`.

---

## 4. Inclusive range patterns (`48u8..=57u8`) are rejected in `match` arms

While slice expressions support `..=`, `match` pattern grammar does not accept inclusive range patterns like `48u8..=57u8 -> true`, requiring chained `if`/`else` comparisons for character-class dispatch.

- **Related upstream issue:** None found.
- **Minimal reproducer (`src/mod.code`):**
  ```codira
  func is_digit(b: u8) -> bool {
      match b {
          48u8..=57u8 -> true,
          _ -> false,
      }
  }
  public func main() {
      println(is_digit(49u8))
  }
  ```
- **Exact compiler command:**
  ```bash
  /root/projects/FOSS/codira-releases/2612/codira-26.12-linux-x86_64-fedora44/codira \
    build --exe --color disable
  ```
- **Expected output:** Compiles (or documents lack of range patterns).
- **Actual output (exit 1):**
  ```text
  error: syntax error
   --> mod.code:3:13
    |
  3 |         48u8..=57u8 -> true,
    |             ^ expected THIN_ARROW
  ```
- **Workaround:** Use `if b >= 48u8 && b <= 57u8` helper functions.

---

## 5. `codira --help`, `codira -h`, and `codira help` fail instead of printing usage

Running the top-level `codira` binary with `--help`, `-h`, or `help` exits with status 2 and an error message instead of printing CLI subcommands (`codira build --help` works).

- **Related upstream issue:** None found.
- **Minimal reproducer:** N/A (CLI invocation only).
- **Exact compiler command:**
  ```bash
  /root/projects/FOSS/codira-releases/2612/codira-26.12-linux-x86_64-fedora44/codira --help
  ```
- **Expected output:** Prints CLI help / subcommand list and exits 0.
- **Actual output (exit 2):**
  ```text
  error: unexpected argument found
  ```

---

## 6. Legacy collection modules remain unimportable (`#161`)

As documented in `std/STATUS.md`, `std.collections.list`, `std.collections.dict`, `std.collections.span`, and `std.collections.array` are not importable because they depend on unimplemented `Pointer[T]` / `FixedBuf[T, N]`. Built-in growable `[T]` arrays (with `.push()`, `.reserve()`, `.len()`, and `[u8]` byte-buffer methods `push_str`, `push_int`, `string_take_utf8`) work cleanly and replace `List[T]`.

- **Related upstream issue:** `#161` (`std: port the collections blocked on Pointer[T]`).
- **Minimal reproducer (`src/mod.code`):**
  ```codira
  import std.collections.list.{List}
  public func main() {}
  ```
- **Exact compiler command:**
  ```bash
  CODIRA_STD_PATH=/root/projects/FOSS/Codira/std \
    /root/projects/FOSS/codira-releases/2612/codira-26.12-linux-x86_64-fedora44/codira \
    build --exe --color disable
  ```
- **Expected output:** Either imports cleanly or is superseded/removed.
- **Actual output (exit 1):**
  ```text
  error: cannot find type `Pointer[T]` in this scope
    --> std/collections/list.code:10:10
     |
  10 |     ptr: Pointer[T],
     |          ^^^^^^^^^^ not found in this scope
  ```
