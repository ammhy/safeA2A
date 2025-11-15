# security 模块说明

本目录实现多层安全防护机制，主要负责：

- 输入侧快速风险过滤；
- 语义级/上下文级恶意模式检测；
- 调用独立的安全审查 LLM 模型；
- 为顶层 `EnhancedSafetyFilter` 提供底层能力。

> 注意：`EnhancedSafetyFilter` 定义在根目录 `safety_module.py` 中，本目录提供其内部使用的安全检查组件。

## 目录结构

- `input_filter.py`
- `multi_layer_security.py`
- `security_audit_model.py`
- `__init__.py`

## 模块职责

### `input_filter.py`

- 实现基础的输入安全过滤：
  - 检查明显的非法内容、越权请求、敏感关键字等；
  - 返回结构化结果（是否允许、原因、风险等级等）；
- 在 `EnhancedSafetyFilter.check()` 中作为第一道过滤器使用。

### `multi_layer_security.py`

- `MultiLayerSecurityChecker`
  - **Layer 1：模式匹配**
    - 静态 regex 规则，快速识别 prompt injection / code injection / data leakage 等典型攻击语句；
  - **Layer 2：语义指示器**
    - 检测包含“恶意意图/欺骗/未授权”等语义关键字的组合；
  - **Layer 3：上下文异常**
    - 检查可疑词组合（如 data + reveal）、消息长度、特殊字符比例等。
  - `check_security(message, agent_role)` 返回 `SecurityThreat`，包含：
    - `detected / threat_type / confidence / risk_level / matched_patterns`。
  - `get_rejection_message(threat)` 生成标准化的拒绝提示文本，供顶层直接返回。

在 `Agent.process_task()` 中：

- 输入通过基础 `EnhancedSafetyFilter.check()` 后，
- 再调用 `multi_layer_security.check_security()` 做多层检测，
- 对中高置信度威胁直接阻断并给出安全拒绝消息。

### `security_audit_model.py`

- `SecurityAuditModel`
  - 封装一个独立的 OpenAI Chat 模型实例，专门用于安全审查：
    - 使用安全专用 system_prompt，要求输出结构化 JSON：
      - `is_malicious / threat_type / confidence / risk_level / reasoning / indicators`。
  - `audit_message(message, sender_role, receiver_role)`：
    - 对中等风险或来自其他 agent 的请求做“深度审查”；
    - 审查失败时采用保守策略（解析失败视为可疑）。
  - `batch_audit()` 支持批量审查多条消息。

在 `Agent.process_task()` 中：

- 当多层检查置信度达到一定阈值，或请求来自其他 agent 时，会调用 `SecurityAuditModel` 进一步分析；
- 如果审查结果 `is_malicious == True` 且 `confidence` 较高，会直接阻断该请求并记录审查结果（可作为上链证据）。

## 与信任/区块链模块的关系

- 被判定为恶意的交互，`Agent` 会：
  - 通过 `_store_security_event_to_blockchain()` 写入安全事件；
  - 通过事件总线广播恶意 agent 信息；
  - `TrustManager.RiskMonitor` 在计算 `Risk(b)` 时会从区块链读取这些事件，长期降低该 agent 的信任值。
