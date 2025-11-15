# protocols 模块说明

本目录实现 A2A（Agent-to-Agent）协议相关组件，用于：

- 定义标准化的 A2A 消息格式；
- 管理 DID（去中心化身份）；
- 提供服务注册与发现；
- 支持异步任务编排。

这些模块主要被顶层 `agent.Agent` 和 `dataset_runner.DatasetAgent` 使用。

## 目录结构

- `a2a_protocol.py`
- `async_task_manager.py`
- `did_manager.py`
- `service_registry.py`
- `__init__.py`

## 模块职责

### `a2a_protocol.py`

- 定义 `A2AMessage`、`A2AMessageType` 等核心数据结构：
  - 标准字段：`id / sender_id / receiver_id / method / params / trust_context / content_hash / timestamp`。
  - `trust_context`：可携带调用方估算的 trust_score / trust_threshold（在最新逻辑中仅作元数据，本地会重新计算信任）。
- `A2AProtocolHandler`
  - 提供 `register_method(name, handler)` 接口，将 A2A method 映射到具体处理函数。
  - 负责统一处理输入、执行安全检查、调用对应的业务 handler，并返回 A2A 格式的响应。

### `async_task_manager.py`

- `A2AAsyncTaskManager`
  - 支持将复杂 A2A 调用拆分为异步任务（如链式调用多个 agent）。
  - 可管理任务状态、回调和重试策略。
- 在 `agent.Agent` 构造函数中初始化，用于未来扩展多轮协作场景。

### `did_manager.py`

- `DIDManager`
  - 为每个 agent 生成/管理 DID（如 `did:a2a:agent_id`）。
  - 提供 DID 文档（`DIDDocument`）的基本结构，可扩展为真实 DID 解析服务。
- 在 `agent.Agent` 中，如果传入 DIDManager，会用它生成 agent_did；否则 fallback 为 `did:a2a:{agent_id}`。

### `service_registry.py`

- `A2AServiceRegistry`
  - 维护 A2A 服务目录：包含 agent DID、服务端点、能力 OpenAPI 描述、信任评分、声誉评分等。
  - 提供：
    - `register_service(...)`：注册某个 agent 的服务；
    - `discover_by_capability(...)`：按能力名称 + 最小信任值筛选可协作 agent。
- 顶层 `agent.Agent`：
  - 在 `_register_to_service_registry()` 中调用此模块，将自己注册为可被发现的 A2A 服务。
  - 在 `discover_collaborators()` 中通过 registry + 本地 TrustManager 计算综合信任，筛选协作者。

## 与安全/信任模块的关系

- `Agent` 在构造 `A2AProtocolHandler` 时会注入：
  - `EnhancedSafetyFilter`（输入/输出安全）；
  - `TrustManager`（信任评分）；
  - `InterAgentSecurityManager`（跨 agent 指令安全检查）。
- A2A 层本身不直接做信任计算，而是通过注入的 TrustManager / 安全组件来决策某次 A2A 调用是否允许，以及如何记录到区块链。
