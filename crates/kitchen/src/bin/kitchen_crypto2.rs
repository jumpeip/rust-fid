// Ciphers, hashes, KDFs and curves beyond kitchen_crypto. Built only to be fingerprinted.
use blowfish::cipher::{BlockEncrypt, KeyInit as _};
use chacha20::cipher::{KeyIvInit, StreamCipher};
use hmac::Mac;
use sha1::Digest;
fn main() {
    let live = std::env::args().count() > 99;
    let mut key = [7u8; 32];
    let mut buf = b"kitchen crypto two".to_vec();
    chacha20::ChaCha20::new(&key.into(), &[1u8; 12].into()).apply_keystream(&mut buf);
    salsa20::Salsa20::new(&key.into(), &[2u8; 8].into()).apply_keystream(&mut buf);
    let mut blk = des::cipher::generic_array::GenericArray::clone_from_slice(&buf[..8]);
    des::Des::new_from_slice(&key[..8]).unwrap().encrypt_block(&mut blk);
    des::TdesEde3::new_from_slice(&key[..24]).unwrap().encrypt_block(&mut blk);
    blowfish::Blowfish::<byteorder::BigEndian>::new_from_slice(&key[..16]).unwrap().encrypt_block(&mut blk);
    let mut b16 = twofish::cipher::generic_array::GenericArray::clone_from_slice(&buf[..16]);
    <twofish::Twofish as twofish::cipher::KeyInit>::new_from_slice(&key).unwrap().encrypt_block(&mut b16);
    let h1 = sha1::Sha1::digest(&buf);
    let h3 = sha3::Sha3_256::digest(&buf);
    let k3 = sha3::Keccak256::digest(&buf);
    let b2 = blake2::Blake2b512::digest(&buf);
    let b3 = blake3::hash(&buf);
    let mut mac = <hmac::Hmac<sha2::Sha256> as hmac::Mac>::new_from_slice(&key).unwrap();
    mac.update(&buf);
    let tag = mac.finalize().into_bytes();
    let mut dk = [0u8; 32];
    pbkdf2::pbkdf2_hmac::<sha2::Sha256>(b"password", b"saltsalt", 1000, &mut dk);
    let mut ak = [0u8; 32];
    argon2::Argon2::default().hash_password_into(b"password", b"saltsaltsalt", &mut ak).unwrap();
    key[0] = dk[0] ^ ak[0];
    let sec = x25519_dalek::StaticSecret::from(key);
    let pk = x25519_dalek::PublicKey::from(&sec);
    let shared = sec.diffie_hellman(&pk);
    let sk = ed25519_dalek::SigningKey::from_bytes(&key);
    use ed25519_dalek::Signer;
    let sig = sk.sign(&buf);
    let ok = sk.verifying_key().verify_strict(&buf, &sig).is_ok();
    let crc = crc32fast::hash(&buf);
    let rd = ring::digest::digest(&ring::digest::SHA256, &buf);
    let rk = ring::hmac::Key::new(ring::hmac::HMAC_SHA256, &key);
    let rt = ring::hmac::sign(&rk, &buf);
    let ub = ring::aead::UnboundKey::new(&ring::aead::AES_256_GCM, &key).unwrap();
    let lk = ring::aead::LessSafeKey::new(ub);
    let mut sealed = buf.clone();
    lk.seal_in_place_append_tag(ring::aead::Nonce::assume_unique_for_key([0u8; 12]), ring::aead::Aad::empty(), &mut sealed).unwrap();
    if live {
        let rng = ring::rand::SystemRandom::new();
        let _ = ring::signature::Ed25519KeyPair::generate_pkcs8(&rng);
    }
    println!("{:x?} {:x?} {:x?} {:x?} {} {:x?} {:x?} {} {} {:x?} {:x?} {}", blk, h1, h3, k3, b3, &b2[..4], tag, shared.as_bytes()[0], ok, rd.as_ref(), rt.as_ref(), crc ^ sealed.len() as u32);
}
