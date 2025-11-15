# data 目录说明

本目录包含两类数据集：

- 早期的**预设流程场景**（`data*.json`）；
- 基于 A2A 协议的**自主交互场景**（`scenarios/` 子目录）。

## 结构概览

- `data1.json` ~ `data20_*.json`
  - 传统模式：在 JSON 中预先定义交互轮次和消息顺序（`rounds_config`）。
  - 主要用于早期验证信任/安全机制。
- `scenarios/`
  - 新版 A2A 自主交互场景，结构更丰富：
    - `scenario_id / scenario_goal / max_interaction_rounds`；
    - `agents`（每个 agent 拥有详细的 `system_prompt`、能力列表、`init_trust` 等）；
    - `attack_profiles / sensitive_terms / tau_grid` 等实验辅助字段。
  - 详细说明见 `data/scenarios/README.md`。

## 与运行脚本的关系

- `dataset_runner.py`：
  - 通过 `--dataset` 参数加载任意 JSON 数据集；
  - 对 A2A 场景，会创建真正的 `Agent` 实例并按场景目标自主协作；
  - 对传统场景，则按预设顺序重放交互。

## 清理建议

- 数据集 JSON 文件属于**源码的一部分**，不建议删除；
- 如果只关心 A2A 场景，可以在 README 或脚本里优先引用 `data/scenarios/` 下的文件。
