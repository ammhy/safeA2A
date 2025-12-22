# Safe-A2A 系统文档概览 (Documentation Overview)

为了提供更清晰的项目视图，原有的综合文档已被拆分为以下两个专注于特定领域的文档：

## 1. [当前系统逻辑与架构深度解析 (README_Current_Logic_Analysis.md)](./README_Current_Logic_Analysis.md)

**必读人群**：想要理解系统目前“怎么跑起来的”的开发者。

**主要内容**：
*   **实验全流程**：从预训练到测试的详细步骤。
*   **核心架构**：`DualHeadDQN` 网络结构图解。
*   **关键机制**：
    *   特征工程 (Feature Engineering)
    *   信任管理 (Trust Management)
    *   奖励函数 (Reward Function)
*   **学习模式**：对比 Offline Pre-training 和 Online Testing 的区别。

---

## 2. [核心困惑、挑战与改进路线图 (README_Future_Improvements.md)](./README_Future_Improvements.md)

**必读人群**：想要了解系统“有什么问题”以及“未来怎么做”的研究者/架构师。

**主要内容**：
*   **七大核心困惑 (The 7 Major Challenges)**：
    *   攻击特征学习 (RAG vs NN)
    *   DQN 的智能瓶颈 (LLM-as-Agent)
    *   **信任死刑效应** (Trust Avalanche & Recovery)
    *   **在线奖励悖论** (Offline RL & Day-Inference/Night-Training)
    *   多轮攻击上下文丢失
    *   对抗性攻击脆弱性
*   **战略定位**：明确项目作为 **AgentScope 安全中间件** 的工程价值。

---

> 原 `Combined_README.md` 已重命名为 `Combined_README_Old.md` 备份。
