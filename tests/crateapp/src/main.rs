// Independent test program (not used to build the fidb): a stealer-shaped flow.
use aes_gcm::{aead::{Aead, KeyInit}, Aes128Gcm, Nonce};
use base64::{engine::general_purpose::STANDARD as B64, Engine};
use std::io::Write;
#[derive(serde::Serialize)]
struct Loot { host: String, procs: Vec<(u32, String)>, rows: Vec<(String, String)>, blob: String }
#[tokio::main(flavor = "multi_thread", worker_threads = 2)]
async fn main() {
    let mut sys = sysinfo::System::new(); sys.refresh_processes();
    let procs: Vec<(u32, String)> = sys.processes().iter().take(20).map(|(p, x)| (p.as_u32(), x.name().to_string())).collect();
    let mut rows = vec![];
    if let Ok(db) = rusqlite::Connection::open(std::env::temp_dir().join("t.db")) {
        let _ = db.execute_batch("CREATE TABLE IF NOT EXISTS c(k TEXT, v TEXT); INSERT INTO c VALUES('a','b');");
        if let Ok(mut s) = db.prepare("SELECT k, v FROM c") {
            if let Ok(it) = s.query_map([], |r| Ok((r.get::<_, String>(0)?, r.get::<_, String>(1)?))) { rows.extend(it.flatten()); }
        }
    }
    let key = Aes128Gcm::generate_key(&mut aes_gcm::aead::OsRng);
    let ct = Aes128Gcm::new(&key).encrypt(Nonce::from_slice(&[7u8; 12]), b"x".as_ref()).unwrap_or_default();
    let loot = Loot { host: sysinfo::System::host_name().unwrap_or_default(), procs, rows, blob: B64.encode(ct) };
    let body = serde_json::to_vec(&loot).unwrap();
    let mut z = zip::ZipWriter::new(std::io::Cursor::new(Vec::new()));
    let _ = z.start_file("l.json", zip::write::FileOptions::default());
    let _ = z.write_all(&body);
    let zipped = z.finish().map(|c| c.into_inner()).unwrap_or_default();
    tokio::fs::write(std::env::temp_dir().join("l.zip"), &zipped).await.ok();
    let c = reqwest::Client::new();
    match tokio::time::timeout(std::time::Duration::from_secs(2), c.post("http://127.0.0.1:1/up").body(zipped).send()).await {
        Ok(Ok(r)) => println!("{}", r.status()),
        _ => println!("offline"),
    }
}
