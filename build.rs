use std::{env, process::Command};

fn main() {
    for path in ["catalog.py", "operations.jsonl", "manifest.toml"] {
        println!("cargo:rerun-if-changed={path}");
    }
    let status = Command::new("python3")
        .args(["catalog.py", "--out", &env::var("OUT_DIR").unwrap()])
        .status()
        .expect("Python 3.11+ is required for the offline catalog build");
    assert!(status.success(), "check the n8n catalog");
}
