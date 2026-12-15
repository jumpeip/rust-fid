use std::io::Read;
fn main() {
    let c = reqwest::blocking::Client::builder().danger_accept_invalid_certs(true).build().unwrap();
    if let Ok(r) = c.get("https://127.0.0.1/a").query(&[("q", "1")]).send() {
        println!("{} {:?}", r.status(), r.headers().get("server")); let _ = r.text();
    }
    if let Ok(r) = c.post("http://127.0.0.1/p").body(vec![0u8; 16]).send() { let _ = r.bytes(); }
    let _ = reqwest::blocking::get("http://127.0.0.1/");
    if let Ok(r) = ureq::get("http://127.0.0.1/u").set("User-Agent", "x").call() {
        let mut s = String::new(); let _ = r.into_reader().read_to_string(&mut s);
    }
    let _ = ureq::post("http://127.0.0.1/j").send_json(serde_json::json!({"k": 1}));
    let _ = ureq::AgentBuilder::new().timeout(std::time::Duration::from_secs(1)).build().get("http://x/").call();
    let u = url::Url::parse("https://user:pw@example.com:8080/p/a?x=1#f").unwrap();
    let j = u.join("../b").unwrap();
    println!("{} {:?} {} {:?}", u.host_str().unwrap_or(""), u.port(), j, u.query_pairs().collect::<Vec<_>>());
    let e = url::form_urlencoded::Serializer::new(String::new()).append_pair("a", "b c").finish();
    println!("{}", e);
}
