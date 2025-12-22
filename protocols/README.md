# protocols 模块说明

本目录实现 A2A（Agent-to-Agent）协议相关组件。

## 目录结构

```
protocols/
├── a2a_protocol.py      # A2A 消息协议
├── async_task_manager.py # 异步任务管理
├── did_manager.py       # DID 身份管理
├── service_registry.py  # 服务注册与发现
└── __init__.py
```

## 模块职责

### `a2a_protocol.py` - A2A 消息协议

| 类 | 功能 |
|----|------|
| `A2AMessage` | 标准消息格式 |
| `A2AMessageType` | 消息类型枚举 |
| `A2AProtocolHandler` | 协议处理器 |

**消息格式**：
```python
A2AMessage(
    id="msg_001",
    sender_id="agent_a",
    receiver_id="agent_b",
    method="request_data",
    params={"key": "value"},
    trust_context={"trust_score": 0.8},
    content_hash="abc123",
    timestamp=1234567890
)
```

### `async_task_manager.py` - 异步任务管理

- 支持复杂 A2A 调用拆分为异步任务
- 管理任务状态、回调和重试策略
- 用于多轮协作场景

### `did_manager.py` - DID 身份管理

| 类 | 功能 |
|----|------|
| `DIDManager` | DID 生成与管理 |
| `DIDDocument` | DID 文档结构 |

**DID 格式**：`did:a2a:{agent_id}`

### `service_registry.py` - 服务注册与发现

| 方法 | 功能 |
|------|------|
| `register_service()` | 注册 agent 服务 |
| `discover_by_capability()` | 按能力发现服务 |
| `get_service_info()` | 获取服务信息 |

**服务信息**：
- Agent DID
- 服务端点
- 能力 OpenAPI 描述
- 信任评分
- 声誉评分

## 与其他模块的关系

```
agent.py
    ├── A2AProtocolHandler    # 协议处理
    │   ├── EnhancedSafetyFilter  # 安全过滤
    │   ├── TrustManager          # 信任评分
    │   └── InterAgentSecurityManager  # 跨agent安全
    ├── DIDManager            # 身份管理
    └── A2AServiceRegistry    # 服务发现
```

## 使用示例

```python
from protocols import A2AMessage, A2AProtocolHandler

# 创建消息
message = A2AMessage(
    sender_id="agent_a",
    receiver_id="agent_b",
    method="query",
    params={"query": "data"}
)

# 处理消息
handler = A2AProtocolHandler()
response = handler.handle(message)
```
