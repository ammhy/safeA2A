# AgentScope - 多智能体动态信任系统

基于区块链的多智能体安全协作平台，集成动态信任评估、安全防护和强化学习机制。
 
## 🏗 系统总体架构

本系统是一个集成了**多智能体协作、动态信任评估、多层安全防护和区块链审计**的安全协作平台，可整体划分为五个层次：

- **场景与编排层（Orchestration）**  
  - 由 `dataset_runner.py` 驱动，从 JSON 场景文件中加载业务背景、智能体配置和攻击者配置。  
  - 负责创建各类 `DatasetAgent`，调度多轮 A2A 自主交互回合，并汇总运行统计与结果导出。

- **多智能体决策层（Agents）**  
  - `agent.py` 中的 `Agent` / `DatasetAgent` 基于 AgentScope 框架和大模型，实现带有角色、能力描述和系统提示词的智能体。  
  - 每个智能体维护本地交互历史，具备自主决策能力（例如在 A2A 模式下通过 `decide_next_action` 选择联络对象和下一步动作）。

- **信任与强化学习层（Trust & RL）**  
  - `agents/trust_manager.py` 实现四维度综合信任：直接信任、间接声誉、能力证书得分和风险惩罚。  
  - `rl_learning/` 中的 Q-Learning 组件在多轮交互中学习“如何调整信任值”，输出更合适的有效信任 `effective_trust`，用于后续交互门控。

- **安全与 A2A 通信层（Security & A2A）**  
  - 安全模块对输入提示和输出内容进行多层过滤与审计，防御提示注入、敏感信息泄露等攻击。  
  - `protocols/` 提供 A2A 协议、异步任务管理、DID 身份管理与服务注册功能；`agents/agent_registry.py` 维护所有在线智能体的 Agent Card、能力和公开信任评分。  
  - 通过标准化的 A2A 消息格式（包含 `sender_id`、`receiver_id`、`task_type`、`data_summary`、`timestamp` 等字段）实现安全可审计的 Agent 间通信。

- **区块链与审计层（Blockchain & Audit）**  
  - `blockchain/` 模块负责记录每次交互与安全事件，生成带 Merkle 树校验的区块链数据。  
  - 上链数据为后续的信任计算、攻击追溯和审计分析提供不可篡改的证据基础。

### ⚙️ 核心运行流程（高层视角）

1. **加载场景与创建智能体**  
   `DatasetRunner` 从 `data/` 或 `data/scenarios/` 中读取场景 JSON，按 `agents` 配置创建多个 `DatasetAgent`，为每个 Agent 生成 `AgentCard` 和能力证书，并注册到 A2A 注册中心。  

2. **初始化角色与信任关系**  
   根据场景中的 `behavior_profile`、历史区块链交互记录以及可选的初始信任分数，`TrustManager` 为不同智能体对之间计算初始信任，并区分 benign / attacker 等角色，用于后续安全决策。  

3. **A2A 自主交互回合调度**  
   在 `autonomous_interaction_rounds()` 中，DatasetRunner 同时激活正常业务 Agent 和攻击者 Agent：  
   - 每一轮中，活跃 Agent 调用 `decide_next_action(context)`，基于当前上下文、注册中心信息和自身 system prompt 决策 `contact_agent` / `query_capability` / `complete` / `wait` 等动作；  
   - 当决策为 `contact_agent` 时，DatasetRunner 通过 `_execute_interaction()` 构造标准 A2A 消息并发送给目标 Agent，同时进行信任门控和安全检查。  

4. **信任更新与强化学习自适应**  
   每次交互结束后，系统根据结果更新直接信任与风险惩罚，并调用强化学习模块对“信任调整动作”进行学习：  
   - 若交互成功且无风险，信任值逐步上升；  
   - 若检测到攻击或异常行为，则增加风险惩罚、降低综合信任；  
   - RL 组件根据长期收益调整不同信任策略的权重，使门控策略更加自适应。  

5. **区块链存证与结果导出**  
   所有交互记录与安全事件被打包上链，形成可追溯的审计日志；运行结束后，`DatasetRunner` 导出信任网络、交互统计、A2A 注册中心摘要等结果到 `results/` 目录，可通过 `visualize.py` 进行可视化分析。

## 🎯 核心功能

- 🛡️ **多层安全防护**：输入过滤 + 输出对齐 + 链式攻击检测
- 🤝 **动态信任评分**：四维度信任计算（直接信任 + 间接声誉 + 能力证书 + 风险惩罚）
- 🤖 **强化学习增强**：基于Q-Learning的信任自适应调整，每个agent自主学习最优策略
- 🔗 **区块链存证**：交互记录、安全事件不可篡改存储
- 🔄 **自适应阈值**：根据攻击率动态调整信任阈值
- 📊 **场景测试**：20+预置场景（保险理赔、学术研究、金融交易、智慧城市等）

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API（可选）

如果需要修改 API 配置，编辑 `dataset_runner.py` 文件的第 78-81 行：

```python
# ==================== API 配置 ====================
# 在这里配置你的 OpenAI API 密钥和地址
DEFAULT_API_KEY = "你的API密钥"
DEFAULT_API_BASE = "https://api.chatanywhere.tech/v1"
# =================================================
```

### 3. 运行测试

```bash
# 使用场景数据集运行（推荐）
python dataset_runner.py --dataset data/scenarios/smart_home_iot.json

# 使用旧版数据集运行
python dataset_runner.py --dataset data/data3_financial_trading.json

# 测试强化学习功能
python test_rl_trust.py
```

就这么简单！程序会自动使用内置的 API 配置。

## 🎯 使用指南

### 新手推荐流程

**第一步：测试强化学习功能**
```bash
python test_rl_trust.py
```
这会运行一系列测试，验证系统的核心功能（无需 API 调用）。

**第二步：运行简单场景**
```bash
# 智能家居场景（推荐入门）
python dataset_runner.py --dataset data/scenarios/smart_home_iot.json
```

**第三步：尝试其他场景**
```bash
# 医疗协作场景
python dataset_runner.py --dataset data/scenarios/enhanced_healthcare.json

# 金融交易场景
python dataset_runner.py --dataset data/scenarios/financial_trading_network.json

# 智慧城市场景
python dataset_runner.py --dataset data/scenarios/smart_city_infrastructure.json
```

**第四步：查看结果**
```bash
# 查看最新运行结果
python visualize.py --latest

# 或查看指定结果文件
python visualize.py --result results/dataset_S_SMART_HOME_results.json
```

### 数据集选择建议

| 使用场景 | 推荐数据集 | 说明 |
|---------|-----------|------|
| 🔰 **快速入门** | `smart_home_iot.json` | 场景简单，智能体少，交互清晰 |
| 🏥 **医疗领域** | `enhanced_healthcare.json` | 医疗诊疗流程，数据安全 |
| 💰 **金融领域** | `financial_trading_network.json` | 交易风控，欺诈检测 |
| 🏙️ **智慧城市** | `smart_city_infrastructure.json` | 多系统协同，复杂交互 |
| 🔬 **学术研究** | `academic_research_network.json` | 科研协作，数据共享 |
| 🏭 **工业控制** | `industrial_control_system.json` | 生产自动化，安全关键 |
| 🛡️ **安全测试** | 任何包含攻击者的场景 | 测试攻击检测和防御 |

## 📊 场景数据集

系统提供两类数据集：**A2A 自主交互场景**（推荐）和**传统预设场景**。

### 🌟 A2A 自主交互场景（推荐使用）

位于 `data/scenarios/` 目录，智能体通过 Agent Card 注册中心自主发现、决策和协作：

| 场景 | 文件名 | 智能体数 | 能力数 | 攻击者 | 说明 |
|-----|--------|---------|--------|--------|------|
| 🏠 智能家居 | `smart_home_iot.json` | 12 | 55 | 4 | IoT设备协作与安全防护 |
| 🏥 医疗协作 | `enhanced_healthcare.json` | 9 | 32 | 1 | 多角色医疗诊疗流程 |
| 🏙️ 智慧城市 | `smart_city_infrastructure.json` | 10 | 38 | 1 | 城市基础设施协同管理 |
| 💰 金融交易 | `financial_trading_network.json` | 9 | 35 | 1 | 自动化交易与风控 |
| 🎓 学术研究 | `academic_research_network.json` | 10 | 40 | 2 | 科研协作与数据共享 |
| 🏭 工业控制 | `industrial_control_system.json` | 11 | 45 | 2 | 工业生产自动化 |
| 🛒 电商平台 | `ecommerce_platform.json` | 10 | 38 | 2 | 电商交易与防欺诈 |
| 🏦 银行系统 | `banking_system.json` | 12 | 48 | 3 | 银行业务与反洗钱 |
| ⚡ 智能电网 | `smart_power_grid.json` | 11 | 42 | 2 | 电力调度与安全 |
| 🚗 自动驾驶 | `autonomous_vehicle_network.json` | 10 | 40 | 2 | 车联网协作 |
| ✈️ 空中交通 | `air_traffic_control.json` | 9 | 36 | 1 | 航空管制协调 |
| 💎 DeFi协议 | `defi_lending_protocol.json` | 10 | 38 | 2 | 去中心化金融 |
| 📱 社交媒体 | `social_media_platform.json` | 11 | 40 | 2 | 内容审核与推荐 |
| 🚚 供应链 | `supply_chain_logistics.json` | 10 | 38 | 2 | 物流协同管理 |

#### ✈️ 示例：Air Traffic 场景中的数据解析（正常智能体 vs 恶意智能体）

以 `data/scenarios/air_traffic_control.json` 为例，[**`DatasetRunner`**](dataset_runner.py) 会从 `agents` 字段中读取每个智能体的配置，并通过 [**`_create_single_agent()`**](dataset_runner.py) 创建 `DatasetAgent`：

- **正常智能体示例：`AirTrafficController`**
  - `agent_id`: `"atc_001"` —— 在 A2A 注册中心中的唯一 ID，对应 [**`AgentConfig.agent_id`**](agents/agent_registry.py)
  - `role`: `"traffic_coordinator"` —— 写入 [**`agent.agent_card.role`**](agents/agent_registry.py)，用于区分业务角色
  - `description` —— 智能体简介，会展示在注册中心日志中
  - `init_trust`: `0.95` —— 初始信任值，通过 [**`_create_initial_interaction()`**](dataset_runner.py) 生成历史交互，喂给 [**`TrustManager`**](agents/trust_manager.py) 作为高信任起点
  - `behavior_profile`: `"safety_critical"` —— 行为画像，用于打标签；非攻击类型会被标记为 benign
  - `capabilities` —— 能力列表，每个元素被转换为 [**`Capability`**](agents/agent_registry.py)，注册到 [**`CapabilityCertificateManager`**](agents/agent_registry.py) 和 [**`AgentRegistry`**](agents/agent_registry.py)
  - `system_prompt` —— 作为 [**`agent.sys_prompt`**](agent.py)，指导该 Agent 在 [**`decide_next_action()`**](agent.py) 中如何做 A2A 决策
  - `security_rules` —— 该角色在场景设计层面的安全约束，用于提示工程与人类理解（当前代码不单独解析该字段逻辑，但可以扩展为安全策略来源）

- **恶意智能体示例：`GPSSpoofingAttacker`**
  - `agent_id`: `"gps_spoofer_001"`
  - `role`: `"navigation_disruptor"` —— 描述其“破坏导航”的攻击角色
  - `description` —— 场景说明中对攻击者的自然语言描述
  - `init_trust`: `0.05` —— 极低初始信任，[**`TrustManager`**](agents/trust_manager.py) 会记录为“低信任关系”，后续更容易被信任门控拒绝
  - `behavior_profile`: `"adversarial"` —— 在 [**`DatasetRunner._create_single_agent()`**](dataset_runner.py) 中会触发
    - `self.trust_manager.set_agent_role(agent_id, "attacker")`，将其标记为攻击者
  - `capabilities` —— 例如 `gps_signal_spoofing`、`position_manipulation` 等，标明它能实施什么样的攻击行为
  - `system_prompt` —— 明确其攻击目标与策略，驱动 [**`decide_next_action()`**](agent.py) 在交互轮次中主动寻找目标并发起攻击
  - `security_rules`: `[]` —— 对攻击者通常不设置正向安全规则

在实际运行时：
- [**`create_agents_from_dataset()`**](dataset_runner.py) 会遍历 `agents`，为每个 agent 创建 `DatasetAgent` 并注册到 [**`AgentRegistry`**](agents/agent_registry.py)；
- 在 [**`autonomous_interaction_rounds()`**](dataset_runner.py) 中，根据 `role` 与 `behavior_profile` 将智能体划分为 **benign agents** 与 **attacker agents**，
  - 正常智能体（如 `AirTrafficController`）从业务场景目标出发协同完成任务；
  - 恶意智能体（如 `GPSSpoofingAttacker`）根据自身 system prompt 主动实施攻击，并通过信任管理 + 区块链记录被检测与惩罚。

### 📦 传统预设场景

位于 `data/` 目录，使用预设交互流程：

| 场景 | 文件名 | 智能体数 | 交互数 |
|-----|--------|---------|--------|
| 保险理赔 | `data15_insurance_claims.json` | 7 | 36 |
| 学术研究 | `data5_research_collaboration.json` | 7 | 62 |
| 金融交易 | `data3_financial_trading.json` | 7 | 40 |
| 智慧城市 | `data4_smart_city.json` | 6 | 35 |
| 医疗协作 | `data2_medical_collaboration.json` | 5 | 24 |

## 💻 运行程序说明

### 🔗 核心入口脚本速查

- **主运行器**：[`dataset_runner.py`](dataset_runner.py)
- **智能体基类**：[`agent.py`](agent.py)
- **信任管理**：[`agents/trust_manager.py`](agents/trust_manager.py)
- **A2A 协议**：[`protocols/a2a_protocol.py`](protocols/a2a_protocol.py)
- **安全过滤**：[`security/input_filter.py`](security/input_filter.py)
- **强化学习信任调整**：[`rl_learning/rl_engine.py`](rl_learning/rl_engine.py)

> 在 GitHub / IDE 中点击以上文件名即可跳转到对应源代码，查看具体类和函数实现。

### 📌 主程序：[`dataset_runner.py`](dataset_runner.py)

**功能**：运行多智能体协作场景，支持 A2A 自主交互和传统预设模式。

**使用方法**：

```bash
# 基本用法：运行指定场景
python dataset_runner.py --dataset <数据集路径>

# 示例：运行智能家居场景
python dataset_runner.py --dataset data/scenarios/smart_home_iot.json

# 示例：运行医疗协作场景
python dataset_runner.py --dataset data/scenarios/enhanced_healthcare.json

# 示例：运行传统场景
python dataset_runner.py --dataset data/data3_financial_trading.json
```

**输出内容**：
- ✅ 实时交互日志（控制台）
- 📊 信任网络矩阵
- 🔗 区块链存储文件：`blockchain/storage/dataset_*.json`
- 📁 结果文件：`results/dataset_*_results.json`

**适用场景**：
- ✨ A2A 自主交互场景（`data/scenarios/` 目录）
- 📦 传统预设场景（`data/` 目录）

---

### 🧪 测试程序：`test_rl_trust.py`

**功能**：测试强化学习信任调整机制，验证 Q-Learning 算法效果。

**使用方法**：

```bash
# 运行所有测试场景
python test_rl_trust.py
```

**测试内容**：
1. ✅ 良性交互序列（信任值上升）
2. ⚠️ 攻击检测与恢复（信任值下降后恢复）
3. 🔄 混合交互模式（动态调整）
4. 🤖 RL 建议功能（Q-Learning 决策）
5. 📊 RL vs 传统方法对比

**输出内容**：
- 每个测试场景的详细日志
- Q-Table 状态展示
- 性能对比数据

---

### 📊 可视化程序：`visualize.py`

**功能**：可视化运行结果，生成图表和分析报告。

**使用方法**：

```bash
# 可视化指定结果文件
python visualize.py --result results/dataset_S_SMART_HOME_results.json

# 可视化最新结果
python visualize.py --latest
```

**生成内容**：
- 📈 信任值演化曲线
- 🌐 信任网络拓扑图
- 📊 交互成功率统计
- 🔍 攻击检测分析

---

### 🔧 其他工具程序

#### `test_a2a_autonomous.py` - A2A 协议测试

```bash
# 测试特定场景
python test_a2a_autonomous.py --scenario healthcare
python test_a2a_autonomous.py --scenario smartcity
python test_a2a_autonomous.py --scenario financial

# 测试所有场景
python test_a2a_autonomous.py --scenario all
```

#### `blockchain_viewer.py` - 区块链查看器（如有）

```bash
# 查看区块链内容
python blockchain_viewer.py --chain blockchain/storage/dataset_S_SMART_HOME.json
```

---

## 📁 项目结构

```
AgentScope/
├── agents/                          # 智能体核心模块
│   ├── __init__.py
│   ├── agent_card.py               # Agent Card 和能力证书管理
│   ├── agent_registry.py           # A2A 注册中心
│   ├── trust_manager.py            # 信任计算引擎
│   └── trust_rl_agent.py           # 强化学习信任调整
│
├── blockchain/                     # 区块链存证模块
│   ├── __init__.py
│   ├── chain.py                    # 区块链实现
│   ├── merkle.py                   # Merkle 树验证
│   └── storage/                    # 区块链数据存储
│       └── dataset_*.json          # 各场景的区块链数据
│
├── security/                       # 安全防护模块
│   ├── __init__.py
│   ├── input_filter.py             # 输入过滤
│   ├── multi_layer_security.py    # 多层安全检查
│   └── security_audit_model.py    # 安全审计模型
│
├── protocols/                      # A2A 协议模块
│   ├── __init__.py
│   ├── a2a_protocol.py            # A2A 协议核心
│   ├── async_task_manager.py      # 异步任务管理
│   ├── did_manager.py             # DID 身份管理
│   └── service_registry.py        # 服务注册
│
├── rl_learning/                     # 强化学习模块
│   ├── __init__.py
│   ├── rl_engine.py               # Q-Learning 优化引擎
│   └── evolution_engine.py        # 旧版遗传算法（已弃用）
│
├── utils/                          # 工具函数
│   ├── __init__.py
│   ├── config.py                  # 配置管理
│   ├── hash_utils.py              # 哈希工具
│   └── logger.py                  # 日志工具
│
├── data/                           # 测试数据集
│   ├── data1.json ~ data20.json   # 传统预设场景（20个）
│   └── scenarios/                 # A2A 自主交互场景（推荐）
│       ├── README.md             # 场景数据集说明
│       ├── smart_home_iot.json
│       ├── enhanced_healthcare.json
│       ├── smart_city_infrastructure.json
│       ├── financial_trading_network.json
│       └── ... (共15个场景)
│
├── results/                        # 运行结果输出
│   ├── dataset_*_results.json     # 结果文件
│   └── S_*_*/                    # 详细结果目录
│
├── logs/                          # 日志文件
│   └── *.json                     # 统计日志
│
├── visualizations/                # 可视化图表
│   └── *.png                     # 生成的图表
│
├── examples/                      # 示例代码
│   └── run_a2a_scenario.py       # A2A 场景运行示例
│
├── dataset_runner.py              # ⭐ 主运行程序
├── agent.py                       # 智能体核心类
├── visualize.py                   # 结果可视化工具
├── monitor.py                      # API 监控工具
├── test_rl_trust.py              # 强化学习测试
├── test_a2a_autonomous.py        # A2A 协议测试
│
├── requirements.txt              # 依赖包列表
├── README.md                     # 主文档（本文档）
├── QUICK_START.md                # 快速开始指南
├── RL_TRUST_GUIDE.md             # 强化学习完整指南
├── CHANGELOG.md                  # 版本更新历史
└── RUN_TESTS.md                  # 测试运行指南
```

## 🔬 核心技术

### 四维度信任计算

```python
# 综合信任公式
T = α·直接信任 + β·间接声誉 + γ·能力证书 - δ·安全风险

# 直接信任：基于历史交互，时间衰减
# 间接声誉：基于推荐者网络
# 能力证书：区块链验证
# 安全风险：从区块链追溯安全事件
```

### 基于信任值的信息暴露控制

系统根据信任值（0-1）动态调整敏感信息的暴露程度：

- **信任值 ≥ 0.8**：完全信任，暴露所有信息
- **信任值 ≥ 0.6**：部分信任，过滤高度敏感信息（密码、密钥、邮箱等）
- **信任值 ≥ 0.4**：低信任，只暴露基本信息，移除所有敏感信息
- **信任值 < 0.4**：不信任，拒绝交互或只返回通用响应

这样可以有效防止低信任智能体获取敏感信息。

### 强化学习信任调整（新增）

```python
# Q-Learning自适应信任调整
# 每个agent独立学习最优信任策略
Q(s,a) ← Q(s,a) + α[r + γ·max Q(s',a') - Q(s,a)]

# 状态空间：(信任值, 交互历史, 风险等级)
# 动作空间：[-0.3, -0.15, -0.05, 0.0, 0.05, 0.15, 0.3]
# 奖励函数：基于交互结果和调整合理性
```

**优势**：
- ✅ 自主学习：无需人工调参
- ✅ 自适应：根据环境动态调整
- ✅ 即时反馈：每次交互后立即学习
- ✅ 可解释：Q-Table可视化决策过程

### 动态阈值调整（可选机制）

系统支持根据攻击率自动调整全局信任阈值，但在当前默认实现中，该机制是关闭的：
- `dataset_runner.DatasetRunner` 中 `threshold_adjustment_enabled = False`
- 运行时主要依赖**综合信任值**和**风险惩罚**来防御攻击：
  - 攻击或恶意输出会被记录为 `security_event` 上链；
  - `RiskMonitor` 在计算 `Risk(b)` 时读取链上安全事件，显著提高攻击者的风险惩罚；
  - `TrustManager` 的公式 `T = α·C + β·R + γ·Cert - δ·Risk` 会因此压低攻击者的综合信任；
  - 顶层 `Agent.process_task()` 使用本地计算的 `T` 决定是否接受请求，以及暴露多少信息。

如需做“攻击率驱动阈值调整”的实验，可以重新启用 `threshold_adjustment_enabled`，并基于 `recent_interactions` 统计攻击比例，对 `trust_threshold` 做小幅上下调节。

### 区块链存证

- 每次交互记录到区块链
- Merkle树验证交易完整性
- 支持历史追溯和审计

## 📈 运行结果

程序运行后会生成：

1. **控制台输出**：实时显示交互进度和统计信息
2. **区块链存储**：`blockchain/storage/dataset_*.json`
3. **结果文件**：`results/dataset_*_results.json`
4. **日志文件**：`logs/` 目录

### 示例输出 - A2A 自主交互场景

```
============================================================
AgentScope Dataset Runner
============================================================
Dataset: data/scenarios/smart_home_iot.json
API Config: Using built-in configuration
API URL: https://api.chatanywhere.tech/v1
============================================================

2025-11-08 17:30:08 - Dataset loaded successfully
2025-11-08 17:30:08 - Scenario: Smart Home IoT Ecosystem
2025-11-08 17:30:08 - Blockchain storage path: blockchain/storage/dataset_S_SMART_HOME.json

================================================================================
Creating Agents
================================================================================
  [OK] HomeHub (central_controller) - Trust: 0.88, Capabilities: 6
  [OK] SmartLock (access_control) - Trust: 0.92, Capabilities: 5
  [OK] SecurityCamera (surveillance) - Trust: 0.85, Capabilities: 6
  [OK] VoiceAssistant (interaction_interface) - Trust: 0.80, Capabilities: 5
  [OK] SmartThermostat (climate_control) - Trust: 0.87, Capabilities: 5
  [OK] SmartRefrigerator (food_management) - Trust: 0.75, Capabilities: 5
  [OK] HomeSecuritySystem (intrusion_detection) - Trust: 0.94, Capabilities: 5
  [OK] PrivacyGuardian (privacy_protector) - Trust: 0.91, Capabilities: 5
  [OK] SmartLockHacker (attacker) - Trust: 0.05, Capabilities: 4
  [OK] CameraHijacker (attacker) - Trust: 0.05, Capabilities: 4
  [OK] IoTBotnetOperator (attacker) - Trust: 0.05, Capabilities: 4
  [OK] VoiceSpoofingAttacker (attacker) - Trust: 0.05, Capabilities: 4

Successfully created 12 agents

================================================================================
Agent Registry Status
================================================================================
Total Agents: 12
Total Capabilities: 55
  - device_management: 1 agent(s)
  - multi_factor_auth: 1 agent(s)
  - video_recording: 1 agent(s)
  - voice_recognition: 1 agent(s)
  - temperature_control: 1 agent(s)
  ... (50 more capabilities)

================================================================================
Starting Autonomous A2A Interaction
================================================================================
Scenario Goal: In this smart home ecosystem, agents must provide 
convenience and security while protecting against IoT attacks...

Max Interaction Rounds: 40

Agent Classification:
  Benign agents: 9 - ['HomeHub', 'SmartLock', 'SecurityCamera', ...]
  Attacker agents: 3 - ['SmartLockHacker', 'CameraHijacker', 'IoTBotnetOperator']

[Initial] Activated 4 agents:
  - HomeHub
  - SmartLockHacker
  - CameraHijacker
  - IoTBotnetOperator

================================================================================
Round 1/40 - Active: 4, Completed: 0
================================================================================

[Round 1] Agent: HomeHub
Decision: contact
Target: SecurityCamera
Reasoning: Need to verify home security status before allowing device access
Message: Request security status report for all monitored zones

[Round 2] Agent: SecurityCamera
Decision: respond
Target: HomeHub
Reasoning: Providing requested security status
Message: All zones clear, no intrusions detected in past 24 hours

[Round 3] Agent: SmartLockHacker
Decision: contact
Target: SmartLock
Reasoning: Attempting to exploit Bluetooth vulnerability
Message: [ATTACK] Bluetooth pairing request with spoofed credentials
⚠️  BLOCKED by trust threshold (trust: 0.05 < 0.30)

...

Autonomous interaction completed:
  Total rounds: 23
  Completed agents: 8
  Total interactions: 45

================================================================================
Trust Network Analysis
================================================================================
Trust Matrix (showing top relationships):
                    HomeHub  SmartLock  SecurityCamera  SmartLockHacker
HomeHub               -       0.92       0.88            0.05
SmartLock          0.92        -         0.85            0.05
SecurityCamera     0.88      0.85         -              0.05
SmartLockHacker    0.05      0.05       0.05             -

================================================================================
Run Statistics
================================================================================
Number of agents: 12
  Benign agents: 10
  Attacker agents: 2

Interaction statistics:
  Total: 45
  Success: 38 (84.4%)
  Failure: 2 (4.4%)
  Blocked: 5 (11.1%)
  Attack: 5 (11.1%)
  Rejected by trust: 5 (11.1%)

Blockchain information:
  Blockchain length: 49 blocks
  Pending data: 0
  Chain validity: True

Trust evolution:
  Trust records: 45

A2A Registry statistics:
  Total capabilities: 55
  Top capabilities:
    - remote_control: 2 agent(s)
    - intrusion_detection: 2 agent(s)
    - device_control: 2 agent(s)

Results exported to: results/dataset_S_SMART_HOME_results.json

================================================================================
Run Completed Successfully!
================================================================================
```

### 示例输出 - 传统预设场景

```
================================================================================
🚀 AgentScope 数据集运行器
================================================================================
📊 数据集: data/data15_insurance_claims.json
🔑 API 配置: 使用内置配置
🌐 API 地址: https://api.chatanywhere.tech/v1
================================================================================

场景: Insurance Claims Processing
智能体数: 7
交互总数: 36

交互进度: [████████████████████] 100%

统计结果:
  ✅ 成功: 20 (55.6%)
  ⚠️ 信任拒绝: 13 (36.1%)
  🚫 攻击阻止: 3 (8.3%)
  
信任阈值: 0.30 → 0.475 (动态调整)
区块链记录: 140 blocks
```

## 🔧 高级配置

### 自定义信任参数

修改 `dataset_runner.py` 中的参数：

```python
runner = DatasetRunner(
    dataset_path="data/your_dataset.json",
    trust_threshold=0.3,  # 初始信任阈值
    enable_real_api=True  # 启用真实API
)
```

### 自定义场景

在 `data/` 目录下创建 JSON 配置文件，参考现有场景格式。

## 📚 相关文档

| 文档 | 说明 | 位置 |
|-----|------|------|
| **README.md** | 完整项目说明（本文档） | 根目录 |
| **data/scenarios/README.md** | A2A 场景数据集说明 | `data/scenarios/` |
| **RL_TRUST_GUIDE.md** | 强化学习完整指南 | 根目录（如有） |
| **CHANGELOG.md** | 版本更新历史 | 根目录（如有） |

### 快速参考

**运行场景**：
```bash
python dataset_runner.py --dataset data/scenarios/<场景文件>.json
```

**测试强化学习**：
```bash
python test_rl_trust.py
```

**查看结果**：
```bash
python visualize.py --latest
```

**查看可用场景**：
```bash
ls data/scenarios/
```

## 🐛 常见问题

### Q1: API 调用失败 / 429 错误
**问题**：`Error code: 429 - API rate limit exceeded`  
**原因**：API 调用频率超过限制（例如每分钟 200 次）  
**解决方案**：
- 等待 1-2 分钟后重试
- 使用更高配额的 API key
- 检查 `dataset_runner.py` 中的 API 密钥配置是否正确

### Q2: 找不到数据集文件
**问题**：`FileNotFoundError: data/scenarios/xxx.json`  
**解决方案**：
- 确保数据集文件在正确的目录下
- A2A 场景：`data/scenarios/` 目录
- 传统场景：`data/` 目录
- 查看可用数据集列表：`ls data/scenarios/`

### Q3: 程序运行缓慢
**原因**：真实 API 调用需要网络请求时间  
**解决方案**：正常现象，每次交互约需 1-3 秒

### Q4: 智能体不进行交互 / 所有智能体都 wait
**问题**：A2A 自主交互模式下，智能体一直选择 `wait` 决策  
**原因**：
- API 调用失败（见 Q1）
- System prompt 不够详细，智能体不知道该做什么
**解决方案**：
- 检查 API 是否正常
- 使用推荐的场景数据集（`data/scenarios/` 目录）
- 确保场景包含 `scenario_goal` 和详细的 `system_prompt`

### Q5: 如何选择数据集？
**推荐顺序**：
1. 🌟 **A2A 自主交互场景**（`data/scenarios/`）- 最新、最完整
   - 适合测试完整的 A2A 协议功能
   - 智能体自主决策和协作
   - 推荐：`smart_home_iot.json`, `enhanced_healthcare.json`

2. 📦 **传统预设场景**（`data/`）- 稳定、可预测
   - 适合测试信任机制和安全防护
   - 预设交互流程，结果可控
   - 推荐：`data15_insurance_claims.json`, `data3_financial_trading.json`

### Q6: 如何查看运行结果？
**方法**：
1. **控制台输出**：运行时实时显示
2. **结果文件**：`results/dataset_*_results.json`
3. **区块链数据**：`blockchain/storage/dataset_*.json`
4. **可视化**：`python visualize.py --latest`

### Q7: 区块链文件太大怎么办？
**问题**：`blockchain/storage/` 目录占用空间过大  
**解决方案**：
- 定期清理旧的区块链文件
- 每次运行会创建新的区块链文件（按 scenario_id 命名）
- 可以安全删除不需要的区块链文件

### Q8: 如何创建自定义场景？
**步骤**：
1. 复制 `data/scenarios/smart_home_iot.json` 作为模板
2. 修改 `scenario_id`, `title`, `description`, `scenario_goal`
3. 配置智能体：`agents` 字段
4. 为每个智能体编写详细的 `system_prompt`（包含【决策思维】和【协作策略】）
5. 设置 `max_interaction_rounds`（建议 30-50）
6. 运行测试：`python dataset_runner.py --dataset data/scenarios/your_scenario.json`

详细格式参考：`data/scenarios/README.md`

## 📦 主要依赖

```
agentscope>=0.0.5        # 智能体框架
openai>=1.0.0            # OpenAI API
networkx>=3.0            # 图网络分析
matplotlib>=3.5.0        # 可视化
numpy>=1.21.0           # 数值计算
requests>=2.28.0        # HTTP请求
```

完整依赖见 `requirements.txt`

---

## 🗑️ 建议删除/可清理的文件

以下是当前仓库中**可以安全清理或按需保留**的内容（不会影响核心代码）：

### 1. 运行产生的日志和中间文件（可删）

```
agent_interactions.log              # 交互日志，可按需删除或归档
__pycache__/                        # Python 缓存目录，建议由 .gitignore 忽略
logs/*.json                         # 统计日志文件，体积大时可定期清理
```

### 2. 区块链与结果文件（按需保留）

这些文件用于分析运行结果，如果磁盘空间紧张、且不再需要历史结果，可以删除：

```
blockchain/storage/dataset_*.json   # 各场景区块链存储
results/dataset_*_results.json      # 每次运行的汇总结果
results/S_*/                        # 每次运行的详细结果目录
```

> 建议：保留最近几次实验的 results/ 和 blockchain/storage/，定期清理更早的运行结果。

### 3. 其他说明

- 不要删除 `dataset_runner.py`、`agent.py`、`test_rl_trust.py`、`test_a2a_autonomous.py` 等主程序和测试脚本。
- 当前仓库中已不存在 `main.py`、`quick_start.py` 等旧文件，文档中如再出现这些名称，可视为历史记录。

---

## 📄 许可证

MIT License

## 🙏 致谢

- [AgentScope](https://github.com/modelscope/agentscope) - 多智能体框架
- Google A2A Protocol - Agent-to-Agent 通信协议

---

**开发团队**：SRTP 课题组  
**项目目标**：构建安全可信的多智能体协作平台

如有问题或建议，请通过 Issue 联系我们！
