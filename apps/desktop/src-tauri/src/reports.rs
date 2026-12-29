//! Report bytes originate in the worker. The renderer can only select evidence
//! and return the digest of its preview, never a path or bytes to write.

use crate::protocol::{lower_hex, Failure, Format, Kind, Request};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use sha2::{Digest, Sha256};

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "lowercase", deny_unknown_fields)]
pub enum Source {
    Run { id: String },
    Comparison { ids: Vec<String>, method: String },
}

impl Source {
    pub fn request(self, format: Format) -> Request {
        match self {
            Self::Run { id } => Request::Export { id, format },
            Self::Comparison { ids, method } => Request::ExportComparison {
                ids,
                method,
                format,
            },
        }
    }
}

#[derive(Serialize)]
pub struct Preview {
    content: String,
    digest: String,
}

impl Preview {
    pub fn from_reply(reply: Value) -> Result<Self, Failure> {
        let Value::Object(mut fields) = reply else {
            return Err(Failure::worker());
        };
        let Some(Value::String(content)) = fields.remove("content") else {
            return Err(Failure::worker());
        };
        if !fields.is_empty() || content.is_empty() {
            return Err(Failure::worker());
        }
        let digest = format!("{:x}", Sha256::digest(content.as_bytes()));
        Ok(Self { content, digest })
    }

    pub fn verify(self, expected: &str) -> Result<String, Failure> {
        if self.digest != expected {
            return Err(Failure::new(
                Kind::Request,
                "The report has changed. Preview it again before saving.",
            ));
        }
        Ok(self.content)
    }
}

pub fn check_digest(digest: &str) -> Result<(), Failure> {
    if !lower_hex(digest, 64) {
        return Err(Failure::new(
            Kind::Request,
            "Open a fresh preview before saving this report.",
        ));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn requests_keep_the_reference_first_and_preserve_single_run_exports() {
        let first = "b".repeat(32);
        let last = "a".repeat(32);
        let method = "paired-observed-v2";
        for (input, expected) in [
            (
                json!({"kind":"run","id":first}),
                json!({"op":"export","args":{"id":first,"format":"html"}}),
            ),
            (
                json!({"kind":"comparison","ids":[first,last],"method":method}),
                json!({"op":"export_comparison","args":{"ids":[first,last],"method":method,"format":"html"}}),
            ),
        ] {
            let source: Source = serde_json::from_value(input).unwrap();
            let message = source.request(Format::Html).encode(1).unwrap();
            let actual: Value = serde_json::from_slice(&message).unwrap();
            assert_eq!(actual["op"], expected["op"]);
            assert_eq!(actual["args"], expected["args"]);
        }
    }

    #[test]
    fn export_accepts_only_bounded_evidence_selections() {
        let a = "a".repeat(32);
        let b = "b".repeat(32);
        for input in [
            json!({"kind":"run","id":a,"content":"untrusted"}),
            json!({"kind":"run","id":a,"path":"output.json"}),
            json!({"kind":"run","id":"../private"}),
            json!({"kind":"other","id":a}),
            json!({"kind":"comparison","ids":[a,b],"method":"v2","path":"output.json"}),
            json!({"kind":"comparison","ids":[a,a],"method":"v2"}),
            json!({"kind":"comparison","ids":[a],"method":"v2"}),
            json!({"kind":"comparison","ids":[a,b],"method":"x".repeat(65)}),
            json!({"kind":"comparison","ids":[a,b],"method":"/private"}),
            json!({"kind":"comparison","ids":[a,b],"method":""}),
            json!({"kind":"comparison","ids":[a,b]}),
        ] {
            if let Ok(source) = serde_json::from_value::<Source>(input) {
                assert!(source.request(Format::Csv).encode(1).is_err());
            }
        }
    }

    #[test]
    fn saving_checks_the_exact_preview_bytes_including_line_endings() {
        let data = "Prøve\r\nΣ";
        let digest = "23081f482f5337985edf1cdf40540ce54ba6a294caf905aaa9115c13ec2427bd";
        let preview = Preview::from_reply(json!({"content":data})).unwrap();
        assert_eq!(
            serde_json::to_value(&preview).unwrap(),
            json!({"content":data,"digest":digest})
        );
        assert!(check_digest(digest).is_ok());
        assert_eq!(preview.verify(digest).unwrap().as_bytes(), data.as_bytes());
        let changed = Preview::from_reply(json!({"content":"Prøve\nΣ"})).unwrap();
        assert!(changed.verify(digest).is_err());
        for bad in [
            "".into(),
            digest.to_uppercase(),
            "g".repeat(64),
            "a".repeat(63),
        ] {
            assert!(check_digest(&bad).is_err());
        }
        for bad in [json!({}), json!({"content":1}), json!({"content":""})] {
            assert!(Preview::from_reply(bad).is_err());
        }
    }
}
