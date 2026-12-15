// Exercises a broad slice of std, the way small Rust tools / malware do.
use std::collections::{BTreeMap, HashMap, HashSet, VecDeque};
use std::io::{Read, Write, BufRead};
use std::sync::{Arc, Mutex, mpsc};
use std::{env, fs, net, path::PathBuf, process, thread, time};

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut m: HashMap<String, usize> = HashMap::new();
    for a in &args { *m.entry(a.clone()).or_default() += a.len(); }
    let mut b = BTreeMap::new();
    for (k, v) in &m { b.insert(v, k.to_uppercase()); }
    let s: HashSet<_> = args.iter().map(|x| x.trim().to_string()).collect();
    let mut q: VecDeque<u64> = (0..100).collect();
    q.rotate_left(3);
    println!("{:?} {:?} {} {:x?}", b, s.len(), q.iter().sum::<u64>(), &q.make_contiguous()[..4]);
    let dir: PathBuf = env::temp_dir().join("stdapp");
    let _ = fs::create_dir_all(&dir);
    let p = dir.join("x.txt");
    if let Ok(mut f) = fs::File::create(&p) { let _ = writeln!(f, "hello {}", process::id()); }
    let mut t = String::new();
    if let Ok(mut f) = fs::File::open(&p) { let _ = f.read_to_string(&mut t); }
    for e in fs::read_dir(&dir).into_iter().flatten().flatten() { println!("{}", e.path().display()); }
    let c = Arc::new(Mutex::new(0u32));
    let (tx, rx) = mpsc::channel();
    let hs: Vec<_> = (0..4).map(|i| { let c = c.clone(); let tx = tx.clone();
        thread::spawn(move || { *c.lock().unwrap() += i; tx.send(i * 2).unwrap(); }) }).collect();
    for h in hs { h.join().unwrap(); }
    drop(tx);
    let total: u32 = rx.iter().sum();
    if let Ok(mut st) = net::TcpStream::connect_timeout(&"127.0.0.1:9".parse().unwrap(), time::Duration::from_millis(50)) {
        let _ = st.write_all(b"GET / HTTP/1.0\r\n\r\n");
    }
    if let Ok(o) = process::Command::new("cmd").args(["/c", "ver"]).output() {
        for l in o.stdout.lines() { println!("{}", l.unwrap_or_default()); }
    }
    let v = env::var("PATH").unwrap_or_default();
    let n: f64 = t.len() as f64 / 3.7;
    println!("{} {} {:.3} {:?} {}", total, v.split(';').count(), n, time::SystemTime::now(), t.trim());
}
