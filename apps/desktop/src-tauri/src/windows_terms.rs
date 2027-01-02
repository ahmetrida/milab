//! Portable Windows only. A receipt records a document revision, never an identity.
//! The installed app presents the component conditions in setup instead.
use crate::protocol::{lower_hex, Failure, Kind};
use serde::Deserialize;
use std::{
    fs,
    io::{self, Read, Write},
    path::{Path, PathBuf},
    sync::Mutex,
};

#[derive(Deserialize)]
#[serde(tag = "choice", rename_all = "lowercase", deny_unknown_fields)]
pub enum Decision {
    Inspect,
    Accept { revision: String },
    Decline,
}

#[derive(PartialEq)]
enum Phase {
    Unchecked,
    Presented,
    Ready,
    Closed,
}

pub struct Review {
    // None is reserved for ordinary builds. A missing test location fails closed.
    base: Option<PathBuf>,
    phase: Mutex<Phase>,
}

fn unavailable() -> Failure {
    Failure::new(
        Kind::File,
        "Meridian could not check or save the Windows review. Check access to local app data and available space. Your benchmark history has not been opened.",
    )
}

fn revision() -> &'static str {
    // The package builder checks this hash against the full rendered text.
    include_str!("../../windows/document-hashes.txt")
        .lines()
        .find_map(|s| s.strip_suffix("  01-terms.txt"))
        .filter(|s| lower_hex(s, 64))
        .expect("Review the Windows terms and regenerate their SHA-256 entry")
}

fn redirected(info: &fs::Metadata) -> bool {
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        info.file_attributes() & 0x400 != 0
    }
    #[cfg(not(windows))]
    info.is_symlink()
}

fn receipt(base: &Path) -> io::Result<PathBuf> {
    if !base.is_absolute() || !base.is_dir() {
        return Err(io::Error::other("Missing local application data folder"));
    }
    let folder = base.join("MeridianValidation");
    match fs::symlink_metadata(&folder) {
        Ok(info) if !info.is_dir() || redirected(&info) => {
            return Err(io::Error::other("Invalid Windows test folder"));
        }
        Err(e) if e.kind() != io::ErrorKind::NotFound => return Err(e),
        _ => {}
    }
    Ok(folder.join(format!("windows-terms-{}.txt", revision())))
}

fn recorded(path: &Path) -> io::Result<bool> {
    let info = match fs::symlink_metadata(path) {
        Err(e) if e.kind() == io::ErrorKind::NotFound => return Ok(false),
        result => result?,
    };
    if !info.is_file() || redirected(&info) || info.len() != 64 {
        return Err(io::Error::other("Invalid Windows review file"));
    }
    let mut buffer = [0; 64];
    fs::File::open(path)?.read_exact(&mut buffer)?;
    if buffer != revision().as_bytes() {
        return Err(io::Error::other("Invalid Windows review revision"));
    }
    Ok(true)
}

fn record(base: &Path) -> io::Result<()> {
    let folder = base.join("MeridianValidation");
    let path = receipt(base)?;
    if !folder.exists() {
        fs::create_dir(&folder)?;
    }
    let mut file = tempfile::NamedTempFile::new_in(&folder)?;
    file.write_all(revision().as_bytes())?;
    file.as_file().sync_all()?;
    file.persist_noclobber(path)?;
    Ok(())
}

impl Review {
    pub fn new() -> Self {
        let base = cfg!(all(windows, feature = "windows-validation"))
            .then(|| std::env::var_os("LOCALAPPDATA").unwrap_or_default().into());
        Self::for_location(base)
    }

    fn for_location(base: Option<PathBuf>) -> Self {
        let phase = Mutex::new(if base.is_some() {
            Phase::Unchecked
        } else {
            Phase::Ready
        });
        Self { base, phase }
    }

    pub fn require_ready(&self) -> Result<(), Failure> {
        if *self.phase.lock().map_err(|_| unavailable())? != Phase::Ready {
            return Err(Failure::new(
                Kind::Request,
                "Review the Windows component conditions first.",
            ));
        }
        Ok(())
    }

    pub fn decide(&self, decision: Decision) -> Result<Option<&'static str>, Failure> {
        let mut phase = self.phase.lock().map_err(|_| unavailable())?;
        let reject = || {
            Failure::new(
                Kind::Request,
                "Reopen Meridian to review the current Windows conditions.",
            )
        };
        match decision {
            Decision::Inspect if *phase == Phase::Ready => return Ok(None),
            Decision::Inspect if *phase != Phase::Closed => {
                let base = self.base.as_ref().ok_or_else(reject)?;
                if !receipt(base)
                    .and_then(|path| recorded(&path))
                    .map_err(|_| unavailable())?
                {
                    *phase = Phase::Presented;
                    return Ok(Some(revision()));
                }
                *phase = Phase::Ready;
            }
            Decision::Accept { revision: seen }
                if *phase == Phase::Presented && seen == revision() =>
            {
                record(self.base.as_ref().ok_or_else(reject)?).map_err(|_| unavailable())?;
                *phase = Phase::Ready;
            }
            Decision::Decline if *phase == Phase::Presented => *phase = Phase::Closed,
            _ => return Err(reject()),
        }
        Ok(None)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use Decision::*;

    fn accept() -> Decision {
        Accept {
            revision: revision().into(),
        }
    }

    #[test]
    fn only_a_reviewed_current_revision_opens_a_test_session() {
        let temp = tempfile::tempdir().unwrap();
        let base = temp.path();
        let start = || Review::for_location(Some(base.into()));
        let review = start();
        assert!(review.require_ready().is_err());
        assert!(review.decide(accept()).is_err());
        assert_eq!(review.decide(Inspect).unwrap(), Some(revision()));
        assert!(review
            .decide(Accept {
                revision: "previous".into()
            })
            .is_err());
        assert!(review.require_ready().is_err());
        review.decide(Decline).unwrap();
        assert!(review.decide(accept()).is_err());
        assert!(review.decide(Inspect).is_err());
        assert!(review.require_ready().is_err());
        assert_eq!(fs::read_dir(base).unwrap().count(), 0);

        let new = start();
        new.decide(Inspect).unwrap();
        new.decide(accept()).unwrap();
        new.require_ready().unwrap();
        assert_eq!(
            fs::read_to_string(receipt(base).unwrap()).unwrap(),
            revision()
        );
        assert_eq!(start().decide(Inspect).unwrap(), None);
        assert!(!base.join("MeridianValidation/LocalInferenceLab").exists());
    }

    #[test]
    fn ordinary_builds_and_missing_locations_are_distinct() {
        let ordinary = Review::for_location(None);
        assert_eq!(ordinary.decide(Inspect).unwrap(), None);
        ordinary.require_ready().unwrap();
        assert!(ordinary.decide(accept()).is_err());
        assert!(ordinary.decide(Decline).is_err());
        let missing = Review::for_location(Some(PathBuf::new()));
        assert!(missing.decide(Inspect).is_err());
        assert!(missing.require_ready().is_err());
    }

    #[test]
    fn other_revisions_and_damaged_or_conflicting_files_do_not_grant_consent() {
        let temp = tempfile::tempdir().unwrap();
        let base = temp.path();
        let start = || Review::for_location(Some(base.into()));
        let path = receipt(base).unwrap();
        let folder = path.parent().unwrap();
        fs::create_dir(folder).unwrap();
        fs::write(folder.join("windows-terms-earlier.txt"), revision()).unwrap();
        let review = start();
        assert_eq!(review.decide(Inspect).unwrap(), Some(revision()));
        fs::write(&path, "x".repeat(64)).unwrap();
        assert!(review.decide(accept()).is_err());
        assert!(review.require_ready().is_err());
        assert!(start().decide(Inspect).is_err());
        assert_eq!(fs::read_to_string(&path).unwrap(), "x".repeat(64));
    }

    #[cfg(unix)]
    #[test]
    fn redirected_review_cannot_write_into_an_ordinary_profile() {
        let temp = tempfile::tempdir().unwrap();
        let base = temp.path();
        let ordinary = base.join("LocalInferenceLab");
        fs::create_dir(&ordinary).unwrap();
        let review = Review::for_location(Some(base.into()));
        review.decide(Inspect).unwrap();
        std::os::unix::fs::symlink(&ordinary, base.join("MeridianValidation")).unwrap();
        assert!(review.decide(accept()).is_err());
        assert!(review.require_ready().is_err());
        assert_eq!(fs::read_dir(&ordinary).unwrap().count(), 0);
    }
}
