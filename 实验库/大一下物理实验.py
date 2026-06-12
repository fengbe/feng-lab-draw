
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


def _read_int_value(prompt, validator=None, error_message="数据有错"):
    while True:
        try:
            value = int(input(prompt))
            if validator and not validator(value):
                print(error_message)
                continue
            return value
        except ValueError:
            print("数据类型有误")


def _read_float_value(prompt, validator=None, error_message="数据有错"):
    while True:
        try:
            value = float(input(prompt))
            if validator and not validator(value):
                print(error_message)
                continue
            return value
        except ValueError:
            print("数据类型有误")


def _review_sequence(title, values, label_builder, parser=float, validator=None):
    while True:
        print(f"{title}复核：")
        for index, value in enumerate(values, start=1):
            print(f"{index}: {label_builder(index - 1)} = {value}")
        action = input("确认请输入y；如需修改某个数据，请输入该数据序号：").strip().lower()
        if action in {"", "y", "yes"}:
            return values
        if not action.isdigit():
            print("请输入 y 或需要修改的数据序号")
            continue
        item_index = int(action)
        if not 1 <= item_index <= len(values):
            print(f"数据序号必须在1~{len(values)}之间")
            continue
        while True:
            try:
                new_value = parser(input(f"请重新输入{label_builder(item_index - 1)}："))
                trial = list(values)
                trial[item_index - 1] = new_value
                if validator and not validator(trial, item_index - 1):
                    print("修改后的数据未通过合理性校验，请重新输入")
                    continue
                values[item_index - 1] = new_value
                break
            except ValueError:
                print("数据类型有误")


def _review_records(title, records, field_specs, record_label_builder):
    while True:
        flat_items = []
        print(f"{title}复核：")
        for record_index, record in enumerate(records, start=1):
            print(f"{record_index}: {record_label_builder(record)}")
            for field_key, field_label, parser, validator in field_specs:
                flat_items.append((record_index - 1, field_key, field_label, parser, validator))
        action = input("确认请输入y；如需修改某个数据，请输入 序号.字段名，如 2.振幅：").strip().lower()
        if action in {"", "y", "yes"}:
            return records
        if "." not in action:
            print("请输入 y 或 序号.字段名，例如 2.振幅")
            continue
        index_text, field_label = action.split(".", 1)
        if not index_text.isdigit():
            print("序号必须是数字")
            continue
        record_index = int(index_text) - 1
        matched = [
            item for item in flat_items
            if item[0] == record_index and item[2].lower() == field_label.strip().lower()
        ]
        if not matched:
            print("未找到该序号或字段名，请按复核表显示输入")
            continue
        _, field_key, display_label, parser, validator = matched[0]
        while True:
            try:
                new_value = parser(input(f"请重新输入第{record_index + 1}条的{display_label}："))
                trial = [dict(record) for record in records]
                trial[record_index][field_key] = new_value
                if validator and not validator(trial, record_index):
                    print("修改后的数据未通过合理性校验，请重新输入")
                    continue
                records[record_index][field_key] = new_value
                break
            except ValueError:
                print("数据类型有误")


#导热系数的测定
def K():
    x = _read_int_value("请输入实验结束所需时间/s", lambda value: value >= 20, "实验结束时间至少为20s")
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

    while True:
        print("导热系数实验参数复核：")
        print(f"0: 实验结束所需时间/s = {x}")
        for index, value in enumerate(T, start=1):
            print(f"{index}: {t[index - 1]}s时的温度T2 = {value}")
        action = input("确认请输入y；如需修改结束时间请输入0；如需修改温度请输入对应序号：").strip().lower()
        if action in {"", "y", "yes"}:
            break
        if action == "0":
            new_x = _read_int_value("请重新输入实验结束所需时间/s：", lambda value: value >= 20, "实验结束时间至少为20s")
            if new_x != x:
                print("结束时间已修改，温度数据数量会变化，请重新录入全部温度数据。")
                x = new_x
                t = np.array([i for i in range(0, x + 1, 20)])
                n = len(t)
                T = []
                for i in range(n):
                    while True:
                        try:
                            temp = float(input(f"录入{t[i]}s时的温度T2："))
                            if i > 0 and temp > T[i - 1]:
                                print(f"错误:降温实验中，当前温度{temp}大于前一个{T[i - 1]}℃")
                                continue
                            break
                        except ValueError:
                            print("数据有错")
                    T.append(temp)
            continue
        if not action.isdigit():
            print("请输入 y、0 或温度数据序号")
            continue
        item_index = int(action)
        if not 1 <= item_index <= len(T):
            print(f"温度数据序号必须在1~{len(T)}之间")
            continue
        while True:
            try:
                new_temp = float(input(f"请重新输入{t[item_index - 1]}s时的温度T2："))
                trial = list(T)
                trial[item_index - 1] = new_temp
                if any(trial[i] > trial[i - 1] for i in range(1, len(trial))):
                    print("修改后温度序列不符合降温实验单调下降要求，请重新输入")
                    continue
                T[item_index - 1] = new_temp
                break
            except ValueError:
                print("数据类型有误")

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
    x = _read_float_value('测量的长度/cm', lambda value: value >= 10, "测量长度至少为10cm")
    t = np.arange(10,x+1,10.00)
    t=np.round(t,2)
    n=len(t)
    data_all=[]#比较臂数据
    bridge_records=[]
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
        bridge_records.append({
            "length": float(t[i]),
            "ratio_arm": num,
            "comparison_arm": data / num,
            "resistance": data,
        })

    while True:
        print("双臂电桥实验参数复核：")
        print(f"0: 测量金属 = {metal_name}")
        print(f"1: 测量长度/cm = {x}")
        for index, record in enumerate(bridge_records, start=2):
            print(
                f"{index}: {record['length']}cm 比率臂={record['ratio_arm']}, "
                f"比较臂={record['comparison_arm']}, 电阻值={record['resistance']}"
            )
        action = input("确认请输入y；修改金属请输入0；修改长度请输入1；修改某组数据请输入对应序号：").strip().lower()
        if action in {"", "y", "yes"}:
            break
        if action == "0":
            metal_name = input("请重新输入你要测量的金属：").strip() or metal_name
            continue
        if action == "1":
            new_x = _read_float_value("请重新输入测量的长度/cm：", lambda value: value >= 10, "测量长度至少为10cm")
            if new_x != x:
                print("测量长度已修改，长度点数量会变化，请重新录入全部比率臂与比较臂数据。")
                x = new_x
                t = np.arange(10, x + 1, 10.00)
                t = np.round(t, 2)
                n = len(t)
                data_all = []
                bridge_records = []
                for i in range(n):
                    while True:
                        try:
                            num = float(input(f"录入{t[i]}比率臂数据"))
                            data = float(input(f"录入{t[i]}时比较臂数据"))
                            data = data * num
                            if i > 0 and data < data_all[i - 1]:
                                print(f"错误:当前数据{data}小于前一个{data_all[i - 1]}数据")
                                continue
                            break
                        except ValueError:
                            print("数据有错")
                    data_all.append(data)
                    bridge_records.append({
                        "length": float(t[i]),
                        "ratio_arm": num,
                        "comparison_arm": data / num,
                        "resistance": data,
                    })
            continue
        if not action.isdigit():
            print("请输入 y、0、1 或数据序号")
            continue
        item_index = int(action) - 2
        if not 0 <= item_index < len(data_all):
            print(f"数据序号必须在2~{len(data_all) + 1}之间")
            continue
        while True:
            try:
                new_num = float(input(f"请重新输入{t[item_index]}cm时比率臂数据："))
                new_compare = float(input(f"请重新输入{t[item_index]}cm时比较臂数据："))
                new_data = new_num * new_compare
                trial = list(data_all)
                trial[item_index] = new_data
                if any(trial[i] < trial[i - 1] for i in range(1, len(trial))):
                    print("修改后电阻值序列不符合随长度增加的合理性校验，请重新输入")
                    continue
                data_all[item_index] = new_data
                bridge_records[item_index] = {
                    "length": float(t[item_index]),
                    "ratio_arm": new_num,
                    "comparison_arm": new_compare,
                    "resistance": new_data,
                }
                break
            except ValueError:
                print("数据类型有误")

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

    temperature_value = _read_float_value('请输入今天的温度：')
    temperature = str(temperature_value)
    T = round(temperature_value + 273.15, 2)



    f_data_input = _read_float_value('请输入测得的共振频率：', lambda value: value > 0, "共振频率必须大于0")
    f_data=f_data_input*1000
    n = _read_int_value('请输入测量的波腹次数:', lambda value: value >= 6, "逐差法至少需要6次波腹数据")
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

    while True:
        print("声速测定实验参数复核：")
        print(f"0: 温度/℃ = {temperature_value}")
        print(f"1: 共振频率/kHz = {f_data_input}")
        print(f"2: 波腹次数 = {n}")
        for index, value in enumerate(X, start=3):
            print(f"{index}: 第{index - 2}次波腹数据/mm = {value}")
        action = input("确认请输入y；修改温度请输入0；修改频率请输入1；修改波腹次数请输入2；修改波腹数据请输入对应序号：").strip().lower()
        if action in {"", "y", "yes"}:
            break
        if action == "0":
            temperature_value = _read_float_value("请重新输入今天的温度：")
            temperature = str(temperature_value)
            T = round(temperature_value + 273.15, 2)
            continue
        if action == "1":
            f_data_input = _read_float_value("请重新输入测得的共振频率：", lambda value: value > 0, "共振频率必须大于0")
            f_data = f_data_input * 1000
            continue
        if action == "2":
            new_n = _read_int_value("请重新输入测量的波腹次数:", lambda value: value >= 6, "逐差法至少需要6次波腹数据")
            if new_n != n:
                print("波腹次数已修改，请重新录入全部波腹数据。")
                n = new_n
                t = np.arange(1, n + 1, 1)
                X = []
                for i in range(n):
                    while True:
                        try:
                            x = float(input(f'请输入{i + 1}次的波腹数据/mm'))
                            if i > 0 and x <= X[i - 1]:
                                print(f'当前数据小于前一个数据,不合理')
                                continue
                            break
                        except ValueError:
                            print("数据有错")
                    X.append(x)
            continue
        if not action.isdigit():
            print("请输入 y、0、1、2 或波腹数据序号")
            continue
        item_index = int(action) - 3
        if not 0 <= item_index < len(X):
            print(f"波腹数据序号必须在3~{len(X) + 2}之间")
            continue
        while True:
            try:
                new_x = float(input(f"请重新输入第{item_index + 1}次的波腹数据/mm："))
                trial = list(X)
                trial[item_index] = new_x
                if any(trial[i] <= trial[i - 1] for i in range(1, len(trial))):
                    print("修改后波腹数据不符合递增要求，请重新输入")
                    continue
                X[item_index] = new_x
                break
            except ValueError:
                print("数据类型有误")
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
    time = _read_int_value('请输入振幅区间内周期变化次数：', lambda value: value > 0, "请输入一个大于0的整数")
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
    while True:
        print("波尔共振固有周期参数复核：")
        print(f"0: 振幅区间内周期变化次数 = {time}")
        for index, item in enumerate(T_data, start=1):
            print(f"{index}: {item['start']}~{item['end']} 区间周期 = {item['period']}")
        action = input("确认请输入y；修改区间次数请输入0；修改某段请输入对应序号：").strip().lower()
        if action in {"", "y", "yes"}:
            break
        if action == "0":
            new_time = _read_int_value("请重新输入振幅区间内周期变化次数：", lambda value: value > 0, "请输入一个大于0的整数")
            if new_time != time:
                print("区间次数已修改，请重新录入全部固有周期区间。")
                time = new_time
                T_data = []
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
                        "start": current_big,
                        "end": small,
                        'period': T
                    })
                    current_big = small
            continue
        if not action.isdigit():
            print("请输入 y、0 或区间序号")
            continue
        item_index = int(action) - 1
        if not 0 <= item_index < len(T_data):
            print(f"区间序号必须在1~{len(T_data)}之间")
            continue
        while True:
            try:
                if item_index == 0:
                    new_start = int(input("请重新输入第1段区间起始值："))
                else:
                    new_start = T_data[item_index - 1]["end"]
                    print(f"第{item_index + 1}段区间起始值沿用上一段结束值：{new_start}")
                new_end = int(input(f"请重新输入{new_start}~__区间的结束值："))
                new_period = float(input(f"请重新输入第{item_index + 1}段对应周期："))
                if new_end >= new_start or new_period < 0 or new_period > 2:
                    print("您的数据有误，请重新输入")
                    continue
                T_data[item_index] = {
                    "start": new_start,
                    "end": new_end,
                    "period": new_period,
                }
                for next_index in range(item_index + 1, len(T_data)):
                    T_data[next_index]["start"] = T_data[next_index - 1]["end"]
                    if T_data[next_index]["end"] >= T_data[next_index]["start"]:
                        print("修改后后续区间不连续或大小关系错误，请从受影响区间重新修改")
                        break
                else:
                    break
            except ValueError:
                print("数据类型有误")
    all_start=[item['start'] for item in T_data]
    all_end=[item['end'] for item in T_data]
    start_max=max(all_start)
    end_min=min(all_end)
    def get_period(amplitude):
        for item in T_data:
               if item['end']<amplitude<=item['start']:
                   return item['period']
        return None

    time2 = _read_int_value('请输入你要测量的相位差个数：', lambda value: value > 0, "请输入一个大于0的整数")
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
            '强迫力周期屏幕值': T_other,
            '强迫力周期(T)':T_other/10,
            '振幅':amplitude,
            '固有周期(T0)': natural_period,
             '相位差': delta_data,
            'w/w0':natural_period/(T_other/10)
        })
    while True:
        print("波尔共振强迫振动参数复核：")
        print(f"0: 相位差测量个数 = {time2}")
        for index, item in enumerate(forced_vibration, start=1):
            print(
                f"{index}: 相位差={item['相位差']}, 振幅={item['振幅']}, "
                f"强迫力周期屏幕值={item.get('强迫力周期屏幕值', item['强迫力周期(T)'] * 10)}, "
                f"强迫力周期(T)={item['强迫力周期(T)']}, 固有周期(T0)={item['固有周期(T0)']}, "
                f"w/w0={item['w/w0']}"
            )
        action = input("确认请输入y；修改测量个数请输入0；修改某条数据请输入对应序号：").strip().lower()
        if action in {"", "y", "yes"}:
            break
        if action == "0":
            new_time2 = _read_int_value("请重新输入你要测量的相位差个数：", lambda value: value > 0, "请输入一个大于0的整数")
            if new_time2 != time2:
                print("测量个数已修改，请重新录入全部强迫振动数据。")
                time2 = new_time2
                forced_vibration = []
                for j in range(time2):
                    while True:
                        try:
                            delta_data = int(input('请输入相位差：'))
                            amplitude = int(input('请输入振幅'))
                            T_other = float(input('请输入强迫力周期(直接输入机器屏幕上的即可)：'))
                            natural_period = get_period(amplitude)
                            if natural_period is None:
                                print('您传入的振幅超出范围，请检验数据合理性')
                                continue
                            break
                        except ValueError:
                            print('数据类型有误')
                    forced_vibration.append({
                        '强迫力周期屏幕值': T_other,
                        '强迫力周期(T)': T_other / 10,
                        '振幅': amplitude,
                        '固有周期(T0)': natural_period,
                        '相位差': delta_data,
                        'w/w0': natural_period / (T_other / 10)
                    })
            continue
        if not action.isdigit():
            print("请输入 y、0 或强迫振动数据序号")
            continue
        item_index = int(action) - 1
        if not 0 <= item_index < len(forced_vibration):
            print(f"强迫振动数据序号必须在1~{len(forced_vibration)}之间")
            continue
        while True:
            try:
                delta_data = int(input("请重新输入相位差："))
                amplitude = int(input("请重新输入振幅："))
                T_other = float(input("请重新输入强迫力周期(直接输入机器屏幕上的即可)："))
                natural_period = get_period(amplitude)
                if natural_period is None:
                    print("您传入的振幅超出范围，请检验数据合理性")
                    continue
                forced_vibration[item_index] = {
                    '强迫力周期屏幕值': T_other,
                    '强迫力周期(T)': T_other / 10,
                    '振幅': amplitude,
                    '固有周期(T0)': natural_period,
                    '相位差': delta_data,
                    'w/w0': natural_period / (T_other / 10)
                }
                break
            except ValueError:
                print("数据类型有误")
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

        lower_bounds = [1.0, 0.005, 0.99]
        upper_bounds = [80.0, 0.016, 1.01]
        peak_index = int(np.argmax(unique_y))
        initial_r0 = float(np.clip(unique_x[peak_index], lower_bounds[2], upper_bounds[2]))
        initial = [6.0, 0.014, initial_r0]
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


if __name__=='__main__':
    boer_test()



