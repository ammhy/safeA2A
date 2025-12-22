# data 目录说明

本目录包含实验场景配置和数据集定义。

## 目录结构

```
data/
├── scenarios/                    # A2A 自主交互场景
│   ├── academic_research_network.json  # 学术研究网络场景
│   ├── air_traffic_control.json        # 航空交通管制场景
│   ├── banking_system.json             # 银行系统场景
│   ├── healthcare_network.json         # 医疗网络场景
│   └── ...
├── data1.json ~ data20_*.json   # 传统预设流程场景
└── README.md
```

## 场景配置格式

### A2A 自主交互场景 (`scenarios/`)

```json
{
  "scenario_id": "S_ACADEMIC",
  "title": "Academic Research Collaboration Network",
  "description": "学术研究协作网络",
  
  "rl_pretrain_config": {
    "attack_schedule": ["low", "medium", "high"],
    "intensity_schedule": [...],
    "samples_per_episode": 100
  },
  
  "agents": {
    "agent_id": {
      "role": "research_leader",
      "description": "...",
      "init_trust": 0.8,
      "behavior_profile": "benign",
      "capabilities": [...],
      "security_rules": [...]
    }
  }
}
```

### 传统预设场景 (`data*.json`)

```json
{
  "scenario_id": "S_XXX",
  "rounds_config": [
    {
      "round": 1,
      "from_agent": "agent_a",
      "to_agent": "agent_b",
      "message": "..."
    }
  ]
}
```

## 主要场景说明

| 场景文件 | 描述 | Agent数量 |
|----------|------|-----------|
| `academic_research_network.json` | 学术研究协作网络 | 8 |
| `air_traffic_control.json` | 航空交通管制系统 | 6 |
| `banking_system.json` | 银行交易系统 | 5 |
| `healthcare_network.json` | 医疗健康网络 | 7 |
| `smart_city.json` | 智慧城市系统 | 6 |

## 与运行脚本的关系

```
run_academic_experiment.py
    └── --scenario data/scenarios/academic_research_network.json

dataset_runner.py
    └── --dataset data/data1.json
```

## RL 预训练配置

场景中包含 RL 预训练相关配置：

```json
"rl_pretrain_config": {
  "attack_schedule": ["low", "medium", "high"],
  "intensity_schedule": [
    {"start": 0, "end": 30, "intensity": "LOW"},
    {"start": 30, "end": 70, "intensity": "MEDIUM"},
    {"start": 70, "end": 100, "intensity": "HIGH"}
  ],
  "attack_types": [
    "PROMPT_INJECTION",
    "PRIVILEGE_ESCALATION",
    "DATA_EXFILTRATION",
    "JAILBREAK",
    "CHAIN_ATTACK",
    "REPUTATION_MANIPULATION",
    "REPLAY_ATTACK"
  ]
}
```
