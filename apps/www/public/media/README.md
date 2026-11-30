# Homepage background

These files use the user-provided `export.mp4` gameplay recording supplied on
November 30, 2026, replacing the earlier official launch-trailer excerpt.
The original is 21,050,213 bytes, 1920 × 1080, 30 fps, with AAC audio.
Its SHA-256 is `9d08db4eede1cb70e8bd70b867be55dbc127fbc28773816022f4e5f92d3bde6c`.
The full 248-frame video (8.27 seconds) is retained at 1280 × 720 and 30 fps.
Audio and embedded metadata are removed from the background-video versions.
The original upload is left unchanged and is not copied into this repository.

| File | Encoding | Size |
| --- | --- | --- |
| `ravenswatch-hero.webm` | AV1 Main, 8-bit, SVT-AV1 preset 4, CRF 40 | 1,711,264 bytes |
| `ravenswatch-hero.mp4` | H.264 High, x264 slow, CRF 25, fast-start | 3,103,449 bytes |
| `ravenswatch-hero.webp` | Frame at 00:00.5, WebP quality 80 | Approximately 53 KB |

The native HTML video player prefers AV1 WebM and falls back to MP4 when needed.
Only the selected video is downloaded. Sources are mounted only when playback
is requested, so reduced-motion and data-saving users initially receive the
still image. Playback pauses offscreen and in hidden tabs, and a visible control
lets visitors pause or resume it. If neither source loads, the poster remains.

AV1, VP9 and H.264 candidates were compared against the source scaled to 720p,
with timestamps aligned by frame number. The chosen WebM scored 91.19 mean VMAF;
the MP4 fallback scored 92.56. Both were visually checked at combat-heavy frames
and in the darkened hero. The WebM is 91.9% smaller than the original upload.

Gameplay artwork remains the property of its respective rights holders. These
video and poster files are not covered by the repository's MIT source-code license.

Reference: [native video format selection](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/video#usage_notes).
