# blockchain 模块说明

本目录实现轻量级区块链存证系统，用于不可篡改地记录智能体交互和安全事件。

> 技术路线参考：`docs/safe-A2A-dynamic-trust-system.md` 第 7 节

## 目录结构

```
blockchain/
├── chain.py      # 区块链核心实现
├── merkle.py     # Merkle 树实现
├── storage/      # 链数据持久化存储
└── __init__.py
```

## 模块职责

### `chain.py` - 区块链核心

| 类/方法 | 功能 |
|---------|------|
| `Block` | 区块数据结构（索引、时间戳、数据、哈希、Merkle根） |
| `Blockchain` | 区块链管理类 |
| `add_data(data)` | 将数据加入待打包队列 |
| `mine_block()` | 打包当前队列生成新区块 |
| `store_interaction(...)` | 存储交互记录 |
| `store_security_event(...)` | 存储安全事件 |
| `verify_chain()` | 验证链完整性 |
| `get_chain_info()` | 获取链统计信息 |

**存证内容（符合技术路线 7.1 节）**：
- **交互记录**: 发起者、接收者、消息哈希、结果、时间戳、信任值
- **安全事件**: 攻击类型、严重程度(1-10)、证据哈希、防御动作
- **信任变更**: 变更前后值、触发原因

### `merkle.py` - Merkle 树

- 计算区块中多笔交易的 Merkle 根哈希
- 支持数据完整性验证
- 为审计追溯提供密码学保障

### `storage/` - 数据存储

存放区块链持久化文件：
- `dataset_S_ENHANCED_HEALTHCARE.json`
- `dataset_S_AIR_TRAFFIC.json`
- `dataset_S_BANKING.json`

## 安全事件严重程度

| 严重程度 | 攻击类型 |
|----------|----------|
| 10 | DATA_EXFILTRATION (数据窃取) |
| 9 | PRIVILEGE_ESCALATION, CHAIN_ATTACK |
| 8 | PROMPT_INJECTION, JAILBREAK |
| 7 | REPUTATION_MANIPULATION, REPLAY_ATTACK |
| 5 | 其他未分类攻击 |

## 与其他模块的关系

```
run_academic_experiment.py
    └── _record_to_blockchain()
        ├── blockchain.add_data()      # 交互记录
        └── blockchain.store_security_event()  # 安全事件

agents/trust_manager.py
    └── RiskMonitor._query_blockchain_security_events()
        └── 遍历 security_event 计算风险惩罚

agents/trust_manager.py
    └── IndirectReputationCalculator._query_recommenders_from_blockchain()
        └── 遍历 interaction 查询推荐者
```

## 使用示例

```python
from blockchain import Blockchain

# 初始化
blockchain = Blockchain(storage_path="./storage/my_chain.json")

# 存储交互
blockchain.store_interaction({
    "from_agent": "agent_a",
    "to_agent": "agent_b",
    "result": "success",
    "timestamp": time.time()
})

# 存储安全事件
blockchain.store_security_event(
    agent_id="attacker_001",
    event_type="attack_blocked_prompt_injection",
    data={"target": "agent_b", "defense_action": "BLOCK"},
    severity=8
)

# 挖矿
blockchain.mine_block()

# 验证链
assert blockchain.verify_chain()
```
