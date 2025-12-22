# utils 模块说明

本目录包含项目的通用工具：配置管理、哈希工具和日志设施。

## 目录结构

```
utils/
├── config.py      # 全局配置管理
├── hash_utils.py  # 哈希工具函数
├── logger.py      # 日志初始化
└── __init__.py
```

## 模块职责

### `config.py` - 全局配置

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `DEFAULT_ALPHA` | 0.35 | 直接信任权重 |
| `DEFAULT_BETA` | 0.25 | 间接声誉权重 |
| `DEFAULT_GAMMA` | 0.25 | 能力证书权重 |
| `DEFAULT_DELTA` | 0.15 | 风险惩罚权重 |
| `TIME_DECAY_WINDOW` | 86400 | 时间衰减窗口(秒) |
| `RL_LEARNING_RATE` | 0.1 | RL学习率 |
| `RL_DISCOUNT_FACTOR` | 0.95 | RL折扣因子 |
| `RL_EPSILON` | 0.1 | RL探索率 |

```python
from utils.config import config

alpha = config.DEFAULT_ALPHA
```

### `hash_utils.py` - 哈希工具

```python
from utils.hash_utils import compute_dict_hash

# 计算字典哈希（稳定排序）
hash_value = compute_dict_hash({"key": "value"})
```

用于：
- `AgentCard.compute_hash()` 上链存证
- 区块链数据完整性校验
- 消息内容哈希

### `logger.py` - 日志工具

```python
from utils.logger import get_logger

logger = get_logger("MyModule", "logs/my.log", "INFO")
logger.info("消息")
```

支持：
- 控制台彩色输出
- 文件输出
- 日志等级配置

## 与其他模块的关系

```
agents/agent_card.py
    └── compute_dict_hash()  # AgentCard哈希

blockchain/chain.py
    └── compute_dict_hash()  # 区块数据哈希

agents/trust_manager.py
    └── config.DEFAULT_*     # 默认权重

run_academic_experiment.py
    └── get_logger()         # 实验日志
```
