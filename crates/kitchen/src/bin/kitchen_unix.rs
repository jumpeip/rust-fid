// Linux-only crates (nix, daemonize). Built only to be fingerprinted (Linux targets).
#[cfg(unix)]
fn main() {
    let live = std::env::args().count() > 99;
    println!("{} {} {:?}", nix::unistd::getpid(), nix::unistd::getuid(), nix::unistd::gethostname());
    if let Ok(Some(u)) = nix::unistd::User::from_uid(nix::unistd::getuid()) { println!("{} {:?}", u.name, u.dir); }
    if live {
        match unsafe { nix::unistd::fork() } {
            Ok(nix::unistd::ForkResult::Child) => { let _ = nix::unistd::setsid(); }
            Ok(nix::unistd::ForkResult::Parent { child }) => { let _ = nix::sys::signal::kill(child, nix::sys::signal::Signal::SIGTERM); }
            Err(_) => {}
        }
        let _ = nix::sys::stat::umask(nix::sys::stat::Mode::empty());
        let _ = daemonize::Daemonize::new().pid_file("/tmp/k.pid").working_directory("/tmp").start();
    }
}

#[cfg(not(unix))]
fn main() {}
