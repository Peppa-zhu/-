import locale
import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


APP_TITLE = "视频音频提取器"


class AudioExtractorApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title(APP_TITLE)
        self.geometry("760x540")
        self.minsize(680, 460)

        self.url_rows = []
        self.output_dir_var = tk.StringVar()
        self.status_var = tk.StringVar(value="准备就绪")
        self.log_queue = queue.Queue()
        self.worker_thread = None
        self.yt_dlp_path = None
        self.ffmpeg_path = None

        self._build_ui()
        self._check_dependencies()
        self.after(100, self._drain_log_queue)

    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        main = ttk.Frame(self, padding=16)
        main.grid(row=0, column=0, sticky="nsew")
        main.columnconfigure(1, weight=1)
        main.rowconfigure(1, weight=0)
        main.rowconfigure(5, weight=1)

        title_label = ttk.Label(main, text=APP_TITLE, font=("Microsoft YaHei UI", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 14))

        ttk.Label(main, text="视频链接").grid(row=1, column=0, sticky="nw", padx=(0, 10), pady=6)

        url_area = ttk.Frame(main)
        url_area.grid(row=1, column=1, columnspan=2, sticky="ew", pady=6)
        url_area.columnconfigure(0, weight=1)

        self.url_list_frame = ttk.Frame(url_area)
        self.url_list_frame.grid(row=0, column=0, sticky="ew")
        self.url_list_frame.columnconfigure(0, weight=1)

        self.add_url_button = ttk.Button(url_area, text="新增", command=self._add_url_row)
        self.add_url_button.grid(row=0, column=1, sticky="ne", padx=(8, 0))

        url_hint = ttk.Label(url_area, text="请粘贴 http/https 开头的视频链接")
        url_hint.grid(row=1, column=0, columnspan=2, sticky="w")

        self._add_url_row()

        ttk.Label(main, text="输出文件夹").grid(row=2, column=0, sticky="w", padx=(0, 10), pady=6)
        output_entry = ttk.Entry(main, textvariable=self.output_dir_var)
        output_entry.grid(row=2, column=1, sticky="ew", pady=6)

        self.browse_button = ttk.Button(main, text="浏览...", command=self._choose_output_dir)
        self.browse_button.grid(row=2, column=2, sticky="ew", padx=(8, 0), pady=6)

        actions = ttk.Frame(main)
        actions.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(10, 8))
        actions.columnconfigure(1, weight=1)

        self.start_button = ttk.Button(actions, text="开始提取 MP3", command=self._start_extract)
        self.start_button.grid(row=0, column=0, sticky="w")

        status_label = ttk.Label(actions, textvariable=self.status_var)
        status_label.grid(row=0, column=1, sticky="e")

        log_frame = ttk.LabelFrame(main, text="日志")
        log_frame.grid(row=5, column=0, columnspan=3, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)

        self.log_text = tk.Text(log_frame, height=12, wrap="word", state="disabled")
        self.log_text.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=scrollbar.set)

    def _add_url_row(self):
        row_frame = ttk.Frame(self.url_list_frame)
        row_frame.grid(row=len(self.url_rows), column=0, sticky="ew", pady=(0, 6))
        row_frame.columnconfigure(0, weight=1)

        url_var = tk.StringVar()
        entry = ttk.Entry(row_frame, textvariable=url_var)
        entry.grid(row=0, column=0, sticky="ew")

        remove_button = ttk.Button(
            row_frame,
            text="删除",
            command=lambda frame=row_frame: self._remove_url_row(frame),
        )
        remove_button.grid(row=0, column=1, sticky="e", padx=(8, 0))

        self.url_rows.append(
            {
                "frame": row_frame,
                "entry": entry,
                "remove_button": remove_button,
                "var": url_var,
            }
        )
        self._refresh_remove_buttons()
        entry.focus_set()

    def _remove_url_row(self, frame):
        if len(self.url_rows) <= 1:
            return

        self.url_rows = [row for row in self.url_rows if row["frame"] is not frame]
        frame.destroy()

        for index, row in enumerate(self.url_rows):
            row["frame"].grid_configure(row=index)
        self._refresh_remove_buttons()

    def _refresh_remove_buttons(self):
        state = "normal" if len(self.url_rows) > 1 else "disabled"
        for row in self.url_rows:
            row["remove_button"].configure(state=state)

    def _set_controls_enabled(self, enabled):
        state = "normal" if enabled else "disabled"
        self.start_button.configure(state=state)
        self.add_url_button.configure(state=state)
        self.browse_button.configure(state=state)

        for row in self.url_rows:
            row["entry"].configure(state=state)
            row["remove_button"].configure(state=state if len(self.url_rows) > 1 else "disabled")

    def _choose_output_dir(self):
        selected_dir = filedialog.askdirectory(title="选择音频输出文件夹")
        if selected_dir:
            self.output_dir_var.set(selected_dir)

    def _check_dependencies(self):
        self.yt_dlp_path = self._find_tool("yt-dlp.exe")
        self.ffmpeg_path = self._find_tool("ffmpeg.exe")

        missing = []
        if not self.yt_dlp_path:
            missing.append("yt-dlp")
        if not self.ffmpeg_path:
            missing.append("ffmpeg")

        if missing:
            message = (
                "找不到以下工具："
                + "、".join(missing)
                + "\n\n请确认 exe 打包完整，或在 PowerShell 中安装后重试。"
            )
            self._append_log(message)
            self.status_var.set("缺少依赖")
            messagebox.showwarning("缺少依赖", message)
            self.start_button.configure(state="disabled")
            return

        self._append_log("依赖检查通过：yt-dlp 和 ffmpeg 均可用。")

    def _find_tool(self, filename):
        app_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        bundled_tool = app_dir / "tools" / filename
        if bundled_tool.exists():
            return str(bundled_tool)

        command_name = filename[:-4] if filename.lower().endswith(".exe") else filename
        return shutil.which(command_name)

    def _start_extract(self):
        urls = [row["var"].get().strip() for row in self.url_rows]
        urls = [url for url in urls if url]
        output_dir = self.output_dir_var.get().strip()

        if not urls:
            messagebox.showwarning("缺少链接", "请先粘贴至少一个 B 站视频链接。")
            return

        if not output_dir:
            messagebox.showwarning("缺少输出文件夹", "请先选择音频输出文件夹。")
            return

        output_path = Path(output_dir)
        if not output_path.exists() or not output_path.is_dir():
            messagebox.showwarning("输出文件夹无效", "请选择一个已经存在的文件夹。")
            return

        self._set_controls_enabled(False)
        self.status_var.set(f"正在提取 0/{len(urls)}")
        self._append_log("")
        self._append_log(f"开始批量处理，共 {len(urls)} 个链接。")

        self.worker_thread = threading.Thread(
            target=self._run_batch,
            args=(urls, output_path),
            daemon=True,
        )
        self.worker_thread.start()

    def _run_batch(self, urls, output_path):
        success_count = 0
        failed_count = 0
        total = len(urls)

        for index, url in enumerate(urls, start=1):
            self.log_queue.put(("progress", f"正在提取 {index}/{total}"))
            self.log_queue.put(("log", ""))
            self.log_queue.put(("log", f"[{index}/{total}] 开始处理链接："))
            self.log_queue.put(("log", url))

            success = self._run_yt_dlp(url, output_path)
            if success:
                success_count += 1
                self.log_queue.put(("log", f"[{index}/{total}] 提取完成。"))
            else:
                failed_count += 1
                self.log_queue.put(("log", f"[{index}/{total}] 提取失败，继续处理下一个链接。"))

        all_success = failed_count == 0
        message = f"批量提取完成：成功 {success_count} 个，失败 {failed_count} 个。"
        self.log_queue.put(("done", all_success, message))

    def _run_yt_dlp(self, url, output_path):
        output_template = str(output_path / "%(title)s.%(ext)s")
        command = [
            self.yt_dlp_path or "yt-dlp",
            "--encoding",
            "utf-8",
            "--ffmpeg-location",
            str(Path(self.ffmpeg_path).parent) if self.ffmpeg_path else "",
            "-x",
            "--audio-format",
            "mp3",
            "--audio-quality",
            "0",
            "-o",
            output_template,
            url,
        ]

        self.log_queue.put(("log", "运行命令：yt-dlp -x --audio-format mp3 --audio-quality 0 ..."))

        try:
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONUTF8"] = "1"

            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                env=env,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0,
            )

            if process.stdout:
                for line in process.stdout:
                    self.log_queue.put(("log", self._decode_process_line(line).rstrip()))

            return_code = process.wait()
        except FileNotFoundError as exc:
            self.log_queue.put(("log", f"启动失败：找不到工具。{exc}"))
            return False
        except Exception as exc:
            self.log_queue.put(("log", f"发生异常：{exc}"))
            return False

        return return_code == 0

    def _decode_process_line(self, line):
        try:
            return line.decode("utf-8")
        except UnicodeDecodeError:
            system_encoding = locale.getpreferredencoding(False)
            return line.decode(system_encoding, errors="replace")

    def _drain_log_queue(self):
        try:
            while True:
                item = self.log_queue.get_nowait()
                kind = item[0]

                if kind == "log":
                    self._append_log(item[1])
                elif kind == "progress":
                    self.status_var.set(item[1])
                elif kind == "done":
                    success, message = item[1], item[2]
                    self._append_log(message)
                    self.status_var.set("完成" if success else "部分失败")
                    self._set_controls_enabled(True)
                    if success:
                        messagebox.showinfo("完成", message)
                    else:
                        messagebox.showwarning("部分失败", message)
        except queue.Empty:
            pass

        self.after(100, self._drain_log_queue)

    def _append_log(self, text):
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")


def main():
    app = AudioExtractorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
