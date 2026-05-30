# ASCII Video Player

A small Python script that plays video as colored ASCII characters in a separate window.

## Run

```bash
uv run ascii_window.py video.mp4
```

Loop playback:

```bash
uv run ascii_window.py video.mp4 --loop
```

Without audio:

```bash
uv run ascii_window.py video.mp4 --no-audio
```

## How it works

OpenCV reads the video, resizes each frame to a small grid, and replaces pixels with ASCII characters according to brightness.

Dark areas become light characters such as `.` and `:`, while bright areas use dense characters such as `#`, `B`, and `@`.

Each character gets its color from the original frame, producing colored ASCII video.

Audio is extracted to a temporary WAV file using `imageio-ffmpeg` and played through `pygame`.

## Controls

- `Esc` or `Q` — quit
- `M` — mute or unmute

## Useful settings

More detail:

```bash
uv run ascii_window.py video.mp4 --cols 150 --font-size 8
```

Brighter and more saturated:

```bash
uv run ascii_window.py video.mp4 --brightness 1.7 --saturation 1.8 --color-step 16
```

Lower processing load:

```bash
uv run ascii_window.py video.mp4 --cols 80
```

## Dependencies

Dependencies are already declared in `ascii_window.py`; no separate installation is required.  
uv downloads the required packages on first run and reuses them from its cache.
