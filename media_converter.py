import math
import os
import subprocess
import sys
import threading
from tkinter import filedialog, messagebox

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".ico"}
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".gif"}
AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".flac", ".m4a"}


def get_bin_path(binary_name):
    # Checks inside PyInstaller's temp bundle first, then the exe's folder, then system PATH
    if hasattr(sys, "_MEIPASS"):
        bundled = os.path.join(sys._MEIPASS, binary_name)
        if os.path.exists(bundled):
            return bundled
    local = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), binary_name)
    if os.path.exists(local):
        return local
    return binary_name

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
        self.geometry("520x485")
        self.resizable(False, False)

        self.input_paths = []
        self.is_batch_folder = False
        self.base_folder = ""

        # --- Drag & Drop / File & Folder Picker Zone ---
        self.drop_frame = ctk.CTkFrame(self, corner_radius=10, border_width=2, border_color="#3b8ed0")
        self.drop_frame.pack(fill="x", padx=20, pady=(20, 10))

        self.drop_label = ctk.CTkLabel(
            self.drop_frame,
            text="Drag & Drop files or a folder here\nor choose below",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=75,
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

        # --- Tabs: Image, Video, Audio ---
        self.tabview = ctk.CTkTabview(self, height=165)
        self.tabview.pack(fill="both", expand=True, padx=20, pady=5)

        self.tab_image = self.tabview.add("Image")
        self.tab_video = self.tabview.add("Video")
        self.tab_audio = self.tabview.add("Audio")

        # Image Tab Controls
        ctk.CTkLabel(self.tab_image, text="Target Image Format:").pack(anchor="w", padx=15, pady=(15, 5))
        self.image_fmt = ctk.CTkOptionMenu(self.tab_image, values=["png", "jpg", "webp", "bmp", "ico"])
        self.image_fmt.set("png")
        self.image_fmt.pack(anchor="w", padx=15)

        # Video Tab Controls
        vid_row1 = ctk.CTkFrame(self.tab_video, fg_color="transparent")
        vid_row1.pack(fill="x", padx=15, pady=(10, 5))

        ctk.CTkLabel(vid_row1, text="Target Format:").pack(side="left", padx=(0, 10))
        self.video_fmt = ctk.CTkOptionMenu(
            vid_row1, values=["mp4", "gif", "mkv", "webm", "mov"], command=self.toggle_gif_options
        )
        self.video_fmt.set("gif")
        self.video_fmt.pack(side="left")

        self.gif_opts = ctk.CTkFrame(self.tab_video, fg_color="transparent")
        self.gif_opts.pack(fill="x", padx=15, pady=10)

        ctk.CTkLabel(self.gif_opts, text="GIF FPS:").pack(side="left", padx=(0, 5))
        self.gif_fps = ctk.CTkOptionMenu(self.gif_opts, values=["12", "15", "24", "30"], width=75)
        self.gif_fps.set("15")
        self.gif_fps.pack(side="left", padx=(0, 15))

        ctk.CTkLabel(self.gif_opts, text="Width (px):").pack(side="left", padx=(0, 5))
        self.gif_width = ctk.CTkOptionMenu(self.gif_opts, values=["Original", "480", "640", "800"], width=95)
        self.gif_width.set("640")
        self.gif_width.pack(side="left")

        # Audio Tab Controls
        ctk.CTkLabel(self.tab_audio, text="Target Audio Format:").pack(anchor="w", padx=15, pady=(15, 5))
        self.audio_fmt = ctk.CTkOptionMenu(self.tab_audio, values=["ogg", "mp3", "wav", "flac", "m4a"])
        self.audio_fmt.set("ogg")
        self.audio_fmt.pack(anchor="w", padx=15)
        # --- Desired File Size Input ---
        size_row = ctk.CTkFrame(self, fg_color="transparent")
        size_row.pack(fill="x", padx=22, pady=(8, 4))

        ctk.CTkLabel(size_row, text="Desired max file size (MB):", font=ctk.CTkFont(size=13)).pack(side="left", padx=(0, 10))
        self.target_size_entry = ctk.CTkEntry(size_row, width=90, placeholder_text="Optional")
        self.target_size_entry.pack(side="left")
        ctk.CTkLabel(size_row, text="(leave blank for normal)", text_color="gray", font=ctk.CTkFont(size=12)).pack(
            side="left", padx=(8, 0)
        )

        # --- Convert Button & Status ---
        self.convert_btn = ctk.CTkButton(
            self, text="Convert File", height=38, font=ctk.CTkFont(size=14, weight="bold"), command=self.start_conversion
        )
        self.convert_btn.pack(fill="x", padx=20, pady=(6, 5))

        self.status_label = ctk.CTkLabel(self, text="Ready", text_color="gray")
        self.status_label.pack(anchor="w", padx=22, pady=(0, 10))

    def toggle_gif_options(self, choice):
        if choice == "gif":
            self.gif_opts.pack(fill="x", padx=15, pady=10)
        else:
            self.gif_opts.pack_forget()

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
        else:
            self.drop_label.configure(text=f"Selected:\n{len(valid_files)} files ready")

        self.status_label.configure(text="Ready to convert", text_color="gray")

    def get_duration(self, src, flags):
        res = subprocess.run(
            [FFPROBE_BIN, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", src],
            check=False, capture_output=True,
            text=True,
            creationflags=flags,
        )
        return max(float(res.stdout.strip()), 0.5)

    def start_conversion(self):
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

        current_tab = self.tabview.get()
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
            self.after(0, lambda: self.finish(f"Error on file {completed + 1}/{total}: {e}", error=True))

    def run_ffmpeg(self, src, out_path, tab, ext, target_mb):
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        null_dev = "NUL" if os.name == "nt" else "/dev/null"
        pass_log = f"{out_path}_passlog"

        try:
            # --- 1. GIF CONVERSION ---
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

            # --- 2. VIDEO TARGET SIZE (TWO-PASS BITRATE) ---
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

            # --- 3. AUDIO TARGET SIZE ---
            elif tab == "Audio" and target_mb:
                duration = self.get_duration(src, flags)
                audio_kbps = max(32, min(320, int((target_mb * 8192 * 0.96) / duration)))
                cmd = [FFMPEG_BIN, "-y", "-i", src]
                if ext not in {"wav", "flac"}:
                    cmd += ["-b:a", f"{audio_kbps}k"]
                cmd.append(out_path)
                subprocess.run(cmd, check=True, creationflags=flags)

            # --- 4. IMAGE TARGET SIZE ---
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

            # --- 5. NORMAL CONVERSION (BLANK FIELD) ---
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
        self.convert_btn.configure(state="normal", text="Convert File")
        if not error:
            messagebox.showinfo("Done", msg)


if __name__ == "__main__":
    app = MediaConverterApp()
    app.mainloop()
