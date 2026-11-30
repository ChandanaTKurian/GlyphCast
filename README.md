# Live ASCII Player

A desktop app that turns images and videos into live ASCII art. Pick a file and it is redrawn using text characters, with brighter areas shown by denser characters like `#`, `%` and `@`. Videos play back in real time and loop.

## Features

- Converts images (`.png`, `.jpg`, `.jpeg`) and videos (`.mp4`, `.avi`, `.mov`, `.mkv`, `.webm`) to ASCII
- Real-time video playback, synced to the video's frame rate
- Background frame buffering for smooth playback
- Contrast boost for clearer portraits
- Adjustable detail, font size and display size
- Simple file picker, or pass a file path on the command line

## Requirements

- Python 3.9 or newer
- A monospace font (Consolas, Courier New, DejaVu Sans Mono or Menlo; the app finds one automatically)

Python libraries:

- numpy
- pillow
- imageio
- imageio-ffmpeg (needed for video)

Tkinter comes with most Python installs. On some Linux systems, install it with `sudo apt install python3-tk`.

## Installation


git clone https://github.com/ChandanaTKurian/[repo-name].git 
cd [repo-name]
python -m pip install numpy pillow imageio imageio-ffmpeg

## Usage

Run it and choose a file in the dialog:


python [your_file_name].py


Or give the file directly:


python [your_file_name].py path/to/video.mp4


## Settings

Edit these values at the top of the script:

| Setting | Default | What it does |
|---|---|---|
| `COLS` | 120 | Number of characters per row. Higher means more detail |
| `FONT_SIZE` | 14 | Size of each character |
| `ASCII_CHARS` | `" .:-=+*#%@"` | Characters from darkest to brightest |
| `BG_COLOR` | (5, 5, 5) | Background color |
| `GLOW_STRENGTH` | 0 | Glow effect from 0 (off) to 1 |
| `BUFFER_SIZE` | 45 | Number of frames prepared ahead for video |
| `MAX_SRC_WIDTH` | 320 | Source frames are shrunk to this width for speed |
| `MAX_DISPLAY_WIDTH` / `MAX_DISPLAY_HEIGHT` | 1500 | Maximum window image size |

## How it works

1. Each frame is converted to grayscale and resized to a grid of `COLS` columns. Rows are corrected for characters being taller than they are wide.
2. A contrast adjustment is applied to each pixel's brightness.
3. Each brightness value is mapped to a character from `ASCII_CHARS`.
4. The characters are drawn onto an image with a monospace font. Each row's gray level follows its average brightness.
5. For video, a background thread prepares frames ahead of time while the main loop shows each one at the right moment, skipping frames if it falls behind.

## Troubleshooting

- **"Missing 'imageio'" message:** run `python -m pip install imageio imageio-ffmpeg`.
- **Video is choppy:** lower `COLS` or `MAX_SRC_WIDTH`, or use a shorter or lower-resolution video.
- **Window is too big or small:** change `MAX_DISPLAY_WIDTH` and `MAX_DISPLAY_HEIGHT`.
- **No window opens:** make sure Tkinter is installed.

## Author

Chandana T Kurian
