//! Dedicated Windows field-test build. The renderer cannot select a profile.
use std::{
    fs, io,
    path::{Path, PathBuf},
};
use tauri::utils::config::Config;

pub fn configure(config: &mut Config) {
    // This identifier scopes WebView2 storage, preferences and the singleton.
    config.identifier = "com.ahmetrida.meridian.validation".into();
    for window in &mut config.app.windows {
        window.title = "Meridian Inference Lab - Windows test build".into();
    }
}

fn directory(path: &Path) -> io::Result<()> {
    match fs::create_dir(path) {
        Ok(()) => return Ok(()),
        Err(e) if e.kind() == io::ErrorKind::AlreadyExists => {}
        Err(e) => return Err(e),
    }
    let info = fs::symlink_metadata(path)?;
    #[cfg(windows)]
    let redirected = {
        use std::os::windows::fs::MetadataExt;
        info.file_attributes() & 0x400 != 0 // FILE_ATTRIBUTE_REPARSE_POINT includes junctions.
    };
    #[cfg(not(windows))]
    let redirected = info.is_symlink();
    if !info.is_dir() || redirected {
        return Err(io::Error::other("Expected a private test folder"));
    }
    Ok(())
}

pub fn profile(base: &Path) -> io::Result<PathBuf> {
    if !base.is_absolute() || !base.is_dir() {
        return Err(io::Error::other("Missing local application data folder"));
    }
    let path = base.join("MeridianValidation");
    directory(&path)?;
    directory(&path.join("LocalInferenceLab"))?;
    Ok(path)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn separate_identifier_and_profile_leave_the_ordinary_history_intact() {
        let mut config = Config::default();
        config.app.windows.push(Default::default());
        configure(&mut config);
        assert_eq!(config.identifier, "com.ahmetrida.meridian.validation");
        assert!(config
            .app
            .windows
            .last()
            .unwrap()
            .title
            .contains("Windows test build"));

        let tmp = tempfile::tempdir().unwrap();
        let original = tmp.path().join("LocalInferenceLab");
        fs::create_dir(&original).unwrap();
        fs::write(original.join("history.sqlite3"), b"private").unwrap();
        let isolated = profile(tmp.path()).unwrap();
        assert_eq!(profile(tmp.path()).unwrap(), isolated);
        assert_eq!(isolated, tmp.path().join("MeridianValidation"));
        assert!(isolated.join("LocalInferenceLab").is_dir());
        assert_eq!(
            fs::read(original.join("history.sqlite3")).unwrap(),
            b"private"
        );
    }

    #[test]
    fn unavailable_locations_never_fall_back_to_ordinary_history() {
        assert!(profile(Path::new("")).is_err());
        assert!(profile(Path::new("relative")).is_err());
        let tmp = tempfile::tempdir().unwrap();
        let occupied = tmp.path().join("MeridianValidation");
        fs::write(&occupied, b"existing file").unwrap();
        assert!(profile(tmp.path()).is_err());
        assert_eq!(fs::read(&occupied).unwrap(), b"existing file");
        assert!(!tmp.path().join("LocalInferenceLab").exists());
    }

    #[cfg(unix)]
    #[test]
    fn redirected_history_cannot_alias_a_normal_profile() {
        let tmp = tempfile::tempdir().unwrap();
        let root = tmp.path().join("MeridianValidation");
        fs::create_dir(&root).unwrap();
        std::os::unix::fs::symlink(tmp.path(), root.join("LocalInferenceLab")).unwrap();
        assert!(profile(tmp.path()).is_err());
    }
}
