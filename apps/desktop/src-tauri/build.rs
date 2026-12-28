#[path = "src/integrity.rs"]
mod integrity;

fn main() {
    let worker = std::path::Path::new("resources/worker");
    println!("cargo:rerun-if-changed=resources/worker");
    println!("cargo:rerun-if-changed=src/integrity.rs");
    let expected = integrity::fingerprint(worker)
        .expect("Build the packaged Python worker before compiling the desktop host");
    println!("cargo:rustc-env=MERIDIAN_WORKER_SHA256={expected}");
    tauri_build::build();
}
