# PostgreSQL Bridge (Author: Leety)

一个高效、稳定且易用的 Python 工具，专门用于在两个 PostgreSQL 数据库之间进行数据迁移。它利用 PostgreSQL 原生的 `COPY` 命令，通过流式处理实现极速迁移，同时保持极低的内存占用。

## 🌟 核心特性

- **高性能**: 使用 `COPY ... TO STDOUT` 和 `COPY ... FROM STDIN` 流式复制，远快于传统的 `INSERT`。
- **低内存消耗**: 无论表数据量多大（千万级或亿级），程序仅占用极少量内存。
- **智能映射**: 
    - 自动探测源表和目标表的栏位。
    - 自动匹配同名字段，支持字段数量不一致的情况。
    - 支持跨 Schema (例如 `public.users` -> `backup.users`) 迁移。
    - 支持源表和目标表名不一致的情况。
- **交互式 UI**: 友好的命令行交互界面，带进度条显示。
- **安全保障**: 
    - 交互式隐藏密码输入。
    - 迁移前显示 SQL 预览和预计迁移行数。
    - 迁移前进行数据库连接测试。
- **完善的日志**: 
    - 自动创建 `logs/` 目录。
    - 按天滚动日志文件（Daily Rotation）。
    - 记录完整的迁移 SQL、行数、耗时及错误信息。

## 🛠️ 安装步骤

### 1. 克隆并进入目录
```bash
git clone <repository_url>
cd postgresql-bridge
```

### 2. 创建并激活虚拟环境
```bash
python3 -m venv venv
source venv/bin/activate  # Linux/macOS
# 或 venv\Scripts\activate  # Windows
```

### 3. 安装依赖
```bash
pip install -r requirements.txt
```

### 4. 配置环境
复制模板并填写你的数据库信息：
```bash
cp .env.example .env
```
在 `.env` 中填入你的数据库连接 URL (注意特殊字符需进行 URL 编码)。

## 🚀 使用方法

### 交互模式 (推荐)
通过对话引导完成所有配置：
```bash
python -m src.main interactive
```
+ 提示：如果 `.env` 已配置，程序会优先自动连接；若连接失败，会自动切换到手动输入模式。*

![alt text](./images/image.png)

+ Source Table Name 输入数据库源表: {schema}.{tablename}
+ Destination Table Name 目标数据表: {schema}.{tablename}
+ Optional WHERE filter: 采用SQL方式输入待导入的数据
+ 程序查询出数据后，需要确认输入`y`后才会执行导入

![alt text](./images/1b659dfb196ba1aa3913322b11731bd3.png)

### 参数模式 (适合脚本)
```bash
python -m src.main run --table public.my_table --filter "created_at > '2023-01-01'"
```

## 📂 项目结构
- `src/main.py`: 命令行入口及交互逻辑。
- `src/bridge.py`: 迁移引擎核心逻辑。
- `src/config.py`: 配置读取与管理。
- `src/logger.py`: 结构化日志配置。
- `logs/`: 自动生成的日志存放目录。

## 📝 注意事项
- 确保运行环境可以访问源库和目标库的相应端口。
- 目标表必须预先存在。
- 建议在迁移生产数据前，先使用 `--filter` 限制少量数据进行测试。
