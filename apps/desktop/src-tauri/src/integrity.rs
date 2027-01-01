//! Fingerprint the entire one-folder worker, including native libraries and data.

use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{self, Read},
    path::Path,
};

fn visit(path: &Path, state: &mut Sha256) -> io::Result<()> {
    let mut entries = fs::read_dir(path)?.collect::<Result<Vec<_>, _>>()?;
    entries.sort_by_key(fs::DirEntry::file_name);
    state.update((entries.len() as u64).to_le_bytes());
    for entry in entries {
        let name = entry.file_name();
        let bytes = name
            .to_str()
            .ok_or_else(|| io::Error::other("Invalid resource name"))?
            .as_bytes();
        state.update((bytes.len() as u64).to_le_bytes());
        state.update(bytes);
        let kind = entry.file_type()?;
        if kind.is_dir() {
            state.update(b"D");
            visit(&entry.path(), state)?;
        } else if kind.is_file() {
            state.update(b"F");
            let mut input = fs::File::open(entry.path())?;
            state.update(input.metadata()?.len().to_le_bytes());
            let mut buffer = [0u8; 64 * 1024];
            loop {
                let n = input.read(&mut buffer)?;
                if n == 0 {
                    break;
                }
                state.update(&buffer[..n]);
            }
        } else {
            return Err(io::Error::other("Unexpected worker link or special file"));
        }
    }
    Ok(())
}

pub fn fingerprint(path: &Path) -> io::Result<String> {
    if !path.symlink_metadata()?.file_type().is_dir() {
        return Err(io::Error::other("Missing worker directory"));
    }
    let mut hash = Sha256::new();
    hash.update(b"meridian-worker-v1");
    visit(path, &mut hash)?;
    Ok(format!("{:x}", hash.finalize()))
}
