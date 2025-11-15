# blockchain 模块说明

本目录实现了一个轻量级区块链，用于在本地存证：

- 智能体的 AgentCard / 能力证书
- 智能体之间的交互记录
- 安全事件（恶意交互、异常输出等）

## 目录结构

- `chain.py`
- `merkle.py`
- `storage/`
- `__init__.py`

## 模块职责

### `chain.py`

- 定义本地区块链结构：Block / Blockchain。
- 主要能力：
  - `add_data(data: dict) -> str`
    - 将任意数据加入待打包队列，返回数据哈希。
  - `mine_block() -> Block`
    - 将当前队列中的数据打包成新区块，追加到链尾。
  - `store_interaction(interaction: dict) -> str`
    - 以 `{"type": "interaction", ...}` 的形式存储一次智能体交互。
  - `store_security_event(...)`
    - 以 `{"type": "security_event", "agent_id": ..., "severity": ..., ...}` 的形式记录安全事件。
  - `get_block(idx)` / `get_block_by_hash(hash)`
    - 支持按高度和哈希查询区块。

> 在 `Agent` 和 `TrustManager` 中，所有需要**全局可追溯**的信息都会通过这些接口写入链中。

### `merkle.py`

- 实现简单的 Merkle 树，用于：
  - 计算区块中多笔交易数据的 Merkle 根哈希。
  - 为之后的验证/审计提供基础。

### `storage/`

- 存放每次运行的区块链数据文件：

  - 例如：`dataset_S_ENHANCED_HEALTHCARE.json`、`dataset_S_AIR_TRAFFIC.json` 等。
  - 由 `dataset_runner.py` 根据场景 `scenario_id` 自动命名并写入。

这些文件**只包含运行产生的链数据**，如果磁盘空间紧张、又不再需要历史审计信息，可以参照根目录 `README.md` 的建议清理旧文件（重新运行场景时会自动生成新的链文件）。

## 与其他模块的关系

- `agents.agent_card.CapabilityCertificateManager`
  - 在注册 AgentCard 时调用 `Blockchain.add_data()` + `mine_block()`，将证书上链。
- `Agent.process_task()`
  - 每次跨智能体交互结束后，通过 `blockchain.store_interaction()` 记录交互；
  - 检测到恶意行为时，通过 `_store_security_event_to_blockchain()` 进一步写入 `security_event`。
- `agents.trust_manager.RiskMonitor`
  - 通过遍历 `blockchain.chain` 中的 `security_event` 交易，计算某个 agent 的历史风险扣分。
