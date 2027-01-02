#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod files;
mod integrity;
mod lifecycle;
mod protocol;
mod reports;
mod supervisor;
#[cfg(any(test, all(windows, feature = "windows-validation")))]
mod validation;
mod windows_terms;

use files::Resource;
use lifecycle::{Action, Close, Lifecycle};
use protocol::{Failure, Format, Kind, Request};
use reports::{Preview, Source};
use serde_json::Value;
use std::sync::Arc;
use supervisor::Supervisor;
use tauri::{AppHandle, Manager, RunEvent, State, WebviewWindow};
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons};

struct Session {
    host: Arc<Supervisor>,
    lifecycle: Lifecycle,
    review: windows_terms::Review,
}

fn bundled(url: &tauri::Url) -> bool {
    let origin = matches!(
        (url.scheme(), url.host_str()),
        ("tauri", Some("localhost")) | ("http", Some("tauri.localhost"))
    );
    origin
        && url.port().is_none()
        && url.username().is_empty()
        && url.password().is_none()
        && matches!(url.path(), "" | "/" | "/index.html")
        && url.query().is_none()
}

// WebKit also checks child frames here. Allow the sandboxed inline report
// to load, but keep command validation restricted to the bundled app.
fn navigation(url: &tauri::Url) -> bool {
    bundled(url) || url.as_str() == "about:srcdoc"
}

fn validate_origin(window: &WebviewWindow) -> Result<(), Failure> {
    if window.label() != "main" || !window.url().is_ok_and(|url| bundled(&url)) {
        return Err(Failure::new(
            Kind::Request,
            "Use the installed Meridian window.",
        ));
    }
    Ok(())
}

fn validate(window: &WebviewWindow) -> Result<(), Failure> {
    validate_origin(window)?;
    window.state::<Session>().review.require_ready()
}

#[tauri::command]
async fn review_package(
    window: WebviewWindow,
    state: State<'_, Session>,
    decision: windows_terms::Decision,
) -> Result<Option<&'static str>, Failure> {
    validate_origin(&window)?;
    let close = matches!(decision, windows_terms::Decision::Decline);
    let revision = state.review.decide(decision)?;
    if close {
        window
            .close()
            .map_err(|_| Failure::new(Kind::Request, "Close this window to leave Meridian."))?;
    }
    Ok(revision)
}

async fn dispatch(host: Arc<Supervisor>, request: Request) -> Result<Value, Failure> {
    tauri::async_runtime::spawn_blocking(move || host.ask(request))
        .await
        .map_err(|_| Failure::worker())?
}

#[tauri::command]
async fn request(
    window: WebviewWindow,
    state: State<'_, Session>,
    message: Request,
) -> Result<Value, Failure> {
    validate(&window)?;
    let operation = state.lifecycle.begin(Action::from(&message))?;
    let test_session =
        cfg!(all(windows, feature = "windows-validation")) && matches!(&message, Request::Hello {});
    let result = dispatch(state.host.clone(), message).await;
    operation.observe(&result);
    if test_session {
        let mut startup = result?;
        startup["windows_validation"] = Value::Bool(true);
        Ok(startup)
    } else {
        result
    }
}

#[tauri::command]
fn draft(window: WebviewWindow, state: State<'_, Session>, present: bool) -> Result<(), Failure> {
    validate(&window)?;
    // The host needs only this flag. Prompt text stays in the renderer until review.
    state.lifecycle.set_draft(present);
    Ok(())
}

#[tauri::command]
async fn preview_report(
    window: WebviewWindow,
    state: State<'_, Session>,
    source: Source,
    format: Format,
) -> Result<Preview, Failure> {
    validate(&window)?;
    let operation = state.lifecycle.begin(Action::Read)?;
    let result = dispatch(state.host.clone(), source.request(format)).await;
    operation.observe(&result);
    Preview::from_reply(result?)
}

#[tauri::command]
async fn save_report(
    window: WebviewWindow,
    state: State<'_, Session>,
    source: Source,
    format: Format,
    digest: String,
) -> Result<bool, Failure> {
    validate(&window)?;
    reports::check_digest(&digest)?;
    let operation = state.lifecycle.begin(Action::Write)?;
    let result = dispatch(state.host.clone(), source.request(format)).await;
    operation.observe(&result);
    let reply = result?;
    tauri::async_runtime::spawn_blocking(move || {
        let content = Preview::from_reply(reply)?.verify(&digest)?;
        let ext = format.extension();
        let selected = window
            .dialog()
            .file()
            .set_parent(&window)
            .set_title("Save a redacted report")
            .set_file_name(format!("Meridian-report.{ext}"))
            .add_filter("Meridian report", &[ext])
            .blocking_save_file();
        let Some(file) = selected else {
            return Ok(false);
        };
        let mut path = file
            .into_path()
            .map_err(|_| Failure::new(Kind::File, "Choose a local folder."))?;
        if path.extension().is_none() {
            path.set_extension(ext);
        }
        files::save(&path, format, content.as_bytes())?;
        Ok(true)
    })
    .await
    .map_err(|_| Failure::new(Kind::File, "The save dialog closed unexpectedly."))?
}

#[tauri::command]
fn open_resource(window: WebviewWindow, resource: Resource) -> Result<(), Failure> {
    validate(&window)?;
    open::that_detached(resource.url()?).map_err(|_| {
        Failure::new(
            Kind::Request,
            "The default browser could not open this page.",
        )
    })
}

fn allow_close(app: &AppHandle) -> bool {
    let Some(window) = app.get_webview_window("main") else {
        return true;
    };
    match window.state::<Session>().lifecycle.close() {
        Close::Allow => true,
        Close::Wait => false,
        Close::Confirm { active, draft } => {
            let owner = window.clone();
            let mut note = String::new();
            if active {
                note.push_str("Meridian will stop its active operation. Saved trials stay in history. Ollama may keep working briefly.");
            }
            if draft {
                if active {
                    note.push_str("\n\n");
                }
                note.push_str("Your unsaved draft will be lost when this window closes.");
            }
            let leave = if active {
                "Stop and close"
            } else {
                "Discard and close"
            };
            window
                .dialog()
                .message(note)
                .title("Close Meridian?")
                .parent(&window)
                .buttons(MessageDialogButtons::OkCancelCustom(
                    leave.into(),
                    "Keep working".into(),
                ))
                .show(move |confirmed| {
                    let state = owner.state::<Session>();
                    state.lifecycle.confirm(confirmed);
                    if confirmed && owner.destroy().is_err() {
                        state.lifecycle.confirm(false);
                    }
                });
            false
        }
    }
}

fn main() {
    let context = tauri::generate_context!();
    #[cfg(all(windows, feature = "windows-validation"))]
    let context = {
        let mut isolated = context;
        validation::configure(isolated.config_mut());
        isolated
    };
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _, _| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.show();
                let _ = window.set_focus();
            }
        }))
        .plugin(tauri_plugin_dialog::init())
        .plugin(
            tauri::plugin::Builder::<tauri::Wry>::new("navigation")
                .on_navigation(|view, url| view.label() == "main" && navigation(url))
                .build(),
        )
        .setup(|app| {
            let root = app.path().resource_dir()?.join("resources").join("worker");
            app.manage(Session {
                host: Arc::new(Supervisor::new(root)),
                lifecycle: Lifecycle::default(),
                review: windows_terms::Review::new(),
            });
            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                if !allow_close(window.app_handle()) {
                    api.prevent_close();
                }
            }
        })
        .invoke_handler(tauri::generate_handler![
            review_package,
            request,
            preview_report,
            save_report,
            draft,
            open_resource
        ])
        .build(context)
        .expect("Unable to start the Meridian desktop host");
    app.run(|app, event| match event {
        RunEvent::ExitRequested { api, .. } => {
            if !allow_close(app) {
                api.prevent_exit();
            }
        }
        RunEvent::Exit => app.state::<Session>().host.shutdown(),
        _ => {}
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn inline_reports_can_load_but_are_not_a_command_origin() {
        let preview = tauri::Url::parse("about:srcdoc").unwrap();
        assert!(navigation(&preview));
        assert!(!bundled(&preview));
        for value in [
            "about:blank",
            "about:srcdoc?external",
            "about:srcdoc#fragment",
            "data:text/html,test",
        ] {
            assert!(!navigation(&tauri::Url::parse(value).unwrap()));
        }
    }

    #[test]
    fn external_pages_cannot_navigate_or_invoke() {
        for url in ["tauri://localhost/", "http://tauri.localhost/index.html"] {
            assert!(bundled(&tauri::Url::parse(url).unwrap()));
        }
        for url in [
            "https://example.org/",
            "tauri://other/",
            "http://localhost:5173/",
            "tauri://localhost/?external",
            "tauri://localhost/other",
            "http://tauri.localhost:8080/",
        ] {
            let url = tauri::Url::parse(url).unwrap();
            assert!(!navigation(&url));
            assert!(!bundled(&url));
        }
    }
}
