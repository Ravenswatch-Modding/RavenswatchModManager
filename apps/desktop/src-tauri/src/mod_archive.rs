/// Only the main window can ask the user to select a local mod archive.
/// This grants no filesystem access; the CLI validates and installs the ZIP.
#[tauri::command]
pub async fn pick_mod_archive(
    window: tauri::WebviewWindow,
    title: String,
) -> Result<Option<String>, String> {
    if window.label() != "main" {
        return Err("mod imports are only available in the main window".into());
    }
    let selected = rfd::AsyncFileDialog::new()
        .set_parent(&window)
        .set_title(title)
        .add_filter("ZIP", &["zip"])
        .pick_file()
        .await;
    selected
        .map(|file| {
            file.path()
                .to_str()
                .map(str::to_owned)
                .ok_or_else(|| "the selected path is not valid UTF-8".into())
        })
        .transpose()
}
