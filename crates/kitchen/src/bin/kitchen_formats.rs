// Serialization, archives, compression and binary parsing. Built only to be fingerprinted.
use std::io::{Read, Write};
#[derive(serde::Serialize, serde::Deserialize, Debug, PartialEq)]
struct Cfg { c2: Vec<String>, sleep: u32, key: String }
fn main() -> anyhow::Result<()> {
    let c = Cfg { c2: vec!["https://a".into(), "https://b".into()], sleep: 30, key: "k".into() };
    let y = serde_yaml::to_string(&c)?;
    let c1: Cfg = serde_yaml::from_str(&y)?;
    let t = toml::to_string(&c)?;
    let c2: Cfg = toml::from_str(&t)?;
    let b = bincode::serialize(&c)?;
    let c3: Cfg = bincode::deserialize(&b)?;
    let m = rmp_serde::to_vec(&c)?;
    let c4: Cfg = rmp_serde::from_slice(&m)?;
    let mut w = csv::Writer::from_writer(Vec::new());
    w.write_record(["url", "user", "pass"])?;
    w.write_record(["https://x", "u", "p"])?;
    let cv = w.into_inner()?;
    let mut rd = csv::Reader::from_reader(&cv[..]);
    for r in rd.records() { println!("{:?}", r?); }
    let mut ar = tar::Builder::new(Vec::new());
    let mut h = tar::Header::new_gnu();
    h.set_size(y.len() as u64); h.set_mode(0o644); h.set_cksum();
    ar.append_data(&mut h, "cfg.yaml", y.as_bytes())?;
    let tb = ar.into_inner()?;
    let mut ta = tar::Archive::new(&tb[..]);
    for e in ta.entries()? { let mut e = e?; let mut s = String::new(); e.read_to_string(&mut s)?; println!("{:?} {}", e.path()?, s.len()); }
    let lz = lz4_flex::compress_prepend_size(&tb);
    let un = lz4_flex::decompress_size_prepended(&lz)?;
    let zs = zstd::encode_all(&un[..], 3)?;
    let zd = zstd::decode_all(&zs[..])?;
    let mut br = Vec::new();
    { let mut wr = brotli::CompressorWriter::new(&mut br, 4096, 9, 22); wr.write_all(&zd)?; }
    let mut bd = Vec::new();
    brotli::Decompressor::new(&br[..], 4096).read_to_end(&mut bd)?;
    let mut xr = quick_xml::Reader::from_str("<a x=\"1\"><b>t</b></a>");
    let mut n = 0;
    loop { match xr.read_event()? { quick_xml::events::Event::Eof => break, _ => n += 1 } }
    let me = std::fs::read(std::env::current_exe()?)?;
    if let Ok(goblin::Object::PE(pe)) = goblin::Object::parse(&me) { println!("{} {}", pe.sections.len(), pe.imports.len()); }
    if let Ok(goblin::Object::Elf(elf)) = goblin::Object::parse(&me) { println!("{}", elf.syms.len()); }
    if let Ok(pe) = pelite::PeFile::from_bytes(&me) {
        use pelite::pe64::Pe;
        if let Ok(imp) = pe.imports() { println!("{}", imp.iter().count()); }
    }
    use byteorder::{ByteOrder, LittleEndian};
    println!("{} {} {} {} {} {} {}", c == c1 && c1 == c2, c3 == c4, bd.len(), n, LittleEndian::read_u32(&me[..4]), cv.len(), lz.len());
    Ok(())
}
