import os
import re
import sys
from pathlib import Path

from experiment_service import clear_workspace_records, count_workspace_records, run_experiment


EXPERIMENT_KEY_BY_CATEGORY = {
    "1": "K",
    "2": "R",
    "3": "voice_v",
    "4": "boer_test",
}

PLOT_KEY_BY_MENU = {
    "1": "custom_plot",
}

STATUS_LABELS = {
    "success": "已完成",
    "cancelled": "已取消",
    "error": "运行失败",
}
WORKSPACES_DIR_NAME = "工作区"
LEGACY_GUEST_WORKSPACE_NAME = "访客工作区"
INVALID_WORKSPACE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _safe_print(text):
    message = f"{text}\n"
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        sys.stdout.write(message)
    except UnicodeEncodeError:
        sys.stdout.buffer.write(message.encode(encoding, errors="replace"))
    sys.stdout.flush()


def _stream_output(text):
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        sys.stdout.write(text)
    except UnicodeEncodeError:
        sys.stdout.buffer.write(text.encode(encoding, errors="replace"))
    sys.stdout.flush()


def _request_input(_prompt=""):
    return input()


def _resolve_guest_workspace():
    base_dir = Path(__file__).resolve().parent
    workspace = base_dir / LEGACY_GUEST_WORKSPACE_NAME
    workspace.mkdir(parents=True, exist_ok=True)
    return workspace


def _sanitize_workspace_name(name):
    cleaned = INVALID_WORKSPACE_CHARS.sub("_", name.strip())
    cleaned = cleaned.strip(" .")
    return cleaned or "Guest"


def _list_workspaces(base_dir):
    choices = []
    workspace_root = base_dir / WORKSPACES_DIR_NAME
    if workspace_root.exists():
        for entry in sorted(workspace_root.iterdir(), key=lambda item: item.name.lower()):
            if entry.is_dir():
                choices.append((entry.name, entry))

    legacy_workspace = base_dir / LEGACY_GUEST_WORKSPACE_NAME
    if legacy_workspace.exists():
        choices.append(("Guest（旧访客工作区）", legacy_workspace))
    return choices


def _select_workspace():
    base_dir = Path(__file__).resolve().parent
    choices = _list_workspaces(base_dir)
    _safe_print("=" * 30)
    _safe_print("工作区选择")
    _safe_print("=" * 30)
    for index, (label, path) in enumerate(choices, start=1):
        _safe_print(f"{index}、继续使用 {label} -> {path}")
    create_index = len(choices) + 1
    guest_index = len(choices) + 2
    _safe_print(f"{create_index}、创建新命名工作区")
    _safe_print(f"{guest_index}、使用访客工作区")

    while True:
        choice = input(f"请选择工作区（1~{guest_index}）：").strip()
        if not choice.isdigit():
            _safe_print("输入错误，请输入数字。")
            continue
        choice_num = int(choice)
        if 1 <= choice_num <= len(choices):
            workspace = choices[choice_num - 1][1]
            workspace.mkdir(parents=True, exist_ok=True)
            return workspace
        if choice_num == create_index:
            name = input("请输入新工作区名称：").strip()
            if not name:
                _safe_print("工作区名称不能为空。")
                continue
            workspace = base_dir / WORKSPACES_DIR_NAME / _sanitize_workspace_name(name)
            workspace.mkdir(parents=True, exist_ok=True)
            return workspace
        if choice_num == guest_index:
            return _resolve_guest_workspace()
        _safe_print(f"输入错误，请输入1~{guest_index}之间的数字。")


def _prepare_guest_workspace(workspace):
    existing_records = count_workspace_records(str(workspace))
    if existing_records <= 0:
        _safe_print("未检测到历史访客记录，本次将从空白工作区开始。")
        return

    if workspace.name != LEGACY_GUEST_WORKSPACE_NAME:
        _safe_print(f"已进入工作区 {workspace.name}，检测到 {existing_records} 份历史记录，可继续追加新结果。")
        return

    choice = input(
        f"检测到访客工作区已有 {existing_records} 份历史记录，是否先清空？(y/n)："
    ).strip().lower()
    if choice != "y":
        _safe_print(f"已保留 {existing_records} 份历史访客记录。")
        return

    removed_count = clear_workspace_records(str(workspace))
    _safe_print(f"已清空 {removed_count} 份历史访客记录。")


def directory():
    _safe_print("=" * 30)
    _safe_print("物理实验程序菜单")
    _safe_print("=" * 30)
    _safe_print("1、大一下物理实验")
    _safe_print("2、自定义绘图")
    _safe_print("=" * 30)


def d1_directory():
    _safe_print("=" * 30)
    _safe_print("大一下物理实验")
    _safe_print("=" * 30)
    _safe_print("1、导热系数的测定")
    _safe_print("2、双臂电桥测金属电阻")
    _safe_print("3、示波器的使用,声速测定")
    _safe_print("4、波尔共振仪受迫振动")
    _safe_print("=" * 30)


def plot_directory():
    _safe_print("=" * 30)
    _safe_print("自定义绘图")
    _safe_print("=" * 30)
    _safe_print("1、普通线性图")
    _safe_print("=" * 30)


def get_valid_category():
    """校验大类输入"""
    while True:
        category = input("请选择实验大类（1~2的纯数字）：").strip()
        if category in {"1", "2"}:
            return category
        _safe_print("输入错误！实验大类必须是1~2之间的纯数字，请重新输入。")


def get_valid_experiment_num(max_num):
    """校验实验号"""
    while True:
        num_str = input(f"请输入实验号码（1~{max_num}的纯数字）：").strip()
        if num_str.isdigit():
            num = int(num_str)
            if 1 <= num <= max_num:
                return num_str
        _safe_print(f"输入错误！实验号码必须是1~{max_num}之间的纯数字，请重新输入。")


def main():
    workspace = _select_workspace()
    _prepare_guest_workspace(workspace)
    ai_enabled = bool(os.getenv("APK_API_KEY") and os.getenv("FITMASTER_AI_MODEL"))
    _safe_print(f"当前工作区：{workspace}")
    _safe_print(f"AI审计：{'开启' if ai_enabled else '关闭'}")
    directory()
    while True:
        category = get_valid_category()
        if category == "1":
            d1_directory()
            experiment_key = EXPERIMENT_KEY_BY_CATEGORY.get(get_valid_experiment_num(4))
        else:
            plot_directory()
            experiment_key = PLOT_KEY_BY_MENU.get(get_valid_experiment_num(1))

        _safe_print("\n即将运行所选实验")
        result = run_experiment(
            experiment_key=experiment_key,
            user_workspace=str(workspace),
            ai_enabled=ai_enabled,
            input_provider=_request_input,
            output_callback=_stream_output,
        )
        _safe_print(f"\n运行结果：{STATUS_LABELS.get(result['status'], result['status'])}")
        _safe_print(f"实验分类：{result.get('experiment_category', '未分类实验')}")
        if result.get("experiment_subcategory"):
            _safe_print(f"实验子类：{result['experiment_subcategory']}")
        _safe_print(f"结果目录：{result['output_dir']}")

        choice = input("\n是否继续使用？(y/n)：").strip().lower()
        if choice != "y":
            _safe_print("程序退出，再见！")
            sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        _safe_print("\n程序被用户中断，已退出。")
    except EOFError:
        _safe_print("\n未接收到输入，程序已退出。")
    except Exception as exc:
        _safe_print(f"\n程序出错：{exc}")
        input("按回车键退出...")
