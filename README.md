# ASCII Video Player

A small Python application that plays video as colored ASCII characters in a separate window, with optional audio.

## Requirements

- Python 3.12
- [uv](https://docs.astral.sh/uv/)

## Run

```bash
git clone https://github.com/Chychyndr/ascii-video-player.git
cd ascii-video-player
uv run ascii_window.py video.mp4
```

Use `--loop` for repeated playback or `--no-audio` to disable audio.

## How it works

OpenCV reads the video and resizes each frame to a character grid. Characters are selected according to brightness, and their colors come from the original frame.

Audio is extracted to a temporary WAV file using imageio-ffmpeg and played through pygame. A separate system FFmpeg installation is not required.

## Controls

- Esc or Q: quit
- M: mute or unmute

## Examples

More detail:

```bash
uv run ascii_window.py video.mp4 --cols 150 --font-size 8
```

Brighter, more saturated colors:

```bash
uv run ascii_window.py video.mp4 --brightness 1.7 --saturation 1.8 --color-step 16
```

Lower processing load:

```bash
uv run ascii_window.py video.mp4 --cols 80
```

Run `uv run ascii_window.py --help` for all options. uv installs the dependencies declared in the script automatically.

## License

[MIT](LICENSE)
