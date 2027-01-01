"""Zero-dependency Desktop GUI (tkinter) for SkillFlow-Auto Windows/Ubuntu single-file app."""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import webbrowser
from pathlib import Path
from typing import Optional

from .router import BranchRouter
from .rust_bridge import RustDataEngine
from .workflow_runner import WorkflowAutomationRunner


def _find_skillflow_editor_bin() -> Optional[Path]:
    exe = "skillflow.exe" if os.name == "nt" else "skillflow"
    here = Path(__file__).resolve()
    candidates = []
    meipass = getattr(__import__("sys"), "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "bin" / exe)
    if len(here.parents) >= 3:
        root = here.parents[2]
        candidates.extend([root / "bin" / exe, root / "target" / "release" / exe])
    for c in candidates:
        if c.is_file():
            return c
    found = shutil.which(exe)
    return Path(found) if found else None


def _find_editor_html() -> Path:
    meipass = getattr(__import__("sys"), "_MEIPASS", None)
    root = Path(meipass) if meipass else Path(__file__).resolve().parents[2]
    return root / "ui.html"


def launch_desktop() -> int:
    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, scrolledtext, ttk
    except ImportError as exc:
        print(f"Desktop GUI requires tkinter (on Ubuntu: sudo apt-get install python3-tk): {exc}")
        return 1

    root = tk.Tk()
    root.title("SkillFlow-Auto 2.2.0 · Rust 数据清洗 + Python 工作流 Prompt 组装")
    root.geometry("760x560")

    pkg_var = tk.StringVar()
    in_var = tk.StringVar()
    out_var = tk.StringVar()
    bridge_var = tk.StringVar(value="auto")
    min_level_var = tk.StringVar(value="WARN")
    redact_var = tk.BooleanVar(value=True)
    scripts_var = tk.BooleanVar(value=True)
    watching = {"active": False}

    def log(msg: str) -> None:
        log_box.configure(state="normal")
        log_box.insert("end", msg + "\n")
        log_box.see("end")
        log_box.configure(state="disabled")

    def build_runner() -> WorkflowAutomationRunner:
        engine = RustDataEngine(bridge=bridge_var.get())
        log(f"[ENGINE] Active data backend: {engine.backend_name}")
        return WorkflowAutomationRunner(
            engine=engine,
            router=BranchRouter(),
            allow_scripts=scripts_var.get(),
            clean_options={"min_level": min_level_var.get(), "redact_pii": redact_var.get()},
        )

    def run_batch() -> None:
        if not pkg_var.get() or not in_var.get() or not out_var.get():
            messagebox.showwarning("缺少路径", "请先选择 SkillFlow ZIP 包、输入目录和输出目录。")
            return

        def worker() -> None:
            try:
                runner = build_runner()
                summary = runner.run_batch(Path(pkg_var.get()), Path(in_var.get()), Path(out_var.get()))
                root.after(0, lambda: log(f"[BATCH] 完成：{summary['passed']}/{summary['total']} 成功 -> {out_var.get()}"))
            except Exception as exc:
                root.after(0, lambda msg=f"[ERROR] {exc}": log(msg))

        threading.Thread(target=worker, daemon=True).start()

    def toggle_watch() -> None:
        if watching["active"]:
            watching["active"] = False
            watch_btn.configure(text="启动目录监听 (Watch)")
            log("[WATCH] 已请求停止监听。")
            return
        if not pkg_var.get() or not in_var.get() or not out_var.get():
            messagebox.showwarning("缺少路径", "请先选择 SkillFlow ZIP 包、输入目录和输出目录。")
            return
        watching["active"] = True
        watch_btn.configure(text="停止监听")
        log(f"[WATCH] 开始监听目录：{in_var.get()}")

        def worker() -> None:
            try:
                runner = build_runner()
                runner.watch_directory(
                    Path(pkg_var.get()),
                    Path(in_var.get()),
                    Path(out_var.get()),
                    interval_sec=2.0,
                    on_event=lambda m: root.after(0, lambda msg=m: log(msg)),
                    stop_flag=lambda: not watching["active"],
                )
            except Exception as exc:
                root.after(0, lambda msg=f"[ERROR] {exc}": log(msg))
            finally:
                watching["active"] = False
                root.after(0, lambda: watch_btn.configure(text="启动目录监听 (Watch)"))

        threading.Thread(target=worker, daemon=True).start()

    def open_editor() -> None:
        srv = _find_skillflow_editor_bin()
        if srv is not None:
            subprocess.Popen([str(srv)])
            log(f"[EDITOR] 已启动本机 SkillFlow 服务：{srv}")
            return
        ui_html = _find_editor_html()
        if ui_html.is_file():
            webbrowser.open(ui_html.as_uri())
            log(f"[EDITOR] 已打开离线编辑器：{ui_html}")
        else:
            messagebox.showinfo("未找到编辑器", "未检测到 skillflow 可执行文件或 ui.html。")

    frm = ttk.Frame(root, padding=12)
    frm.pack(fill="both", expand=True)

    def add_row(row: int, label: str, var: tk.StringVar, is_dir: bool) -> None:
        ttk.Label(frm, text=label).grid(row=row, column=0, sticky="w", pady=4)
        ttk.Entry(frm, textvariable=var, width=58).grid(row=row, column=1, sticky="ew", padx=6)

        def pick() -> None:
            p = filedialog.askdirectory() if is_dir else filedialog.askopenfilename(filetypes=[("SkillFlow ZIP", "*.zip"), ("All", "*.*")])
            if p:
                var.set(p)

        ttk.Button(frm, text="选择...", command=pick).grid(row=row, column=2)

    add_row(0, "SkillFlow 包 (.zip)", pkg_var, False)
    add_row(1, "业务数据输入目录", in_var, True)
    add_row(2, "Prompt 输出目录", out_var, True)

    opts = ttk.Frame(frm)
    opts.grid(row=3, column=0, columnspan=3, sticky="ew", pady=8)
    ttk.Label(opts, text="Rust 桥接:").pack(side="left")
    ttk.Combobox(opts, textvariable=bridge_var, values=("auto", "pyo3", "cli"), width=8, state="readonly").pack(side="left", padx=4)
    ttk.Label(opts, text="日志最低级别:").pack(side="left", padx=(10, 0))
    ttk.Combobox(opts, textvariable=min_level_var, values=("DEBUG", "INFO", "WARN", "ERROR"), width=8, state="readonly").pack(side="left", padx=4)
    ttk.Checkbutton(opts, text="PII 脱敏", variable=redact_var).pack(side="left", padx=8)
    ttk.Checkbutton(opts, text="允许执行包内 scripts/", variable=scripts_var).pack(side="left", padx=8)

    btns = ttk.Frame(frm)
    btns.grid(row=4, column=0, columnspan=3, sticky="w", pady=6)
    ttk.Button(btns, text="执行批量处理 (Batch)", command=run_batch).pack(side="left", padx=(0, 8))
    watch_btn = ttk.Button(btns, text="启动目录监听 (Watch)", command=toggle_watch)
    watch_btn.pack(side="left", padx=(0, 8))
    ttk.Button(btns, text="打开 SkillFlow 可视化编排器", command=open_editor).pack(side="left")

    log_box = scrolledtext.ScrolledText(frm, height=18, state="disabled")
    log_box.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=(8, 0))
    frm.columnconfigure(1, weight=1)
    frm.rowconfigure(5, weight=1)

    log("就绪：选择 SkillFlow ZIP 包与业务数据目录（支持 CSV / LOG / MD / TXT），点击批量处理或监听即可自动清洗并组装 Prompt。")
    root.mainloop()
    return 0
