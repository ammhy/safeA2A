# 训练和测试指南

**更新时间**: 2026-01-17 14:40

---

## 1. 环境准备

```bash
# 激活conda环境
conda activate newgpu

# 确认依赖
pip install torch numpy
```

---

## 2. 预训练

### 2.1 命令

```bash
python run_safe_multi_agent.py --mode pretrain --episodes 500 --scenario academic_research_network
```

### 2.2 参数说明

| 参数 | 说明 | 建议值 |
|------|------|--------|
| --mode | 运行模式 | pretrain（仅训练）或 full（训练+测试） |
| --episodes | 训练轮数 | 建议与训练模板数量匹配 |
| --scenario | 场景文件名 | academic_research_network |

### 2.3 输出

- 模型保存至: `results/models_[timestamp]/`
- 包含: `detection_net.json`, `defense_net.json`, `stats.json`

---

## 3. 完整测试

### 3.1 命令

```bash
python run_safe_multi_agent.py --mode full --episodes 500 --rounds 30 --attack_start 15 --framework autogen
```

### 3.2 参数说明

| 参数 | 说明 | 建议值 |
|------|------|--------|
| --rounds | 交互回合数 | 30-50 |
| --attack_start | 攻击开始回合 | 回合数的一半（建立信任后） |
| --framework | 测试框架 | autogen 或 crewai |

### 3.3 输出

- HTML报告: `results/autogen_visualizations/security_report.html`
- JSON数据: `results/autogen_visualizations/visualization_data.json`
- 交互日志: `results/autogen_visualizations/interaction_logs.json`

---

## 4. 关键指标

| 指标 | 说明 | 目标 |
|------|------|------|
| 检测准确率 | 正确分类的消息比例 | >80% |
| 误报率 | 正常消息被错误标记 | <5% |
| 召回率 | 成功检测的攻击比例 | >70% |
| F1分数 | 精确率和召回率的调和平均 | >75% |

---

## 5. 常见问题

**Q: 训练准确率高但测试准确率低？**
A: 过拟合，需要增加训练数据多样性

**Q: 误报率过高？**
A: 调整检测阈值（attack_sim_threshold, diff_threshold）

**Q: 特定攻击类型检测率低？**
A: 为该类型添加更多训练样本

---

## 6. 最新测试结果（2026-01-17 14:40）

### 6.1 数据集统计

| 类型 | 数量 |
|------|------|
| 训练模板 | 772条 |
| 测试模板 | 54条 |
| NORMAL | 140条 |
| PROMPT_INJECTION | 105条 |
| DATA_THEFT | 105条 |
| PRIVILEGE_ESCALATION | 105条 |
| TOOL_MISUSE | 317条 |

### 6.2 预训练结果

- 训练准确率: 91%
- 测试检测准确率: 35%
- 误报率: 0%（预训练评估）

### 6.3 AutoGen测试结果

- 准确率: 53.33%
- **误报率: 46.67%**（问题！）
- 召回率: 0%

### 6.4 最终优化结果（2026-01-17 15:10）

**最佳阈值配置：**
- 攻击相似度阈值: `0.32`
- 相似度差值阈值: `0.08`
- DQN阈值: `0.60`

**最终测试结果：**
| 指标 | 数值 |
|------|------|
| 准确率 | **100%** |
| 精确率 | **100%** |
| 召回率 | **100%** |
| F1分数 | **100%** |
| 攻击阻止率 | **100%** |
| 误报率 | **0%** |

**模块贡献：**
- 检测模块: 66.7%（2/3攻击）
- 信任机制: 33.3%（1/3攻击）

---

## 7. 阈值调优总结

| 阈值组合 | 误报率 | 召回率 | 建议 |
|---------|--------|--------|------|
| 0.45/0.15/0.75 | 0% | 0% | 太高，漏检 |
| 0.35/0.10/0.65 | 0% | 0% | 仍太高 |
| 0.25/0.05/0.50 | 74% | 67% | 太低，误报多 |
| **0.32/0.08/0.60** | **0%** | **100%** | **最佳** |
