#[path = "src/integrity.rs"]
mod integrity;

use std::{env, path::Path};

fn main() {
    let worker = Path::new("resources/worker");
    println!("cargo:rerun-if-changed=resources/worker");
    println!("cargo:rerun-if-changed=src/integrity.rs");
    let expected = integrity::fingerprint(worker)
        .expect("Build the packaged Python worker before compiling the desktop host");
    println!("cargo:rustc-env=MERIDIAN_WORKER_SHA256={expected}");
    tauri_build::build();

    // Tauri updates files in place. A file removed from the worker on an
    // incremental build can remain beside the executable and prevent startup.
    // Match tauri-build's lookup for both stable and split Cargo build paths.
    let out = env::var_os("OUT_DIR").expect("Cargo build directory");
    let target = Path::new(&out)
        .ancestors()
        .find(|dir| dir.file_name().is_some_and(|name| name == "build"))
        .and_then(Path::parent)
        .expect("Locate the desktop build output");
    let staged = integrity::fingerprint(&target.join(worker))
        .expect("Check the staged worker in the desktop build output");
    assert_eq!(
        staged, expected,
        "The staged worker differs from the packaged worker. Rebuild with an empty CARGO_TARGET_DIR."
    );
}
