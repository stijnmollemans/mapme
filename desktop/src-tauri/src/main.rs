// MapMe desktop: starts the bundled Python core (sidecar) on a free localhost port and shows
// its web UI in a native window. The sidecar is stopped when the app exits.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::net::{SocketAddr, TcpListener, TcpStream};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::{Manager, RunEvent, Url, WebviewUrl, WebviewWindowBuilder};
use tauri_plugin_shell::process::CommandChild;
use tauri_plugin_shell::ShellExt;

#[cfg(feature = "smoke-test")]
mod smoke;

struct Sidecar(Mutex<Option<CommandChild>>);

fn free_port() -> u16 {
    TcpListener::bind("127.0.0.1:0")
        .and_then(|l| l.local_addr())
        .map(|a| a.port())
        .unwrap_or(8765)
}

fn wait_until_listening(port: u16, timeout: Duration) -> bool {
    let addr = SocketAddr::from(([127, 0, 0, 1], port));
    let start = Instant::now();
    while start.elapsed() < timeout {
        if TcpStream::connect_timeout(&addr, Duration::from_millis(200)).is_ok() {
            return true;
        }
        std::thread::sleep(Duration::from_millis(150));
    }
    false
}

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            let port = free_port();
            let (_events, child) = app
                .shell()
                .sidecar("mapme-server")?
                .args([
                    "serve",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    &port.to_string(),
                    // The sidecar stops by itself if this app is gone (crash, kill, force-quit).
                    "--exit-with-parent",
                    &std::process::id().to_string(),
                ])
                .spawn()?;
            app.manage(Sidecar(Mutex::new(Some(child))));

            let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("MapMe")
                .inner_size(1400.0, 900.0)
                .min_inner_size(900.0, 600.0)
                .build()?;
            #[cfg(feature = "smoke-test")]
            smoke::listen(window.clone());

            std::thread::spawn(move || {
                if wait_until_listening(port, Duration::from_secs(60)) {
                    let url = Url::parse(&format!("http://127.0.0.1:{port}/")).expect("valid URL");
                    let _ = window.navigate(url);
                } else {
                    let _ = window.eval(
                        "document.querySelector('p').textContent = \
                         'MapMe kon niet starten. / MapMe failed to start.'",
                    );
                }
            });
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building MapMe");

    app.run(|handle, event| {
        if let RunEvent::Exit = event {
            if let Some(state) = handle.try_state::<Sidecar>() {
                if let Some(child) = state.0.lock().ok().and_then(|mut c| c.take()) {
                    let _ = child.kill();
                }
            }
        }
    });
}
