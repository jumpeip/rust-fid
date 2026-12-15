#[cfg(windows)] use std::ffi::c_void;
#[cfg(windows)] use windows_sys::Win32::{Foundation::*, System::{Threading::*, Memory::*, Diagnostics::ToolHelp::*, LibraryLoader::*}};
#[cfg(windows)]
fn main() {
    unsafe {
        let snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        let mut pe: PROCESSENTRY32W = std::mem::zeroed(); pe.dwSize = std::mem::size_of::<PROCESSENTRY32W>() as u32;
        if Process32FirstW(snap, &mut pe) != 0 { loop { let n = String::from_utf16_lossy(&pe.szExeFile); if n.starts_with("explorer") { println!("{}", pe.th32ProcessID) } if Process32NextW(snap, &mut pe) == 0 { break } } }
        CloseHandle(snap);
        let p = VirtualAlloc(std::ptr::null(), 4096, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
        let mut old = 0; VirtualProtect(p, 4096, PAGE_EXECUTE_READ, &mut old); VirtualFree(p, 0, MEM_RELEASE);
        let h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, GetCurrentProcessId()); CloseHandle(h);
        let k = GetModuleHandleA(b"kernel32.dll\0".as_ptr()); let f = GetProcAddress(k, b"Sleep\0".as_ptr()); println!("{:?}", f.is_some());
        let wp = winapi::um::memoryapi::VirtualAlloc(std::ptr::null_mut(), 64, winapi::um::winnt::MEM_COMMIT, winapi::um::winnt::PAGE_READWRITE) as *mut c_void;
        winapi::um::memoryapi::VirtualFree(wp as _, 0, winapi::um::winnt::MEM_RELEASE);
        winapi::um::winuser::MessageBoxW(std::ptr::null_mut(), std::ptr::null(), std::ptr::null(), 0x40000);
        if let Ok(lib) = libloading::Library::new("user32.dll") { let g: Result<libloading::Symbol<unsafe extern "system" fn() -> i32>, _> = lib.get(b"GetDesktopWindow\0"); println!("{}", g.is_ok()); }
    }
    let mut s = sysinfo::System::new_all(); s.refresh_all();
    for (pid, p) in s.processes() { if p.name().contains("svchost") { println!("{} {} {:?}", pid, p.name(), p.exe()); } }
    println!("{:?} {:?} {} {}", sysinfo::System::name(), sysinfo::System::host_name(), s.total_memory(), s.cpus().len());
    let disks = sysinfo::Disks::new_with_refreshed_list(); for d in &disks { println!("{:?} {}", d.mount_point(), d.available_space()); }
    let hk = winreg::RegKey::predef(winreg::enums::HKEY_CURRENT_USER);
    if let Ok(run) = hk.open_subkey("Software\\Microsoft\\Windows\\CurrentVersion\\Run") { for (n, v) in run.enum_values().flatten() { println!("{} {}", n, v); } let _: Result<String, _> = run.get_value("x"); }
    if let Ok((k, _)) = hk.create_subkey("Software\\kitchen") { let _ = k.set_value("v", &"1"); let _ = hk.delete_subkey_all("Software\\kitchen"); }
    println!("{} {} {} {:?}", whoami::username(), whoami::realname(), whoami::distro(), whoami::fallible::hostname());
    for e in walkdir::WalkDir::new(std::env::temp_dir()).max_depth(2).into_iter().filter_map(|e| e.ok()) { if e.file_type().is_file() && e.path().extension().map_or(false, |x| x == "txt") { println!("{}", e.path().display()); } }
    for p in glob::glob("C:\\Users\\*\\AppData\\Local\\*\\User Data\\Local State").into_iter().flatten().flatten() { println!("{}", p.display()); }
}

#[cfg(not(windows))]
fn main() {}
