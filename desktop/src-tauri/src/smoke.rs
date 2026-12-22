//! Test hook, compiled only with the feature `smoke-test`: runs the JavaScript that
//! desktop/smoke/smoke.mjs puts in a folder and writes the result next to it.
use std::path::PathBuf;
use std::time::Duration;

use tauri::WebviewWindow;

pub fn listen(window: WebviewWindow) {
    let Some(dir) = std::env::var_os("MAPME_SMOKE_DIR").map(PathBuf::from) else {
        return;
    };
    std::thread::spawn(move || loop {
        std::thread::sleep(Duration::from_millis(50));
        let command = dir.join("command.js");
        let Ok(js) = std::fs::read_to_string(&command) else {
            continue;
        };
        let _ = std::fs::remove_file(&command);
        let dir = dir.clone();
        let _ = window.eval_with_callback(js, move |result| {
            // Renamed when complete, so that the reader never sees half a file.
            let part = dir.join("result.part");
            let _ = std::fs::write(&part, result);
            let _ = std::fs::rename(&part, dir.join("result.json"));
        });
    });
}
