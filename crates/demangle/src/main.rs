// stdin: one symbol per line -> stdout: demangled without hashes/disambiguators ("{:#}")
use std::io::{BufRead, Write};
fn main() {
    let out = std::io::stdout(); let mut o = std::io::BufWriter::new(out.lock());
    for l in std::io::stdin().lock().lines() {
        let l = l.unwrap();
        match rustc_demangle::try_demangle(&l) { Ok(d) => writeln!(o, "{:#}", d), Err(_) => writeln!(o, "{}", l) }.unwrap();
    }
}
