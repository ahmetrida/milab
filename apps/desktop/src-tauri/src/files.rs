use crate::protocol::{Failure, Format, Kind};
use serde::Deserialize;
use std::{io::Write, path::Path};

pub fn save(path: &Path, format: Format, data: &[u8]) -> Result<(), Failure> {
    let failure = || {
        Failure::new(
            Kind::File,
            "Choose a new filename in a writable folder. Existing files are kept.",
        )
    };
    let directory = path.parent().ok_or_else(failure)?;
    let ext = format.extension();
    if !path
        .extension()
        .is_some_and(|e| e.eq_ignore_ascii_case(ext))
    {
        return Err(Failure::new(
            Kind::File,
            &format!("Choose a filename ending in .{ext}."),
        ));
    }
    let mut temporary = tempfile::NamedTempFile::new_in(directory).map_err(|_| failure())?;
    temporary.write_all(data).map_err(|_| failure())?;
    temporary.as_file().sync_all().map_err(|_| failure())?;
    // No overwrite, even if the target appeared after the native dialog closed.
    temporary.persist_noclobber(path).map_err(|_| failure())?;
    Ok(())
}

#[derive(Deserialize)]
#[serde(tag = "site", rename_all = "snake_case", deny_unknown_fields)]
pub enum Resource {
    Ollama,
    OllamaLicense,
    ModelImport,
    ModelFile,
    Models,
    Model { tag: String },
    Project,
    Releases,
    Security,
}

impl Resource {
    pub fn url(self) -> Result<String, Failure> {
        match self {
            Self::OllamaLicense => Ok("https://github.com/ollama/ollama/blob/main/LICENSE".into()),
            Self::ModelImport => Ok("https://docs.ollama.com/import".into()),
            Self::ModelFile => Ok("https://docs.ollama.com/modelfile".into()),
            Self::Ollama => Ok("https://ollama.com/download".into()),
            Self::Models => Ok("https://ollama.com/library".into()),
            Self::Model { tag }
                if !tag.is_empty()
                    && tag.len() <= 128
                    && !tag.contains("..")
                    && tag
                        .bytes()
                        .all(|b| b.is_ascii_alphanumeric() || b".:-_".contains(&b)) =>
            {
                Ok(format!("https://ollama.com/library/{tag}"))
            }
            Self::Project => Ok("https://github.com/ahmetrida/milab".into()),
            Self::Releases => Ok("https://github.com/ahmetrida/milab/releases".into()),
            Self::Security => Ok("https://github.com/ahmetrida/milab/security".into()),
            _ => Err(Failure::new(
                Kind::Request,
                "This destination is unavailable.",
            )),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn never_overwrite_or_change_the_report_type() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("report.json");
        assert!(save(&path, Format::Html, b"<h1>Hi</h1>").is_err());
        save(&path, Format::Json, b"{}").unwrap();
        assert!(save(&path, Format::Json, b"changed").is_err());
        assert_eq!(std::fs::read(path).unwrap(), b"{}");
    }

    #[test]
    fn external_pages_are_bounded() {
        for tag in [
            "../secret",
            "x?redirect=site",
            "a#note",
            "https://example.org",
        ] {
            assert!(Resource::Model {
                tag: tag.to_owned()
            }
            .url()
            .is_err());
        }
        assert_eq!(
            Resource::Model {
                tag: "qwen2.5:0.5b".into()
            }
            .url()
            .unwrap(),
            "https://ollama.com/library/qwen2.5:0.5b"
        );
    }
}
