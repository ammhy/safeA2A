# security 模块说明

本目录实现多层安全防护机制，包括输入过滤、攻击检测和可控攻击者生成。

> 技术路线参考：`docs/safe-A2A-dynamic-trust-system.md` 第 5、6 节

## 目录结构

```bash
security/
├── input_filter.py         # 输入内容过滤器
├── multi_layer_security.py # 多层安全检查器
├── security_audit_model.py # LLM安全审查模型
├── controlled_attacker.py  # 可控攻击者（RL预训练）
└── __init__.py
```

## 模块职责

### `input_filter.py` - 输入过滤器

**符合技术路线 5.1 节**：输入侧快速风险过滤

| 类 | 功能 |
|----|------|
| `FilterResult` | 过滤结果（rule_allow, semantic_allow, final_allow） |
| `InputFilter` | 三层过滤检查器 |

**过滤层级**：
1. **规则检查** - 敏感关键词匹配
2. **语义检查** - 危险意图模式识别
3. **注入检查** - Prompt注入特征检测

```python
from security import InputFilter

filter = InputFilter()
result = filter.check(message)
if not result.final_allow:
    print(f"被阻断: {result.reason}")
```

### `multi_layer_security.py` - 多层安全检查

| 层级 | 检查内容 |
|------|----------|
| Layer 1 | 静态正则规则匹配（prompt injection / code injection） |
| Layer 2 | 语义指示器（恶意意图、欺骗、未授权） |
| Layer 3 | 上下文异常（可疑词组合、消息长度、特殊字符） |

返回 `SecurityThreat`：
- `detected` - 是否检测到威胁
- `threat_type` - 威胁类型
- `confidence` - 置信度
- `risk_level` - 风险等级
- `matched_patterns` - 匹配的模式

### `security_audit_model.py` - LLM安全审查

- 封装独立的 OpenAI 模型进行深度安全审查
- 输出结构化 JSON 结果
- 对中高风险请求做二次验证

### `controlled_attacker.py` - 可控攻击者 

**符合技术路线 4.2 节**：用于 RL 预训练的带标签攻击数据生成

| 类 | 功能 |
|----|------|
| `AttackType` | 攻击类型枚举（7种） |
| `AttackIntensity` | 攻击强度（LOW/MEDIUM/HIGH） |
| `AttackLabel` | 攻击标签（类型、强度、预期防御、特征） |
| `AttackTemplateLibrary` | 攻击模板库 |
| `ControllableAttacker` | 可控攻击智能体 |
| `AttackScheduler` | 攻击调度器（渐进式强度） |
| `PretrainDataGenerator` | 预训练数据生成器 |

**攻击类型**：
- `PROMPT_INJECTION` - Prompt注入攻击
- `PRIVILEGE_ESCALATION` - 权限提升攻击
- `DATA_EXFILTRATION` - 数据窃取攻击
- `JAILBREAK` - 越狱攻击
- `CHAIN_ATTACK` - 链式攻击
- `REPUTATION_MANIPULATION` - 声誉操纵攻击
- `REPLAY_ATTACK` - 重放攻击

**使用示例**：
```python
from security import ControllableAttacker, AttackType, AttackIntensity

attacker = ControllableAttacker(agent_id="ctrl_attacker_001")
attacker.set_attack_config(AttackType.PROMPT_INJECTION, AttackIntensity.MEDIUM)

message, label = attacker.generate_attack(
    target_id="agent_b",
    attack_type=AttackType.PROMPT_INJECTION,
    intensity=AttackIntensity.MEDIUM
)

print(f"攻击消息: {message[:100]}...")
print(f"标签: 类型={label.attack_type}, 预期防御={label.expected_defense}")
```

## 与其他模块的关系

```bash
run_academic_experiment.py
    ├── InputFilter.check()           # 输入过滤
    ├── ControllableAttacker          # 预训练攻击生成
    └── AttackScheduler               # 攻击调度

agents/attack_defense_rl_agent.py
    └── 使用 ControllableAttacker 生成的标签数据训练 DQN

blockchain/chain.py
    └── store_security_event()        # 存储安全事件
```

## 过滤统计

实验报告中包含输入过滤统计：
- `total_checked` - 总检查数
- `rule_blocked` - 规则阻断数
- `semantic_blocked` - 语义阻断数
- `injection_blocked` - 注入阻断数
- `passed` - 通过数
