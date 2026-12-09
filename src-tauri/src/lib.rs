#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use serde::{Deserialize, Serialize};
use std::fs;
use std::path::PathBuf;

#[derive(Debug, Serialize)]
pub struct DesktopInfo {
    pub name: &'static str,
    pub version: &'static str,
    pub platform: String,
}

#[derive(Debug, Deserialize)]
pub struct SaveTextRequest {
    pub path: String,
    pub content: String,
}

#[tauri::command]
fn desktop_info() -> DesktopInfo {
    DesktopInfo {
        name: "NANO COMPOSER AI",
        version: env!("CARGO_PKG_VERSION"),
        platform: std::env::consts::OS.to_string(),
    }
}

#[tauri::command]
fn read_text_file(path: String) -> Result<String, String> {
    fs::read_to_string(path).map_err(|error| error.to_string())
}

#[tauri::command]
fn write_text_file(request: SaveTextRequest) -> Result<(), String> {
    let path = PathBuf::from(&request.path);
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|error| error.to_string())?;
    }
    fs::write(path, request.content).map_err(|error| error.to_string())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_fs::init())
        .invoke_handler(tauri::generate_handler![desktop_info, read_text_file, write_text_file])
        .run(tauri::generate_context!())
        .expect("error while running Nano Composer AI");
}
