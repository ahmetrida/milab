//! Serialize desktop operations with native close and quit requests.
//! A start needs protection before its acknowledgement reaches the window.
use crate::protocol::{Failure, Kind, Request};
use serde_json::Value;
use std::sync::{Mutex, MutexGuard};

#[derive(Debug, Copy, Clone, PartialEq, Eq)]
pub enum Action {
    Start,
    Activity,
    Hello,
    Write,
    Read,
}

impl From<&Request> for Action {
    fn from(request: &Request) -> Self {
        match request {
            Request::Start { .. } | Request::Download { .. } => Self::Start,
            Request::Activity {} | Request::Cancel { .. } => Self::Activity,
            Request::Hello {} => Self::Hello,
            Request::Delete { .. } | Request::Rename { .. } | Request::SaveComparison { .. } => {
                Self::Write
            }
            _ => Self::Read,
        }
    }
}

#[derive(Default, Debug, PartialEq, Eq)]
enum Phase {
    #[default]
    Open,
    Confirming,
    Exiting,
}

#[derive(Debug, PartialEq, Eq)]
pub enum Close {
    Allow,
    Wait,
    Confirm { active: bool, draft: bool },
}

#[derive(Default)]
struct Status {
    phase: Phase,
    pending: Option<Action>,
    owned: bool,
    draft: bool,
}

#[derive(Default)]
pub struct Lifecycle(Mutex<Status>);

pub struct Operation<'a>(&'a Lifecycle);

fn owns_work(activity: &Value) -> bool {
    activity["run"]["owned"] == true || activity["download"]["owned"] == true
}

impl Lifecycle {
    fn status(&self) -> MutexGuard<'_, Status> {
        self.0.lock().unwrap_or_else(|e| e.into_inner())
    }

    pub fn begin(&self, action: Action) -> Result<Operation<'_>, Failure> {
        let mut state = self.status();
        if state.pending.is_some()
            || state.phase == Phase::Exiting
            || (state.phase == Phase::Confirming && matches!(action, Action::Start | Action::Write))
        {
            return Err(Failure::new(
                Kind::Busy,
                "Finish the current operation or close dialog first.",
            ));
        }
        state.pending = Some(action);
        Ok(Operation(self))
    }

    pub fn set_draft(&self, present: bool) {
        self.status().draft = present;
    }

    pub fn close(&self) -> Close {
        let mut state = self.status();
        match state.phase {
            Phase::Exiting => return Close::Allow,
            Phase::Confirming => return Close::Wait,
            Phase::Open => {}
        }
        // Never tear down a save dialog, an atomic file write or a history edit.
        if state.pending == Some(Action::Write) {
            return Close::Wait;
        }
        let active = state.owned || state.pending == Some(Action::Start);
        if active || state.draft {
            state.phase = Phase::Confirming;
            return Close::Confirm {
                active,
                draft: state.draft,
            };
        }
        state.phase = Phase::Exiting;
        Close::Allow
    }

    pub fn confirm(&self, leave: bool) {
        let mut state = self.status();
        state.phase = if leave { Phase::Exiting } else { Phase::Open };
    }
}

impl Operation<'_> {
    pub fn observe(&self, reply: &Result<Value, Failure>) {
        let mut state = self.0.status();
        match reply {
            Ok(value) => match state.pending {
                Some(Action::Start) => state.owned = true,
                Some(Action::Activity) => state.owned = owns_work(value),
                Some(Action::Hello) => state.owned = owns_work(&value["activity"]),
                _ => {}
            },
            // The supervisor discards a lost child before returning this error.
            Err(error) if matches!(error.kind, Kind::Worker) => state.owned = false,
            _ => {}
        }
    }
}

impl Drop for Operation<'_> {
    fn drop(&mut self) {
        self.0.status().pending = None;
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn closing_during_start_prompts_once_and_rejects_new_work_until_resolved() {
        let state = Lifecycle::default();
        let launch = state.begin(Action::Start).unwrap();
        assert_eq!(
            state.close(),
            Close::Confirm {
                active: true,
                draft: false
            }
        );
        assert_eq!(state.close(), Close::Wait);
        launch.observe(&Ok(json!({"id":"started"})));
        drop(launch);
        assert!(state.begin(Action::Start).is_err());
        assert!(state.begin(Action::Write).is_err());
        state.confirm(false);
        assert_eq!(
            state.close(),
            Close::Confirm {
                active: true,
                draft: false
            }
        );
        state.confirm(true);
        assert_eq!(state.close(), Close::Allow);
        assert!(state.begin(Action::Activity).is_err());
    }

    #[test]
    fn an_observer_cannot_stop_another_session_and_held_writes_prevent_exit() {
        let state = Lifecycle::default();
        state
            .begin(Action::Hello)
            .unwrap()
            .observe(&Ok(json!({"activity":{"run":{"owned":false}}})));
        let saving = state.begin(Action::Write).unwrap();
        assert_eq!(state.close(), Close::Wait);
        assert!(state.begin(Action::Start).is_err());
        drop(saving);
        assert_eq!(state.close(), Close::Allow);
    }

    #[test]
    fn loss_of_the_worker_clears_ownership_but_keeps_draft_protection() {
        let state = Lifecycle::default();
        state
            .begin(Action::Activity)
            .unwrap()
            .observe(&Ok(json!({"download":{"owned":true}})));
        state.set_draft(true);
        assert_eq!(
            state.close(),
            Close::Confirm {
                active: true,
                draft: true
            }
        );
        state.confirm(false);
        state
            .begin(Action::Read)
            .unwrap()
            .observe(&Err(Failure::worker()));
        assert_eq!(
            state.close(),
            Close::Confirm {
                active: false,
                draft: true
            }
        );
        state.confirm(false);
        state.set_draft(false);
        assert_eq!(state.close(), Close::Allow);
    }
}
