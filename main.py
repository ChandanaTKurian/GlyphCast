from collections import deque
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageTk

# Characters ordered from darkest/sparsest to brightest/densest
ASCII_CHARS = " .:-=+*#%@"

# Size, speed & visual tuning
COLS = 120               # Higher = wider ASCII grid & more detail
GLOW_STRENGTH = 0
FONT_SIZE = 14           # Larger font increases character size
BG_COLOR = (5, 5, 5)
BUFFER_SIZE = 45
MAX_SRC_WIDTH = 320      # Downscales source frame before ASCII mapping for speed
MAX_DISPLAY_WIDTH = 1500 # Scales the output ASCII frame up to this max width
MAX_DISPLAY_HEIGHT = 1500 # Scales the output ASCII frame up to this max height


def pick_file(root: tk.Tk) -> str:
    root.withdraw()
    file_path = filedialog.askopenfilename(
        parent=root,
        title="Select a Video or Image File",
        filetypes=[
            ("Media files", "*.mp4 *.avi *.mov *.mkv *.webm *.png *.jpg *.jpeg"),
            ("All files", "*.*"),
        ],
    )
    return file_path


def load_font(size: int) -> ImageFont.ImageFont:
    for path in (
        "consola.ttf",
        "cour.ttf",
        "DejaVuSansMono.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def fit_display_image(img: Image.Image) -> Image.Image:
    w, h = img.size
    if w <= 0 or h <= 0:
        return img
    scale = min(MAX_DISPLAY_WIDTH / w, MAX_DISPLAY_HEIGHT / h)
    # Scale up or down cleanly while preserving aspect ratio
    new_w = max(1, int(w * scale))
    new_h = max(1, int(h * scale))
    if (new_w, new_h) == (w, h):
        return img
    resample = Image.Resampling.NEAREST if scale >= 1.0 else Image.Resampling.BILINEAR
    return img.resize((new_w, new_h), resample)


def frame_to_ascii_pil(
    rgb_frame: np.ndarray,
    cols: int,
    font: ImageFont.ImageFont,
    char_w: int,
    char_h: int,
) -> Image.Image:
    pil_src = Image.fromarray(rgb_frame).convert("L")
    w, h = pil_src.size

    if w > MAX_SRC_WIDTH:
        src_scale = MAX_SRC_WIDTH / w
        pil_src = pil_src.resize(
            (MAX_SRC_WIDTH, max(1, int(h * src_scale))),
            Image.Resampling.BILINEAR,
        )
        w, h = pil_src.size

    aspect_correction = char_w / max(1, char_h)
    rows = max(1, int((h / max(1, w)) * cols * aspect_correction))

    small = pil_src.resize((cols, rows), Image.Resampling.BILINEAR)
    arr = np.asarray(small, dtype=np.float32) / 255.0

    norm = np.clip((arr - 0.45) * 1.3 + 0.5, 0.0, 1.0)
    char_count = len(ASCII_CHARS)
    indices = np.minimum(char_count - 1, (norm * char_count).astype(np.int32))

    lut = np.array(list(ASCII_CHARS), dtype="<U1")
    char_grid = lut[indices]
    char_grid[norm < 0.05] = " "

    out_img = Image.new("RGB", (cols * char_w, rows * char_h), BG_COLOR)
    draw = ImageDraw.Draw(out_img)

    row_means = norm.mean(axis=1)
    for r in range(rows):
        if row_means[r] < 0.05:
            continue
        line_str = "".join(char_grid[r])
        shade = min(255, max(55, int(60 + row_means[r] * 195)))
        draw.text((0, r * char_h), line_str, font=font, fill=(shade, shade, shade))

    if GLOW_STRENGTH > 0:
        glow = out_img.filter(ImageFilter.GaussianBlur(radius=2))
        out_img = Image.blend(out_img, glow, GLOW_STRENGTH)

    return fit_display_image(out_img)


def run_player(root: tk.Tk, file_path: str, font: ImageFont.ImageFont, char_w: int, char_h: int):
    lower = file_path.lower()
    is_image = lower.endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp"))

    root.deiconify()
    root.title("Living ASCII Player")
    root.configure(bg="#050505")

    label = tk.Label(root, bg="#050505")
    label.pack(padx=10, pady=10)

    running = True

    def on_close():
        nonlocal running
        running = False
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    if is_image:
        rgb = np.asarray(Image.open(file_path).convert("RGB"))
        ascii_pil = frame_to_ascii_pil(rgb, COLS, font, char_w, char_h)
        tk_img = ImageTk.PhotoImage(ascii_pil)
        label.config(image=tk_img)
        label.image = tk_img
        root.mainloop()
        return

    try:
        import imageio.v3 as iio
    except ImportError:
        label.config(
            text="Missing 'imageio'. Install with:\npython -m pip install imageio imageio-ffmpeg",
            fg="#ffffff",
            font=("Courier New", 12),
        )
        root.mainloop()
        return

    try:
        meta = iio.immeta(file_path)
        fps = float(meta.get("fps") or 24.0)
    except Exception:
        fps = 24.0

    ready_frames = deque(maxlen=BUFFER_SIZE)
    buffer_lock = threading.Lock()
    playback_start = None
    start_lock = threading.Lock()

    def producer():
        nonlocal playback_start
        while running:
            with start_lock:
                playback_start = None

            try:
                for idx, frame in enumerate(iio.imiter(file_path)):
                    if not running:
                        return

                    with start_lock:
                        p_start = playback_start

                    if p_start is not None:
                        expected_idx = int((time.perf_counter() - p_start) * fps)
                        if idx < expected_idx - 1:
                            continue

                    while running and len(ready_frames) >= BUFFER_SIZE - 2:
                        time.sleep(0.005)
                    if not running:
                        return

                    ascii_pil = frame_to_ascii_pil(frame, COLS, font, char_w, char_h)
                    with buffer_lock:
                        ready_frames.append((idx, ascii_pil))
            except Exception as err:
                if running:
                    root.after(
                        0,
                        lambda e=err: label.config(
                            text=f"Error reading video:\n{e}",
                            fg="#ff6666",
                            font=("Courier New", 11),
                        ),
                    )
                return

    worker = threading.Thread(target=producer, daemon=True)
    worker.start()

    last_shown_idx = -1

    def tick():
        nonlocal playback_start, last_shown_idx
        if not running:
            return

        chosen = None
        wait_ms = 12

        with buffer_lock:
            if ready_frames:
                with start_lock:
                    if playback_start is None:
                        playback_start = time.perf_counter()
                    p_start = playback_start

                elapsed = time.perf_counter() - p_start
                target_idx = int(elapsed * fps)

                newest_idx = ready_frames[-1][0]
                if newest_idx < last_shown_idx:
                    with start_lock:
                        playback_start = time.perf_counter() - (newest_idx / fps)
                        p_start = playback_start
                    elapsed = time.perf_counter() - p_start
                    target_idx = newest_idx

                while ready_frames and ready_frames[0][0] <= target_idx:
                    candidate = ready_frames.popleft()
                    if candidate[0] != last_shown_idx:
                        chosen = candidate

                if chosen is None and ready_frames and target_idx < ready_frames[0][0]:
                    wait_ms = max(4, int(((ready_frames[0][0] / fps) - elapsed) * 1000))

        if chosen is not None:
            frame_idx, ascii_pil = chosen
            last_shown_idx = frame_idx
            tk_img = ImageTk.PhotoImage(ascii_pil)
            label.config(image=tk_img)
            label.image = tk_img

        if running:
            root.after(wait_ms, tick)

    root.after(150, tick)
    root.mainloop()


def main():
    root = tk.Tk()
    file_path = sys.argv[1] if len(sys.argv) > 1 else pick_file(root)
    if not file_path:
        print("No file selected.")
        root.destroy()
        return

    font = load_font(FONT_SIZE)
    bbox = font.getbbox("M")
    char_w = max(6, bbox[2] - bbox[0])
    char_h = max(10, int((bbox[3] - bbox[1]) * 1.15))

    run_player(root, file_path, font, char_w, char_h)


if __name__ == "__main__":
    main()