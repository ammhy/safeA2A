# 日志系统说明

## 📁 日志文件结构

```
logs/
├── system_YYYY-MM-DD.log     # 系统主日志（所有级别）
├── errors_YYYY-MM-DD.log     # 错误日志（ERROR及以上级别）
└── .gitignore                # Git忽略规则
```

## 📊 日志分类

### 系统日志器
- **SYSTEM** - 系统级操作和状态
- **AGENT** - 智能体创建和交互
- **TRUST** - 信任计算和更新
- **BLOCKCHAIN** - 区块链操作
- **SECURITY** - 安全事件和攻击检测

## 🔄 日志轮转

- **系统日志**: 单文件最大10MB，保留5个备份
- **错误日志**: 单文件最大5MB，保留3个备份
- **按日期分割**: 每天创建新的日志文件

## 📝 日志格式

### 控制台输出（彩色）
```
[2025-11-06 15:57:15.255] [INFO    ] Loading scenarios...
```

### 文件输出（包含日志器名称）
```
[2025-11-06 15:57:15.255] [INFO    ] [SYSTEM] Loading scenarios...
```

## 🎨 颜色编码

- 🔵 **DEBUG** - 青色
- 🟢 **INFO** - 绿色  
- 🟡 **WARNING** - 黄色
- 🔴 **ERROR** - 红色
- 🟣 **CRITICAL** - 紫色

## 📋 使用示例

```python
from logging_config import system_logger, agent_logger

# 系统日志
system_logger.info("System initialized")

# 智能体日志
agent_logger.debug("Agent created: Buyer")
```

## 🛠️ 配置选项

在 `logging_config.py` 中可以调整：
- 日志级别
- 文件大小限制
- 备份数量
- 日志目录路径
