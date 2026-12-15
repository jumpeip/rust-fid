// Runtime utilities, logging, embedding, string obfuscation and host recon. Built only to be
// fingerprinted.
#[macro_use]
extern crate litcrypt;
use_litcrypt!();
#[derive(rust_embed::RustEmbed)]
#[folder = "assets/"]
struct Assets;
static DIR: include_dir::Dir = include_dir::include_dir!("$CARGO_MANIFEST_DIR/assets");
lazy_static::lazy_static! { static ref TABLE: Vec<u32> = (0..64).map(|i| i * 7).collect(); }
static CELL: once_cell::sync::Lazy<parking_lot::Mutex<Vec<String>>> = once_cell::sync::Lazy::new(|| parking_lot::Mutex::new(Vec::new()));
fn main() {
    let live = std::env::args().count() > 99;
    let _ = env_logger::try_init();
    let _ = tracing_subscriber::fmt::try_init();
    log::info!("start {}", TABLE.len());
    tracing::info!(target: "kitchen", n = 1, "tracing");
    let sum: u64 = rayon::prelude::ParallelIterator::sum(rayon::prelude::IntoParallelIterator::into_par_iter(0..1000u64));
    let (tx, rx) = crossbeam_channel::unbounded::<String>();
    std::thread::spawn(move || { tx.send(obfstr::obfstr!("hidden string").to_string()).ok(); });
    let s = rx.recv().unwrap_or_default();
    CELL.lock().push(lc!("encrypted literal"));
    let rw = parking_lot::RwLock::new(0); *rw.write() += 1;
    for f in Assets::iter() { if let Some(e) = Assets::get(&f) { println!("{} {}", f, e.data.len()); } }
    for f in DIR.files() { println!("{:?} {}", f.path(), f.contents().len()); }
    println!("{:?} {:?} {:?}", dirs::home_dir(), dirs::data_local_dir(), dirs::config_dir());
    println!("{:?} {:?}", hostname::get(), local_ip_address::local_ip());
    println!("{:?}", mac_address::get_mac_address());
    println!("{} {}", whoami::username(), whoami::devicename());
    let mut sys = sysinfo::System::new_all();
    sys.refresh_all();
    println!("{} {}", sys.processes().len(), sysinfo::System::kernel_version().unwrap_or_default());
    if live {
        let _ = self_replace::self_delete();
        if let Ok(lib) = unsafe { libloading::Library::new("libfoo") } { let _ = unsafe { lib.get::<unsafe extern "C" fn()>(b"f\0") }; }
        for e in walkdir::WalkDir::new("/").into_iter().flatten() { println!("{}", e.path().display()); }
        for p in glob::glob("/home/*/.ssh/id_*").into_iter().flatten().flatten() { println!("{}", p.display()); }
    }
    println!("{} {} {}", sum, s, CELL.lock().len());
}
