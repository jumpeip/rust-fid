// Windows-only offensive / surveillance crates. Built only to be fingerprinted (Windows targets).
#[cfg(windows)] use windows::Win32::System::Threading::GetCurrentProcessId;
#[cfg(windows)]
fn main() {
    let live = std::env::args().count() > 99;
    let pid = unsafe { GetCurrentProcessId() };
    unsafe {
        let snap = windows::Win32::System::Diagnostics::ToolHelp::CreateToolhelp32Snapshot(
            windows::Win32::System::Diagnostics::ToolHelp::TH32CS_SNAPPROCESS, 0);
        if let Ok(h) = snap { let _ = windows::Win32::Foundation::CloseHandle(h); }
        let _ = windows::Win32::UI::WindowsAndMessaging::GetForegroundWindow();
    }
    let mut info = [0u8; 48];
    let st = unsafe {
        ntapi::ntpsapi::NtQueryInformationProcess(ntapi::ntpsapi::NtCurrentProcess, 0,
            info.as_mut_ptr() as _, info.len() as u32, std::ptr::null_mut())
    };
    if live {
        let pe = std::fs::read("payload.exe").unwrap_or_default();
        unsafe { let _ = memexec::memexec_exe(&pe); }
        if let Ok(screens) = screenshots::Screen::all() {
            for s in screens { if let Ok(img) = s.capture() { std::hint::black_box(&img); } }
        }
        if let Ok(mut cb) = arboard::Clipboard::new() { let _ = cb.get_text(); let _ = cb.set_text("x"); }
        let _ = clipboard_win::get_clipboard_string();
        let _ = rdev::listen(|e| { if let rdev::EventType::KeyPress(k) = e.event_type { println!("{:?}", k); } });
        if let Ok(com) = wmi::COMLibrary::new() {
            if let Ok(w) = wmi::WMIConnection::new(com) {
                let r: Result<Vec<std::collections::HashMap<String, wmi::Variant>>, _> = w.raw_query("SELECT * FROM Win32_Process");
                println!("{:?}", r.map(|v| v.len()));
            }
        }
        use windows_service::service_manager::{ServiceManager, ServiceManagerAccess};
        if let Ok(m) = ServiceManager::local_computer(None::<&str>, ServiceManagerAccess::CONNECT | ServiceManagerAccess::CREATE_SERVICE) {
            let _ = m.open_service("WinDefend", windows_service::service::ServiceAccess::QUERY_STATUS);
        }
        if let Ok(c) = native_tls::TlsConnector::builder().danger_accept_invalid_certs(true).build() {
            if let Ok(t) = std::net::TcpStream::connect("127.0.0.1:443") { let _ = c.connect("x", t); }
        }
    }
    println!("{} {}", pid, st);
}

#[cfg(not(windows))]
fn main() {}
