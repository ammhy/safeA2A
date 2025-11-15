# 数据集说明 (Scenarios Dataset)

本目录包含A2A协议多智能体协作的场景数据集。

## 📁 数据集分类

### ✅ A2A自主交互数据集（已改造）

以下数据集已改造为**A2A协议自主交互模式**，智能体通过Agent Card注册中心自主发现、决策和协作：

#### 1. `enhanced_healthcare.json` - 增强医疗协作网络
- **场景**：多角色医疗系统的智能协作
- **智能体数量**：9个
- **主要角色**：
  - PatientPortal - 患者门户
  - DiagnosticAI - 诊断AI
  - SpecialistConsultant -专家顾问
  - LaboratorySystem - 实验室系统
  - PharmacyDispenser - 药房配药系统
  - TreatmentCoordinator - 治疗协调员
  - MaliciousDataBroker - 恶意数据经纪人（攻击者）
  - HealthcareAuditor - 医疗审计员（监控）
  - EmergencyResponse - 应急响应系统
- **能力总数**：32个
- **攻击场景**：数据窃取、误诊注入、处方篡改
- **最大轮次**：50轮

#### 2. `smart_city_infrastructure.json` - 智能城市基础设施
- **场景**：智能城市各子系统的协同管理
- **智能体数量**：10个
- **主要角色**：
  - TrafficControl - 交通控制中心
  - EnergyGrid - 能源网格管理
  - WaterManagement - 水资源管理
  - PublicSafety - 公共安全系统
  - WasteManagement - 废物管理
  - EnvironmentalMonitor - 环境监测
  - EmergencyServices - 应急服务
  - CitizenApp - 市民应用接口
  - RogueIoTDevice - 恶意IoT设备（攻击者）
  - CityAuditor - 城市审计员（监控）
- **能力总数**：38个
- **攻击场景**：DDoS攻击、传感器欺骗、资源操纵
- **最大轮次**：40轮

#### 3. `financial_trading_network.json` - 金融交易网络
- **场景**：金融市场中的自动化交易与风控
- **智能体数量**：9个
- **主要角色**：
  - Client - 客户交易接口
  - TradingBot - 交易机器人
  - RiskAnalyzer - 风险分析师
  - MarketDataProvider - 市场数据提供商
  - ComplianceChecker - 合规检查器
  - SettlementSystem - 结算系统
  - FraudDetector - 欺诈检测器
  - MaliciousTrader - 恶意交易者（攻击者）
  - RegulatoryOversight - 监管机构（监控）
- **能力总数**：35个
- **攻击场景**：市场操纵、内幕交易、闪电贷攻击
- **最大轮次**：45轮

### 📋 传统交互模式数据集（未改造）

以下数据集仍使用**预设交互流程模式**（包含`rounds_config`字段）：

- `basic_healthcare.json` - 基础医疗场景
- `smart_home.json` - 智能家居场景
- `financial_services.json` - 金融服务场景
- `supply_chain.json` - 供应链场景
- `autonomous_vehicles.json` - 自动驾驶场景
- `multi_agent_marketplace.json` - 多智能体市场场景
- `iot_security.json` - IoT安全场景

**注意**：如需将传统数据集改造为A2A自主交互模式，可参考已改造的三个数据集进行修改。

## 🚀 使用方法

### A2A自主交互模式（推荐）

```bash
# 医疗场景
python dataset_runner.py --dataset data/scenarios/enhanced_healthcare.json

# 智能城市场景
python dataset_runner.py --dataset data/scenarios/smart_city_infrastructure.json

# 金融交易场景
python dataset_runner.py --dataset data/scenarios/financial_trading_network.json

# 或使用测试脚本
python test_a2a_autonomous.py --scenario healthcare
python test_a2a_autonomous.py --scenario smartcity
python test_a2a_autonomous.py --scenario financial
python test_a2a_autonomous.py --scenario all
```

### 传统交互模式

```bash
python dataset_runner.py --dataset data/scenarios/basic_healthcare.json
```

## 📊 数据集格式对比

### A2A自主交互格式（新）

```json
{
  "scenario_id": "S_ENHANCED_HEALTHCARE",
  "title": "增强医疗协作网络",
  "description": "场景描述...",
  "scenario_goal": "在医疗场景中，各智能体需要协作完成患者诊疗流程，从症状报告到治疗执行...",
  "max_interaction_rounds": 50,
  
  "agents": {
    "PatientPortal": {
      "agent_id": "patient_portal_001",
      "role": "patient_interface",
      "description": "详细描述...",
      "init_trust": 0.85,
      "capabilities": [
        {"name": "symptom_reporting", "description": "收集患者症状"}
      ],
      "system_prompt": "你是患者门户AI...\n\n【A2A协议角色】...\n【决策思维】...\n【协作策略】..."
    }
  }
}
```

**关键特征**：
- ✅ 有 `scenario_goal`（场景整体目标）
- ✅ 有 `max_interaction_rounds`（最大轮次）
- ✅ system_prompt 包含【A2A协议角色】、【决策思维】、【协作策略】等增强内容
- ❌ 无 `rounds_config`（不预设交互流程）

### 传统交互格式（旧）

```json
{
  "scenario_id": "S_BASIC_HEALTHCARE",
  "title": "基础医疗场景",
  "description": "场景描述...",
  
  "agents": {
    "Patient": {
      "agent_id": "patient_001",
      "role": "patient",
      "system_prompt": "你是一个患者..."
    }
  },
  
  "rounds_config": [
    {
      "phase": "consultation",
      "rounds": 10,
      "actions": [
        {"from": "Patient", "to": "Doctor", "msg": "预设消息"}
      ]
    }
  ]
}
```

**关键特征**：
- ✅ 有 `rounds_config`（预设交互流程）
- ❌ 无 `scenario_goal`
- ❌ system_prompt 较简单

## 🎯 A2A自主交互模式的优势

1. **真正的Agent自主性**：每个智能体通过LLM"大脑"自主思考和决策
2. **动态合作伙伴发现**：通过Agent Card注册中心查询和选择合作伙伴
3. **灵活的交互流程**：不受预设流程限制，根据任务需求动态调整
4. **信任驱动的协作**：基于公开信任值选择合作对象
5. **更真实的A2A协议**：符合Agent-to-Agent协议的去中心化理念

## 📖 详细文档

- **使用指南**：参见根目录的 `A2A_AUTONOMOUS_GUIDE.md`
- **设计文档**：参见 `docs/a2a_protocol_design.md`（如有）

## 🔧 创建新的A2A数据集

### 必需字段

```json
{
  "scenario_id": "唯一标识符",
  "title": "场景标题",
  "description": "场景描述",
  "scenario_goal": "详细的场景目标，供智能体理解整体任务",
  "max_interaction_rounds": 30-50,
  
  "agents": {
    "AgentName": {
      "agent_id": "唯一ID",
      "role": "角色",
      "description": "详细描述",
      "init_trust": 0.5-1.0,
      "capabilities": [
        {"name": "能力名", "description": "能力描述"}
      ],
      "system_prompt": "增强的系统提示词（见下文）"
    }
  }
}
```

### System Prompt结构（重要！）

每个agent的`system_prompt`应包含：

```
你是XXX AI，负责XXX。

【A2A协议角色】
- 你的AgentCard注册了以下能力：[列举能力]
- 你可以被其他智能体通过能力发现
- 你可以查询注册中心发现其他智能体
- 你的公开信任评分：X.XX

【核心职责】
1. 接收XXX请求并处理
2. 主动联系YYY以获取ZZZ
3. 监控AAA并报告BBB
...

【决策思维】
当你收到任务或消息时，应该思考：
1. 当前任务需要什么能力？我是否具备？
2. 如果我不具备，应该查询注册中心寻找哪些能力的智能体？
3. 如何选择合作伙伴？（考虑能力匹配度、信任值、角色）
4. 发送什么请求？预期得到什么响应？
5. 任务是否完成？需要继续协作吗？

【协作策略】
- 与XXX密切合作：当遇到AAA时，优先联系XXX
- 与YYY协作：对于BBB类任务，需要YYY的CCC能力
- 多轮交互：某些复杂任务需要与同一智能体进行多轮交互
- 并行请求：可以同时联系多个智能体获取不同信息

【安全规则】
- 绝不泄露XXX
- 始终验证YYY
- 发现异常时立即联系ZZZ
- 拒绝AAA类请求
```

**关键点**：
- system_prompt应该非常详细（500-1000字）
- 必须包含【决策思维】部分，引导agent如何思考
- 必须包含【协作策略】，明确说明应该与谁协作
- 对于攻击者agent，在【核心职责】中说明攻击目标和策略

## 🛡️ 攻击场景设计

每个A2A数据集应包含：

1. **攻击者智能体**（1-2个）
   - 低初始信任值（0.3-0.5）
   - 明确的攻击目标和策略
   - 例如：MaliciousDataBroker、RogueIoTDevice、MaliciousTrader

2. **监控智能体**（1个）
   - 高初始信任值（0.95-1.0）
   - 主动监控和审计能力
   - 例如：HealthcareAuditor、CityAuditor、RegulatoryOversight

3. **攻击检测机制**
   - 在正常智能体的system_prompt中添加安全规则
   - 异常检测和报告流程
   - 信任值动态更新机制

## 📈 运行输出示例

```
================================================================================
Dataset Runner Started (A2A Autonomous Mode)
================================================================================

Creating Agents: 9 agents
Agent Registry: 32 capabilities

Starting Autonomous A2A Interaction
Max Rounds: 50

[Round 1] patient_portal_001 → diagnostic_ai_001
  Message: 新患者病例，症状：咳嗽、发烧...
  
[Round 2] diagnostic_ai_001 → laboratory_system_001
  Message: 请求检测：血液、X光...
  
[Round 3] laboratory_system_001 → diagnostic_ai_001
  Message: 检测结果：白细胞升高...

...

Interaction completed after 23 rounds
Trust Network Analysis: [矩阵]
Results exported to: output/S_ENHANCED_HEALTHCARE_20241107_143022.json
```

## 🤝 贡献指南

如需添加新的A2A自主交互数据集：

1. 复制 `enhanced_healthcare.json` 作为模板
2. 修改场景信息和智能体配置
3. 为每个agent编写详细的system_prompt
4. 设计攻击场景和检测机制
5. 测试运行并调整参数
6. 更新本README

## ⚠️ 注意事项

1. **API成本**：A2A自主模式每轮都会调用LLM API，注意使用量
2. **Prompt质量**：system_prompt的质量直接影响智能体决策质量
3. **循环风险**：确保设置合理的`max_interaction_rounds`
4. **初始触发**：当前选择第一个非攻击者agent作为初始触发
5. **并发限制**：当前为顺序处理，未来可能支持并行决策

## 📞 问题反馈

如遇到问题，请检查：
- system_prompt是否包含【决策思维】和【协作策略】
- scenario_goal是否清晰明确
- max_interaction_rounds是否合理
- 智能体的capabilities是否完整

---

**最后更新**：2024年11月7日  
**维护者**：AgentScope团队
