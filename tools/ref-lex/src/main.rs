use std::env;
use std::fs;
use std::io::{self, BufWriter, Write};
use std::process;

fn write_escaped<W: Write>(out: &mut W, s: &str) -> io::Result<()> {
    out.write_all(b"\"")?;
    for &b in s.as_bytes() {
        match b {
            b'\\' => out.write_all(b"\\\\")?,
            b'"' => out.write_all(b"\\\"")?,
            b'\n' => out.write_all(b"\\n")?,
            b'\r' => out.write_all(b"\\r")?,
            b'\t' => out.write_all(b"\\t")?,
            0 => out.write_all(b"\\0")?,
            0x01..=0x1f | 0x7f => write!(out, "\\x{:02x}", b)?,
            _ => out.write_all(&[b])?,
        }
    }
    out.write_all(b"\"")
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let (parse_mode, path) = if args.len() == 2 {
        (false, &args[1])
    } else if args.len() == 3 && args[1] == "--parse" {
        (true, &args[2])
    } else {
        eprintln!("usage: ref-lex [--parse] <file.code>");
        process::exit(2);
    };
    let text = match fs::read_to_string(path) {
        Ok(t) => t,
        Err(e) => {
            eprintln!("error reading {}: {}", path, e);
            process::exit(1);
        }
    };

    if parse_mode {
        let parse = codira_syntax::SourceFile::parse(&text);
        print!("{}", parse.debug_dump());
        return;
    }

    let tokens = codira_syntax::tokenize(&text);
    let stdout = io::stdout();
    let mut out = BufWriter::new(stdout.lock());
    let mut offset: usize = 0;
    for tok in tokens {
        let len: u32 = tok.len.into();
        let end = offset + len as usize;
        let slice = &text[offset..end];
        write!(out, "{:?} {}..{} ", tok.kind, offset, end).unwrap();
        write_escaped(&mut out, slice).unwrap();
        writeln!(out).unwrap();
        offset = end;
    }
    out.flush().unwrap();
}
