import builtins
import contextlib
import inspect
import io
import os
import shutil
import traceback
from datetime import datetime

os.environ.setdefault("MPLBACKEND", "Agg")

from 实验库 import 大一下物理实验, 通用绘图工具


EXPERIMENT_MODULES = [
    大一下物理实验,
    通用绘图工具,
]


EXPERIMENT_LABELS = {
    "K": "导热系数的测定",
    "R": "双臂电桥测金属电阻",
    "voice_v": "示波器的使用 / 声速测定",
    "boer_test": "波尔共振仪受迫振动",
    "custom_plot": "自定义绘图",
}

EXPERIMENT_CATEGORIES = {
    "K": ("大一下物理实验", ""),
    "R": ("大一下物理实验", ""),
    "voice_v": ("大一下物理实验", ""),
    "boer_test": ("大一下物理实验", ""),
    "custom_plot": ("自定义绘图", "普通线性图"),
}

EXCLUDED_FUNCTIONS = {
    "configure_runtime",
    "get_runtime_snapshot",
    "R2",
}


class UserCancelledError(Exception):
    pass


class CallbackTextStream(io.TextIOBase):
    def __init__(self, callback):
        self.callback = callback
        self.chunks = []

    def write(self, text):
        if not text:
            return 0
        self.chunks.append(text)
        self.callback(text)
        return len(text)

    def flush(self):
        return None

    def get_value(self):
        return "".join(self.chunks)


def discover_experiments():
    experiments = []
    for experiment_module in EXPERIMENT_MODULES:
        for name, func in inspect.getmembers(experiment_module, inspect.isfunction):
            if name.startswith("_") or name in EXCLUDED_FUNCTIONS:
                continue
            if func.__module__ != experiment_module.__name__:
                continue
            category, subcategory = EXPERIMENT_CATEGORIES.get(name, ("未分类实验", ""))
            label = EXPERIMENT_LABELS.get(name, name)
            display_parts = [part for part in (category, subcategory, label) if part]
            experiments.append(
                {
                    "key": name,
                    "label": label,
                    "category": category,
                    "subcategory": subcategory,
                    "display_label": " / ".join(display_parts),
                    "callable": func,
                    "module": experiment_module,
                }
            )

    def sort_key(item):
        preferred = list(EXPERIMENT_LABELS.keys())
        if item["key"] in preferred:
            return (0, preferred.index(item["key"]))
        return (1, item["category"], item["subcategory"], item["label"])

    return sorted(experiments, key=sort_key)


def get_experiment_map():
    return {item["key"]: item for item in discover_experiments()}


def get_workspace_records_dir(user_workspace):
    return os.path.join(user_workspace, "实验记录")


def count_workspace_records(user_workspace):
    records_dir = get_workspace_records_dir(user_workspace)
    if not os.path.isdir(records_dir):
        return 0
    return sum(1 for entry in os.scandir(records_dir))


def clear_workspace_records(user_workspace):
    records_dir = get_workspace_records_dir(user_workspace)
    if not os.path.isdir(records_dir):
        return 0

    removed_count = 0
    for entry in os.scandir(records_dir):
        path = entry.path
        if entry.is_dir():
            shutil.rmtree(path)
        else:
            os.remove(path)
        removed_count += 1
    return removed_count


def build_run_output_dir(user_workspace, experiment_key):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    records_dir = get_workspace_records_dir(user_workspace)
    run_dir = os.path.join(records_dir, f"{timestamp}_{experiment_key}")
    image_dir = os.path.join(run_dir, "生成的拟合图")
    os.makedirs(image_dir, exist_ok=True)
    return image_dir


def run_experiment(experiment_key, user_workspace, ai_enabled, input_provider, output_callback):
    experiments = get_experiment_map()
    if experiment_key not in experiments:
        raise ValueError(f"未找到实验函数：{experiment_key}")

    experiment_info = experiments[experiment_key]
    output_dir = build_run_output_dir(user_workspace, experiment_key)
    stream = CallbackTextStream(output_callback)
    input_log = []
    original_input = builtins.input

    def patched_input(prompt=""):
        if prompt:
            output_callback(prompt)
        value = input_provider(prompt)
        if value is None:
            raise UserCancelledError("用户取消了本次输入。")
        value = str(value)
        input_log.append({"prompt": prompt, "value": value})
        return value

    experiment_module = experiment_info["module"]
    if hasattr(experiment_module, "configure_runtime"):
        experiment_module.configure_runtime(output_dir=output_dir, ai_enabled=ai_enabled)
    status = "success"
    error_message = None

    try:
        builtins.input = patched_input
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            experiments[experiment_key]["callable"]()
    except UserCancelledError as exc:
        status = "cancelled"
        error_message = str(exc)
        output_callback(f"\n{error_message}\n")
    except Exception as exc:
        status = "error"
        error_message = f"{type(exc).__name__}: {exc}"
        output_callback(f"\n运行失败：{error_message}\n")
        output_callback(traceback.format_exc())
    finally:
        builtins.input = original_input

    if hasattr(experiment_module, "get_runtime_snapshot"):
        snapshot = experiment_module.get_runtime_snapshot()
    else:
        snapshot = {
            "last_ai_report": None,
            "saved_paths": [],
        }
    return {
        "experiment_key": experiment_info["key"],
        "experiment_label": experiment_info["label"],
        "experiment_category": experiment_info["category"],
        "experiment_subcategory": experiment_info["subcategory"],
        "experiment_display_label": experiment_info["display_label"],
        "status": status,
        "error_message": error_message,
        "input_log": input_log,
        "output_log": stream.get_value(),
        "ai_report": snapshot["last_ai_report"],
        "saved_paths": snapshot["saved_paths"],
        "output_dir": output_dir,
    }
