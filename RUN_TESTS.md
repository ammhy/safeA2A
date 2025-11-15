# 🧪 测试运行指南

本文档说明如何运行项目中的各种测试。

## 📋 快速测试（推荐）

### 1. API连接测试（最快，30秒）
测试API配置是否正确：

```bash
python test_api_quick.py
```

**预期输出**：
- ✅ `[SUCCESS] API connection successful!`
- ✅ `[RESPONSE] Hello`

**如果失败**：
- 检查 `test_api_quick.py` 中的API配置
- 确认网络连接正常

---

### 2. 强化学习信任测试（推荐，5分钟）
测试强化学习信任调整功能：

```bash
python test_rl_trust.py
```

**测试内容**：
- ✅ 场景1：良性交互测试
- ✅ 场景2：攻击检测测试
- ✅ 场景3：混合交互测试
- ✅ 场景4：RL建议测试
- ✅ 场景5：RL vs 传统方法对比

**预期输出**：
```
================================================================================
  REINFORCEMENT LEARNING TRUST ADJUSTMENT TEST SUITE
================================================================================
[TEST] Scenario 1: Benign Interactions...
[SUCCESS] All benign interactions passed
...
================================================================================
  ALL TESTS COMPLETED SUCCESSFULLY!
================================================================================
```

---

## 🎯 完整功能测试

### 3. 快速开始示例（10分钟）
运行5个预设场景：

```bash
# 运行默认场景
python quick_start.py

# 运行场景1：基础交互
python quick_start.py 1

# 运行场景2：恶意攻击检测
python quick_start.py 2

# 运行场景3：多智能体协作
python quick_start.py 3

# 运行场景4：信任演化
python quick_start.py 4

# 运行场景5：自定义场景
python quick_start.py 5
```

---

### 4. 多场景批量运行（15分钟）
从配置文件加载并运行多个场景：

```bash
python multi_scenario_runner.py
```

**功能**：
- 列出所有可用场景
- 选择单个场景运行
- 批量运行所有场景
- 生成详细统计报告

---

### 5. 数据集运行器（20分钟）
运行完整的数据集测试：

```bash
# 运行默认数据集
python dataset_runner.py

# 运行指定数据集
python dataset_runner.py --dataset data/data15_insurance_claims.json
python dataset_runner.py --dataset data/data5_research_collaboration.json
python dataset_runner.py --dataset data/data3_financial_trading.json
```

---

## 🔧 主程序测试

### 6. 模拟运行（main.py）
运行多智能体模拟：

```bash
# 运行模拟（默认配置）
python main.py simulate

# 自定义配置
python main.py simulate --num-agents 10 --num-interactions 50 --malicious-ratio 0.2

# 运行强化学习训练
python main.py train

# 查看帮助
python main.py help
```

---

## 📊 测试文件说明

| 文件 | 用途 | 运行时间 | 推荐度 |
|------|------|----------|--------|
| `test_api_quick.py` | API连接测试 | 30秒 | ⭐⭐⭐⭐⭐ |
| `test_rl_trust.py` | RL信任功能测试 | 5分钟 | ⭐⭐⭐⭐⭐ |
| `quick_start.py` | 快速开始示例 | 10分钟 | ⭐⭐⭐⭐ |
| `multi_scenario_runner.py` | 多场景运行器 | 15分钟 | ⭐⭐⭐⭐ |
| `dataset_runner.py` | 数据集测试 | 20分钟 | ⭐⭐⭐ |
| `test_api.py` | 完整API测试 | 5分钟 | ⭐⭐⭐ |
| `test_a2a_autonomous.py` | A2A协议测试 | 10分钟 | ⭐⭐⭐ |
| `main.py` | 主程序模拟 | 10-30分钟 | ⭐⭐⭐ |

---

## 🚀 推荐测试顺序

### 第一次运行（验证环境）
```bash
# 1. 测试API连接
python test_api_quick.py

# 2. 测试RL功能
python test_rl_trust.py

# 3. 运行快速示例
python quick_start.py 1
```

### 完整功能测试
```bash
# 1. API测试
python test_api_quick.py

# 2. RL测试
python test_rl_trust.py

# 3. 快速开始（所有场景）
python quick_start.py 1
python quick_start.py 2
python quick_start.py 3
python quick_start.py 4
python quick_start.py 5

# 4. 数据集测试
python dataset_runner.py --dataset data/data15_insurance_claims.json
```

---

## ⚠️ 常见问题

### 1. API连接失败
**错误**：`401 Unauthorized` 或 `timeout`

**解决**：
- 检查 `test_api_quick.py` 中的API配置
- 确认API密钥有效
- 检查网络连接

### 2. 模块导入错误
**错误**：`ModuleNotFoundError`

**解决**：
```bash
# 确保在项目根目录运行
cd E:\srtp\jailbreak\AgentScope

# 安装依赖
pip install -r requirements.txt
```

### 3. 文件找不到
**错误**：`FileNotFoundError`

**解决**：
- 确保在项目根目录运行
- 检查数据文件是否存在：`data/` 目录

### 4. 运行速度慢
**说明**：
- 正常现象，真实API需要网络请求
- 每个测试可能需要几秒到几分钟
- 耐心等待，不要中断

---

## 📝 测试输出位置

- **日志文件**：`logs/` 目录
- **结果文件**：`results/` 目录
- **可视化图表**：`visualizations/` 目录
- **区块链数据**：`blockchain/storage/` 目录

---

## 🎯 快速命令参考

```bash
# 最快测试（30秒）
python test_api_quick.py

# 推荐测试（5分钟）
python test_rl_trust.py

# 快速开始（10分钟）
python quick_start.py 1

# 完整测试（20分钟）
python dataset_runner.py
```

---

**祝测试顺利！** 🎉

