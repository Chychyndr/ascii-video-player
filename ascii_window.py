# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "opencv-python>=4.10.0.84",
#     "numpy>=2.0.0",
#     "pygame==2.6.1",
#     "imageio-ffmpeg>=0.5.1",
# ]
# ///

import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
import pygame


ASCII_CHARS = np.array(list(".,:;irsXA253hMHGS#9B&@"))


class GlyphCache:
    def __init__(self, font: pygame.font.Font, color_step: int):
        self.font = font
        self.color_step = max(1, color_step)
        self.cache: dict[tuple[str, tuple[int, int, int]], pygame.Surface] = {}

    def quantize_color(self, color: np.ndarray) -> tuple[int, int, int]:
        step = self.color_step

        # Convert uint8 channels before arithmetic to avoid overflow.
        r = int(color[0]) // step * step + step // 2
        g = int(color[1]) // step * step + step // 2
        b = int(color[2]) // step * step + step // 2

        return min(r, 255), min(g, 255), min(b, 255)

    def get(self, char: str, color: np.ndarray) -> pygame.Surface:
        key = (char, self.quantize_color(color))

        glyph = self.cache.get(key)
        if glyph is None:
            glyph = self.font.render(char, True, key[1])
            self.cache[key] = glyph

        return glyph


def extract_audio_to_wav(video_path: Path) -> Path | None:
    """
    Extract audio from the video into a temporary WAV file.
    Uses FFmpeg from imageio-ffmpeg; no system FFmpeg installation is required.
    """
    temp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    audio_path = Path(temp.name)
    temp.close()

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

    command = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-loglevel",
        "error",
        str(audio_path),
    ]

    result = subprocess.run(
        command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    if result.returncode != 0 or not audio_path.exists() or audio_path.stat().st_size == 0:
        try:
            audio_path.unlink(missing_ok=True)
        except OSError:
            pass

        return None

    return audio_path


def get_video_fps(cap: cv2.VideoCapture) -> float:
    fps = cap.get(cv2.CAP_PROP_FPS)

    if fps is None or fps <= 1 or fps > 240:
        return 30.0

    return float(fps)


def calculate_rows(
    video_width: int,
    video_height: int,
    cols: int,
    cell_width: int,
    cell_height: int,
) -> int:
    video_aspect = video_height / video_width
    char_aspect = cell_width / cell_height

    rows = int(cols * video_aspect * char_aspect)
    return max(8, rows)


def enhance_rgb(
    rgb: np.ndarray,
    brightness: float,
    saturation: float,
    contrast: float,
    gamma: float,
) -> np.ndarray:
    arr = rgb.astype(np.float32) / 255.0

    arr = np.power(arr, gamma)
    arr = (arr - 0.5) * contrast + 0.5

    luma = (
        arr[:, :, 0] * 0.2126
        + arr[:, :, 1] * 0.7152
        + arr[:, :, 2] * 0.0722
    )

    luma = luma[:, :, None]
    arr = luma + (arr - luma) * saturation
    arr *= brightness

    return np.clip(arr * 255.0, 0, 255).astype(np.uint8)


def frame_to_ascii_data(
    frame: np.ndarray,
    cols: int,
    rows: int,
    brightness: float,
    saturation: float,
    contrast: float,
    gamma: float,
    ascii_gamma: float,
) -> tuple[np.ndarray, np.ndarray]:
    small = cv2.resize(frame, (cols, rows), interpolation=cv2.INTER_AREA)

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    gray = np.power(gray, ascii_gamma)

    indexes = (gray * (len(ASCII_CHARS) - 1)).astype(np.uint8)
    chars = ASCII_CHARS[indexes]

    rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
    rgb = enhance_rgb(
        rgb=rgb,
        brightness=brightness,
        saturation=saturation,
        contrast=contrast,
        gamma=gamma,
    )

    return chars, rgb


def draw_ascii_frame(
    screen: pygame.Surface,
    chars: np.ndarray,
    rgb: np.ndarray,
    glyph_cache: GlyphCache,
    cell_width: int,
    cell_height: int,
):
    screen.fill((0, 0, 0))

    rows, cols = chars.shape

    for y in range(rows):
        y_pos = y * cell_height

        for x in range(cols):
            char = chars[y, x]
            glyph = glyph_cache.get(char, rgb[y, x])
            screen.blit(glyph, (x * cell_width, y_pos))


def open_video(path: Path) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(str(path))

    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {path}")

    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def start_audio(audio_path: Path | None) -> bool:
    if audio_path is None:
        return False

    try:
        pygame.mixer.music.load(str(audio_path))
        pygame.mixer.music.play()
        return True
    except pygame.error:
        return False


def restart_audio(audio_path: Path | None) -> bool:
    if audio_path is None:
        return False

    try:
        pygame.mixer.music.stop()
        pygame.mixer.music.play()
        return True
    except pygame.error:
        return False


def run(
    video_path: Path,
    cols: int,
    fps_override: int | None,
    font_size: int,
    loop: bool,
    play_audio: bool,
    color_step: int,
    brightness: float,
    saturation: float,
    contrast: float,
    gamma: float,
    ascii_gamma: float,
):
    audio_path = extract_audio_to_wav(video_path) if play_audio else None

    cap = open_video(video_path)

    video_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    video_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    video_fps = get_video_fps(cap)

    target_fps = fps_override or video_fps
    clock_fps = max(1, int(round(target_fps)))

    if video_width <= 0 or video_height <= 0:
        raise RuntimeError("Could not determine video dimensions.")

    pygame.mixer.pre_init(frequency=48000, size=-16, channels=2, buffer=512)
    pygame.init()
    pygame.font.init()

    try:
        font = pygame.font.SysFont("Consolas", font_size)

        cell_width = max(1, font.size("@")[0])
        cell_height = max(1, font.get_linesize())

        rows = calculate_rows(
            video_width=video_width,
            video_height=video_height,
            cols=cols,
            cell_width=cell_width,
            cell_height=cell_height,
        )

        window_width = cols * cell_width
        window_height = rows * cell_height

        screen = pygame.display.set_mode((window_width, window_height))
        pygame.display.set_caption("ASCII Video")

        clock = pygame.time.Clock()
        glyph_cache = GlyphCache(font, color_step=color_step)

        audio_enabled = start_audio(audio_path)

        running = True
        muted = False
        last_caption_update = time.perf_counter()

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False

                    elif event.key == pygame.K_m and audio_enabled:
                        muted = not muted
                        pygame.mixer.music.set_volume(0.0 if muted else 1.0)

            ok, frame = cap.read()

            if not ok:
                if loop:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    restart_audio(audio_path)
                    continue

                running = False
                continue

            chars, rgb = frame_to_ascii_data(
                frame=frame,
                cols=cols,
                rows=rows,
                brightness=brightness,
                saturation=saturation,
                contrast=contrast,
                gamma=gamma,
                ascii_gamma=ascii_gamma,
            )

            draw_ascii_frame(
                screen=screen,
                chars=chars,
                rgb=rgb,
                glyph_cache=glyph_cache,
                cell_width=cell_width,
                cell_height=cell_height,
            )

            pygame.display.flip()
            clock.tick(clock_fps)

            now = time.perf_counter()
            if now - last_caption_update >= 0.5:
                real_fps = clock.get_fps()
                audio_text = "audio on" if audio_enabled else "audio off"

                if muted:
                    audio_text = "muted"

                pygame.display.set_caption(
                    f"ASCII Video | {real_fps:.1f} FPS | video {video_fps:.1f} FPS | {audio_text} | grid {cols}x{rows}"
                )
                last_caption_update = now

    finally:
        cap.release()

        try:
            pygame.mixer.music.stop()
            pygame.mixer.quit()
        except pygame.error:
            pass

        pygame.quit()

        if audio_path is not None:
            try:
                audio_path.unlink(missing_ok=True)
            except OSError:
                pass


def parse_args():
    parser = argparse.ArgumentParser(
        description="Play video as colored ASCII characters with audio in a separate window."
    )

    parser.add_argument("video", type=Path, help="Path to the video file")

    parser.add_argument(
        "--cols",
        type=int,
        default=110,
        help="ASCII grid width. Higher values add detail; lower values improve performance.",
    )

    parser.add_argument(
        "--fps",
        type=int,
        default=None,
        help="Override the frame rate. Defaults to the video's frame rate.",
    )

    parser.add_argument(
        "--font-size",
        type=int,
        default=9,
        help="Font size.",
    )

    parser.add_argument(
        "--loop",
        action="store_true",
        help="Loop the video.",
    )

    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="Disable audio.",
    )

    parser.add_argument(
        "--color-step",
        type=int,
        default=24,
        help="Color quantization step. Smaller values give more shades, e.g. 16, 24, 32, 64.",
    )

    parser.add_argument(
        "--brightness",
        type=float,
        default=1.45,
        help="Color brightness.",
    )

    parser.add_argument(
        "--saturation",
        type=float,
        default=1.55,
        help="Color saturation.",
    )

    parser.add_argument(
        "--contrast",
        type=float,
        default=1.12,
        help="Contrast.",
    )

    parser.add_argument(
        "--gamma",
        type=float,
        default=0.62,
        help="Color gamma. Lower values are brighter.",
    )

    parser.add_argument(
        "--ascii-gamma",
        type=float,
        default=0.68,
        help="ASCII density. Lower values produce brighter, denser characters.",
    )

    return parser.parse_args()


def main():
    args = parse_args()

    if not args.video.exists():
        print(f"File not found: {args.video}")
        sys.exit(1)

    run(
        video_path=args.video,
        cols=args.cols,
        fps_override=args.fps,
        font_size=args.font_size,
        loop=args.loop,
        play_audio=not args.no_audio,
        color_step=args.color_step,
        brightness=args.brightness,
        saturation=args.saturation,
        contrast=args.contrast,
        gamma=args.gamma,
        ascii_gamma=args.ascii_gamma,
    )


if __name__ == "__main__":
    main()