#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod files;
mod integrity;
mod protocol;
mod reports;
mod supervisor;

use files::Resource;
use protocol::{Failure, Format, Kind, Request};
use reports::{Preview, Source};
use serde_json::Value;
use std::sync::{
    atomic::{AtomicBool, Ordering},
    Arc,
};
use supervisor::Supervisor;
use tauri::{Manager, RunEvent, State, WebviewWindow};
use tauri_plugin_dialog::{DialogExt, MessageDialogButtons};

struct Session {
    host: Arc<Supervisor>,
    running: AtomicBool,
    closing: AtomicBool,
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

fn validate(window: &WebviewWindow) -> Result<(), Failure> {
    if window.label() != "main" || !window.url().is_ok_and(|url| bundled(&url)) {
        return Err(Failure::new(
            Kind::Request,
            "Use the installed Meridian window.",
        ));
    }
    Ok(())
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
    let starting = matches!(message, Request::Start { .. } | Request::Download { .. });
    let activity = matches!(message, Request::Activity {} | Request::Cancel { .. });
    let reply = dispatch(state.host.clone(), message).await?;
    if starting {
        state.running.store(true, Ordering::Release);
    } else if activity {
        let busy = reply["run"]["owned"] == true || reply["download"]["owned"] == true;
        state.running.store(busy, Ordering::Release);
    }
    Ok(reply)
}

#[tauri::command]
async fn preview_report(
    window: WebviewWindow,
    state: State<'_, Session>,
    source: Source,
    format: Format,
) -> Result<Preview, Failure> {
    validate(&window)?;
    let reply = dispatch(state.host.clone(), source.request(format)).await?;
    Preview::from_reply(reply)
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
    let reply = dispatch(state.host.clone(), source.request(format)).await?;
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

fn main() {
    let app = tauri::Builder::default()
        .plugin(tauri_plugin_single_instance::init(|app, _, _| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.show();
                let _ = window.set_focus();
            }
        }))
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri::plugin::Builder::<tauri::Wry>::new("navigation")
            .on_navigation(|view, url| view.label() == "main" && navigation(url)).build())
        .setup(|app| {
            let root = app.path().resource_dir()?.join("resources").join("worker");
            app.manage(Session {
                host: Arc::new(Supervisor::new(root)),
                running: AtomicBool::new(false), closing: AtomicBool::new(false),
            });
            Ok(())
        })
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested {api,..} = event {
                let state = window.state::<Session>();
                if state.running.load(Ordering::Acquire) {
                    api.prevent_close();
                    if state.closing.swap(true, Ordering::AcqRel) {
                        return;
                    }
                    let owner = window.clone();
                    window.dialog().message("The active operation will stop. Saved trials will stay in history. Ollama may keep working briefly.")
                        .title("Close Meridian?").parent(window)
                        .buttons(MessageDialogButtons::OkCancelCustom("Stop and close".into(),"Keep working".into()))
                        .show(move |confirmed| {
                            owner.state::<Session>().closing.store(false, Ordering::Release);
                            if confirmed {
                                let _ = owner.destroy();
                            }
                        });
                }
            }
        })
        .invoke_handler(tauri::generate_handler![request, preview_report, save_report, open_resource])
        .build(tauri::generate_context!())
        .expect("Unable to start the Meridian desktop host");
    app.run(|app, event| {
        if matches!(event, RunEvent::Exit) {
            app.state::<Session>().host.shutdown();
        }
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
