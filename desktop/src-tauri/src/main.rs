// MapMe desktop: starts the bundled Python core (sidecar) on a free localhost port and shows
// its web UI in a native window. The sidecar is stopped when the app exits.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::net::{SocketAddr, TcpListener, TcpStream};
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::webview::NewWindowResponse;
use tauri::{Manager, RunEvent, Url, WebviewUrl, WebviewWindowBuilder};

#[cfg(feature = "smoke-test")]
mod smoke;

struct Sidecar(Mutex<Child>);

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

/// The Python core sits next to the app. Not started through tauri-plugin-shell: its script in the
/// page catches every click on a link and then opens nothing, as the page has no permissions.
fn start_core(port: u16) -> Result<Child, Box<dyn std::error::Error>> {
    let name = format!("mapme-server{}", std::env::consts::EXE_SUFFIX);
    let mut command = Command::new(tauri::utils::platform::current_exe()?.with_file_name(name));
    command
        .args(["serve", "--host", "127.0.0.1", "--port", &port.to_string()])
        // The core stops by itself if this app is gone (crash, kill, force-quit).
        .args(["--exit-with-parent", &std::process::id().to_string()])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        const CREATE_NO_WINDOW: u32 = 0x0800_0000;
        command.creation_flags(CREATE_NO_WINDOW);
    }
    Ok(command.spawn()?)
}

/// macOS drops a download without a handler, and neither macOS nor Linux shows the user where the
/// file went. The interface shows the message (ui/src/components/SavedNotice.tsx). WebView2 on
/// Windows has its own list of downloads.
#[cfg(not(windows))]
fn tell_where_exports_go<'a, R: tauri::Runtime, M: Manager<R>>(
    window: WebviewWindowBuilder<'a, R, M>,
) -> WebviewWindowBuilder<'a, R, M> {
    use tauri::webview::DownloadEvent;

    // macOS does not repeat the path when the download is done.
    let paths = Mutex::new(std::collections::HashMap::new());
    window.on_download(move |webview, event| {
        let Ok(mut paths) = paths.lock() else {
            return false;
        };
        match event {
            DownloadEvent::Requested { url, destination } => {
                paths.insert(url, destination.display().to_string());
            }
            DownloadEvent::Finished { url, success, .. } => {
                let path = paths.remove(&url).filter(|_| success);
                let detail = serde_json::json!({ "detail": { "path": path } });
                let _ = webview.eval(format!(
                    "window.dispatchEvent(new CustomEvent('mapme:saved', {detail}))"
                ));
            }
            _ => {}
        }
        true
    })
}

fn main() {
    let app = tauri::Builder::default()
        .setup(|app| {
            let port = free_port();
            let child = start_core(port)?;
            app.manage(Sidecar(Mutex::new(child)));

            let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("MapMe")
                .inner_size(1400.0, 900.0)
                .min_inner_size(900.0, 600.0)
                // Links to other sites open in the user's browser, never inside the app.
                .on_new_window(|url, _| {
                    if url.scheme() == "https" {
                        let _ = open::that_detached(url.as_str());
                    }
                    NewWindowResponse::Deny
                });
            #[cfg(not(windows))]
            let window = tell_where_exports_go(window);
            let window = window.build()?;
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
                if let Ok(mut child) = state.0.lock() {
                    let _ = child.kill();
                }
            }
        }
    });
}
