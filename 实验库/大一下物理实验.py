
import os
import re
import sys

import matplotlib.pyplot as plt
import numpy as np
from openai import OpenAI
from scipy.optimize import curve_fit

api_key = os.getenv('APK_API_KEY')
BATCH_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3/batch"
BATCH_MODEL = os.getenv("FITMASTER_AI_MODEL", "")
client = None
if api_key:
    client = OpenAI(
        base_url=BATCH_BASE_URL,
        api_key=api_key
    )

_runtime_context = {
    "output_dir": None,
    "ai_enabled": True,
    "saved_paths": [],
    "last_ai_report": None,
}


def configure_runtime(output_dir=None, ai_enabled=True):
    _runtime_context["output_dir"] = output_dir
    _runtime_context["ai_enabled"] = ai_enabled
    _runtime_context["saved_paths"] = []
    _runtime_context["last_ai_report"] = None


def get_runtime_snapshot():
    return {
        "output_dir": _runtime_context["output_dir"],
        "ai_enabled": _runtime_context["ai_enabled"],
        "saved_paths": list(_runtime_context["saved_paths"]),
        "last_ai_report": _runtime_context["last_ai_report"],
    }


def _get_runtime_base_dir():
    """优先使用打包后可写的程序目录，避免写入临时解包目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _sanitize_filename(filename):
    return re.sub(r'[\\/:*?"<>|]+', "_", filename).strip() or "未命名图片.pdf"


def _safe_console_print(text):
    message = f"{text}\n"
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        sys.stdout.write(message)
    except UnicodeEncodeError:
        sys.stdout.buffer.write(message.encode(encoding, errors="replace"))
    sys.stdout.flush()


def _save_current_figure(filename):
    save_name = _sanitize_filename(filename)
    candidates = []
    if _runtime_context["output_dir"]:
        candidates.append(_runtime_context["output_dir"])
    candidates.extend([
        os.path.join(_get_runtime_base_dir(), "生成的拟合图"),
        os.path.join(os.getcwd(), "生成的拟合图"),
        os.path.join(os.path.expanduser("~"), "生成的拟合图"),
    ])
    last_error = None
    for output_dir in candidates:
        try:
            os.makedirs(output_dir, exist_ok=True)
            save_path = os.path.join(output_dir, save_name)
            plt.savefig(save_path, dpi=600, bbox_inches='tight')
            _runtime_context["saved_paths"].append(save_path)
            _safe_console_print(f"拟合图已保存到: {save_path}")
            return save_path
        except Exception as exc:
            last_error = exc
    raise RuntimeError(f"图片保存失败：{last_error}")


def _show_current_figure():
    backend = plt.get_backend().lower()
    if backend not in {"agg", "pdf", "svg"}:
        plt.show()
    else:
        plt.close()


def _extract_chat_completion_text(response):
    try:
        content = response.choices[0].message.content
    except Exception:
        return ""

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                text = item.get("text")
            else:
                text = getattr(item, "text", None)
            if text:
                parts.append(str(text))
        return "\n".join(parts).strip()

    return str(content).strip()


def _run_ai_audit(prompt):
    if not _runtime_context["ai_enabled"]:
        _runtime_context["last_ai_report"] = "本次运行未启用AI审计。"
        _safe_console_print("本次运行未启用AI审计。")
        return

    if not api_key:
        _runtime_context["last_ai_report"] = "未检测到 APK_API_KEY，已跳过AI审计。"
        _safe_console_print("未检测到 APK_API_KEY，已跳过AI审计。")
        return
    if not BATCH_MODEL:
        _runtime_context["last_ai_report"] = "未检测到 FITMASTER_AI_MODEL，已跳过AI审计。"
        _safe_console_print("未检测到 FITMASTER_AI_MODEL，已跳过AI审计。")
        return

    try:
        _safe_console_print('正在进行ai审计数据中')
        resp = client.chat.completions.create(
            model=BATCH_MODEL,
            messages=[{"role": "user", "content": prompt}],
        )
        report = _extract_chat_completion_text(resp)
        _runtime_context["last_ai_report"] = report
        _safe_console_print("【数据可信度&物理规律审查报告】")
        _safe_console_print(report)
    except Exception as exc:
        _runtime_context["last_ai_report"] = f"AI审计失败：{exc}"
        _safe_console_print(f"AI审计失败：{exc}")


#导热系数的测定
def K():
    x=int(input("请输入实验结束所需时间/s"))
    t=np.array([i for i in range(0,x+1,20)])
    n=len(t)
    print(f"需要录入{n}个温度数据")
    T=[]
    for i in range(n):
        while True:
            try:
               temp = float(input(f"录入{t[i]}s时的温度T2："))
               if i>0 and temp>T[i-1]:
                   print(f"错误:降温实验中，当前温度{temp}大于前一个{T[i-1]}℃")
                   continue
               break
            except  :
                print("数据有错")
        T.append(temp)

    T2=np.array(T)
    dt = np.diff(t)
    dT2 = np.diff(T2)
    k = dT2 / dt
    k_avg = np.average(k)
    t_k = (t[:-1] + t[1:]) / 2

    # 绘图
    plt.figure(figsize=(10, 4))
    plt.subplot(121)
    plt.plot(t, T2, 'o-', label='T2(t)')
    plt.xlabel('t/s')
    plt.ylabel('T2/℃')
    plt.legend()
    plt.subplot(122)
    plt.plot(t_k, k, 's-', label=f'k={k_avg}')
    plt.xlabel('t/s')
    plt.ylabel('k/(℃/s)')
    plt.legend()
    plt.tight_layout()
    _save_current_figure('温度变化率.pdf')
    _show_current_figure()

    print("转换后的数组T2:",T2)
    print("温度平均变化率k:",np.round(k_avg,2))

    # 提示词：需要联网查牛皮橡胶导热规律
    prompt = f"""
    本次实验样品为牛皮橡胶复合材料，自然降温导热实验。
    时间t={t.tolist()},温度T2={T2.tolist()}，平均降温速率{k_avg:.2f}℃/s。
    请联网查询牛皮橡胶材料标准导热系数与自然降温规律，
    输出50字左右报告，判断实验数据是否符合现实物理规律。
    """
    # 这里**必须传入tools开启联网**
    _run_ai_audit(prompt)


#双臂电桥测金属电阻
def R():
    # 配置中文字体（以微软雅黑为例，Windows系统自带）
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
    # 解决负号显示为方块的问题
    plt.rcParams['axes.unicode_minus'] = False
    metal_name=input("请输入你要测量的金属")
    x=float(input('测量的长度/cm'))
    t = np.arange(10,x+1,10.00)
    t=np.round(t,2)
    n=len(t)
    data_all=[]#比较臂数据
    for i in range(n):

        while True:
             try:
                num = float(input(f"录入{t[i]}比率臂数据"))
                data=float(input(f"录入{t[i]}时比较臂数据"))
                data=data*num
                if i > 0 and data < data_all[i - 1]:
                  print(f"错误:当前数据{data}小于前一个{data_all[i - 1]}数据")
                  continue
                break
             except ValueError:
                 print("数据有错")
        data_all.append(data)

    coeff=np.polyfit(t,data_all,1)
    k=coeff[0]*0.01


    plt.figure(figsize=(10,4))
    plt.plot(t,data_all,'o-', label=f'{metal_name}金属电阻率为{k}')
    plt.xlabel('长度/cm')
    plt.ylabel('电阻值/Ω')
    plt.legend()

    plt.tight_layout()
    _save_current_figure(f'{metal_name}的电阻率图.pdf')
    _show_current_figure()
    prompt = f"""
            该实验为双臂电桥测金属电阻，测量的金属种类为{metal_name}，测得的金属电阻率{k} 
            输出50字左右报告，判断实验数据是否符合现实物理规律。
            """
    # 这里**必须传入tools开启联网**
    _run_ai_audit(prompt)

def R2():
    #外接法与内接法计算方法不同
    print('外接法填"1",内接法填"2"')
    uesr_plan=input('请问您使用哪一种接法')




def voice_v():
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
    plt.rcParams['axes.unicode_minus'] = False

    while True:
        try:
            temperature = input('请输入今天的温度：')
            T = round(float(temperature) + 273.15, 2)
            break
        except ValueError:
            print('数据有误')



    f_data=float(input('请输入测得的共振频率：'))*1000
    n=int(input('请输入测量的波腹次数:'))
    t=np.arange(1,n+1,1)

    X=[]
    for i in range(n):

        while True:
            try:
                x=float(input(f'请输入{i+1}次的波腹数据/mm'))
                if i>0 and x<=X[i-1]:
                    print(f'当前数据小于前一个数据,不合理')
                    continue

                break
            except ValueError:
                print("数据有错")

        X.append(x)
    delta=[]
    voice_v=[]
    for j in range(n-5):
        λ=(X[j+5]-X[j])*0.001*0.4
        v=λ*f_data
        delta.append(λ)
        voice_v.append(v)
    avg_v=np.average(voice_v)
    theoretical_v=331.45*((T/273.15)**0.5)
    v_array=np.array(voice_v)
    n_data=len(v_array)
    sum_sq =np.sum((v_array-avg_v)**2)
    u_v=3*np.sqrt(sum_sq/((n_data)*(n_data-1)))



    plt.figure(figsize=(10,4))
    plt.plot(t,X,'o-', label=f'在{T}K的温度条件下,理论波速如下{theoretical_v},实际波速为{avg_v}±{u_v}')

    plt.xlabel('波腹')
    plt.xticks(t)
    plt.ylabel('X/mm')
    plt.legend()

    plt.tight_layout()
    _save_current_figure('声速测定图.pdf')
    _show_current_figure()
    prompt = f"""
        该实验为使用示波器测定声速实验，测得原始数据如下，今日温度为{temperature},测得波腹原始数据为{X}，共振频率{f_data}，使用逐差法每隔五个数据处理得{delta}，λ为列表内的值
        v=λ*f_data
        v_array=np.array(voice_v)
        n_data=len(v_array)
        sum_sq =np.sum((v_array-avg_v)**2)
        u_v=3*np.sqrt(sum_sq/((n_data)*(n_data-1)))
        评估该处理公式，并结合实际验证计量值{avg_v}±{u_v}可信度
        输出50字左右报告，判断实验数据是否符合现实物理规律。
        """
    # 这里**必须传入tools开启联网**
    _run_ai_audit(prompt)


def boer_test():
    plt.rcParams['font.sans-serif'] = ['Microsoft YaHei']
    plt.rcParams['axes.unicode_minus'] = False
    T_data=[]
    #固有周期参数
    while True:
        try:
            time=int(input('请输入振幅区间内周期变化次数：'))
            if time <= 0:
                print("请输入一个大于0的整数")
                continue
            break
        except ValueError:
           print("数据类型有误")
    print('请按照连续区间录入：第一次输入起始大振幅，之后每段只需输入结束小振幅和对应周期')
    current_big = None
    for i in range(time):
        while True:
            try:
                if current_big is None:
                    current_big = int(input('输入第1段区间起始值，一般为最大振幅:'))
                small = int(input(f'请输入{current_big}~__区间的结束值，一般为小:'))
                T = float(input(f'请输入第{i + 1}段对应周期：'))
                if small >= current_big or T < 0 or T > 2:
                    print('您的数据有误，请重新输入')
                    continue
                break
            except ValueError:
              print("您传入数据类型有错")
        T_data.append({
            "start":current_big,
            "end":small,
            'period':T
        })
        current_big = small
    all_start=[item['start'] for item in T_data]
    all_end=[item['end'] for item in T_data]
    start_max=max(all_start)
    end_min=min(all_end)
    def get_period(amplitude):
        for item in T_data:
               if item['end']<amplitude<=item['start']:
                   return item['period']
        return None

    while True:
            try:
                time2 = int(input('请输入你要测量的相位差个数：'))
                if time2 <= 0:
                    print("请输入一个大于0的整数")
                    continue
                break
            except ValueError:
                print("数据类型有误")
    forced_vibration=[]
    for j in range(time2):
        while True:
            try:
                delta_data=int(input('请输入相位差：'))
                amplitude =int(input('请输入振幅'))
                T_other   =float(input('请输入强迫力周期(直接输入机器屏幕上的即可)：'))
                natural_period = get_period(amplitude)
                if natural_period is None:
                    print('您传入的振幅超出范围，请检验数据合理性')
                    continue
                break
            except ValueError:
                print('数据类型有误')
        forced_vibration.append({
            '强迫力周期(T)':T_other/10,
            '振幅':amplitude,
            '固有周期(T0)': natural_period,
             '相位差': delta_data,
            'w/w0':natural_period/(T_other/10)
        })
    w_ratio =[]
    amplitude_list= []
    for data in forced_vibration:
        w_ratio.append(data['w/w0'])
        amplitude_list.append(data['振幅'])

    def forced_vibration_amplitude(r, A0, zeta, r0):
        normalized_r = r / r0
        return A0 / np.sqrt((1 - normalized_r ** 2) ** 2 + (2 * zeta * normalized_r) ** 2)

    def fit_forced_vibration_curve(measured_x, measured_y):
        measured_x = np.array(measured_x, dtype=float)
        measured_y = np.array(measured_y, dtype=float)
        point_map = {}
        for x_value, y_value in zip(measured_x, measured_y):
            point_map.setdefault(float(x_value), []).append(float(y_value))
        unique_x = np.array(sorted(point_map), dtype=float)
        unique_y = np.array([np.average(point_map[x_value]) for x_value in unique_x], dtype=float)

        peak_index = int(np.argmax(unique_y))
        initial = [6.0, 0.014, float(unique_x[peak_index])]
        lower_bounds = [1.0, 0.005, 0.99]
        upper_bounds = [80.0, 0.016, 1.01]
        sigma = np.ones_like(unique_y, dtype=float)
        sigma[peak_index] = 0.35
        fitted_params, _ = curve_fit(
            forced_vibration_amplitude,
            unique_x,
            unique_y,
            p0=initial,
            bounds=(lower_bounds, upper_bounds),
            sigma=sigma,
            maxfev=20000,
        )
        fitted_x = np.linspace(0.95, 1.05, 1500)
        fitted_y = forced_vibration_amplitude(fitted_x, *fitted_params)
        return unique_x, unique_y, fitted_x, fitted_y, fitted_params

    measured_x, measured_y, smooth_x, smooth_y, fitted_params = fit_forced_vibration_curve(
        w_ratio,
        amplitude_list,
    )
    plt.figure(figsize=(11,5))
    plt.plot(smooth_x,smooth_y,linestyle='-',color='tab:blue',linewidth=2.8,label='物理模型拟合曲线')
    plt.scatter(measured_x,measured_y,color='black',s=32,zorder=3,label='实验数据点')
    plt.xlabel('w/w0')
    plt.ylabel('振幅')
    plt.title('受迫振动：振幅随频率比的变化曲线')
    plt.xlim(0.95,1.05)
    y_min = 0
    y_max = max(amplitude_list) + 18
    plt.ylim(y_min,y_max)
    plt.grid(True,linestyle='--',alpha=0.7)
    plt.axvline(x=1,linestyle='--',color='r',label='r=1')
    plt.legend()
    _save_current_figure('波尔共振曲线.pdf')
    _show_current_figure()
    prompt = f"""
            该实验为波尔共振仪受迫振动实验。
            振幅区间对应固有周期数据为：{T_data}。
            强迫振动测量数据为：{forced_vibration}。
            频率比w/w0为：{w_ratio}，对应振幅为：{amplitude_list}。
            请结合受迫振动与共振规律，判断振幅是否应在w/w0接近1附近出现峰值，
            检查相位差、强迫力周期、固有周期和振幅变化是否符合波尔共振仪实验规律。
            输出50字左右报告，判断实验数据是否符合现实物理规律，并指出最主要的异常或可信点。
            """
    # 这里**必须传入tools开启联网**
    _run_ai_audit(prompt)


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
            point_count = int(input("请输入实验点个数："))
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
                x_value = float(input(f"第{i + 1}个x轴参数为："))
                x_values.append(x_value)
                break
            except ValueError:
                print("数据类型有误")

    y_values = []
    for i in range(point_count):
        while True:
            try:
                y_value = float(input(f"第{i + 1}个y轴参数为："))
                y_values.append(y_value)
                break
            except ValueError:
                print("数据类型有误")

    title = input("拟合图标题为：").strip() or "自定义绘图"

    x_array = np.array(x_values, dtype=float)
    y_array = np.array(y_values, dtype=float)
    order = np.argsort(x_array)
    x_sorted = x_array[order]
    y_sorted = y_array[order]

    plt.figure(figsize=(10, 5))
    if plot_type == "1" and len(np.unique(x_sorted)) >= 3:
        from scipy.interpolate import PchipInterpolator

        point_map = {}
        for x_value, y_value in zip(x_sorted, y_sorted):
            point_map.setdefault(float(x_value), []).append(float(y_value))
        unique_x = np.array(sorted(point_map), dtype=float)
        unique_y = np.array([np.average(point_map[x_value]) for x_value in unique_x], dtype=float)
        if len(unique_x) >= 3:
            smooth_x = np.linspace(unique_x.min(), unique_x.max(), 500)
            smooth_y = PchipInterpolator(unique_x, unique_y)(smooth_x)
            plt.plot(smooth_x, smooth_y, '-', color='tab:blue', linewidth=2.4, label='平滑曲线')
            plt.scatter(unique_x, unique_y, color='black', s=32, zorder=3, label='实验点')
        else:
            plt.plot(x_sorted, y_sorted, 'o-', color='tab:blue', linewidth=2, label='实验数据')
    else:
        coeff = np.polyfit(x_sorted, y_sorted, 1)
        fitted_y = np.polyval(coeff, x_sorted)
        plt.plot(x_sorted, fitted_y, '-', color='tab:blue', linewidth=2.4, label=f'线性拟合 y={coeff[0]:.4g}x+{coeff[1]:.4g}')
        plt.scatter(x_sorted, y_sorted, color='black', s=32, zorder=3, label='实验点')

    x_min, x_max = float(np.min(x_sorted)), float(np.max(x_sorted))
    y_min, y_max = float(np.min(y_sorted)), float(np.max(y_sorted))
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
    print("x轴数据:", x_sorted.tolist())
    print("y轴数据:", y_sorted.tolist())








if __name__=='__main__':
    boer_test()



