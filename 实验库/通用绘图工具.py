import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import PchipInterpolator

from 实验库.大一下物理实验 import (
    _save_current_figure,
    _show_current_figure,
    configure_runtime,
    get_runtime_snapshot,
)


def _read_positive_int(prompt, minimum=1):
    while True:
        try:
            value = int(input(prompt))
            if value < minimum:
                print(f"数量必须大于等于{minimum}")
                continue
            return value
        except ValueError:
            print("数据类型有误")


def _read_positive_float(prompt):
    while True:
        try:
            value = float(input(prompt))
            if value <= 0:
                print("数值必须大于0")
                continue
            return value
        except ValueError:
            print("数据类型有误")


def _parse_point(raw_value):
    cleaned = raw_value.strip().replace("，", ",")
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = cleaned[1:-1].strip()
    parts = [part.strip() for part in cleaned.split(",")]
    if len(parts) != 2:
        raise ValueError("请按 x,y 或 (x,y) 格式输入")
    return float(parts[0]), float(parts[1])


def _read_plot_points(line_name, point_count):
    points = []
    index = 0
    while index < point_count:
        prompt = f"请输入{line_name}第{index + 1}个数据（x,y）："
        try:
            x_value, y_value = _parse_point(input(prompt))
        except ValueError as exc:
            print(f"数据类型有误：{exc}")
            continue
        points.append((x_value, y_value))
        index += 1

    _review_plot_points(line_name, points)
    return points


def _review_plot_points(line_name, points):
    while True:
        print(f"{line_name}数据复核：")
        for index, (x_value, y_value) in enumerate(points, start=1):
            print(f"{index}: ({x_value}, {y_value})")
        action = input("确认请输入y；如需修改某个数据，请输入该数据序号：").strip().lower()
        if action in {"", "y", "yes"}:
            return
        if not action.isdigit():
            print("请输入 y 或需要修改的数据序号")
            continue
        point_index = int(action)
        if not 1 <= point_index <= len(points):
            print(f"数据序号必须在1~{len(points)}之间")
            continue
        while True:
            try:
                new_point = _parse_point(input(f"请重新输入{line_name}第{point_index}个数据（x,y）："))
            except ValueError as exc:
                print(f"数据类型有误：{exc}")
                continue
            points[point_index - 1] = new_point
            break


def _average_duplicate_x(x_values, y_values):
    point_map = {}
    for x_value, y_value in zip(x_values, y_values):
        point_map.setdefault(float(x_value), []).append(float(y_value))
    unique_x = np.array(sorted(point_map), dtype=float)
    unique_y = np.array([np.average(point_map[x_value]) for x_value in unique_x], dtype=float)
    return unique_x, unique_y


def _build_symmetric_points(unique_x, unique_y, axis_x, anchor_side):
    if anchor_side == "left":
        source_mask = unique_x <= axis_x
    else:
        source_mask = unique_x >= axis_x

    source_x = unique_x[source_mask]
    source_y = unique_y[source_mask]
    if len(source_x) < 2:
        return unique_x, unique_y, unique_x, unique_y

    mirrored_x = 2 * axis_x - source_x
    anchor_x = np.concatenate([source_x, mirrored_x])
    anchor_y = np.concatenate([source_y, source_y])
    anchor_x, anchor_y = _average_duplicate_x(anchor_x, anchor_y)
    return anchor_x, anchor_y, source_x, source_y


def _plot_smooth_line(line_name, x_sorted, y_sorted, symmetric_config):
    unique_x, unique_y = _average_duplicate_x(x_sorted, y_sorted)
    if len(unique_x) < 3:
        plt.plot(x_sorted, y_sorted, 'o-', linewidth=2, label=f'{line_name} 实验数据')
        return x_sorted, y_sorted

    anchor_x = unique_x
    anchor_y = unique_y
    source_x = unique_x
    source_y = unique_y
    show_deviation_points = False

    if symmetric_config["enabled"]:
        axis_x = symmetric_config["axis_x"]
        if axis_x is None:
            axis_x = float(unique_x[int(np.argmax(unique_y))])
        anchor_x, anchor_y, source_x, source_y = _build_symmetric_points(
            unique_x,
            unique_y,
            axis_x,
            symmetric_config["anchor_side"],
        )
        show_deviation_points = len(anchor_x) >= 3
        if len(anchor_x) < 3:
            anchor_x, anchor_y = unique_x, unique_y

    smooth_x = np.linspace(anchor_x.min(), anchor_x.max(), 500)
    smooth_y = PchipInterpolator(anchor_x, anchor_y)(smooth_x)
    label_suffix = "对称平滑曲线" if symmetric_config["enabled"] else "平滑曲线"
    line_plot = plt.plot(smooth_x, smooth_y, '-', linewidth=2.4, label=f'{line_name} {label_suffix}')
    color = line_plot[0].get_color()
    plt.scatter(
        source_x,
        source_y,
        color=color,
        s=32,
        zorder=3,
        label=f'{line_name} 实际穿过点',
    )
    if show_deviation_points:
        interp_y = np.interp(unique_x, anchor_x, anchor_y)
        deviation = np.abs(unique_y - interp_y)
        y_range = max(float(np.max(anchor_y) - np.min(anchor_y)), 1.0)
        deviation_mask = deviation > y_range * 0.08
        ignored_mask = ~np.isin(unique_x, source_x)
        marker_mask = deviation_mask | ignored_mask
        if np.any(marker_mask):
            plt.scatter(
                unique_x[marker_mask],
                unique_y[marker_mask],
                facecolors='none',
                edgecolors=color,
                s=54,
                zorder=4,
                label=f'{line_name} 偏差标点',
            )
    return smooth_x, smooth_y


def custom_plot():
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
    plt.rcParams['axes.unicode_minus'] = False

    plot_type_options = {
        "1": "平滑曲线",
        "2": "普通线性关系",
    }
    while True:
        print("请选择绘图类型：")
        print("1、平滑曲线")
        print("2、普通线性关系")
        plot_type = input("请输入绘图类型编号：").strip()
        if plot_type in plot_type_options:
            break
        print("绘图类型有误，请输入1或2")

    symmetric_config = {
        "enabled": False,
        "anchor_side": "left",
        "axis_x": None,
    }
    if plot_type == "1":
        symmetric_choice = input("是否生成对称曲线？(y/n)：").strip().lower()
        if symmetric_choice in {"y", "yes"}:
            symmetric_config["enabled"] = True
            while True:
                print("请选择对称生成方式：")
                print("1、左侧实际点对齐并生成右侧曲线")
                print("2、右侧实际点对齐并生成左侧曲线")
                align_choice = input("请输入编号：").strip()
                if align_choice == "1":
                    symmetric_config["anchor_side"] = "left"
                    break
                if align_choice == "2":
                    symmetric_config["anchor_side"] = "right"
                    break
                print("输入有误，请输入1或2")
            axis_text = input("请输入对称轴x值（留空则使用最大y值所在x）：").strip()
            if axis_text:
                try:
                    symmetric_config["axis_x"] = float(axis_text)
                except ValueError:
                    print("对称轴x值类型有误，将自动使用最大y值所在x")

    x_label = input("设置x轴（请输入x轴名称）：").strip() or "x"
    while True:
        try:
            x_step = _read_positive_float("设置x轴横坐标间距：")
            break
        except ValueError:
            print("数据类型有误")

    y_label = input("设置y轴（请输入y轴名称）：").strip() or "y"
    while True:
        try:
            y_step = _read_positive_float("设置y轴纵坐标间距：")
            break
        except ValueError:
            print("数据类型有误")

    line_count = _read_positive_int("请问您要绘制几条线？", minimum=1)

    line_series = []
    for line_index in range(line_count):
        default_name = f"第{line_index + 1}条线"
        line_name = input(f"请输入{default_name}名称：").strip() or default_name
        point_count = _read_positive_int(f"请问您要为{line_name}输入几个数据？", minimum=2)
        points = _read_plot_points(line_name, point_count)
        x_values = [point[0] for point in points]
        y_values = [point[1] for point in points]

        x_array = np.array(x_values, dtype=float)
        y_array = np.array(y_values, dtype=float)
        order = np.argsort(x_array)
        line_series.append(
            {
                "name": line_name,
                "x": x_array[order],
                "y": y_array[order],
            }
        )

    title = input("拟合图标题为：").strip() or "自定义绘图"

    plt.figure(figsize=(10, 5))
    all_x = []
    all_y = []
    for line in line_series:
        x_sorted = line["x"]
        y_sorted = line["y"]
        line_name = line["name"]
        all_x.extend(x_sorted.tolist())
        all_y.extend(y_sorted.tolist())

        if plot_type == "1" and len(np.unique(x_sorted)) >= 3:
            smooth_x, smooth_y = _plot_smooth_line(line_name, x_sorted, y_sorted, symmetric_config)
            all_x.extend(np.asarray(smooth_x, dtype=float).tolist())
            all_y.extend(np.asarray(smooth_y, dtype=float).tolist())
        else:
            coeff = np.polyfit(x_sorted, y_sorted, 1)
            fitted_y = np.polyval(coeff, x_sorted)
            line_plot = plt.plot(
                x_sorted,
                fitted_y,
                '-',
                linewidth=2.4,
                label=f'{line_name} 线性拟合 y={coeff[0]:.4g}x+{coeff[1]:.4g}',
            )
            plt.scatter(
                x_sorted,
                y_sorted,
                color=line_plot[0].get_color(),
                s=32,
                zorder=3,
                label=f'{line_name} 实验点',
            )

    x_min, x_max = float(np.min(all_x)), float(np.max(all_x))
    y_min, y_max = float(np.min(all_y)), float(np.max(all_y))
    x_padding = x_step if x_min == x_max else max(x_step, (x_max - x_min) * 0.08)
    y_padding = y_step if y_min == y_max else max(y_step, (y_max - y_min) * 0.08)
    plt.xlim(x_min - x_padding, x_max + x_padding)
    plt.ylim(y_min - y_padding, y_max + y_padding)
    plt.xticks(np.arange(x_min - x_padding, x_max + x_padding + x_step, x_step))
    plt.yticks(np.arange(y_min - y_padding, y_max + y_padding + y_step, y_step))
    plt.xlabel(x_label)
    plt.ylabel(y_label)
    plt.title(title)
    plt.grid(True, linestyle='--', alpha=0.65)
    plt.legend()
    plt.tight_layout()
    _save_current_figure(f"{title}.pdf")
    _show_current_figure()

    print("绘图类型:", plot_type_options[plot_type])
    for line in line_series:
        print(f"{line['name']} x轴数据:", line["x"].tolist())
        print(f"{line['name']} y轴数据:", line["y"].tolist())
