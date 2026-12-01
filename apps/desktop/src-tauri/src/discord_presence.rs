//! Discord Rich Presence over the local Discord client's IPC socket.
//!
//! The protocol is small enough that a crate would add more than it saves:
//! connect to `discord-ipc-N` (a Unix socket, or a named pipe on Windows),
//! send frames of `[opcode u32 LE][length u32 LE][JSON]`, handshake once with
//! the application id, then send `SET_ACTIVITY`. Discord answers every frame,
//! and the answer is read and dropped so the pipe never fills up.
//!
//! Nothing here touches the network. If Discord is not running there is no
//! socket, the call returns `Ok(false)`, and the next update tries again.

use serde::Deserialize;
use serde_json::{json, Value};
use std::io::{Read, Write};
use std::sync::Mutex;

/// The "RSMM" Discord application (Developer Portal → General Information →
/// Application ID). Discord shows its name and icon as the activity. Public by
/// design: every OAuth URL and RPC handshake carries it.
const CLIENT_ID: &str = "1571932663286337628";

const OP_HANDSHAKE: u32 = 0;
const OP_FRAME: u32 = 1;
/// Discord's replies are a few hundred bytes; anything bigger is not Discord.
const MAX_REPLY: usize = 64 * 1024;

trait Pipe: Read + Write + Send {}
impl<T: Read + Write + Send> Pipe for T {}

static CONNECTION: Mutex<Option<Box<dyn Pipe>>> = Mutex::new(None);

#[derive(Deserialize)]
pub struct Activity {
    details: String,
    state: Option<String>,
    /// Unix seconds; Discord shows "elapsed" from it.
    start: Option<i64>,
}

fn encode(op: u32, payload: &Value) -> Vec<u8> {
    let body = payload.to_string().into_bytes();
    let mut frame = Vec::with_capacity(8 + body.len());
    frame.extend_from_slice(&op.to_le_bytes());
    frame.extend_from_slice(&(body.len() as u32).to_le_bytes());
    frame.extend_from_slice(&body);
    frame
}

fn read_frame(pipe: &mut dyn Pipe) -> std::io::Result<()> {
    let mut header = [0u8; 8];
    pipe.read_exact(&mut header)?;
    let len = u32::from_le_bytes([header[4], header[5], header[6], header[7]]) as usize;
    if len > MAX_REPLY {
        return Err(std::io::Error::other("oversized Discord reply"));
    }
    let mut body = vec![0u8; len];
    pipe.read_exact(&mut body)
}

fn activity_payload(activity: Option<Activity>, nonce: u64) -> Value {
    let activity = activity.map(|a| {
        let mut v = json!({ "details": a.details });
        if let Some(state) = a.state {
            v["state"] = json!(state);
        }
        if let Some(start) = a.start {
            v["timestamps"] = json!({ "start": start });
        }
        v
    });
    json!({
        "cmd": "SET_ACTIVITY",
        "args": { "pid": std::process::id(), "activity": activity },
        "nonce": nonce.to_string(),
    })
}

#[cfg(unix)]
fn open_pipe() -> Option<Box<dyn Pipe>> {
    use std::os::unix::net::UnixStream;
    use std::time::Duration;
    let bases: Vec<String> = ["XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP"]
        .iter()
        .filter_map(|k| std::env::var(k).ok())
        .chain(std::iter::once("/tmp".to_string()))
        .collect();
    // Flatpak and Snap builds of Discord put the socket in a subfolder.
    let subdirs = ["", "app/com.discordapp.Discord/", "snap.discord/"];
    for base in &bases {
        for sub in subdirs {
            for i in 0..10 {
                let path = format!("{}/{sub}discord-ipc-{i}", base.trim_end_matches('/'));
                if let Ok(stream) = UnixStream::connect(&path) {
                    // A Discord that stops answering must not hang the worker.
                    let _ = stream.set_read_timeout(Some(Duration::from_secs(2)));
                    let _ = stream.set_write_timeout(Some(Duration::from_secs(2)));
                    return Some(Box::new(stream));
                }
            }
        }
    }
    None
}

#[cfg(windows)]
fn open_pipe() -> Option<Box<dyn Pipe>> {
    // ponytail: a named pipe opened as a File has no read timeout. Discord
    // answers every frame, so this has not been a problem; add overlapped I/O
    // if a hung Discord ever blocks the worker.
    (0..10).find_map(|i| {
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .open(format!(r"\\.\pipe\discord-ipc-{i}"))
            .ok()
            .map(|f| Box::new(f) as Box<dyn Pipe>)
    })
}

fn connect() -> Option<Box<dyn Pipe>> {
    let mut pipe = open_pipe()?;
    let hello = encode(OP_HANDSHAKE, &json!({ "v": 1, "client_id": CLIENT_ID }));
    pipe.write_all(&hello).ok()?;
    read_frame(pipe.as_mut()).ok()?; // READY
    Some(pipe)
}

fn send(activity: Option<Activity>) -> bool {
    static NONCE: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    let nonce = NONCE.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let frame = encode(OP_FRAME, &activity_payload(activity, nonce));
    let mut guard = CONNECTION.lock().unwrap_or_else(|e| e.into_inner());
    if guard.is_none() {
        *guard = connect();
    }
    let Some(pipe) = guard.as_mut() else {
        return false;
    };
    if pipe.write_all(&frame).is_ok() && read_frame(pipe.as_mut()).is_ok() {
        return true;
    }
    // Discord restarted or closed: drop the dead pipe and reconnect next time.
    *guard = None;
    false
}

/// Set (or with `None`, clear) the activity. `Ok(false)` means Discord is not
/// running, which is normal and not an error.
#[tauri::command]
pub async fn set_discord_presence(activity: Option<Activity>) -> Result<bool, String> {
    tauri::async_runtime::spawn_blocking(move || send(activity))
        .await
        .map_err(|e| e.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn frames_are_opcode_length_json() {
        let frame = encode(OP_FRAME, &json!({ "a": 1 }));
        assert_eq!(&frame[0..4], &1u32.to_le_bytes());
        assert_eq!(&frame[4..8], &7u32.to_le_bytes());
        assert_eq!(&frame[8..], br#"{"a":1}"#);
    }

    #[test]
    fn payload_omits_missing_fields_and_clears_with_null() {
        let set = activity_payload(
            Some(Activity {
                details: "Playing modded".into(),
                state: Some("12 mods".into()),
                start: Some(5),
            }),
            3,
        );
        assert_eq!(set["cmd"], "SET_ACTIVITY");
        assert_eq!(set["nonce"], "3");
        assert_eq!(set["args"]["activity"]["details"], "Playing modded");
        assert_eq!(set["args"]["activity"]["state"], "12 mods");
        assert_eq!(set["args"]["activity"]["timestamps"]["start"], 5);

        let bare = activity_payload(
            Some(Activity {
                details: "x".into(),
                state: None,
                start: None,
            }),
            0,
        );
        assert!(bare["args"]["activity"].get("state").is_none());
        assert!(bare["args"]["activity"].get("timestamps").is_none());

        assert!(activity_payload(None, 0)["args"]["activity"].is_null());
    }

    /// Needs a running Discord app; shows on the real profile. Cycles the three
    /// activities, each held `RSMM_DISCORD_TEST_SECS` seconds (default 20).
    /// Run with `cargo test --lib live_discord -- --ignored --nocapture`.
    #[test]
    #[ignore]
    fn live_discord() {
        let hold = std::env::var("RSMM_DISCORD_TEST_SECS")
            .ok()
            .and_then(|v| v.parse().ok())
            .unwrap_or(20);
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_secs() as i64;
        let steps = [
            ("Managing mods", Some("12 mods enabled"), None),
            ("Playing modded", Some("12 mods"), Some(now)),
            ("Playing vanilla", None, Some(now)),
        ];
        for (details, state, start) in steps {
            let ok = send(Some(Activity {
                details: details.into(),
                state: state.map(Into::into),
                start,
            }));
            println!("{details}: reached Discord = {ok}");
            assert!(ok, "no Discord IPC socket answered");
            std::thread::sleep(std::time::Duration::from_secs(hold));
        }
        let cleared = send(None);
        println!("cleared: reached Discord = {cleared}");
        assert!(cleared);
    }
}
