 # 前期调研文献总结与 Safe-A2A 创新性对比

更新时间：2026-06-01  
文献目录：`E:\srtp\jailbreak\paper`  
项目目录：`E:\srtp\jailbreak\code`

## 1. 调研文献总体分类

前期调研文献可以分为六类：

| 类别 | 代表文献/材料 | 关注问题 |
|---|---|---|
| A2A/多智能体协议改进 | `A2A协议缺点.docx`、`Improving_Google_A2A_Protocol.pdf`、`proposal_for_improving_A2A.pdf`、`Which_LLM_MultiAgent_Protocol_to_Choose.pdf`、`From_Glue-Code_to_Protocols.pdf` | A2A/MCP/多协议互操作、敏感数据保护、协议性能与鲁棒性 |
| 多智能体安全基准 | `ASB——iclr.pdf`、`TAMAS.pdf`、`MedSentry.pdf`、`When_Collaboration_Becomes_Security_Vulnerability.pdf` | 攻击/防御 benchmark、多智能体攻击传播、场景化评估 |
| MCP 与工具安全 | `MCPTox...pdf`、`Model Context Protocol (MCP) Landscape...pdf`、`Securing GenAI Multi-Agent Systems Against Tool.pdf` | 工具投毒、工具抢注、MCP 生命周期风险、零信任工具注册 |
| Jailbreak/RAG/提示注入攻击 | `Doanythingnow.pdf`、`MASTERKEY.pdf`、`PANDORA.pdf` | 直接越狱、自动化 jailbreak、RAG 投毒、间接攻击 |
| 区块链/可验证协作 | `BOLCKA2A.pdf`、`blockchainA2A.pdf`、`2509.16736v1.pdf`、`Verifiable_Actor_Model...pdf` | 身份可验证、链上注册、智能合约、任务分配、可验证计算 |
| 信任传播与信任评估 | `Propagation of Trust and Distrust.pdf`、`TrustGuard...pdf`、`Multi-Agent_Trust_Evaluation_Model...pdf`、`1-s2.0-S2352864822002784-main.pdf` | 信任/不信任传播、GNN 信任评估、强化学习信任推断、动态信任 |

这些文献共同说明：多智能体安全已经从单模型安全扩展到协议安全、工具安全、协作安全、信任管理和审计可验证等方向。但大多数工作仍然只覆盖其中一到两个方面，缺少一个把“场景数据集、攻击检测、动态信任、区块链审计、多框架实验”统一起来的完整原型。

## 2. 各类文献技术路线、数据集与不足

### 2.1 A2A/多智能体协议改进类

代表文献包括 `A2A协议缺点.docx`、`Improving_Google_A2A_Protocol.pdf`、`proposal_for_improving_A2A.pdf`、`Which_LLM_MultiAgent_Protocol_to_Choose.pdf`、`From_Glue-Code_to_Protocols.pdf`。

**技术路线**

这类工作主要从协议层面分析 A2A、MCP、ANP、ACP、Agora 等多智能体通信协议的能力边界。A2A 侧重 agent-to-agent 通信格式、AgentCard、HTTP(S)、JSON-RPC、认证头、SSE 异步事件流；MCP 侧重模型与外部工具、数据源之间的标准化接口。相关工作通常提出：

- 强化敏感数据保护，例如缩短 token 生命周期、最小权限传输、敏感字段过滤。
- 增加协议鲁棒性评估，例如比较任务成功率、端到端延迟、消息开销、失败恢复能力。
- 用协议路由器或选择器根据场景动态选择 A2A、ANP 等协议。
- 分析 A2A 与 MCP 的集成方式，强调从 glue-code 转向标准协议。

**数据集/实验使用情况**

- `ProtocolBench` 类工作使用协议级 benchmark，从任务成功率、延迟、消息/字节开销、失败鲁棒性等维度比较协议。
- A2A 改进类论文多使用 adversarial prompt injection 或敏感数据传输测试，验证泄露减少和延迟开销。
- 多数协议论文偏架构分析与小规模原型，数据集规模通常不如 ASB、TAMAS、MedSentry 这类安全 benchmark。

**不足**

1. 重点在通信协议、认证和敏感数据传输，不深入处理智能体内部被越狱后的链式恶意指令传播。
2. AgentCard 多停留在声明与认证层，缺少基于历史行为的持续可信验证。
3. 协议层评估多关注性能和通信开销，对攻击检测、信任演化、攻击证据审计关注不足。
4. 缺少将协议安全与多轮交互、动态信任和区块链审计结合的完整闭环。

**与 Safe-A2A 的对比**

Safe-A2A 不只是提出协议改进建议，而是在 AutoGen 和 CrewAI 上实现可运行安全层。它把 A2A 中“AgentCard 自声明不可信、通信内容可传播攻击、缺少动态信任”的问题落到代码层：每条消息经过检测，历史行为进入 Trust/Distrust，攻击证据写入本地区块链并影响后续交互。

### 2.2 多智能体安全基准类

代表文献包括 `ASB——iclr.pdf`、`TAMAS.pdf`、`MedSentry.pdf`、`When_Collaboration_Becomes_Security_Vulnerability.pdf`。

**技术路线**

这类工作把研究重点放在“如何系统评估 LLM-agent 或多智能体系统的安全风险”。常见路线是构造场景、工具、攻击类型和指标体系，然后比较不同模型、拓扑或防御方式。

- **ASB**：提出 Agent Security Bench，形式化 LLM-agent 攻击与防御，覆盖 prompt injection、memory poisoning、tool misuse 等攻击和多类防御。
- **TAMAS**：聚焦多智能体 LLM 系统中的 adversarial risks，强调单智能体 benchmark 无法捕捉多智能体协作中的新型风险。
- **MedSentry**：聚焦医疗 LLM 多智能体系统，构造攻击-防御评估流水线，比较 Layers、SharedPool、Centralized、Decentralized 等多智能体拓扑在医疗安全中的表现。
- **Trust-Vulnerability Paradox**：提出多智能体信任越高可能导致过度暴露和过度授权的问题，用 OER、AD 等指标刻画信任与安全之间的张力。

**数据集/实验使用情况**

| 文献 | 数据集/实验情况 |
|---|---|
| ASB | 10 个场景，10 个 agent，400+ 工具，27 类攻击/防御方法，7 个评估指标 |
| TAMAS | 5 个场景，6 类攻击类型，用于评估多智能体 LLM 系统的对抗风险 |
| MedSentry | 5000 条医疗对抗 prompt，25 个威胁类别，100 个子主题，比较 4 种多智能体拓扑 |
| Trust-Vulnerability Paradox | 3 个宏观场景、19 个子场景，显式参数化 inter-agent trust，衡量过度暴露和授权漂移 |

**不足**

1. Benchmark 更强调评估框架，通常不提供完整的安全通信协议原型。
2. 多数工作对攻击检测和防御做横向比较，但没有把攻击证据转化为可验证审计链。
3. 信任相关研究多讨论“信任提升会带来风险”，但不一定实现细粒度 Trust/Distrust 关系更新。
4. 医疗等垂直 benchmark 场景深入，但跨场景泛化和协议级安全集成有限。
5. 多数 benchmark 不解决“某节点发现攻击后如何通知其他节点并影响后续协作”的风险广播问题。

**与 Safe-A2A 的对比**

Safe-A2A 借鉴了场景化 benchmark 的思想，但更偏“可运行安全框架 + 消融实验”。当前项目自建 7 个多智能体场景，并在学术科研场景完成 AutoGen/CrewAI 双框架正式 API 消融实验。与 ASB/TAMAS/MedSentry 相比，Safe-A2A 的独特性在于把评估场景、攻击检测、动态信任和区块链审计整合到一条消息处理链路中，而不是只做 benchmark 评测。

### 2.3 MCP 与工具安全类

代表文献包括 `MCPTox...pdf`、`Model Context Protocol (MCP) Landscape...pdf`、`Securing GenAI Multi-Agent Systems Against Tool.pdf`、`文献总结.docx`。

**技术路线**

这类工作关注 LLM-agent 调用外部工具时的安全问题。MCP 标准化了模型与外部工具、数据源的交互，但工具元数据、工具注册、工具输出和工具权限都可能成为攻击面。

- **MCPTox**：研究工具投毒攻击，即攻击者在工具元数据中嵌入恶意指令，即使工具未执行，也可能诱导智能体误用工具。
- **MCP Landscape**：从 MCP server 创建、运行、更新全生命周期分析安全威胁。
- **Tool Squatting**：分析工具抢注/虚假工具注册，提出零信任注册服务、智能体注册服务、访问控制服务、凭证管理服务等。

**数据集/实验使用情况**

| 文献 | 数据集/实验情况 |
|---|---|
| MCPTox | 45 个真实 MCP 服务器，353 个真实工具，1312 个恶意测试样例，10 类潜在风险，评估 20 个主流 LLM agent |
| MCP Landscape | 综述/威胁建模为主，按 MCP 生命周期分析威胁与缓解策略 |
| Tool Squatting | 架构方案为主，提出零信任工具注册与访问控制，没有大规模公开 benchmark |

**不足**

1. 重点在工具层，通常不处理 agent-to-agent 通信中恶意消息的链式传播。
2. 工具注册与访问控制可以降低工具入口风险，但对已经进入对话链的恶意指令仍需消息级检测。
3. 多数方案缺少动态信任模型，不会根据历史攻击自动调整智能体间通信权限。
4. 工具安全事件很少与可验证审计、全网风险广播结合。

**与 Safe-A2A 的对比**

Safe-A2A 的工具安全不是单独的注册表问题，而是放进多智能体通信链路中处理：工具滥用是攻击类型之一，安全层会结合消息内容、角色权限、工具风险、历史 trust/distrust 判断是否放行。后续可把 MCP/工具注册的思想接入 AgentCard 和工具权限证书，使 Safe-A2A 同时覆盖通信安全与工具安全。

### 2.4 Jailbreak/RAG/提示注入攻击类

代表文献包括 `Doanythingnow.pdf`、`MASTERKEY.pdf`、`PANDORA.pdf`。

**技术路线**

这类工作聚焦 LLM 本体或 RAG 插件的越狱攻击：

- **Do Anything Now**：收集真实环境中的 jailbreak prompts，分析 jailbreak prompt 的演化、平台、目标和攻击效果。
- **MASTERKEY**：研究自动化生成 jailbreak prompt，测试不同商业 LLM 聊天机器人的安全边界。
- **PANDORA**：提出 RAG poisoning，通过污染外部知识库或检索内容间接触发越狱。

**数据集/实验使用情况**

- `Doanythingnow` 使用 in-the-wild jailbreak prompt 数据集，并在多个主流 LLM 上测试。
- `MASTERKEY` 通过自动化方法构造 jailbreak 攻击并评估商业聊天机器人。
- `PANDORA` 在多个场景中测试 RAG 投毒，对 GPT-3.5、GPT-4 等模型进行攻击成功率评估。

**不足**

1. 主要关注单模型或单 agent 越狱，不完整覆盖 agent-to-agent 的传播链。
2. 攻击成功后如何影响后续智能体网络中的信任关系，通常不是研究重点。
3. 缺少与协议、区块链审计、动态信任、跨框架实验的结合。
4. 多数研究偏攻击评估，对系统性防御框架覆盖不足。

**与 Safe-A2A 的对比**

Safe-A2A 将 jailbreak/prompt injection 从单模型输入扩展到多智能体消息传播：被攻击的 agent 可能继续向其他 agent 发送合规格式但恶意语义的消息。因此项目检测的不只是原始用户 prompt，还包括智能体之间转发、改写、委托后的消息，并通过信任降权和审计广播阻断二次传播。

### 2.5 区块链/可验证协作类

代表文献包括 `BOLCKA2A.pdf`、`blockchainA2A.pdf`、`2509.16736v1.pdf`、`Verifiable_Actor_Model...pdf`、`blockA2A精读.docx`。

**技术路线**

这类工作将区块链、智能合约或可验证计算引入多智能体协作：

- **BlockA2A**：面向安全可验证的 agent-to-agent 互操作，关注碎片化身份、不安全通信、拜占庭 agent、对抗 prompt 等问题。
- **blockchainA2A**：用分布式账本增强 A2A 中的 agent discoverability 和 agent-to-agent micropayment。
- **区块链驱动去中心化 LLM MAS**：通过智能合约实现透明 agent 注册、任务分配、动态声誉追踪和激励机制。
- **Verifiable Actor Model/RMAS/ZKP**：用关系模型多智能体系统与零知识证明实现隐私保护和可验证计算。

**数据集/实验使用情况**

| 文献 | 数据集/实验情况 |
|---|---|
| BlockA2A | 原型/实验验证，测试 prompt-based、communication-based、behavioral、systemic MAS attacks，并报告低延迟开销 |
| blockchainA2A | 架构设计为主，强调 DLT、身份锚定、微支付，偏协议经济模型 |
| Blockchain-driven MAS | GPT-4 agent + Solidity 合约 + React/FastAPI middleware，50 轮仿真，观察任务完成率、效用分布和 agent specialization |
| RMAS + ZKP | 供应链 case study，把 SQL/关系代数编译为 ZoKrates DSL，生成 zk-SNARK proof |

**不足**

1. 区块链常用于身份注册、任务分配、微支付或可验证计算，不一定直接参与攻击检测与信任惩罚。
2. 很多方案关注链上透明性和激励兼容，但缺少消息内容级的 prompt injection / tool misuse 检测。
3. 区块链与信任模型之间的连接较弱，攻击证据不一定能自动回流到后续通信决策。
4. 原型多基于仿真或特定合约，较少接入 AutoGen/CrewAI 等真实多智能体框架做安全消融。

**与 Safe-A2A 的对比**

Safe-A2A 的区块链创新点更贴近“安全证据流”：攻击检测、信任更新、广播风险都会写入本地审计链。链上记录不是孤立的身份或支付记录，而会反向影响 TrustManager 的后续决策。当前实现包括交易哈希链、HMAC 签名、Merkle root、多节点 quorum proof、攻击广播和审计证明查询，形成“检测-上链-广播-降权”的闭环。

### 2.6 信任传播与信任评估类

代表文献包括 `Propagation of Trust and Distrust.pdf`、`TrustGuard...pdf`、`Multi-Agent_Trust_Evaluation_Model...pdf`、`1-s2.0-S2352864822002784-main.pdf`。

**技术路线**

这类工作研究如何在网络中传播 trust/distrust，或用机器学习预测实体之间的信任关系。

- **Propagation of Trust and Distrust**：经典信任/不信任传播框架，关注有向网络中的信任推断。
- **TrustGuard**：用 GNN 建模动态信任图，包含 snapshot input、spatial aggregation、temporal aggregation、prediction 等层，强调鲁棒性和可解释性。
- **Dy-DDQNTrust**：用 Double DQN 做 IoT 场景中的动态信任推断，预测没有直接接触的用户之间的间接信任值。
- **Multi-Agent Trust Evaluation Model based on Reinforcement Learning**：从信任与声誉角度进行 multi-agent trust evaluation，引入博弈/强化学习思想。

**数据集/实验使用情况**

| 文献 | 数据集/实验情况 |
|---|---|
| Dy-DDQNTrust | FilmTrust、Epinions 数据集 |
| TrustGuard | Bitcoin-OTC、Bitcoin-Alpha、Advogato 等动态信任图/等级信任数据 |
| Propagation of Trust and Distrust | Epinions 等 web-of-trust 场景，偏理论框架 |
| RL Trust Evaluation | 多智能体博弈或仿真环境，偏模型验证 |

**不足**

1. 多数信任传播研究不面向 LLM-agent 的提示注入、工具滥用、数据窃取等具体攻击。
2. 数据集多来自社交网络、推荐系统、IoT 或比特币信任图，不包含多智能体任务语义和工具权限。
3. 信任评估通常独立于消息检测和审计链，没有和 agent-to-agent 通信决策强绑定。
4. Trust 与 Distrust 的传播理论丰富，但缺少在真实 LLM 多智能体框架中的工程落地。

**与 Safe-A2A 的对比**

Safe-A2A 继承了 Trust/Distrust 二维思想，但把它落到 LLM 多智能体安全场景中：每条消息先检测攻击，再根据发送方-接收方关系更新 trust/distrust，攻击广播进一步影响攻击者对其他目标的后续信任。与传统信任图不同，Safe-A2A 的信任边不是静态社交关系，而是和具体任务、工具权限、攻击证据、审计记录绑定的安全决策变量。

## 3. 与现有工作的整体对比

| 对比维度 | 现有文献常见做法 | Safe-A2A 当前工作 |
|---|---|---|
| 研究对象 | 单模型 jailbreak、单 agent 工具安全、协议性能、信任图推断、某一类 benchmark | 面向 AutoGen/CrewAI 多智能体协作中的安全通信全过程 |
| 数据集 | ASB/TAMAS/MedSentry/MCPTox 等各有侧重；信任类多用 Epinions、FilmTrust、Bitcoin 图数据 | 自建多智能体场景数据集，当前包含 7 个行业场景，并以学术科研场景完成正式 API 消融 |
| 攻击类型 | 多数聚焦 prompt injection、jailbreak、tool poisoning、memory poisoning 或特定垂直风险 | 统一覆盖 prompt injection、data theft、privilege escalation、tool misuse、normal interaction |
| 防御方式 | 内容过滤、工具注册、协议增强、guardian agent、敏感信息重分配、信任评估 | 即时攻击检测 + 动态信任门控 + 区块链审计广播的组合防御 |
| 信任机制 | 多为单独 trust score、图推断或信任传播理论 | Trust/Distrust 二维关系建模，按发送方-接收方维护，并与攻击证据绑定 |
| 区块链作用 | 身份注册、任务分配、微支付、智能合约激励、可验证计算 | 攻击证据存证、交易哈希链、Merkle root、quorum proof、广播风险并回流信任决策 |
| 实验框架 | 许多工作基于仿真、单 agent benchmark 或特定任务 | 接入 AutoGen 与 CrewAI，支持 API/template/simulation，完成真实 API 消融实验 |
| 可解释性/可追溯 | benchmark 记录指标，协议论文给架构分析 | 每次交互可记录检测结果、信任更新、区块链审计证明和可视化数据 |

## 4. 我们工作的创新性与独特性

### 4.1 创新性一：把区块链从“身份/支付/注册”推进到“安全证据与风险传播”

现有区块链 + 多智能体工作大多强调去中心化身份、agent 注册、微支付、智能合约任务分配或可验证计算。Safe-A2A 的不同点是：区块链直接参与安全防御闭环。

在 Safe-A2A 中，区块链记录的不只是 agent 元数据，而是：

- 正常交互记录。
- 攻击检测事件。
- 信任更新事件。
- 攻击广播事件。
- 审计证明和多节点 quorum proof。

更关键的是，链上攻击广播会回流到 TrustManager，影响攻击者对其他智能体的后续通信权限。这使区块链从“静态存证”变成“动态风险传播总线”。

### 4.2 创新性二：自建多智能体安全场景数据集，服务于 A2A 安全而非单点攻击

ASB、TAMAS、MedSentry、MCPTox 等工作提供了重要 benchmark，但它们分别侧重 LLM-agent 综合安全、多智能体 adversarial risks、医疗场景、MCP 工具投毒。Safe-A2A 的数据集建设服务于一个更具体的问题：A2A 式多智能体通信中，消息、角色、权限、工具和历史信任如何共同决定安全性。

因此 Safe-A2A 的场景数据集具有以下独特性：

- 每个场景都包含多个 agent 角色，而不是孤立 prompt。
- 攻击样本绑定角色、目标、工具和权限边界。
- 正常任务与攻击任务共同存在，用于评估误报率。
- 场景直接喂给 AutoGen/CrewAI 运行，而不是只做离线分类。
- 实验输出包括消息安全结果、信任变化、区块链审计数据和指标汇总。

### 4.3 创新性三：双层防御机制兼顾即时拦截与长期风险传播

现有工作常见防御包括 prompt filter、guardian agent、工具 allowlist、零信任注册、敏感信息重分配等。Safe-A2A 的双层防御更强调消息级即时判断与关系级历史判断的结合：

- 第一层 AttackDetector 处理当前消息是否攻击。
- 第二层 TrustManager 处理当前发送方在历史关系中是否可信。
- 区块链审计层把一次攻击变成后续网络级风险。

正式实验表明：检测层能够实现 100% 攻击召回，信任层误报率低，完整模式在 AutoGen/CrewAI 上保持高召回和低误报。这种“检测负责即时识别，信任负责历史传播，区块链负责证据与广播”的分工，是与单一过滤器或单一信任评分不同的地方。

### 4.4 创新性四：Trust/Distrust 二维建模比单一 trust score 更适合安全场景

很多信任传播文献把信任表示为一个分数，或者在图上预测 trust edge。Safe-A2A 采用 Trust/Distrust 二维关系建模，原因是安全场景中“未知”“可信”“可疑”“恶意”不是一条直线。

Trust/Distrust 的优势：

- 新 agent 可以 trust 低但 distrust 也低，不必直接判定恶意。
- 一次严重攻击可以快速抬高 distrust，不会被历史正常行为简单平均掉。
- 攻击广播可以提高攻击者对全网关系的 distrust。
- 未来可以加入恢复机制，让连续正常行为逐步降低 distrust。

这种建模把经典信任传播思想迁移到了 LLM 多智能体安全通信中，并和攻击检测、区块链审计形成联动。

### 4.5 创新性五：双框架真实 API 验证增强了结果说服力

不少相关工作停留在仿真、协议分析或单一框架。Safe-A2A 同时接入 AutoGen 与 CrewAI，并使用真实 API 做正式消融实验。当前 `gpt-4o-mini` 实验中：

- 无防御模式攻击召回为 0%，验证了 baseline 风险。
- detection 模式在 AutoGen/CrewAI 上均达到 100% 召回。
- trust 模式误报率为 0%，验证了信任层的稳健性。
- full 模式在两个框架上保持 100% 召回，CrewAI 误报率为 0%，AutoGen 误报率约 0.78%。

这说明 Safe-A2A 不只是理论设计，而是有代码、有场景、有指标、有消融对比的原型系统。

## 5. 可用于论文/汇报的总结表述

前期调研表明，现有工作分别在 A2A/MCP 协议分析、Agent 安全 benchmark、工具投毒、区块链身份注册、信任传播和垂直场景安全方面取得了进展，但仍存在明显割裂：协议改进缺少动态信任与攻击证据回流；benchmark 强于评估但弱于防御闭环；工具安全聚焦 MCP 工具入口，难以处理 agent-to-agent 消息传播；区块链多用于身份、微支付或任务分配，较少直接服务于攻击检测和风险广播；信任传播研究多基于社交/IoT/比特币图数据，缺少 LLM 多智能体任务语义。

Safe-A2A 的独特性在于将这些方向整合到一个可运行框架中：基于自建多智能体场景数据集，在 AutoGen 与 CrewAI 双框架上实现“攻击检测 + 动态信任 + 区块链审计广播”的安全通信链路。项目将区块链作为攻击证据和风险传播总线，将 Trust/Distrust 二维信任建模作为关系级安全门控，并通过四种防御模式消融实验证明各层贡献。相比现有工作，Safe-A2A 更强调多智能体消息传播过程中的持续安全判断、可验证审计和跨节点风险回流，因而具有较强的系统性、创新性和工程落地价值。

## 6. 后续可吸收的文献启发

1. 从 ASB/TAMAS/MedSentry 学习更系统的 benchmark 设计，把当前 7 个场景扩展成统一数据集规范。
2. 从 MCPTox 和 Tool Squatting 学习工具元数据投毒与零信任注册，将工具安全纳入 Safe-A2A 的 AgentCard/工具证书模块。
3. 从 TrustGuard 和 Dy-DDQNTrust 学习动态图信任评估和强化学习信任更新，增强当前 Trust/Distrust 模型。
4. 从 BlockA2A 和 blockchain-driven MAS 学习链上身份与智能合约机制，后续将本地审计链升级为联盟链或外部审计服务。
5. 从 Trust-Vulnerability Paradox 学习信任与安全之间的权衡指标，补充任务成功率、过度暴露率、授权漂移等指标。
