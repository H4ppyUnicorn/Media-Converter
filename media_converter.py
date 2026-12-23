import json
import math
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
import yt_dlp
from tkinterdnd2 import DND_FILES, TkinterDnD

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".ico"}
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".gif"}
AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".flac", ".m4a"}

CONFIG_DIR = os.path.join(os.getenv("APPDATA") or os.path.expanduser("~"), "MediaConverter")
CONFIG_PATH = os.path.join(CONFIG_DIR, "settings.json")

def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(sys.argv[0]))

def get_default_cookies():
    candidate = os.path.join(get_app_dir(), "cookies.txt")
    return candidate if os.path.isfile(candidate) else ""

DEFAULT_SETTINGS = {
    "image_fmt": "png",
    "video_fmt": "gif",
    "gif_fps": "15",
    "gif_width": "640",
    "audio_fmt": "ogg",
    "web_fmt": "mp4",
    "vegas_safe": True,
    "download_dir": os.path.join(os.path.expanduser("~"), "Downloads"),
    "cookies_path": "",
}

def get_bin_path(binary_name):
    if hasattr(sys, "_MEIPASS"):
        bundled = os.path.join(sys._MEIPASS, binary_name)
        if os.path.exists(bundled):
            return bundled
    local = os.path.join(get_app_dir(), binary_name)
    if os.path.exists(local):
        return local
    return binary_name

ICON_PATH = get_bin_path("icon.ico")
FFMPEG_BIN = get_bin_path("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
FFPROBE_BIN = get_bin_path("ffprobe.exe" if os.name == "nt" else "ffprobe")

class CTkDnD(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.TkdndVersion = TkinterDnD._require(self)
class MediaConverterApp(CTkDnD):
    def __init__(self):
        super().__init__()
        self.title("Local Media Converter")
        self.geometry("540x515")
        self.resizable(False, False)
        if os.name == "nt":
            try:
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("H4ppyUnicorn.MediaConverter.1")
            except Exception:
                pass
        if os.path.exists(ICON_PATH):
            self.wm_iconbitmap(ICON_PATH)
            self.after(250, lambda: self.wm_iconbitmap(ICON_PATH))

        self.settings = self.load_settings()
        self.input_paths = []
        self.is_batch_folder = False
        self.base_folder = ""
        self.download_dir = self.settings["download_dir"]
        self.cookies_path = self.settings["cookies_path"] or get_default_cookies()

        # --- Drag & Drop / File & Folder Picker Zone ---
        self.drop_frame = ctk.CTkFrame(self, corner_radius=10, border_width=2, border_color="#3b8ed0")
        self.drop_frame.pack(fill="x", padx=20, pady=(18, 8))

        self.drop_label = ctk.CTkLabel(
            self.drop_frame,
            text="Drag & Drop files or a folder here\nor use the Web Link tab below",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=70,
        )
        self.drop_label.pack(fill="x", padx=10, pady=(10, 5))

        btn_row = ctk.CTkFrame(self.drop_frame, fg_color="transparent")
        btn_row.pack(pady=(0, 12))

        self.browse_btn = ctk.CTkButton(btn_row, text="Browse File(s)...", width=135, command=self.browse_files)
        self.browse_btn.pack(side="left", padx=6)

        self.folder_btn = ctk.CTkButton(btn_row, text="Browse Folder...", width=135, command=self.browse_folder)
        self.folder_btn.pack(side="left", padx=6)

        self.drop_frame.drop_target_register(DND_FILES)
        self.drop_frame.dnd_bind("<<Drop>>", self.on_drop)
        self.drop_label.drop_target_register(DND_FILES)
        self.drop_label.dnd_bind("<<Drop>>", self.on_drop)

        # --- Tabs: Image, Video, Audio, Web Link ---
        self.tabview = ctk.CTkTabview(self, height=195, command=self.on_tab_change)
        self.tabview.pack(fill="both", expand=True, padx=20, pady=5)

        self.tab_image = self.tabview.add("Image")
        self.tab_video = self.tabview.add("Video")
        self.tab_audio = self.tabview.add("Audio")
        self.tab_web = self.tabview.add("Web Link")

        # Image Tab Controls
        ctk.CTkLabel(self.tab_image, text="Target Image Format:").pack(anchor="w", padx=15, pady=(15, 5))
        self.image_fmt = ctk.CTkOptionMenu(
            self.tab_image, values=["png", "jpg", "webp", "bmp", "ico"], command=lambda _: self.save_settings()
        )
        self.image_fmt.set(self.settings["image_fmt"])
        self.image_fmt.pack(anchor="w", padx=15)

        # Video Tab Controls
        vid_row1 = ctk.CTkFrame(self.tab_video, fg_color="transparent")
        vid_row1.pack(fill="x", padx=15, pady=(10, 5))

        ctk.CTkLabel(vid_row1, text="Target Format:").pack(side="left", padx=(0, 10))
        self.video_fmt = ctk.CTkOptionMenu(
            vid_row1, values=["mp4", "gif", "mkv", "webm", "mov"], command=self.on_video_fmt_change
        )
        self.video_fmt.set(self.settings["video_fmt"])
        self.video_fmt.pack(side="left")

        self.gif_opts = ctk.CTkFrame(self.tab_video, fg_color="transparent")
        if self.settings["video_fmt"] == "gif":
            self.gif_opts.pack(fill="x", padx=15, pady=10)

        ctk.CTkLabel(self.gif_opts, text="GIF FPS:").pack(side="left", padx=(0, 5))
        self.gif_fps = ctk.CTkOptionMenu(
            self.gif_opts, values=["12", "15", "24", "30"], width=75, command=lambda _: self.save_settings()
        )
        self.gif_fps.set(self.settings["gif_fps"])
        self.gif_fps.pack(side="left", padx=(0, 15))

        ctk.CTkLabel(self.gif_opts, text="Width (px):").pack(side="left", padx=(0, 5))
        self.gif_width = ctk.CTkOptionMenu(
            self.gif_opts, values=["Original", "480", "640", "800"], width=95, command=lambda _: self.save_settings()
        )
        self.gif_width.set(self.settings["gif_width"])
        self.gif_width.pack(side="left")

        # Audio Tab Controls
        ctk.CTkLabel(self.tab_audio, text="Target Audio Format:").pack(anchor="w", padx=15, pady=(15, 5))
        self.audio_fmt = ctk.CTkOptionMenu(
            self.tab_audio, values=["ogg", "mp3", "wav", "flac", "m4a"], command=lambda _: self.save_settings()
        )
        self.audio_fmt.set(self.settings["audio_fmt"])
        self.audio_fmt.pack(anchor="w", padx=15)

        # Web Link Tab Controls
        url_row = ctk.CTkFrame(self.tab_web, fg_color="transparent")
        url_row.pack(fill="x", padx=12, pady=(10, 6))

        ctk.CTkLabel(url_row, text="URL:").pack(side="left", padx=(0, 6))
        self.url_entry = ctk.CTkEntry(url_row, placeholder_text="Paste video or audio link here...")
        self.url_entry.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(url_row, text="Paste", width=65, command=self.paste_url).pack(side="left", padx=(6, 0))

        web_opts_row = ctk.CTkFrame(self.tab_web, fg_color="transparent")
        web_opts_row.pack(fill="x", padx=12, pady=4)

        ctk.CTkLabel(web_opts_row, text="Format:").pack(side="left", padx=(0, 6))
        self.web_fmt = ctk.CTkOptionMenu(
            web_opts_row, values=["mp4", "mp3", "ogg", "wav"], width=95, command=lambda _: self.save_settings()
        )
        self.web_fmt.set(self.settings["web_fmt"])
        self.web_fmt.pack(side="left", padx=(0, 14))

        self.vegas_safe_var = ctk.BooleanVar(value=self.settings["vegas_safe"])
        self.vegas_safe_chk = ctk.CTkCheckBox(
            web_opts_row,
            text="VEGAS-safe H.264/AAC",
            variable=self.vegas_safe_var,
            font=ctk.CTkFont(size=12),
            command=self.save_settings,
        )
        self.vegas_safe_chk.pack(side="left")

        save_row = ctk.CTkFrame(self.tab_web, fg_color="transparent")
        save_row.pack(fill="x", padx=12, pady=(4, 2))

        self.save_dir_label = ctk.CTkLabel(
            save_row, text=f"Save to: {self.download_dir}", text_color="gray", font=ctk.CTkFont(size=11)
        )
        self.save_dir_label.pack(side="left", fill="x", expand=True)

        self.cookies_btn = ctk.CTkButton(
            save_row,
            text=self.get_cookies_btn_text(),
            width=95,
            height=24,
            fg_color="#2e7d32" if self.cookies_path else "#3a3a3a",
            command=self.choose_cookies_file,
        )
        self.cookies_btn.pack(side="right", padx=(6, 0))

        ctk.CTkButton(save_row, text="Change...", width=75, height=24, command=self.choose_download_dir).pack(side="right")

        # --- Desired File Size Input ---
        self.size_row = ctk.CTkFrame(self, fg_color="transparent")
        self.size_row.pack(fill="x", padx=22, pady=(8, 4))

        ctk.CTkLabel(self.size_row, text="Desired max file size (MB):", font=ctk.CTkFont(size=13)).pack(side="left", padx=(0, 10))
        self.target_size_entry = ctk.CTkEntry(self.size_row, width=90, placeholder_text="Optional")
        self.target_size_entry.pack(side="left")
        ctk.CTkLabel(self.size_row, text="(leave blank for normal)", text_color="gray", font=ctk.CTkFont(size=12)).pack(
            side="left", padx=(8, 0)
        )

        # --- Convert / Download Button & Status ---
        self.convert_btn = ctk.CTkButton(
            self, text="Convert File", height=38, font=ctk.CTkFont(size=14, weight="bold"), command=self.start_conversion
        )
        self.convert_btn.pack(fill="x", padx=20, pady=(6, 5))

        self.status_label = ctk.CTkLabel(self, text="Ready", text_color="gray")
        self.status_label.pack(anchor="w", padx=22, pady=(0, 10))

        # --- Copy/Paste & Non-Latin Keyboard Shortcut Fix ---
        self.bind_all("<Control-KeyPress>", self.fix_cyrillic_shortcuts)
        self.attach_context_menu(self.url_entry)
        self.attach_context_menu(self.target_size_entry)
    def get_cookies_btn_text(self):
        if self.cookies_path and os.path.isfile(self.cookies_path):
            return "Cookies: ON"
        return "Cookies..."

    def choose_cookies_file(self):
        path = filedialog.askopenfilename(
            title="Select Netscape cookies.txt (Cancel to clear)",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        self.cookies_path = path if path else ""
        self.cookies_btn.configure(
            text=self.get_cookies_btn_text(),
            fg_color="#2e7d32" if self.cookies_path else "#3a3a3a",
        )
        self.save_settings()

    def load_settings(self):
        data = DEFAULT_SETTINGS.copy()
        try:
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if isinstance(saved, dict):
                    data.update(saved)
        except Exception:
            pass
        if not os.path.isdir(data.get("download_dir", "")):
            data["download_dir"] = DEFAULT_SETTINGS["download_dir"]
        if data.get("cookies_path") and not os.path.isfile(data["cookies_path"]):
            data["cookies_path"] = ""
        return data

    def save_settings(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            data = {
                "image_fmt": self.image_fmt.get(),
                "video_fmt": self.video_fmt.get(),
                "gif_fps": self.gif_fps.get(),
                "gif_width": self.gif_width.get(),
                "audio_fmt": self.audio_fmt.get(),
                "web_fmt": self.web_fmt.get(),
                "vegas_safe": self.vegas_safe_var.get(),
                "download_dir": self.download_dir,
                "cookies_path": self.cookies_path,
            }
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def paste_url(self):
        try:
            text = self.clipboard_get().strip()
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, text)
        except Exception:
            pass

    def fix_cyrillic_shortcuts(self, event):
        widget = self.focus_get()
        if not widget:
            return
        # Only manually trigger if keysym isn't already standard Latin (i.e. Cyrillic layout is active)
        if event.keysym.lower() in {"v", "c", "x", "a"}:
            return
        if event.keycode == 86:
            widget.event_generate("<<Paste>>")
            return "break"
        elif event.keycode == 67:
            widget.event_generate("<<Copy>>")
            return "break"
        elif event.keycode == 88:
            widget.event_generate("<<Cut>>")
            return "break"
        elif event.keycode == 65:
            widget.event_generate("<<SelectAll>>")
            return "break"


    def attach_context_menu(self, ctk_entry):
        menu = tk.Menu(self, tearoff=0, bg="#2b2b2b", fg="white", activebackground="#3b8ed0")
        menu.add_command(label="Paste", command=lambda: ctk_entry._entry.event_generate("<<Paste>>"))
        menu.add_command(label="Copy", command=lambda: ctk_entry._entry.event_generate("<<Copy>>"))
        menu.add_command(label="Cut", command=lambda: ctk_entry._entry.event_generate("<<Cut>>"))
        menu.add_separator()
        menu.add_command(label="Clear", command=lambda: ctk_entry.delete(0, "end"))
        ctk_entry._entry.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    def on_tab_change(self):
        if self.tabview.get() == "Web Link":
            self.convert_btn.configure(text="Download Media")
            self.size_row.pack_forget()
        else:
            self.convert_btn.configure(text="Convert File")
            self.size_row.pack(fill="x", padx=22, pady=(8, 4), before=self.convert_btn)

    def choose_download_dir(self):
        folder = filedialog.askdirectory(title="Select download folder", initialdir=self.download_dir)
        if folder:
            self.download_dir = folder
            self.save_dir_label.configure(text=f"Save to: {self.download_dir}")
            self.save_settings()

    def on_video_fmt_change(self, choice):
        if choice == "gif":
            self.gif_opts.pack(fill="x", padx=15, pady=10)
        else:
            self.gif_opts.pack_forget()
        self.save_settings()

    def on_drop(self, event):
        paths = list(self.tk.splitlist(event.data))
        self.load_selection(paths)

    def browse_files(self):
        paths = filedialog.askopenfilenames(title="Select media file(s)")
        if paths:
            self.load_selection(list(paths))

    def browse_folder(self):
        folder = filedialog.askdirectory(title="Select folder to batch convert")
        if folder:
            self.load_selection([folder])

    def load_selection(self, paths):
        if len(paths) == 1 and os.path.isdir(paths[0]):
            folder = paths[0]
            self.is_batch_folder = True
            self.base_folder = folder
            self.input_paths = [
                os.path.join(folder, f)
                for f in os.listdir(folder)
                if os.path.isfile(os.path.join(folder, f))
            ]
            self.drop_label.configure(text=f"Folder Selected:\n{os.path.basename(folder)} ({len(self.input_paths)} files)")
            self.status_label.configure(text="Select target tab & click Convert", text_color="gray")
            return

        valid_files = [p for p in paths if os.path.isfile(p)]
        if not valid_files:
            return

        self.is_batch_folder = False
        self.base_folder = ""
        self.input_paths = valid_files

        if len(valid_files) == 1:
            filename = os.path.basename(valid_files[0])
            size_mb = os.path.getsize(valid_files[0]) / (1024 * 1024)
            self.drop_label.configure(text=f"Selected:\n{filename} ({size_mb:.2f} MB)")
            ext = os.path.splitext(filename)[1].lower()
            if ext in IMAGE_EXTS:
                self.tabview.set("Image")
            elif ext in VIDEO_EXTS:
                self.tabview.set("Video")
            elif ext in AUDIO_EXTS:
                self.tabview.set("Audio")
            self.on_tab_change()
        else:
            self.drop_label.configure(text=f"Selected:\n{len(valid_files)} files ready")

        self.status_label.configure(text="Ready to convert", text_color="gray")

    def get_duration(self, src, flags):
        res = subprocess.run(
            [FFPROBE_BIN, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", src],
            check=False,
            capture_output=True,
            text=True,
            creationflags=flags,
        )
        return max(float(res.stdout.strip()), 0.5)

    def start_conversion(self):
        current_tab = self.tabview.get()

        # --- Web Link Download Branch ---
        if current_tab == "Web Link":
            url = self.url_entry.get().strip()
            if not url:
                messagebox.showwarning("No URL", "Paste a video or audio link first.")
                return
            fmt = self.web_fmt.get()
            vegas_safe = self.vegas_safe_var.get()
            cookies_file = self.cookies_path if (self.cookies_path and os.path.isfile(self.cookies_path)) else get_default_cookies()
            self.convert_btn.configure(state="disabled", text="Downloading...")
            self.status_label.configure(text="Fetching stream info...", text_color="#3b8ed0")
            threading.Thread(
                target=self.run_web_download, args=(url, fmt, vegas_safe, self.download_dir, cookies_file), daemon=True
            ).start()
            return

        # --- Local File / Batch Folder Branch ---
        if not self.input_paths:
            messagebox.showwarning("No Selection", "Drop or browse for file(s) or a folder first.")
            return

        raw_target = self.target_size_entry.get().strip().replace(",", ".")
        target_mb = None
        if raw_target:
            try:
                target_mb = float(raw_target)
                if target_mb <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Invalid Size", "Enter a valid number in MB (e.g., 8 or 2.5) or leave it blank.")
                return

        allowed_exts = {"Image": IMAGE_EXTS, "Video": VIDEO_EXTS, "Audio": AUDIO_EXTS}[current_tab]
        queue = [p for p in self.input_paths if os.path.splitext(p)[1].lower() in allowed_exts]

        if not queue:
            messagebox.showwarning("No Matching Files", f"No {current_tab.lower()} files found in your selection.")
            return

        ext = {"Image": self.image_fmt.get(), "Video": self.video_fmt.get(), "Audio": self.audio_fmt.get()}[current_tab]
        suffix = f"_{raw_target}MB" if target_mb else "_converted"

        out_dir = os.path.join(self.base_folder, "converted_output") if self.is_batch_folder else None
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        self.convert_btn.configure(state="disabled", text="Working...")
        threading.Thread(
            target=self.run_batch, args=(queue, out_dir, suffix, current_tab, ext, target_mb), daemon=True
        ).start()

    def run_web_download(self, url, fmt, vegas_safe, out_dir, cookies_file):
        def progress_hook(d):
            if d["status"] == "downloading":
                pct = d.get("_percent_str", "").strip()
                self.after(0, lambda p=pct: self.status_label.configure(
                    text=f"Downloading... {p}", text_color="#3b8ed0"
                ))
            elif d["status"] == "finished":
                self.after(0, lambda: self.status_label.configure(
                    text="Merging / converting with FFmpeg...", text_color="#3b8ed0"
                ))

        ydl_opts = {
            "outtmpl": os.path.join(out_dir, "%(title)s.%(ext)s"),
            "ffmpeg_location": os.path.dirname(FFMPEG_BIN) if os.path.isabs(FFMPEG_BIN) else None,
            "progress_hooks": [progress_hook],
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
        }

        if cookies_file and os.path.isfile(cookies_file):
            ydl_opts["cookiefile"] = cookies_file

        if fmt in {"mp3", "ogg", "wav"}:
            ydl_opts["format"] = "bestaudio/best"
            ydl_opts["postprocessors"] = [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": fmt,
                "preferredquality": "192",
            }]
        else:
            if vegas_safe:
                ydl_opts["format"] = "bv*[vcodec^=avc]+ba[ext=m4a]/b[ext=mp4]/bv*+ba/b"
            else:
                ydl_opts["format"] = "bv*+ba/b"
            ydl_opts["merge_output_format"] = "mp4"

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=True)
                title = info.get("title", "media")
            self.after(0, lambda: self.finish(f"Downloaded: {title}.{fmt}\nSaved in: {out_dir}"))
        except Exception as e:
            err_msg = str(e)
            self.after(0, lambda msg=err_msg: self.finish(f"Download error: {msg}", error=True))

    def run_batch(self, queue, out_dir, suffix, tab, ext, target_mb):
        total = len(queue)
        completed = 0
        try:
            for i, src in enumerate(queue, start=1):
                name = os.path.basename(src)
                self.after(0, lambda i=i, n=name: self.status_label.configure(
                    text=f"Converting {i} of {total}: {n}...", text_color="#3b8ed0"
                ))
                base_name, _ = os.path.splitext(name)
                if out_dir:
                    out_path = os.path.join(out_dir, f"{base_name}.{ext}")
                else:
                    out_path = os.path.join(os.path.dirname(src), f"{base_name}{suffix}.{ext}")

                self.run_ffmpeg(src, out_path, tab, ext, target_mb)
                completed += 1

            if total == 1 and not out_dir:
                orig_mb = os.path.getsize(queue[0]) / (1024 * 1024)
                new_mb = os.path.getsize(out_path) / (1024 * 1024)
                summary = f"Saved: {os.path.basename(out_path)} ({orig_mb:.2f} MB -> {new_mb:.2f} MB)"
            else:
                summary = f"Finished {completed}/{total} files!"
                if out_dir:
                    summary += f"\nSaved in: {out_dir}"

            self.after(0, lambda: self.finish(summary))
        except Exception as e:
            err_msg = str(e)
            self.after(0, lambda msg=err_msg: self.finish(f"Error on file {completed + 1}/{total}: {msg}", error=True))

    def run_ffmpeg(self, src, out_path, tab, ext, target_mb):
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        null_dev = "NUL" if os.name == "nt" else "/dev/null"
        pass_log = f"{out_path}_passlog"

        try:
            if ext == "gif":
                palette = f"{out_path}_palette.png"
                fps = int(self.gif_fps.get())
                width_str = self.gif_width.get()
                width = None if width_str == "Original" else int(width_str)

                while True:
                    scale_filter = "" if not width else f",scale={width}:-1:flags=lanczos"
                    vf = f"fps={fps}{scale_filter}"
                    pal_opts = "palettegen=stats_mode=diff" if target_mb else "palettegen"
                    use_opts = "paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle" if target_mb else "paletteuse"

                    subprocess.run([FFMPEG_BIN, "-y", "-i", src, "-vf", f"{vf},{pal_opts}", palette], check=True, creationflags=flags)
                    subprocess.run(
                        [FFMPEG_BIN, "-y", "-i", src, "-i", palette, "-lavfi", f"{vf}[x];[x][1:v]{use_opts}", "-loop", "0", out_path],
                        check=True,
                        creationflags=flags,
                    )
                    if os.path.exists(palette):
                        os.remove(palette)

                    if not target_mb or (os.path.getsize(out_path) / (1024 * 1024)) <= target_mb:
                        break

                    current_w = width if width else 640
                    if current_w <= 200 and fps <= 8:
                        break
                    width = max(200, int(current_w * 0.8))
                    fps = max(8, fps - 2)

            elif tab == "Video" and target_mb:
                duration = self.get_duration(src, flags)
                total_kbps = (target_mb * 8192 * 0.95) / duration
                audio_kbps = 96 if total_kbps < 500 else 128
                video_kbps = max(100, int(total_kbps - audio_kbps))

                vcodec = "libvpx-vp9" if ext == "webm" else "libx264"
                acodec = "libopus" if ext == "webm" else "aac"
                fmt_flag = ["-f", "webm"] if ext == "webm" else ["-f", "mp4"]

                subprocess.run(
                    [FFMPEG_BIN, "-y", "-i", src, "-c:v", vcodec, "-b:v", f"{video_kbps}k", "-pass", "1", "-passlogfile", pass_log, "-an"]
                    + fmt_flag
                    + [null_dev],
                    check=True,
                    creationflags=flags,
                )
                subprocess.run(
                    [
                        FFMPEG_BIN, "-y", "-i", src, "-c:v", vcodec, "-b:v", f"{video_kbps}k",
                        "-pass", "2", "-passlogfile", pass_log, "-c:a", acodec, "-b:a", f"{audio_kbps}k", out_path,
                    ],
                    check=True,
                    creationflags=flags,
                )

            elif tab == "Audio" and target_mb:
                duration = self.get_duration(src, flags)
                audio_kbps = max(32, min(320, int((target_mb * 8192 * 0.96) / duration)))
                cmd = [FFMPEG_BIN, "-y", "-i", src]
                if ext not in {"wav", "flac"}:
                    cmd += ["-b:a", f"{audio_kbps}k"]
                cmd.append(out_path)
                subprocess.run(cmd, check=True, creationflags=flags)

            elif tab == "Image" and target_mb:
                quality = 90
                scale_pct = 100
                while True:
                    cmd = [FFMPEG_BIN, "-y", "-i", src]
                    if scale_pct < 100:
                        cmd += ["-vf", f"scale=iw*{scale_pct/100:.2f}:-1"]
                    if ext in {"jpg", "jpeg"}:
                        q_val = max(2, min(31, math.ceil((100 - quality) / 3.2)))
                        cmd += ["-q:v", str(q_val)]
                    elif ext == "webp":
                        cmd += ["-quality", str(quality)]
                    cmd.append(out_path)
                    subprocess.run(cmd, check=True, creationflags=flags)

                    if (os.path.getsize(out_path) / (1024 * 1024)) <= target_mb or (quality <= 20 and scale_pct <= 25):
                        break
                    if quality > 25 and ext in {"jpg", "jpeg", "webp"}:
                        quality -= 15
                    else:
                        scale_pct = int(scale_pct * 0.8)

            else:
                subprocess.run([FFMPEG_BIN, "-y", "-i", src, out_path], check=True, creationflags=flags)

        finally:
            for f in os.listdir(os.path.dirname(out_path) or "."):
                if f.startswith(os.path.basename(pass_log)):
                    try:
                        os.remove(os.path.join(os.path.dirname(out_path), f))
                    except OSError:
                        pass

    def finish(self, msg, error=False):
        color = "#e05252" if error else "#4caf50"
        self.status_label.configure(text=msg.replace("\n", " | "), text_color=color)
        btn_label = "Download Media" if self.tabview.get() == "Web Link" else "Convert File"
        self.convert_btn.configure(state="normal", text=btn_label)
        if not error:
            messagebox.showinfo("Done", msg)

if __name__ == "__main__":
    app = MediaConverterApp()
    app.mainloop()
