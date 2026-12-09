# Nano Composer AI — Test and validation note

The repository provides the source structure for a Tauri 2 shell and Windows installer targets. A signed installer cannot be produced in a Linux-only source environment or in the absence of Rust, Tauri CLI, Windows SDK, and Visual Studio Build Tools. Building `cargo test` verifies the native shell where those dependencies are installed; `npm run tauri:build` generates Windows NSIS/MSI packages on a Windows build host.
