# utils 模块说明

本目录包含项目的通用工具：配置管理、哈希工具和日志设施。

## 目录结构

- `config.py`
- `hash_utils.py`
- `logger.py`
- `__init__.py`

## 模块职责

### `config.py`

- 集中存放全局配置，例如：
  - 默认信任权重：`DEFAULT_ALPHA / DEFAULT_BETA / DEFAULT_GAMMA / DEFAULT_DELTA`；
  - 时间衰减窗口：`TIME_DECAY_WINDOW`（影响直接信任、风险惩罚的时间系数）；
  - RL 相关参数：`RL_LEARNING_RATE / RL_DISCOUNT_FACTOR / RL_EPSILON ...`；
  - 日志配置：日志文件路径、日志等级等。
- 通过 `from utils.config import config` 使用，避免到处硬编码魔法数字。

### `hash_utils.py`

- 提供哈希相关工具函数：
  - `compute_dict_hash(data: dict) -> str`
    - 对字典进行稳定排序并计算哈希，用于：
      - `AgentCard.compute_hash()` 上链存证；
      - 区块链数据的完整性校验等。

### `logger.py`

- 封装日志初始化逻辑：
  - 提供 `get_logger(name, file_path, level)`；
  - 配置控制台彩色输出与文件输出格式；
  - 与 `logs/README.md` 中描述的日志体系一致。

## 与其他模块的关系

- `agents.agent_card` 与 `blockchain` 共同使用 `compute_dict_hash`；
- `agents.trust_manager`、`dataset_runner.DatasetRunner` 等核心类都从 `config` 中读取默认参数；
- 日志相关模块通过 `get_logger` 创建命名 logger（如 `DatasetRunner`、`TRUST`、`SECURITY`）。
