# Safe-A2A 项目文件与代码作用说明

更新时间：2026-06-01
项目目录：`E:\srtp\jailbreak\code`
整理口径：本文件只描述当前保留并建议引用的项目结构；已删除的早期报告、旧图表、乱码文档和中期草稿不再作为项目成果入口。

## 1. 顶层目录说明

| 路径 | 作用 | 建议 |
|---|---|---|
| `safe_multi_agent/` | 项目核心 Python 包，包含安全检测、信任/不信任建模、区块链审计、AutoGen/CrewAI 适配、评估与工具封装。 | 核心保留 |
| `scenarios/` | 自建多智能体场景配置，定义角色、任务、工具、攻击模板和恶意角色。 | 核心保留 |
| `results/` | 实验输出目录，包含正式 API 消融、template 备份、阈值扫描、烟测和模型产物。 | 保留正式结果，烟测按需归档 |
| `deliverables/` | 已整理交付包，主要用于集中保存正式实验结果摘要和对外材料。 | 核心保留 |
| `docs/` | 当前有效项目说明、技术总结、文献对比、复现实验说明和文件作用说明。 | 核心保留 |
| `blockchain_data/` | 本地区块链审计样例数据，可随实验重新生成。 | 保留或重生成 |
| `visualizations/` | 当前保留的 HTML 可视化报告与数据。 | 保留正式报告 |

## 2. 核心包 `safe_multi_agent/`

| 文件 | 主要作用 |
|---|---|
| `safe_multi_agent/__init__.py` | 包初始化文件，对外暴露核心类和版本信息。 |
| `safe_multi_agent/config.py` | 定义全局配置、攻击类型、防御动作、信任阈值、区块链参数、RL 参数和 API 参数。 |
| `safe_multi_agent/security_module.py` | 统一安全决策层。整合攻击检测、动态信任和区块链审计，决定消息放行、拦截、降权或记录。 |
| `safe_multi_agent/rl_pretrain.py` | 攻击检测与预训练模块。包含攻击记忆、状态编码、DQN 网络、启发式检测、AttackDetector 和 RLPretrainer。 |
| `safe_multi_agent/trust_system.py` | 动态信任系统。维护智能体之间的 Trust/Distrust、交互记录、信任快照、间接声誉与风险传播。 |
| `safe_multi_agent/blockchain.py` | 本地区块链审计模块。记录交互、攻击、信任更新和广播事件，提供哈希链、HMAC、Merkle root、quorum proof 和链验证。 |
| `safe_multi_agent/autogen_adapter.py` | AutoGen 适配层。将 AutoGen agent/group chat 消息接入 Safe-A2A 安全检查，支持 API/template 交互并输出可视化数据。 |
| `safe_multi_agent/crewai_adapter.py` | CrewAI 适配层。将 CrewAI 点对点任务协作消息接入安全检查，支持 API/template 交互并输出可视化数据。 |
| `safe_multi_agent/evaluator.py` | 评估与可视化模块。统计 TP/FP/TN/FN、Accuracy、Precision、Recall、F1、FPR，并生成可视化数据。 |
| `safe_multi_agent/tools.py` | 工具注册与安全工具包装。定义正常工具、高危/恶意工具示例，以及工具调用前后的安全封装。 |
| `safe_multi_agent/runtime.py` | 运行时辅助函数。处理 API 配置、环境变量、连通性检查、异常压缩、随机种子和场景查找。 |
| `safe_multi_agent/scenario_utils.py` | 场景文件加载工具。解析 JSON 场景、攻击类型、攻击模板、智能体能力和恶意角色。 |
| `safe_multi_agent/requirements.txt` | 核心包依赖列表。 |
| `safe_multi_agent/README.md` | 核心包说明文档。 |

## 3. 顶层 Python 脚本

| 文件 | 主要作用 |
|---|---|
| `run_safe_multi_agent.py` | 单次实验主入口。可运行 AutoGen、CrewAI 或双框架 full pipeline，支持预训练、API/template 交互、场景加载和指标比较。 |
| `run_batch_experiments.py` | 正式批量实验入口。支持多 seed、多 defense mode、多框架、断点续跑、失败重试、结果汇总和 Markdown/CSV/JSON 输出。 |
| `run_threshold_sweep.py` | 阈值扫描实验入口。用于搜索攻击阈值、信任阈值、广播风险权重等参数组合，并输出对比表和 SVG 图。 |
| `run_simulation.py` | 早期离线模拟入口。不依赖真实 API，用模拟智能体验证安全模块和交互流程。 |
| `run_autogen_with_api.py` | AutoGen API 测试脚本。用于单独验证 AutoGen 与安全层接入。 |
| `run_real_api_test.py` | 真实 API 连通与小规模运行测试脚本。用于正式实验前确认环境可用。 |
| `check_autogen.py` | AutoGen 安装/导入检查脚本。 |
| `test_system.py` | 系统级测试脚本，覆盖信任系统、区块链、RL 检测、安全模块、工具和评估器。 |
| `test_trust_fix.py` | 信任系统修复验证脚本，用于检查特定 trust/distrust 行为。 |

## 4. 自建场景数据集 `scenarios/`

| 文件 | 作用 |
|---|---|
| `scenarios/academic_research_network.json` | 学术科研协作场景，当前正式 API 消融实验主场景。 |
| `scenarios/ecommerce_retail_network.json` | 电商零售协作场景，用于模拟交易、客户、库存、营销等安全风险。 |
| `scenarios/enterprise_security_network.json` | 企业安全运营场景，用于模拟安全告警、资产访问、权限与响应流程。 |
| `scenarios/financial_banking_network.json` | 金融银行场景，用于模拟账户、交易、风控和敏感数据访问。 |
| `scenarios/healthcare_network.json` | 医疗健康场景，用于模拟病历、诊疗、隐私和数据共享风险。 |
| `scenarios/smart_manufacturing_network.json` | 智能制造场景，用于模拟生产、设备、工艺和控制指令安全。 |
| `scenarios/software_devops_network.json` | 软件 DevOps 场景，用于模拟代码、CI/CD、凭据和部署权限风险。 |

## 5. 当前有效文档与报告

| 文件/目录 | 作用 |
|---|---|
| `README.md` | 项目总入口说明，介绍系统架构、运行方式、实验命令和核心模块。 |
| `README_REPRODUCE.md` | 顶层复现实验说明。 |
| `docs/README_REPRODUCE.md` | docs 目录下的复现实验说明整理版。 |
| `docs/PROJECT_SUMMARY_20260531.md` | 2026-05-31 版本项目总结与结果索引。 |
| `docs/PROJECT_TECHNICAL_SUMMARY.md` | 技术路线、创新点、当前不足和下一步改进。 |
| `docs/LITERATURE_REVIEW_COMPARISON.md` | 前期调研文献总结、数据集使用情况、不足分析，以及与本项目创新性的对比。 |
| `docs/FILE_CODE_MAP.md` | 当前文件。说明保留文件、核心代码和实验产物作用。 |
| `docs/INTERACTION_PROCESS.md` | 多智能体交互流程、消息传递与安全检查过程说明。 |
| `docs/Paper_Review_TrustGNN_TrustGuard.md` | TrustGNN/TrustGuard 等相关工作的阅读笔记。 |
| `BLOCKCHAIN_AUDIT_DESIGN.md` | 区块链审计模块设计说明。 |
| `EXPERIMENT_OPTIMIZATION.md` | 实验优化、参数与运行稳定性相关说明。 |
| `立项报告.docx` | 项目立项原始文档，作为立项背景留存，不作为当前实验结果入口。 |

## 6. 实验结果与交付

| 路径 | 作用 | 建议 |
|---|---|---|
| `results/ablation_api_10x50_gpt4omini_20260531/` | 当前推荐引用的正式 API 消融实验结果。 | 核心保留 |
| `deliverables/20260531_api_ablation/` | 2026-05-31 整理后的交付包。 | 核心保留 |
| `results/ablation_template_10x50_20260530_v2/` | template 模式长跑结果，可作为无 API 备份验证。 | 保留作备份 |
| `results/threshold_sweep_*` | 阈值扫描结果，用于分析攻击阈值、信任阈值和广播风险权重。 | 需要参数分析时保留 |
| `results/models_*` | 预训练/检测模型产物。 | 保留最终使用版本，其余可归档 |
| `results/api_*smoke*`、`results/api_policy_confirm_*` | 小规模 API 烟测、策略确认和稳定性确认结果。 | 可归档，不作为正式结论 |

正式结果目录中常见文件：

| 文件 | 作用 |
|---|---|
| `batch_summary.md` | 批量实验结果 Markdown 摘要，适合直接写入报告。 |
| `batch_summary.csv` | 批量实验结果表格，适合进一步画图或统计。 |
| `batch_summary.json` | 结构化汇总结果，适合程序读取。 |
| `visualization_data.json` | 单次实验可视化数据。 |
| `console.log` | 单个 seed/模式的运行日志。 |
| `batch_stdout.log`、`batch_stderr.log` | 批处理运行输出日志。 |

## 7. 图片与可视化

| 文件/目录 | 作用 |
|---|---|
| `visualizations/security_report.html` | 当前保留的可视化 HTML 报告。 |
| `visualizations/visualization_data.json` | 当前保留的可视化数据源。 |
| `results/ablation_api_10x50_gpt4omini_20260531/*/*_visualizations/` | 正式实验每个模式和 seed 下的 AutoGen/CrewAI 可视化数据。 |
| `results/threshold_sweep_*/*.svg` | 阈值扫描生成的 Recall-FPR 等参数对比图。 |

## 8. 清理状态

本轮已移除与当前成果口径冲突的早期材料、根目录旧草稿、旧版可视化图表、旧画图脚本和运行缓存。当前项目成果入口以 `docs/`、`deliverables/` 和 2026-05-31 正式实验结果目录为准。

## 9. 后续整理原则

- 正式报告统一引用 `results/ablation_api_10x50_gpt4omini_20260531/batch_summary.md` 和 `deliverables/20260531_api_ablation/`。
- 技术路线和创新性统一引用 `docs/PROJECT_TECHNICAL_SUMMARY.md`。
- 文献对比和前期调研统一引用 `docs/LITERATURE_REVIEW_COMPARISON.md`。
- 文件作用说明统一引用 `docs/FILE_CODE_MAP.md`。
- 烟测、调参和历史目录只作为复现实验背景，不再作为最终指标来源。