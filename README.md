# 实验拟合大师

实验拟合大师是一套面向实验室教学和科研小工具开发的 Python GUI 框架。它把“桌面软件外壳、实验函数发现、输入弹窗接管、日志展示、结果目录隔离、图片保存、AI 审计开关”收敛成一条最小链路，让开发者或 agent 可以专注写实验处理函数。

当前课程示例实验库位于 `实验库/大一下物理实验.py`，通用绘图工具位于 `实验库/通用绘图工具.py`。开发者可以对照已有函数模板，复制配置并用普通 `def` 函数加入自己的实验；GUI 会通过 `experiment_service.py` 自动发现开放函数，`main.py` 负责选择、运行和展示。

## 适用场景

- 实验室希望快速把数据处理脚本变成可点击的 GUI 软件。
- 教师希望按课程/年级维护实验模板库。
- Agent 需要在既有模板中新增实验，而不重写桌面 UI。
- 学生或访客只需要录入实验数据并获得拟合图、报告和输出目录。

## 快速开始

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

如果当前 Python 的 Tk 运行时不可用，`main.py` 会回退到 `legacy_cli.py` 命令行模式。Windows 用户也可以双击 `启动实验拟合大师.vbs` 或 `启动实验拟合大师.bat`。

## 新增实验

1. 打开对应实验库文件，例如课程实验使用 `实验库/大一下物理实验.py`，通用工具使用独立文件。
2. 复制一个已有实验函数，例如 `K()`、`R()`、`voice_v()` 或 `boer_test()`。
3. 改成新的 `def your_experiment():`，用 `input()` 获取实验数据，用 `print()` 输出过程日志。
4. 绘图后调用 `_save_current_figure("你的图名.pdf")`，再调用 `_show_current_figure()`。
5. 如果需要 AI 审计，组织 prompt 后调用 `_run_ai_audit(prompt)`。
6. 在 `experiment_service.py` 的 `EXPERIMENT_LABELS` 中加入函数名和中文显示名；未加入时也会以函数名显示。
7. 运行 `python main.py`，在实验下拉框选择新增实验。

`experiment_service.py` 会在运行时接管 `input()` 和 `print()`，因此实验函数可以保持简单的函数式写法，不需要直接依赖 Tkinter。

GUI 中先按“实验大类”筛选，再选择具体实验。前四个示例实验归类为 `大一下物理实验`；内置 `实验库/通用绘图工具.py` 中的 `custom_plot()` 归类为 `自定义绘图 / 普通线性图`：选择平滑曲线或普通线性关系，设置 x/y 轴名称与刻度间距，输入绘制线条数量，再按每条线录入 x/y 数据，最后输入图表标题即可生成 PDF。

## AI 审计配置

AI 审计默认可关闭。需要启用时配置：

- `APK_API_KEY`: 火山引擎方舟或兼容 OpenAI SDK 的 API Key。
- `FITMASTER_AI_MODEL`: 模型或批量推理端点 ID。

未配置时程序会自动跳过 AI 审计，不影响实验拟合和图像输出。

## Codex Skill 用法

本仓库根目录提供 `SKILL.md`，可作为 Codex skill 使用。将仓库作为 skill 安装或引用后，向 agent 说明“使用实验拟合大师框架新增某个实验”，agent 会优先修改实验库函数和服务层标签，而不是重写 GUI。

## 项目结构

```text
.
├── main.py                         # Tk GUI 主入口
├── experiment_service.py           # 实验发现、运行桥接、输出目录管理
├── legacy_cli.py                   # Tk 不可用时的命令行回退入口
├── 实验库/
│   ├── 大一下物理实验.py            # 大一下物理课程实验模板库
│   └── 通用绘图工具.py              # 通用自定义绘图工具
├── SKILL.md                        # Agent 使用说明
├── agents/openai.yaml              # Skill UI 元数据
├── requirements.txt
└── 使用说明.txt
```

## 发布状态

当前版本具备公开到 GitHub 的基本条件：没有发现硬编码密钥，运行产物已通过 `.gitignore` 排除，具备依赖文件、许可、README、skill 说明和最小编译校验。
