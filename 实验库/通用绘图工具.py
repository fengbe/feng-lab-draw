import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import PchipInterpolator

from 实验库.大一下物理实验 import (
    _save_current_figure,
    _show_current_figure,
    configure_runtime,
    get_runtime_snapshot,
)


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

    x_label = input("设置x轴（请输入x轴名称）：").strip() or "x"
    while True:
        try:
            x_step = float(input("设置x轴横坐标间距："))
            if x_step <= 0:
                print("横坐标间距必须大于0")
                continue
            break
        except ValueError:
            print("数据类型有误")

    y_label = input("设置y轴（请输入y轴名称）：").strip() or "y"
    while True:
        try:
            y_step = float(input("设置y轴纵坐标间距："))
            if y_step <= 0:
                print("纵坐标间距必须大于0")
                continue
            break
        except ValueError:
            print("数据类型有误")

    while True:
        try:
            line_count = int(input("请问您要绘制几条线？"))
            if line_count <= 0:
                print("线条数量必须大于0")
                continue
            break
        except ValueError:
            print("数据类型有误")

    line_series = []
    for line_index in range(line_count):
        default_name = f"第{line_index + 1}条线"
        line_name = input(f"请输入{default_name}名称：").strip() or default_name
        while True:
            try:
                point_count = int(input(f"请输入{line_name}实验点个数："))
                if point_count < 2:
                    print("至少需要2个实验点")
                    continue
                break
            except ValueError:
                print("数据类型有误")

        x_values = []
        for i in range(point_count):
            while True:
                try:
                    x_value = float(input(f"{line_name}第{i + 1}个x轴参数为："))
                    x_values.append(x_value)
                    break
                except ValueError:
                    print("数据类型有误")

        y_values = []
        for i in range(point_count):
            while True:
                try:
                    y_value = float(input(f"{line_name}第{i + 1}个y轴参数为："))
                    y_values.append(y_value)
                    break
                except ValueError:
                    print("数据类型有误")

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
            point_map = {}
            for x_value, y_value in zip(x_sorted, y_sorted):
                point_map.setdefault(float(x_value), []).append(float(y_value))
            unique_x = np.array(sorted(point_map), dtype=float)
            unique_y = np.array([np.average(point_map[x_value]) for x_value in unique_x], dtype=float)
            if len(unique_x) >= 3:
                smooth_x = np.linspace(unique_x.min(), unique_x.max(), 500)
                smooth_y = PchipInterpolator(unique_x, unique_y)(smooth_x)
                line_plot = plt.plot(smooth_x, smooth_y, '-', linewidth=2.4, label=f'{line_name} 平滑曲线')
                plt.scatter(
                    unique_x,
                    unique_y,
                    color=line_plot[0].get_color(),
                    s=32,
                    zorder=3,
                    label=f'{line_name} 实验点',
                )
            else:
                plt.plot(x_sorted, y_sorted, 'o-', linewidth=2, label=f'{line_name} 实验数据')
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
