from __future__ import annotations

import os
import re
import sys
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from experiment_service import (
    clear_workspace_records,
    count_workspace_records,
    discover_experiments,
    run_experiment,
)


APP_TITLE = "实验拟合大师"
VOLCENGINE_URL = "https://www.volcengine.com/"
USAGE_DOC_NAME = "使用说明.txt"
ISSUE_LOG_NAME = "开发断点与问题拆解日志.txt"
LAUNCHER_BAT_NAME = "启动实验拟合大师.bat"
LAUNCHER_VBS_NAME = "启动实验拟合大师.vbs"
DESKTOP_SHORTCUT_SCRIPT_NAME = "创建桌面快捷方式.ps1"
AI_GUIDE_TEXT = (
    "1. 在火山引擎方舟申请 API Key。\n"
    "2. 打开“编辑环境变量”。\n"
    "3. 新增变量名：APK_API_KEY。\n"
    "4. 新增变量名：FITMASTER_AI_MODEL。\n"
    "5. 填入模型或批量推理端点 ID 后重启软件。"
)
DELIVERY_NOTES = (
    "当前版本已跑通访客模式最小链路：\n"
    "1. 自动发现实验函数并直接运行。\n"
    "2. 通过统一桥接接管 input/print。\n"
    "3. 结果写入所选工作区，可直接打开输出目录。\n"
    "4. 已预留会话解析、运行前后钩子和扩展入口。"
)
STATUS_LABELS = {
    "success": "已完成",
    "cancelled": "已取消",
    "error": "运行失败",
}
WORKSPACES_DIR_NAME = "工作区"
LEGACY_GUEST_WORKSPACE_NAME = "访客工作区"
INVALID_WORKSPACE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

SessionResolver = Callable[[Path], "SessionContext"]
RunHook = Callable[["SessionContext", dict], None]
ExtensionPanelHook = Callable[[tk.Misc], None]


@dataclass(slots=True)
class SessionContext:
    display_name: str
    workspace: Path
    user_id: int | None = None

    @property
    def session_label(self) -> str:
        if self.user_id is None:
            return f"访客：{self.display_name}"
        return f"用户：{self.display_name}"

    @property
    def mode_label(self) -> str:
        return "访客模式" if self.user_id is None else "登录模式"


@dataclass(slots=True)
class AppExtensionHooks:
    resolve_session: SessionResolver | None = None
    before_run: RunHook | None = None
    after_run: RunHook | None = None
    open_extension_panel: ExtensionPanelHook | None = None

    def summary_lines(self) -> list[str]:
        return [
            f"会话解析：{'已接入自定义逻辑' if self.resolve_session else '默认访客模式'}",
            f"运行前钩子：{'已接入' if self.before_run else '已预留'}",
            f"运行后钩子：{'已接入' if self.after_run else '已预留'}",
            f"扩展入口：{'已接入' if self.open_extension_panel else '已预留'}",
        ]


def resolve_app_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        for candidate in (exe_dir, exe_dir.parent, exe_dir.parent.parent):
            if (candidate / "main.py").exists() or (candidate / "实验库").exists():
                return candidate
        return exe_dir
    return Path(__file__).resolve().parent


def iter_tcl_root_candidates() -> list[Path]:
    candidates: list[Path] = []

    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS) / "tcl")  # type: ignore[attr-defined]

    custom_root = os.getenv("FITMASTER_TCL_ROOT")
    if custom_root:
        candidates.append(Path(custom_root))

    program_files = Path(os.getenv("ProgramFiles", r"C:\Program Files"))
    shadowbot_root = program_files / "ShadowBot"
    if shadowbot_root.exists():
        for pattern in ("shadowbot-*\\python310\\tcl", "shadowbot-*\\python\\tcl"):
            candidates.extend(sorted(shadowbot_root.glob(pattern), reverse=True))

    candidates.append(Path(sys.executable).resolve().parent / "tcl")
    return candidates


def prepare_tk_runtime() -> None:
    for root in iter_tcl_root_candidates():
        tcl_dir = root / "tcl8.6"
        tk_dir = root / "tk8.6"
        if tcl_dir.exists():
            os.environ["TCL_LIBRARY"] = str(tcl_dir)
        if tk_dir.exists():
            os.environ["TK_LIBRARY"] = str(tk_dir)
        if tcl_dir.exists() and tk_dir.exists():
            return


def build_guest_session(base_dir: Path) -> SessionContext:
    workspace = base_dir / LEGACY_GUEST_WORKSPACE_NAME
    workspace.mkdir(parents=True, exist_ok=True)
    return SessionContext(display_name="Guest", workspace=workspace)


def sanitize_workspace_name(name: str) -> str:
    cleaned = INVALID_WORKSPACE_CHARS.sub("_", name.strip())
    cleaned = cleaned.strip(" .")
    return cleaned or "Guest"


def get_named_workspaces(base_dir: Path) -> list[tuple[str, Path]]:
    choices: list[tuple[str, Path]] = []
    workspace_root = base_dir / WORKSPACES_DIR_NAME
    if workspace_root.exists():
        for entry in sorted(workspace_root.iterdir(), key=lambda item: item.name.lower()):
            if entry.is_dir():
                choices.append((entry.name, entry))

    legacy_workspace = base_dir / LEGACY_GUEST_WORKSPACE_NAME
    if legacy_workspace.exists():
        choices.append(("Guest（旧访客工作区）", legacy_workspace))
    return choices


def build_named_session(base_dir: Path, display_name: str) -> SessionContext:
    safe_name = sanitize_workspace_name(display_name)
    workspace = base_dir / WORKSPACES_DIR_NAME / safe_name
    workspace.mkdir(parents=True, exist_ok=True)
    return SessionContext(display_name=safe_name, workspace=workspace)


def open_path(target: Path) -> None:
    target = target.resolve()
    if not target.exists():
        raise FileNotFoundError(f"路径不存在：{target}")
    if hasattr(os, "startfile"):
        os.startfile(target)  # type: ignore[attr-defined]
        return
    webbrowser.open(target.as_uri())


class FitMasterApp(tk.Tk):
    def __init__(self, extension_hooks: AppExtensionHooks | None = None) -> None:
        prepare_tk_runtime()
        super().__init__()
        self.base_dir = resolve_app_base_dir()
        self.extension_hooks = extension_hooks or AppExtensionHooks()
        self.session = self._resolve_session()
        self.startup_workspace_note = ""
        self.experiments = discover_experiments()
        self.experiment_by_label = {
            item["display_label"]: item for item in self.experiments
        }
        self.category_values = self._get_category_values()
        default_category = self.category_values[0] if self.category_values else ""
        default_label = self._get_experiments_for_category(default_category)[0]["display_label"] if self.experiments else ""
        self.selected_category_var = tk.StringVar(value=default_category)
        self.selected_experiment_var = tk.StringVar(value=default_label)
        self.ai_enabled_var = tk.BooleanVar(
            value=bool(os.getenv("APK_API_KEY") and os.getenv("FITMASTER_AI_MODEL"))
        )
        self.ai_status_var = tk.StringVar()
        self.status_var = tk.StringVar(value="就绪")
        self.is_running = False
        self.last_result: dict | None = None
        self.history_outputs: dict[str, Path] = {}
        self.documents = {
            "usage": self.base_dir / USAGE_DOC_NAME,
            "issue_log": self.base_dir / ISSUE_LOG_NAME,
            "launcher_bat": self.base_dir / LAUNCHER_BAT_NAME,
            "launcher_vbs": self.base_dir / LAUNCHER_VBS_NAME,
            "shortcut_script": self.base_dir / DESKTOP_SHORTCUT_SCRIPT_NAME,
        }

        self._configure_window()
        self._build_layout()
        self._update_ai_toggle_label()
        self._prepare_session_workspace()
        self._append_startup_note()
        self._refresh_actions()

    def _get_category_values(self) -> list[str]:
        values = []
        for experiment in self.experiments:
            category = experiment.get("category", "未分类实验")
            if category not in values:
                values.append(category)
        return values

    def _get_experiments_for_category(self, category: str) -> list[dict]:
        if not category:
            return self.experiments
        return [
            experiment for experiment in self.experiments
            if experiment.get("category") == category
        ]

    def _resolve_session(self) -> SessionContext:
        if self.extension_hooks.resolve_session is None:
            return self._select_workspace_session()
        return self.extension_hooks.resolve_session(self.base_dir)

    def _select_workspace_session(self) -> SessionContext:
        dialog = tk.Toplevel(self)
        dialog.title("选择工作区")
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.grab_set()

        result: dict[str, SessionContext | None] = {"session": None}
        workspaces = get_named_workspaces(self.base_dir)
        display_values = [label for label, _path in workspaces]
        selected_var = tk.StringVar(value=display_values[0] if display_values else "")
        name_var = tk.StringVar()

        frame = ttk.Frame(dialog, padding=16)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="继续使用已有工作区").grid(row=0, column=0, columnspan=2, sticky="w")
        existing_box = ttk.Combobox(
            frame,
            textvariable=selected_var,
            values=display_values,
            state="readonly" if display_values else "disabled",
            width=42,
        )
        existing_box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 12))

        ttk.Label(frame, text="或输入新工作区名称").grid(row=2, column=0, columnspan=2, sticky="w")
        name_entry = ttk.Entry(frame, textvariable=name_var, width=44)
        name_entry.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 12))

        def use_existing() -> None:
            label = selected_var.get()
            for workspace_label, workspace_path in workspaces:
                if workspace_label == label:
                    display_name = "Guest" if workspace_label.startswith("Guest") else workspace_label
                    result["session"] = SessionContext(display_name=display_name, workspace=workspace_path)
                    dialog.destroy()
                    return
            messagebox.showwarning(APP_TITLE, "当前没有可继续使用的工作区。", parent=dialog)

        def create_new() -> None:
            raw_name = name_var.get().strip()
            if not raw_name:
                messagebox.showwarning(APP_TITLE, "请输入新工作区名称。", parent=dialog)
                return
            result["session"] = build_named_session(self.base_dir, raw_name)
            dialog.destroy()

        def use_default() -> None:
            result["session"] = build_guest_session(self.base_dir)
            dialog.destroy()

        button_row = ttk.Frame(frame)
        button_row.grid(row=4, column=0, columnspan=2, sticky="ew")
        button_row.columnconfigure(0, weight=1)
        button_row.columnconfigure(1, weight=1)
        button_row.columnconfigure(2, weight=1)

        ttk.Button(button_row, text="继续所选工作区", command=use_existing).grid(
            row=0, column=0, sticky="ew", padx=(0, 8)
        )
        ttk.Button(button_row, text="创建新工作区", command=create_new).grid(
            row=0, column=1, sticky="ew", padx=(0, 8)
        )
        ttk.Button(button_row, text="使用访客工作区", command=use_default).grid(
            row=0, column=2, sticky="ew"
        )

        dialog.protocol("WM_DELETE_WINDOW", use_default)
        dialog.update_idletasks()
        x = self.winfo_rootx() + max((self.winfo_width() - dialog.winfo_width()) // 2, 0)
        y = self.winfo_rooty() + max((self.winfo_height() - dialog.winfo_height()) // 2, 0)
        dialog.geometry(f"+{x}+{y}")
        dialog.after(10, lambda: name_entry.focus_force() if not display_values else existing_box.focus_force())
        self.wait_window(dialog)
        return result["session"] or build_guest_session(self.base_dir)

    def _configure_window(self) -> None:
        self.title(APP_TITLE)
        self.geometry("1260x820")
        self.minsize(1060, 720)

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 20, "bold"))
        style.configure("Muted.TLabel", font=("Microsoft YaHei UI", 10))
        style.configure("CardTitle.TLabel", font=("Microsoft YaHei UI", 11, "bold"))

    def _build_layout(self) -> None:
        shell = ttk.Frame(self, padding=18)
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(0, weight=5)
        shell.columnconfigure(1, weight=3)
        shell.rowconfigure(2, weight=1)

        self._build_header(shell)
        self._build_controls(shell)
        self._build_log_panel(shell)
        self._build_side_panel(shell)
        self._build_status_bar(shell)

    def _build_header(self, parent: ttk.Frame) -> None:
        frame = ttk.Frame(parent)
        frame.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        frame.columnconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text=APP_TITLE, style="Title.TLabel").grid(
            row=0,
            column=0,
            sticky="w",
        )
        ttk.Label(
            frame,
            text="当前交付为访客模式最小链路，可直接运行实验，并已预留后续登录与持久化扩展口。",
            style="Muted.TLabel",
            wraplength=620,
            justify="left",
        ).grid(row=1, column=0, sticky="w", pady=(4, 0))

        info = ttk.Frame(frame)
        info.grid(row=0, column=1, rowspan=2, sticky="e")
        ttk.Label(info, text=self.session.mode_label).grid(row=0, column=0, sticky="e")
        ttk.Label(info, text=self.session.session_label, style="Muted.TLabel").grid(
            row=1,
            column=0,
            sticky="e",
            pady=(4, 0),
        )
        ttk.Label(
            info,
            text=f"工作区：{self.session.workspace}",
            style="Muted.TLabel",
            wraplength=420,
            justify="right",
        ).grid(row=2, column=0, sticky="e", pady=(4, 0))
        ttk.Label(
            info,
            text=self._format_extension_summary(),
            style="Muted.TLabel",
            wraplength=420,
            justify="right",
        ).grid(row=3, column=0, sticky="e", pady=(4, 0))

    def _build_controls(self, parent: ttk.Frame) -> None:
        card = ttk.LabelFrame(parent, text="运行控制", padding=14)
        card.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        card.columnconfigure(1, weight=1)
        card.columnconfigure(3, weight=2)

        ttk.Label(card, text="实验大类").grid(row=0, column=0, sticky="w")
        self.category_box = ttk.Combobox(
            card,
            textvariable=self.selected_category_var,
            values=self.category_values,
            state="readonly",
        )
        self.category_box.grid(row=0, column=1, sticky="ew", padx=(10, 20))
        self.category_box.bind("<<ComboboxSelected>>", self._on_category_changed)

        ttk.Label(card, text="实验项目").grid(row=0, column=2, sticky="w")
        self.experiment_box = ttk.Combobox(
            card,
            textvariable=self.selected_experiment_var,
            values=[
                item["display_label"]
                for item in self._get_experiments_for_category(self.selected_category_var.get())
            ],
            state="readonly",
        )
        self.experiment_box.grid(row=0, column=3, sticky="ew", padx=(10, 0))

        self.ai_toggle_button = ttk.Checkbutton(
            card,
            textvariable=self.ai_status_var,
            variable=self.ai_enabled_var,
            command=self._update_ai_toggle_label,
        )
        self.ai_toggle_button.grid(row=1, column=0, sticky="w", pady=(12, 0))

        ttk.Label(
            card,
            text="未配置 APK_API_KEY 或 FITMASTER_AI_MODEL 时会自动跳过 AI 审计。",
            style="Muted.TLabel",
        ).grid(row=1, column=1, columnspan=3, sticky="w", pady=(12, 0))

        action_grid = ttk.Frame(card)
        action_grid.grid(row=2, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        for column in range(4):
            action_grid.columnconfigure(column, weight=1)

        self.run_button = ttk.Button(
            action_grid,
            text="开始实验",
            command=self._on_run_clicked,
        )
        self.run_button.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.clear_button = ttk.Button(
            action_grid,
            text="清空日志",
            command=self._clear_log,
        )
        self.clear_button.grid(row=0, column=1, sticky="ew", padx=(0, 8))

        self.open_output_button = ttk.Button(
            action_grid,
            text="打开本次输出",
            command=self._open_last_output_dir,
        )
        self.open_output_button.grid(row=0, column=2, sticky="ew", padx=(0, 8))

        ttk.Button(
            action_grid,
            text="打开工作区",
            command=self._open_workspace,
        ).grid(row=0, column=3, sticky="ew")

        ttk.Button(
            action_grid,
            text="打开使用文档",
            command=self._open_usage_doc,
        ).grid(row=1, column=0, sticky="ew", pady=(8, 0), padx=(0, 8))

        ttk.Button(
            action_grid,
            text="打开问题日志",
            command=self._open_issue_log,
        ).grid(row=1, column=1, sticky="ew", pady=(8, 0), padx=(0, 8))

        ttk.Button(
            action_grid,
            text="打开启动脚本",
            command=self._open_launcher_entry,
        ).grid(row=1, column=2, sticky="ew", pady=(8, 0), padx=(0, 8))

        ttk.Button(
            action_grid,
            text="扩展接口",
            command=self._open_extension_entry,
        ).grid(row=1, column=3, sticky="ew", pady=(8, 0))

    def _on_category_changed(self, _event: object | None = None) -> None:
        experiments = self._get_experiments_for_category(self.selected_category_var.get())
        labels = [item["display_label"] for item in experiments]
        self.experiment_box.configure(values=labels)
        self.selected_experiment_var.set(labels[0] if labels else "")
        self._refresh_actions()

    def _update_ai_toggle_label(self) -> None:
        if self.ai_enabled_var.get():
            self.ai_status_var.set("AI 审计：开启（点击关闭）")
        else:
            self.ai_status_var.set("AI 审计：关闭（点击开启）")

    def _build_log_panel(self, parent: ttk.Frame) -> None:
        card = ttk.LabelFrame(parent, text="运行日志", padding=14)
        card.grid(row=2, column=0, sticky="nsew", padx=(0, 14))
        card.columnconfigure(0, weight=1)
        card.rowconfigure(0, weight=1)

        self.log_text = ScrolledText(
            card,
            wrap="word",
            font=("Consolas", 10),
            state="disabled",
        )
        self.log_text.grid(row=0, column=0, sticky="nsew")

    def _build_side_panel(self, parent: ttk.Frame) -> None:
        container = ttk.Frame(parent)
        container.grid(row=2, column=1, sticky="nsew")
        container.rowconfigure(2, weight=1)
        container.columnconfigure(0, weight=1)

        delivery_card = ttk.LabelFrame(container, text="最小链路说明", padding=14)
        delivery_card.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        delivery_card.columnconfigure(0, weight=1)

        ttk.Label(
            delivery_card,
            text=DELIVERY_NOTES,
            justify="left",
            wraplength=360,
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            delivery_card,
            text="\n".join(self.extension_hooks.summary_lines()),
            style="Muted.TLabel",
            justify="left",
            wraplength=360,
        ).grid(row=1, column=0, sticky="w", pady=(10, 0))

        ai_card = ttk.LabelFrame(container, text="AI 配置说明", padding=14)
        ai_card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        ai_card.columnconfigure(0, weight=1)

        ttk.Label(
            ai_card,
            text=AI_GUIDE_TEXT,
            justify="left",
            wraplength=360,
        ).grid(row=0, column=0, sticky="w")
        ttk.Button(
            ai_card,
            text="打开火山引擎",
            command=self._open_volcengine,
        ).grid(row=1, column=0, sticky="w", pady=(10, 0))

        history_card = ttk.LabelFrame(container, text="本次会话记录", padding=14)
        history_card.grid(row=2, column=0, sticky="nsew")
        history_card.columnconfigure(0, weight=1)
        history_card.rowconfigure(0, weight=1)

        self.history_tree = ttk.Treeview(
            history_card,
            columns=("time", "experiment", "status"),
            show="headings",
            height=10,
        )
        self.history_tree.heading("time", text="时间")
        self.history_tree.heading("experiment", text="实验")
        self.history_tree.heading("status", text="状态")
        self.history_tree.column("time", width=90, anchor="center")
        self.history_tree.column("experiment", width=190, anchor="w")
        self.history_tree.column("status", width=90, anchor="center")
        self.history_tree.grid(row=0, column=0, sticky="nsew")
        self.history_tree.bind("<Double-1>", self._open_selected_history_output)
        self.history_tree.bind(
            "<<TreeviewSelect>>",
            lambda _event: self._refresh_actions(),
        )

        self.open_history_button = ttk.Button(
            history_card,
            text="打开所选输出目录",
            command=self._open_selected_history_output,
        )
        self.open_history_button.grid(row=1, column=0, sticky="ew", pady=(10, 0))

    def _build_status_bar(self, parent: ttk.Frame) -> None:
        ttk.Label(
            parent,
            textvariable=self.status_var,
            style="Muted.TLabel",
        ).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(12, 0))

    def _format_extension_summary(self) -> str:
        active_count = sum(
            bool(item)
            for item in (
                self.extension_hooks.resolve_session,
                self.extension_hooks.before_run,
                self.extension_hooks.after_run,
                self.extension_hooks.open_extension_panel,
            )
        )
        return f"扩展状态：已接入 {active_count}/4 个钩子"

    def _append_startup_note(self) -> None:
        self._append_log(f"{APP_TITLE} 已启动。\n")
        self._append_log(f"当前会话：{self.session.session_label}\n")
        self._append_log(f"工作区：{self.session.workspace}\n")
        if self.startup_workspace_note:
            self._append_log(f"{self.startup_workspace_note}\n")
            self.status_var.set(self.startup_workspace_note)
        self._append_log("最小链路已就绪，可直接选择实验并运行。\n")

    def _prepare_session_workspace(self) -> None:
        workspace = self.session.workspace
        workspace.mkdir(parents=True, exist_ok=True)

        if self.session.user_id is not None:
            return

        existing_records = count_workspace_records(str(workspace))
        if existing_records <= 0:
            self.startup_workspace_note = "未检测到历史记录，本次将从空白工作区开始。"
            return

        if workspace.name != LEGACY_GUEST_WORKSPACE_NAME:
            self.startup_workspace_note = (
                f"已进入工作区“{self.session.display_name}”，检测到 {existing_records} 份历史记录，可继续追加新结果。"
            )
            return

        should_clear = messagebox.askyesno(
            APP_TITLE,
            f"检测到访客工作区已有 {existing_records} 份历史记录。\n"
            "是否先清空旧记录，再开始本次使用？",
            parent=self,
        )
        if not should_clear:
            self.startup_workspace_note = (
                f"已保留 {existing_records} 份历史访客记录，可继续查看或追加新结果。"
            )
            return

        try:
            removed_count = clear_workspace_records(str(workspace))
        except Exception as exc:
            self.startup_workspace_note = f"清空历史访客记录失败：{type(exc).__name__}: {exc}"
            messagebox.showerror(APP_TITLE, self.startup_workspace_note, parent=self)
            return

        self.startup_workspace_note = f"已清空 {removed_count} 份历史访客记录。"

    def _refresh_actions(self) -> None:
        has_experiment = bool(self.experiments)
        has_last_output = bool(self.last_result and self.last_result.get("output_dir"))
        has_history_selection = bool(self.history_tree.selection())

        self.run_button.configure(
            state="disabled" if self.is_running or not has_experiment else "normal"
        )
        self.clear_button.configure(state="disabled" if self.is_running else "normal")
        self.open_output_button.configure(
            state="normal" if has_last_output else "disabled"
        )
        self.open_history_button.configure(
            state="normal" if has_history_selection else "disabled"
        )

    def _append_log(self, text: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", text)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
        self.log_text.update_idletasks()

    def _clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self.status_var.set("日志已清空。")

    def _on_run_clicked(self) -> None:
        if self.is_running:
            return

        label = self.selected_experiment_var.get().strip()
        if not label:
            messagebox.showwarning(APP_TITLE, "请先选择实验项目。")
            return

        self.is_running = True
        self._refresh_actions()
        self.status_var.set(f"正在运行：{label}")
        self._append_log("\n" + "=" * 60 + "\n")
        self._append_log(
            f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 启动实验：{label}\n"
        )
        self._append_log(f"当前会话：{self.session.session_label}\n")
        self._append_log(f"输出工作区：{self.session.workspace}\n")
        self._append_log(
            f"AI 审计：{'开启' if self.ai_enabled_var.get() else '关闭'}\n"
        )
        if self.ai_enabled_var.get() and (
            not os.getenv("APK_API_KEY") or not os.getenv("FITMASTER_AI_MODEL")
        ):
            self._append_log(
                "提示：未检测到 APK_API_KEY 或 FITMASTER_AI_MODEL，本次将自动跳过 AI 审计。\n"
            )

        self.after(10, lambda: self._run_selected_experiment(label))

    def _run_selected_experiment(self, label: str) -> None:
        experiment = self.experiment_by_label.get(label)
        if experiment is None:
            self.is_running = False
            self._refresh_actions()
            self.status_var.set("未找到选中的实验。")
            messagebox.showerror(APP_TITLE, "未找到选中的实验，请重新选择。")
            return

        if self.extension_hooks.before_run is not None:
            try:
                self.extension_hooks.before_run(self.session, dict(experiment))
            except Exception as exc:
                self._append_log(f"扩展钩子 before_run 执行失败：{type(exc).__name__}: {exc}\n")

        try:
            result = run_experiment(
                experiment_key=experiment["key"],
                user_workspace=str(self.session.workspace),
                ai_enabled=self.ai_enabled_var.get(),
                input_provider=self._request_input,
                output_callback=self._append_log,
            )
        except Exception as exc:
            self.status_var.set("实验启动失败。")
            self._append_log(f"\n实验启动失败：{type(exc).__name__}: {exc}\n")
            messagebox.showerror(APP_TITLE, f"实验启动失败：{exc}")
        else:
            self.last_result = result
            self._register_history_item(result)
            self._append_run_summary(result)
            if self.extension_hooks.after_run is not None:
                try:
                    self.extension_hooks.after_run(self.session, dict(result))
                except Exception as exc:
                    self._append_log(
                        f"扩展钩子 after_run 执行失败：{type(exc).__name__}: {exc}\n"
                    )
            final_status = STATUS_LABELS.get(result["status"], result["status"])
            self.status_var.set(f"{result['experiment_label']}：{final_status}")
            if result["status"] == "error":
                messagebox.showerror(
                    APP_TITLE,
                    f"{result['experiment_label']}运行失败，请查看日志。",
                )
        finally:
            self.is_running = False
            self._refresh_actions()

    def _request_input(self, prompt: str) -> str | None:
        answer = self._ask_experiment_value(prompt or "请输入实验数据：")
        if answer is not None:
            self._append_log(f"{answer}\n")
        return answer

    def _ask_experiment_value(self, prompt: str) -> str | None:
        dialog = tk.Toplevel(self)
        dialog.title(APP_TITLE)
        dialog.transient(self)
        dialog.resizable(False, False)
        dialog.grab_set()

        result: dict[str, str | None] = {"value": None}
        frame = ttk.Frame(dialog, padding=16)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)

        ttk.Label(
            frame,
            text=prompt,
            justify="left",
            wraplength=420,
        ).grid(row=0, column=0, columnspan=2, sticky="w")

        value_var = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=value_var, width=46)
        entry.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 12))

        def submit(_event: object | None = None) -> None:
            result["value"] = value_var.get()
            dialog.destroy()

        def cancel(_event: object | None = None) -> None:
            result["value"] = None
            dialog.destroy()

        ttk.Button(frame, text="确定", command=submit).grid(row=2, column=0, sticky="e", padx=(0, 8))
        ttk.Button(frame, text="取消", command=cancel).grid(row=2, column=1, sticky="w")

        dialog.bind("<Return>", submit)
        dialog.bind("<Escape>", cancel)
        dialog.protocol("WM_DELETE_WINDOW", cancel)

        dialog.update_idletasks()
        x = self.winfo_rootx() + max((self.winfo_width() - dialog.winfo_width()) // 2, 0)
        y = self.winfo_rooty() + max((self.winfo_height() - dialog.winfo_height()) // 2, 0)
        dialog.geometry(f"+{x}+{y}")
        dialog.after(10, lambda: (entry.focus_force(), entry.icursor("end")))
        self.wait_window(dialog)
        return result["value"]

    def _append_run_summary(self, result: dict) -> None:
        status_text = STATUS_LABELS.get(result["status"], result["status"])
        self._append_log("\n" + "-" * 60 + "\n")
        self._append_log(f"实验分类：{result.get('experiment_category', '未分类实验')}\n")
        if result.get("experiment_subcategory"):
            self._append_log(f"实验子类：{result['experiment_subcategory']}\n")
        self._append_log(f"实验名称：{result['experiment_label']}\n")
        self._append_log(f"运行结果：{status_text}\n")
        if result.get("error_message"):
            self._append_log(f"错误信息：{result['error_message']}\n")
        if result.get("saved_paths"):
            self._append_log("输出文件：\n")
            for path in result["saved_paths"]:
                self._append_log(f"  - {path}\n")
        if result.get("ai_report"):
            self._append_log(f"AI 报告：{result['ai_report']}\n")
        self._append_log(f"结果目录：{result['output_dir']}\n")

    def _register_history_item(self, result: dict) -> None:
        item_id = self.history_tree.insert(
            "",
            0,
            values=(
                datetime.now().strftime("%H:%M:%S"),
                result["experiment_label"],
                STATUS_LABELS.get(result["status"], result["status"]),
            ),
        )
        self.history_outputs[item_id] = Path(result["output_dir"])
        self.history_tree.selection_set(item_id)

    def _open_last_output_dir(self) -> None:
        if not self.last_result:
            return
        self._open_output(Path(self.last_result["output_dir"]))

    def _open_workspace(self) -> None:
        self._open_output(self.session.workspace)

    def _open_selected_history_output(self, _event: object | None = None) -> None:
        selection = self.history_tree.selection()
        self._refresh_actions()
        if not selection:
            return
        output_dir = self.history_outputs.get(selection[0])
        if output_dir:
            self._open_output(output_dir)

    def _open_output(self, target: Path) -> None:
        try:
            open_path(target)
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"无法打开目录：{exc}")

    def _open_usage_doc(self) -> None:
        self._open_document(self.documents["usage"], "使用文档")

    def _open_issue_log(self) -> None:
        self._open_document(self.documents["issue_log"], "问题日志")

    def _open_launcher_entry(self) -> None:
        target = self.documents["launcher_vbs"]
        if not target.exists():
            target = self.documents["launcher_bat"]
        self._open_document(target, "启动脚本")

    def _open_document(self, target: Path, label: str) -> None:
        try:
            open_path(target)
        except Exception as exc:
            messagebox.showerror(APP_TITLE, f"无法打开{label}：{exc}")

    def _open_extension_entry(self) -> None:
        if self.extension_hooks.open_extension_panel is not None:
            try:
                self.extension_hooks.open_extension_panel(self)
            except Exception as exc:
                messagebox.showerror(APP_TITLE, f"扩展入口执行失败：{exc}")
            return

        messagebox.showinfo(
            APP_TITLE,
            "当前版本已预留 4 个扩展接口：\n"
            "1. resolve_session：接管默认访客会话。\n"
            "2. before_run：实验启动前注入校验或用户态逻辑。\n"
            "3. after_run：实验完成后接管落库、审计或推送。\n"
            "4. open_extension_panel：挂接登录、用户中心或更多配置界面。",
        )

    def _open_volcengine(self) -> None:
        webbrowser.open(VOLCENGINE_URL)


def launch_app(extension_hooks: AppExtensionHooks | None = None) -> None:
    app = FitMasterApp(extension_hooks=extension_hooks)
    app.mainloop()


def main() -> None:
    try:
        launch_app()
    except tk.TclError as exc:
        python_home = Path(sys.executable).resolve().parent
        print("桌面版启动失败：当前 Python 的 Tcl/Tk 运行时不可用。")
        print(f"解释器：{sys.executable}")
        print(f"期望的 Tcl 目录：{python_home / 'tcl' / 'tcl8.6'}")
        print(f"错误信息：{exc}")
        print("已自动回退到命令行模式；如需 GUI，请先修复当前 Python 的 Tcl/Tk 安装。")
        from legacy_cli import main as legacy_main

        try:
            legacy_main()
        except EOFError:
            print("未接收到更多输入，程序已退出。")


if __name__ == "__main__":
    main()
