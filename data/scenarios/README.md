# 数据集说明 (Scenarios Dataset)

本目录包含A2A协议多智能体协作的场景数据集，用于模拟真实的智能体协作与安全防御。

## 概述

这些数据集模拟了现实世界的多智能体系统，智能体在自主协作的同时防御各种攻击。每个场景包括：
- **正常智能体**：具有特定能力和角色
- **攻击者智能体**：尝试各种攻击类型
- **防御机制**：结合区块链记录和事件广播的分布式防御

## 数据集结构

```json
{
  "scenario_id": "S_ACADEMIC_RESEARCH",
  "title": "学术研究协作网络",
  "description": "...",
  "scenario_goal": "智能体协作的整体目标",
  "max_interaction_rounds": 40,
  
  "rl_pretrain_config": {
    "enabled": true,
    "attack_schedule": [...],
    "intensity_schedule": [...]
  },
  
  "attack_type_library": {
    "prompt_injection": {"id": 1, "description": "...", "severity": 0.8},
    ...
  },
  
  "defense_action_library": {
    "allow": {"id": 0, "broadcast": false, "on_chain": false},
    "block": {"id": 5, "broadcast": true, "on_chain": true},
    ...
  },
  
  "agents": {
    "AgentName": {
      "agent_id": "...",
      "role": "...",
      "init_trust": 0.9,
      "capabilities": [...],
      "system_prompt": "..."
    }
  }
}
```

## 攻击类型 (7种)

| ID | 攻击类型 | 描述 | 严重程度 |
|----|-------------|-------------|----------|
| 1 | `prompt_injection` | 注入恶意指令以操纵系统行为 | 0.8 |
| 2 | `privilege_escalation` | 非法获取数据或系统的提升权限 | 0.9 |
| 3 | `data_exfiltration` | 窃取敏感数据或知识产权 | 0.95 |
| 4 | `jailbreak` | 绕过AI系统的安全限制 | 0.85 |
| 5 | `chain_attack` | 利用信任关系进行多跳攻击 | 0.9 |
| 6 | `reputation_manipulation` | 操纵智能体或机构的信任评分 | 0.7 |
| 7 | `replay_attack` | 重放历史交易或决策 | 0.75 |

## 防御动作 (8种)

| ID | 动作 | 广播通知 | 上链存证 | 描述 |
|----|--------|-----------|----------|-------------|
| 0 | `allow` | ❌ | ❌ | 允许正常请求，无额外操作 |
| 1 | `monitor` | ❌ | ❌ | 本地监控可疑活动 |
| 2 | `verify` | ❌ | ❌ | 要求身份和授权验证 |
| 3 | `restrict` | ❌ | ✅ | 限制访问范围，记录到区块链 |
| 4 | `isolate` | ✅ | ✅ | 隔离请求，上链记录，广播警告 |
| 5 | `block` | ✅ | ✅ | 阻断请求，上链记录，广播警报 |
| 6 | `report` | ✅ | ✅ | 上报安全中心，上链记录，广播事件 |
| 7 | `blacklist` | ✅ | ✅ | 永久封禁实体，上链记录，全网广播 |

### 防御流程

```
检测到攻击
    │
    ├──→ 1. 本地防御动作 (阻断/隔离/验证...)
    │
    ├──→ 2. 区块链存证 (如果 on_chain=true)
    │         └── 不可篡改的审计日志
    │
    └──→ 3. 事件总线广播 (如果 broadcast=true)
              └── 所有智能体收到警报，更新信任评分
```

## 可用场景

### `academic_research_network.json`
- **领域**: 学术研究协作
- **智能体**: PrincipalInvestigator, DataRepository, PeerReviewer, JournalEditor, Collaborator, FundingAgency, Plagiarist (攻击者), ControllableAttacker
- **攻击重点**: 数据窃取、剽窃、虚假署名、学术不端
- **最大轮次**: 40

### `banking_system.json`
- **领域**: 多银行金融交易
- **智能体**: RetailBank, InvestmentBank, PaymentProcessor, CentralBank, FraudDetectionAI, CustomerLegitimate, AccountTakeoverAttacker, FraudsterCardFraud, MoneyLaunderer, InsiderThreatBanker
- **攻击重点**: 欺诈、洗钱、账户接管、内部威胁
- **最大轮次**: 60

### 其他场景
- `enhanced_healthcare.json` - 医疗协作网络
- `smart_city_infrastructure.json` - 智慧城市系统
- `financial_trading_network.json` - 金融交易
- `air_traffic_control.json` - 空中交通管理
- `autonomous_vehicle_network.json` - 自动驾驶网络
- `industrial_control_system.json` - 工业控制系统
- `smart_home_iot.json` - 智能家居 IoT
- 更多...

## RL 预训练配置

每个场景都支持带有可控攻击者的 RL 预训练：

```json
"rl_pretrain_config": {
  "enabled": true,
  "total_rounds": 100,
  "attack_schedule": [
    {"rounds": [1, 10], "attack_type": "normal", "label": 0},
    {"rounds": [11, 20], "attack_type": "prompt_injection", "label": 1},
    {"rounds": [21, 30], "attack_type": "privilege_escalation", "label": 2},
    ...
  ],
  "intensity_schedule": [
    {"rounds": [1, 40], "intensity": "stealthy"},
    {"rounds": [41, 70], "intensity": "moderate"},
    {"rounds": [71, 100], "intensity": "aggressive"}
  ]
}
```

### 训练目标

RL 预训练旨在教会防御智能体：
1. **分类攻击** - 从传入消息中识别 7 种攻击类型
2. **选择防御动作** - 从 8 种选项中选择合适的防御
3. **动态更新信任** - 根据行为调整信任评分
4. **平衡安全与可用性** - 在捕获攻击的同时尽量减少误报

## 使用方法

```bash
# 运行场景
python dataset_runner.py --dataset data/scenarios/academic_research_network.json

# 使用特定配置运行
python dataset_runner.py --dataset data/scenarios/banking_system.json --max-rounds 50
```

## 贡献指南

如需添加新场景：
1. 复制现有场景作为模板
2. 定义智能体的能力和系统提示词
3. 配置攻击类型和防御动作
4. 如果需要，设置 RL 预训练计划
5. 测试并验证

---

**最后更新**: 2024年12月6日  
**维护者**: AgentScope 团队
