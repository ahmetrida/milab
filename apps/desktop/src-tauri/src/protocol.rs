use serde::{Deserialize, Serialize};
use serde_json::Value;

pub const VERSION: u8 = 1;
pub const MAX_REQUEST: usize = 2 * 1024 * 1024;
pub const MAX_REPLY: usize = 16 * 1024 * 1024;

#[derive(Debug, Clone, Copy, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Format {
    Json,
    Csv,
    Html,
}

impl Format {
    pub fn extension(self) -> &'static str {
        match self {
            Self::Json => "json",
            Self::Csv => "csv",
            Self::Html => "html",
        }
    }
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct Selection {
    model: String,
    digest: String,
    preset: Option<String>,
    custom: Vec<String>,
    repeats: u8,
    output_tokens: u16,
    context_length: u16,
    temperature: f64,
    seed: i32,
    think: Option<bool>,
    observe_runtime: bool,
    cold_start: bool,
    request_timeout: u16,
    run_timeout: u16,
}

#[derive(Debug, Deserialize, Serialize, Default)]
#[serde(rename_all = "lowercase")]
pub enum Order {
    #[default]
    Newest,
    Oldest,
}

#[derive(Debug, Deserialize, Serialize, Default)]
#[serde(rename_all = "lowercase")]
pub enum Status {
    #[default]
    All,
    Complete,
    Running,
    Failed,
    Cancelled,
    Interrupted,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Item {
    Run,
    Comparison,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(
    tag = "op",
    content = "args",
    rename_all = "snake_case",
    deny_unknown_fields
)]
pub enum Request {
    Hello {},
    Connect {
        terms: bool,
        usage: bool,
    },
    Refresh {},
    Estimate {
        prompts: u16,
        repeats: u8,
        cold_start: bool,
    },
    Disconnect {},
    Review(Selection),
    Start {
        review_id: String,
    },
    Discard {
        review_id: String,
    },
    Activity {},
    Cancel {
        id: String,
    },
    History {
        query: String,
        offset: u32,
        #[serde(default)]
        order: Order,
        #[serde(default)]
        status: Status,
    },
    Comparisons {
        query: String,
        offset: u32,
        order: Order,
    },
    OpenComparison {
        id: String,
    },
    SaveComparison {
        title: String,
        ids: Vec<String>,
        method: String,
    },
    Rename {
        kind: Item,
        id: String,
        title: String,
        revision: String,
    },
    ReviewDelete {
        kind: Item,
        id: String,
    },
    Delete {
        token: String,
        confirm: bool,
        include_linked: bool,
    },
    DiscardDelete {
        token: String,
    },
    Detail {
        id: String,
    },
    Compare {
        ids: Vec<String>,
    },
    Download {
        tag: String,
        manifest: String,
        confirm: bool,
    },
    // Only the native preview and save commands can construct these requests.
    #[serde(skip_deserializing)]
    Export {
        id: String,
        format: Format,
    },
    #[serde(skip_deserializing)]
    ExportComparison {
        ids: Vec<String>,
        method: String,
        format: Format,
    },
}

#[derive(Serialize)]
struct Message<'a> {
    v: u8,
    id: u64,
    #[serde(flatten)]
    request: &'a Request,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Reply {
    pub id: u64,
    pub v: u8,
    pub result: Option<Value>,
    pub error: Option<String>,
}

#[derive(Clone, Copy, Debug, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Kind {
    Request,
    Busy,
    Worker,
    Integrity,
    File,
}

#[derive(Debug, Serialize)]
pub struct Failure {
    pub kind: Kind,
    pub message: String,
}

impl Failure {
    pub fn new(kind: Kind, message: &str) -> Self {
        Self {
            kind,
            message: message.to_owned(),
        }
    }

    pub fn worker() -> Self {
        Self::new(Kind::Worker, "Meridian lost contact with the local worker. Reconnect and check saved results before retrying.")
    }
}

pub fn lower_hex(value: &str, size: usize) -> bool {
    value.len() == size
        && value
            .bytes()
            .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
}

pub fn valid_id(id: &str) -> bool {
    lower_hex(id, 32)
}

fn valid_method(method: &str) -> bool {
    (1..=64).contains(&method.len())
        && method
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"-_.".contains(&b))
}

fn valid_title(title: &str) -> bool {
    !title.trim().is_empty() && title.chars().count() <= 80 && !title.chars().any(char::is_control)
}

fn valid_selection(ids: &[String]) -> bool {
    (2..=5).contains(&ids.len())
        && ids
            .iter()
            .enumerate()
            .all(|(i, id)| valid_id(id) && !ids[..i].contains(id))
}

impl Request {
    pub fn encode(&self, id: u64) -> Result<Vec<u8>, Failure> {
        let valid = match self {
            Request::Review(plan) => {
                plan.custom.len() <= 100
                    && plan.custom.iter().all(|s| s.chars().count() <= 16_000)
                    && plan.model.len() <= 254
                    && plan.digest.len() <= 128
                    && plan.preset.as_ref().is_none_or(|p| p.len() <= 96)
            }
            Request::Cancel { id }
            | Request::Detail { id }
            | Request::ReviewDelete { id, .. }
            | Request::DiscardDelete { token: id }
            | Request::OpenComparison { id }
            | Request::Export { id, .. }
            | Request::Start { review_id: id }
            | Request::Discard { review_id: id } => valid_id(id),
            Request::Compare { ids } => valid_selection(ids),
            Request::ExportComparison { ids, method, .. } => {
                valid_selection(ids) && valid_method(method)
            }
            Request::SaveComparison { ids, method, title } => {
                valid_selection(ids) && valid_title(title) && valid_method(method)
            }
            Request::Rename {
                id,
                title,
                revision,
                ..
            } => valid_id(id) && valid_id(revision) && valid_title(title),
            Request::Delete { token, confirm, .. } => *confirm && valid_id(token),
            Request::History { query, .. } | Request::Comparisons { query, .. } => {
                query.chars().count() <= 128
            }
            Request::Download {
                tag,
                manifest,
                confirm,
            } => *confirm && tag.len() <= 254 && manifest.len() == 64,
            _ => true,
        };
        if !valid {
            return Err(Failure::new(
                Kind::Request,
                "Check your selection and try again.",
            ));
        }
        let mut packet = serde_json::to_vec(&Message {
            v: VERSION,
            id,
            request: self,
        })
        .map_err(|_| Failure::new(Kind::Request, "This request cannot be encoded."))?;
        packet.push(b'\n');
        if packet.len() > MAX_REQUEST {
            return Err(Failure::new(
                Kind::Request,
                "This request exceeds the desktop size limit.",
            ));
        }
        Ok(packet)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn renderer_cannot_supply_an_id_version_path_or_raw_export_command() {
        for msg in [
            json!({"op":"hello","args":{},"id":7}),
            json!({"op":"hello","args":{},"v":2}),
            json!({"op":"history","args":{"query":"","offset":0,"path":"/tmp"}}),
            json!({"op":"export","args":{"id":"f".repeat(32),"format":"json"}}),
            json!({"op":"export_comparison","args":{
                "ids":["a".repeat(32),"b".repeat(32)],"method":"paired-observed-v2","format":"csv"
            }}),
            json!({"op":"shell","args":{}}),
        ] {
            assert!(serde_json::from_value::<Request>(msg).is_err());
        }
    }

    #[test]
    fn history_edits_need_distinct_runs_and_deletion_cannot_accept_a_path_or_run_id() {
        let key = "a".repeat(32);
        for value in [
            json!({"op":"delete","args":{"id":key,"confirm":true,"include_linked":false}}),
            json!({"op":"delete","args":{"token":key,"confirm":true,"path":"/tmp","include_linked":true}}),
            json!({"op":"review_delete","args":{"kind":"profile","id":key}}),
        ] {
            assert!(serde_json::from_value::<Request>(value).is_err());
        }
        for request in [
            Request::SaveComparison {
                ids: vec![key.clone(); 2],
                title: "Test".into(),
                method: "method".into(),
            },
            Request::Rename {
                kind: Item::Run,
                id: key.clone(),
                revision: key.clone(),
                title: "a\nb".into(),
            },
            Request::Delete {
                token: key,
                confirm: false,
                include_linked: false,
            },
        ] {
            assert!(request.encode(1).is_err());
        }
    }

    #[test]
    fn host_supplies_the_envelope_and_limits_selections() {
        let encoded = Request::Hello {}.encode(18).unwrap();
        assert_eq!(encoded.last(), Some(&b'\n'));
        assert_eq!(
            serde_json::from_slice::<Value>(&encoded).unwrap(),
            json!({"v":1,"id":18,"op":"hello","args":{}})
        );
        assert!(Request::Detail {
            id: "../private".into()
        }
        .encode(1)
        .is_err());
        assert!(Request::Compare {
            ids: vec!["a".repeat(32); 6]
        }
        .encode(1)
        .is_err());
    }
}
