# Media Converter

A fast, offline, dark-mode desktop tool for converting and compressing images, videos, GIFs, and audio—plus downloading media directly from web links. Built with Python, CustomTkinter, FFmpeg, and yt-dlp as a completely self-contained Windows executable.

No daily conversion limits, no file size paywalls, no accounts, and no uploading your files to third-party servers.

---

## Features

* **100% Standalone ("Run-and-Go"):** `MediaConverter.exe` bundles **FFmpeg**, **FFprobe**, and **yt-dlp** inside a single executable. No Python or external installs required.
* **4 All-in-One Tabs:**
  * **Image:** Convert between `png`, `jpg`, `webp`, `bmp`, and `ico`.
  * **Video:** Convert between `mp4`, `gif`, `mkv`, `webm`, and `mov` (with custom two-pass palette generation, FPS, and width controls for crisp GIFs).
  * **Audio:** Convert between `ogg`, `mp3`, `wav`, `flac`, and `m4a` (or extract audio directly from video files).
  * **Web Link:** Paste a link to download video (`mp4`) or audio (`mp3`, `ogg`, `wav`) straight to your chosen folder, with a **VEGAS-safe H.264/AAC** toggle for smooth video editing.
* **Desired Max File Size (MB):** Enter a target MB limit (e.g., `8` or `10` for Discord) and the tool automatically calculates bitrates or scales resolution/FPS to fit under your limit. Leave blank for standard full-quality conversion.
* **Drag-and-Drop & Batch Folder Support:** Drop single files, multiple files, or an entire folder at once. Folder conversions automatically output into a clean `converted_output` subfolder.
* **Persistent Settings:** Automatically remembers your preferred formats, GIF settings, VEGAS-safe toggle, and download folder between sessions.

---

## Quick Start (Windows)

1. Go to the [**Releases**](../../releases) page and download the latest **`MediaConverter.exe`**.
2. Double-click **`MediaConverter.exe`** to launch.
   * *Note: If Windows SmartScreen pops up on first launch, click **More info** -> **Run anyway**.*
3. Drag and drop any media file or folder into the window (or switch to the **Web Link** tab to paste a URL) and click **Convert File** / **Download Media**.

---

## Note on Windows Defender / Antivirus Alerts

Because `MediaConverter.exe` is packaged using PyInstaller's `--onefile` flag (which unpacks Python and FFmpeg into a temporary folder at runtime), Windows Defender or some VirusTotal scanners may flag it as a **false positive** (such as `Trojan:Win32/Wacatac` or `PuA`).

* **100% Open Source:** The full source code is available right here in [`media_converter.py`](media_converter.py).
* **Build From Source:** If you prefer not to run pre-compiled executables, you can inspect the script and run or build it yourself using the instructions below.

---

## Running or Building From Source

### Prerequisites
* Python 3.10+
* `ffmpeg` and `ffprobe` available in your system PATH

### Run Directly
```powershell
pip install customtkinter tkinterdnd2 yt-dlp
python media_converter.py
```

### Build Standalone `.exe`
```powershell
pip install pyinstaller
\$ff = (Get-Command ffmpeg).Source
\$fp = (Get-Command ffprobe).Source
python -m PyInstaller --noconfirm --onefile --windowed --icon="icon.ico" --add-data "icon.ico;." --collect-all tkinterdnd2 --add-binary "ff;." --add-binary "fp;." --name "MediaConverter" media_converter.py
```

---

## Acknowledgments

This project is powered by the following open-source tools and libraries:

* **[FFmpeg](https://ffmpeg.org)** — Multimedia processing engine (licensed under LGPL/GPL).
* **[yt-dlp](https://github.com)** — Media extraction and downloading library (released under The Unlicense).
* **[CustomTkinter](https://github.com)** by Tom Schimansky — Modern dark-mode Tkinter UI framework (MIT License).
* **[tkinterdnd2](https://github.com)** — Native drag-and-drop support for Tkinter (MIT License).

---

## License

Licensed under the [MIT License](LICENSE).
