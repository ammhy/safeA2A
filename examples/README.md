# examples 目录说明

本目录存放简单的示例脚本，帮助快速理解如何在代码层面使用本项目提供的组件。

## 当前示例

- `run_a2a_scenario.py`
  - 演示如何：
    - 从 `data/scenarios/` 选择一个 A2A 场景；
    - 通过 `dataset_runner.DatasetRunner` 创建场景中的各个 Agent；
    - 启动一轮自主 A2A 交互，并在结束后查看结果。

> 对于日常使用，一般直接通过命令行运行 `dataset_runner.py` 即可；`examples/` 更适合作为二次开发时的参考代码。
