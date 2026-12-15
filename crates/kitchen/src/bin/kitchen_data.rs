use clap::Parser;
use std::io::{Read, Write};
#[derive(Parser, Debug)]
struct Args { #[arg(short, long, default_value = "x")] name: String, #[arg(short, long, default_value_t = 1)] count: u8 }
#[derive(serde::Serialize, serde::Deserialize, Debug)]
struct Cred { url: String, user: String, pass: Vec<u8> }
fn main() -> anyhow::Result<()> {
    let a = Args::parse();
    let db = rusqlite::Connection::open_in_memory()?;
    db.execute("CREATE TABLE logins (origin_url TEXT, username_value TEXT, password_value BLOB)", [])?;
    db.execute("INSERT INTO logins VALUES (?1, ?2, ?3)", rusqlite::params!["u", a.name, vec![1u8, 2]])?;
    let mut st = db.prepare("SELECT origin_url, username_value, password_value FROM logins")?;
    let creds: Vec<Cred> = st.query_map([], |r| Ok(Cred { url: r.get(0)?, user: r.get(1)?, pass: r.get(2)? }))?.collect::<Result<_, _>>()?;
    let js = serde_json::to_vec(&creds)?;
    let mut zbuf = std::io::Cursor::new(Vec::new());
    { let mut z = zip::ZipWriter::new(&mut zbuf); z.start_file("creds.json", zip::write::FileOptions::default().compression_method(zip::CompressionMethod::Deflated))?; z.write_all(&js)?; z.finish()?; }
    let mut zr = zip::ZipArchive::new(std::io::Cursor::new(zbuf.into_inner()))?;
    for i in 0..zr.len() { let mut f = zr.by_index(i)?; let mut s = String::new(); f.read_to_string(&mut s)?; println!("{} {}", f.name(), s.len()); }
    let mut gz = flate2::write::GzEncoder::new(Vec::new(), flate2::Compression::best()); gz.write_all(&js)?; let gzd = gz.finish()?;
    let mut un = String::new(); flate2::read::GzDecoder::new(&gzd[..]).read_to_string(&mut un)?;
    let mut zl = flate2::write::ZlibEncoder::new(Vec::new(), flate2::Compression::default()); zl.write_all(&js)?; let _ = zl.finish()?;
    let re = regex::Regex::new(r"(?i)[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}|\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b")?;
    for m in re.find_iter("x a@b.com 1BoatSLRHtKNngkdXEeobR76b53LETtpyT") { println!("{}", m.as_str()); }
    let rb = regex::bytes::Regex::new(r"[\x20-\x7e]{6,}")?; println!("{}", rb.find_iter(&gzd).count());
    let now = chrono::Local::now(); println!("{} {}", now.format("%Y-%m-%d %H:%M:%S"), chrono::Utc::now().timestamp());
    println!("{} {} {}", uuid::Uuid::new_v4(), a.count, un.len());
    Ok(())
}
