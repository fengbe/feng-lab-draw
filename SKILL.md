---
name: experiment-gui-builder
description: Build and extend Python Tkinter GUI software for laboratory experiment fitting with the FitMasterApp framework. Use when Codex needs to add new experiment functions, adapt course experiment templates, wire simple def-style data-processing functions into the GUI, manage experiment labels, preserve the input/print bridge, save fitting plots, or prepare this repository as a reusable lab GUI skill.
---

# Experiment GUI Builder

Use this skill to extend the FitMasterApp laboratory GUI framework.

## Core Pattern

- Keep course experiment logic as plain Python functions in the matching course file such as `实验库/大一下物理实验.py`.
- Keep generic utilities such as custom plotting in separate files such as `实验库/通用绘图工具.py`.
- Collect data with `input()` and write progress with `print()`.
- Save plots with `_save_current_figure("图名.pdf")`, then call `_show_current_figure()`.
- Let `experiment_service.py` bridge function execution into GUI dialogs, logs, workspaces, and output directories.
- Let `main.py` remain the Tkinter shell unless the user explicitly asks to redesign the GUI.
- Use `通用绘图工具.custom_plot()` as the built-in generic plotting example for smooth curves and simple linear relationships.

## Add An Experiment

1. Open the matching library file. Use `实验库/大一下物理实验.py` for course experiments and a separate utility file for generic tools.
2. Copy the nearest existing experiment function.
3. Rename it to a concise Python identifier such as `newton_ring` or `thermal_expansion`.
4. Keep validation close to each `input()` call and re-prompt on invalid values.
5. Use NumPy/SciPy/Matplotlib for calculation and fitting.
6. Save every generated figure through `_save_current_figure(...)`.
7. Add an optional prompt and call `_run_ai_audit(prompt)` only after deterministic calculations finish.
8. Add the function name to `EXPERIMENT_LABELS` in `experiment_service.py` with a user-facing Chinese label.
9. Run `python -m py_compile main.py experiment_service.py legacy_cli.py "实验库\大一下物理实验.py"`.

## Service Layer Rules

- Do not call Tkinter from experiment functions.
- Do not manually redirect stdout or monkeypatch `input()` inside experiments; `run_experiment()` already owns that.
- Add internal helper functions with a leading underscore so automatic discovery ignores them.
- Add unfinished public functions to `EXCLUDED_FUNCTIONS` until they are ready to expose.
- Keep `EXPERIMENT_LABELS` ordered when the GUI should show a preferred sequence.

## Runtime And Output

- Guest outputs go under `访客工作区/实验记录/<timestamp>_<experiment>/生成的拟合图`.
- Generated records, caches, IDE files, virtual environments, build output, and `.env` files must stay out of Git.
- AI audit is optional. Use `APK_API_KEY` for the API key and `FITMASTER_AI_MODEL` for the model or endpoint ID. Never hard-code personal keys or private endpoint IDs.

## Validation Checklist

- Compile the Python modules.
- Import `discover_experiments()` and confirm the new label appears.
- Run the experiment once through `experiment_service.run_experiment()` with deterministic test inputs when feasible.
- Confirm at least one expected PDF path is returned in `saved_paths` for plotting experiments.
- Check `git status --short` before finalizing so generated workspaces or caches are not staged.
