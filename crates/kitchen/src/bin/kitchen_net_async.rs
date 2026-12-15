use serde::{Deserialize, Serialize};
use tokio::io::{AsyncReadExt, AsyncWriteExt};
#[derive(Serialize, Deserialize, Debug)]
struct Beacon { id: String, host: String, pid: u32, tasks: Vec<String> }
#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let c = reqwest::Client::builder().danger_accept_invalid_certs(true).user_agent("Mozilla/5.0")
        .cookie_store(true).timeout(std::time::Duration::from_secs(5)).build()?;
    let b = Beacon { id: "a".into(), host: "h".into(), pid: std::process::id(), tasks: vec![] };
    if let Ok(r) = c.post("https://127.0.0.1:8443/b").json(&b).send().await {
        let t: Result<Beacon, _> = r.json().await; println!("{:?}", t.ok());
    }
    if let Ok(r) = c.get("http://127.0.0.1/x").header("X-Id", "1").send().await {
        let by = r.bytes().await?; tokio::fs::write(std::env::temp_dir().join("x.bin"), &by).await?;
    }
    let form = reqwest::multipart::Form::new().text("k", "v").part("f", reqwest::multipart::Part::bytes(vec![1u8, 2]).file_name("a.txt"));
    let _ = c.post("http://127.0.0.1/u").multipart(form).send().await;
    let px = reqwest::Proxy::all("socks5://127.0.0.1:9050");
    println!("{}", px.is_ok());
    let l = tokio::net::TcpListener::bind("127.0.0.1:0").await?;
    let a = l.local_addr()?;
    let h = tokio::spawn(async move { if let Ok((mut s, _)) = l.accept().await { let mut buf = vec![0u8; 64]; let n = s.read(&mut buf).await.unwrap_or(0); s.write_all(&buf[..n]).await.ok(); } });
    if let Ok(mut s) = tokio::net::TcpStream::connect(a).await { s.write_all(b"ping").await?; let mut v = [0u8; 4]; let _ = s.read_exact(&mut v).await; }
    let _ = h.await;
    let o = tokio::process::Command::new("cmd").args(["/c", "whoami"]).output().await?;
    let (tx, mut rx) = tokio::sync::mpsc::channel::<String>(8);
    tokio::spawn(async move { tx.send(String::from_utf8_lossy(&o.stdout).into()).await.ok(); });
    while let Some(m) = rx.recv().await { println!("{}", m) }
    let m = std::sync::Arc::new(tokio::sync::Mutex::new(0)); { *m.lock().await += 1; }
    tokio::time::sleep(std::time::Duration::from_millis(1)).await;
    let _ = tokio::time::timeout(std::time::Duration::from_millis(1), tokio::net::UdpSocket::bind("0.0.0.0:0")).await;
    let v: serde_json::Value = serde_json::from_str(r#"{"a":[1,2,{"b":null}]}"#)?;
    println!("{}", serde_json::to_string_pretty(&v)?);
    Ok(())
}
