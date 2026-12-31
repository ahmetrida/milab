use crate::{
    integrity,
    protocol::{Failure, Kind, Reply, Request, MAX_REPLY, VERSION},
};
use serde_json::Value;
use std::{
    env,
    io::{self, BufRead, BufReader, Read, Write},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{mpsc, Mutex},
    thread,
    time::{Duration, Instant},
};

const EXPECTED: &str = env!("MERIDIAN_WORKER_SHA256");
const TIMEOUT: Duration = Duration::from_secs(20);
const GRACE: Duration = Duration::from_secs(5);

#[cfg(windows)]
const PROGRAM: &str = "meridian-worker.exe";
#[cfg(not(windows))]
const PROGRAM: &str = "meridian-worker";

type Exchange = (Vec<u8>, mpsc::Sender<Reply>);

fn verified_command(root: &Path) -> Result<Command, Failure> {
    let invalid = || {
        Failure::new(Kind::Integrity,
        "The local worker is missing or has changed. Reinstall the matching Meridian package before continuing.")
    };
    if !root.is_absolute() || integrity::fingerprint(root).map_err(|_| invalid())? != EXPECTED {
        return Err(invalid());
    }
    let executable = root.join(PROGRAM);
    if !executable.is_file() {
        return Err(invalid());
    }
    let mut command = Command::new(executable);
    command.current_dir(root).env_clear();
    for key in [
        "HOME",
        "XDG_DATA_HOME",
        "USERPROFILE",
        "LOCALAPPDATA",
        "APPDATA",
        "SYSTEMROOT",
        "WINDIR",
        "TEMP",
        "TMP",
        "TMPDIR",
        "LANG",
        "LC_ALL",
        "OLLAMA_MODELS",
    ] {
        if let Some(value) = env::var_os(key) {
            command.env(key, value);
        }
    }
    #[cfg(unix)]
    command.env("PATH", "/usr/bin:/bin:/usr/sbin:/sbin");
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x08000000); // CREATE_NO_WINDOW
        #[cfg(feature = "windows-validation")]
        {
            let base = env::var_os("LOCALAPPDATA")
                .map(PathBuf::from)
                .unwrap_or_default();
            let isolated = crate::validation::profile(&base).map_err(|_| {
                Failure::new(Kind::File, "The Windows test profile is unavailable. Check local folder access and free space.")
            })?;
            command.env("LOCALAPPDATA", isolated);
        }
        if let Some(root) = env::var_os("SystemRoot") {
            command.env("PATH", PathBuf::from(root).join("System32"));
        }
    }
    Ok(command)
}

fn read_reply(input: &mut impl BufRead) -> io::Result<Reply> {
    let mut frame = Vec::new();
    input
        .take((MAX_REPLY + 1) as u64)
        .read_until(b'\n', &mut frame)?;
    if frame.len() > MAX_REPLY || !frame.ends_with(b"\n") {
        return Err(io::Error::other("Invalid worker frame"));
    }
    serde_json::from_slice(&frame).map_err(io::Error::other)
}

struct Worker {
    child: Child,
    input: Option<mpsc::Sender<Exchange>>,
    sequence: u64,
}

impl Worker {
    fn launch(mut command: Command) -> Result<Self, Failure> {
        let child = command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|_| Failure::worker())?;
        let mut worker = Self {
            child,
            input: None,
            sequence: 0,
        };
        let mut stdin = worker.child.stdin.take().ok_or_else(Failure::worker)?;
        let mut stdout = BufReader::new(worker.child.stdout.take().ok_or_else(Failure::worker)?);
        let (send, requests) = mpsc::channel::<Exchange>();
        // Keep both blocking directions away from the host watchdog, including writes
        // of large custom workloads when a damaged worker stops reading.
        thread::Builder::new()
            .name("meridian-pipe".into())
            .spawn(move || {
                for (frame, respond) in requests {
                    if stdin.write_all(&frame).and_then(|_| stdin.flush()).is_err() {
                        break;
                    }
                    let Ok(reply) = read_reply(&mut stdout) else {
                        break;
                    };
                    if respond.send(reply).is_err() {
                        break;
                    }
                }
            })
            .map_err(|_| Failure::worker())?;
        worker.input = Some(send);
        Ok(worker)
    }

    fn ask(&mut self, request: Request) -> Result<Value, Failure> {
        self.sequence += 1;
        let data = request.encode(self.sequence)?;
        let (send, receive) = mpsc::channel();
        self.input
            .as_ref()
            .ok_or_else(Failure::worker)?
            .send((data, send))
            .map_err(|_| Failure::worker())?;
        let reply = receive
            .recv_timeout(TIMEOUT)
            .map_err(|_| Failure::worker())?;
        if reply.id != self.sequence || reply.v != VERSION {
            return Err(Failure::worker());
        }
        match (reply.result, reply.error) {
            (Some(data @ Value::Object(_)), None) => Ok(data),
            (None, Some(message)) if !message.is_empty() && message.len() <= 2048 => {
                Err(Failure::new(Kind::Request, &message))
            }
            _ => Err(Failure::worker()),
        }
    }
}

impl Drop for Worker {
    fn drop(&mut self) {
        self.input.take(); // close stdin and allow Python to finish its owned job
        let until = Instant::now() + GRACE;
        while Instant::now() < until {
            match self.child.try_wait() {
                Ok(Some(_)) => return,
                Ok(None) => thread::sleep(Duration::from_millis(40)),
                Err(_) => break,
            }
        }
        // Only the child handle created above. Never search for a process by name.
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

pub struct Supervisor {
    root: PathBuf,
    worker: Mutex<Option<Worker>>,
}

impl Supervisor {
    pub fn new(root: PathBuf) -> Self {
        Self {
            root,
            worker: Mutex::new(None),
        }
    }

    pub fn ask(&self, request: Request) -> Result<Value, Failure> {
        let mut slot = self.worker.try_lock().map_err(|_| {
            Failure::new(
                Kind::Busy,
                "Meridian is finishing the previous request. Try again in a moment.",
            )
        })?;
        if slot.is_none() {
            // After a lost reply only an explicit, read-only handshake can create
            // a new session. Queued work must not cross this boundary.
            if !matches!(request, Request::Hello {}) {
                return Err(Failure::worker());
            }
            *slot = Some(Worker::launch(verified_command(&self.root)?)?);
        }
        let result = slot.as_mut().ok_or_else(Failure::worker)?.ask(request);
        if matches!(
            &result,
            Err(Failure {
                kind: Kind::Worker,
                ..
            })
        ) {
            // A start may already have committed. Never replay an uncertain request.
            slot.take();
        }
        result
    }

    pub fn shutdown(&self) {
        if let Ok(mut slot) = self.worker.lock() {
            slot.take();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::{fs, io::Cursor};

    #[test]
    fn invalid_frames_and_untrusted_paths_fail_closed() {
        for frame in [b"{}".as_slice(), b"{}\n", b"not a reply\n"] {
            assert!(read_reply(&mut Cursor::new(frame)).is_err());
        }
        assert!(verified_command(Path::new("relative")).is_err());
        let folder = tempfile::tempdir().unwrap();
        fs::write(folder.path().join(PROGRAM), b"untrusted").unwrap();
        assert!(matches!(
            verified_command(folder.path()),
            Err(Failure {
                kind: Kind::Integrity,
                ..
            })
        ));
        let before = integrity::fingerprint(folder.path()).unwrap();
        fs::write(folder.path().join("lib"), b"extra").unwrap();
        assert_ne!(integrity::fingerprint(folder.path()).unwrap(), before);
    }

    #[test]
    fn a_lost_worker_cannot_be_replaced_by_a_pending_action() {
        let host = Supervisor::new(PathBuf::from("invalid"));
        for action in [
            Request::Activity {},
            Request::Start {
                review_id: "a".repeat(32),
            },
            Request::Connect {
                terms: true,
                usage: true,
            },
        ] {
            assert!(matches!(
                host.ask(action),
                Err(Failure {
                    kind: Kind::Worker,
                    ..
                })
            ));
        }
        assert!(host.worker.lock().unwrap().is_none());
        assert!(matches!(
            host.ask(Request::Hello {}),
            Err(Failure {
                kind: Kind::Integrity,
                ..
            })
        ));
    }

    #[test]
    fn a_dead_child_is_discarded_without_replaying_commands() {
        let folder = tempfile::tempdir().unwrap();
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("resources/worker");
        let mut command = verified_command(&root).unwrap();
        for key in ["HOME", "LOCALAPPDATA", "USERPROFILE", "XDG_DATA_HOME"] {
            command.env(key, folder.path());
        }
        let mut child = Worker::launch(command).unwrap();
        child.ask(Request::Hello {}).unwrap();
        child.child.kill().unwrap();
        child.child.wait().unwrap();
        let host = Supervisor {
            root,
            worker: Mutex::new(Some(child)),
        };
        assert!(matches!(
            host.ask(Request::Activity {}),
            Err(Failure {
                kind: Kind::Worker,
                ..
            })
        ));
        assert!(host.worker.lock().unwrap().is_none());
        assert!(matches!(
            host.ask(Request::Start {
                review_id: "a".repeat(32)
            }),
            Err(Failure {
                kind: Kind::Worker,
                ..
            })
        ));
        assert!(host.worker.lock().unwrap().is_none());
    }

    #[test]
    fn packaged_worker_serves_a_real_offline_profile_and_survives_a_rejected_command() {
        let folder = tempfile::tempdir().unwrap();
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("resources/worker");
        let mut command = verified_command(&root).unwrap();
        for key in ["HOME", "LOCALAPPDATA", "USERPROFILE", "XDG_DATA_HOME"] {
            command.env(key, folder.path());
        }
        let mut worker = Worker::launch(command).unwrap();
        let hello = worker.ask(Request::Hello {}).unwrap();
        assert_eq!(hello["workloads"].as_array().unwrap().len(), 44);
        assert!(hello["library"]["version"].is_null());
        assert!(worker
            .ask(Request::Connect {
                terms: false,
                usage: true
            })
            .is_err());
        let history = worker
            .ask(Request::History {
                query: String::new(),
                offset: 0,
                status: Default::default(),
                order: Default::default(),
            })
            .unwrap();
        assert_eq!(history["total"], 0);
        drop(worker);
    }
}
