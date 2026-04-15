# 医嘱计费时空矛盾检测器

检测医院HIS中医嘱开立时间、计费时间、护理执行时间三个时间戳之间的矛盾模式，输出Ledger式可疑清单。

## 项目背景

在医院信息系统中，医嘱、计费和护理执行三个环节的时间戳本应有严格的先后顺序。当出现以下情况时，可能存在计费错误或窜换项目的风险：

- **T1**：计费时间早于医嘱开立时间
- **T2**：计费时间早于护理执行时间
- **T3**：医嘱取消后24小时内仍有计费
- **T4**：同一患者同一项目24小时内重复计费
- **T5**：计费项目与医嘱项目编码不一致

本工具帮助医院信息科和医务科快速扫描数据，定位可疑记录，生成核查清单。

## 功能特性

- **五大矛盾检测**：覆盖计费时间戳审计的主要场景
- **Ledger式报告**：输出符合中式台账习惯的矛盾清单
- **CLI工具**：命令行快速扫描，适合批量检测
- **Web界面**：可视化查看、筛选、导出
- **历史对比**：记录历次检测结果，追踪整改情况
- **模拟数据**：附带数据生成器，方便测试和演示

## 技术栈

- Python 3.10+
- pandas（数据处理）
- Click（CLI）
- Flask（Web界面）
- SQLite（历史记录）

## 安装

```bash
cd order-billing-audit
pip install -r requirements.txt
```

## 快速开始

### 1. 生成模拟数据

```bash
python -m src.cli generate-data --output data/
```

### 2. 运行检测

```bash
python -m src.cli detect --input-dir data/
```

### 3. 生成报告

```bash
python -m src.cli report --output report.md --format md
```

### 4. 启动Web界面

```bash
python -m src.cli serve --port 5000
```

然后访问 http://localhost:5000

## 命令行参考

### 主命令

```bash
# 生成模拟数据
python -m src.cli generate-data --output data/

# 运行检测
python -m src.cli detect --input-dir data/

# 生成报告
python -m src.cli report --output report.md --format md

# 启动Web服务
python -m src.cli serve --port 5000

# 查看历史记录
python -m src.cli history --list

# 数据质量检查
python -m src.cli quality --input-dir data/
```

### generate-data 命令

```bash
python -m src.cli generate-data [OPTIONS]

选项:
  --output TEXT        输出目录路径 [必需]
  --orders INTEGER     生成的医嘱数量 (默认: 1000)
  --charges INTEGER    生成的计费记录数量 (默认: 5000)
  --nursing INTEGER    生成的护理记录数量 (默认: 2000)
  --seed INTEGER       随机种子，用于复现结果
  --verbose            显示详细输出
```

### detect 命令

```bash
python -m src.cli detect [OPTIONS]

选项:
  --input-dir TEXT     输入数据目录 [必需]
  --output-dir TEXT    输出目录 (默认: ./output)
  --dept-filter TEXT   按科室代码过滤 (逗号分隔)
  --type-filter TEXT   按矛盾类型过滤 (T1,T2,T3,T4,T5)
  --start-date TEXT    开始日期 (YYYY-MM-DD)
  --end-date TEXT      结束日期 (YYYY-MM-DD)
  --verbose            显示详细输出
  --log-level TEXT     日志级别 (DEBUG/INFO/WARNING/ERROR)
```

### report 命令

```bash
python -m src.cli report [OPTIONS]

选项:
  --input-dir TEXT     检测结果目录 [必需]
  --output TEXT        输出文件路径 [必需]
  --format TEXT        输出格式: md/csv/json (默认: md)
  --dept TEXT          按科室分组
  --type TEXT          按矛盾类型分组
  --verbose            显示详细输出
```

### history 命令

```bash
python -m src.cli history [OPTIONS]

选项:
  --list               列出所有历史检测记录
  --compare TEXT       比较两次检测结果 (格式: id1,id2)
  --since TEXT         显示指定天数内的记录
  --limit INTEGER      显示记录数量 (默认: 10)
```

### serve 命令

```bash
python -m src.cli serve [OPTIONS]

选项:
  --host TEXT          监听地址 (默认: 127.0.0.1)
  --port INTEGER       监听端口 (默认: 5000)
  --debug              启用调试模式
  --log-level TEXT     日志级别
```

### quality 命令

```bash
python -m src.cli quality [OPTIONS]

选项:
  --input-dir TEXT     输入数据目录 [必需]
  --output TEXT        输出报告路径
  --format TEXT        输出格式: md/json (默认: md)
```

## 数据格式

### orders（医嘱表）

| 字段 | 类型 | 说明 |
|------|------|------|
| patient_id | str | 患者ID |
| visit_id | str | 住院次数 |
| order_no | str | 医嘱编号 |
| item_code | str | 项目编码 |
| item_name | str | 项目名称 |
| order_time | datetime | 医嘱开立时间 |
| dept_code | str | 开立科室 |
| doctor_code | str | 开立医生 |
| status | str | 状态（ACTIVE/CANCELLED） |

### charges（计费表）

| 字段 | 类型 | 说明 |
|------|------|------|
| patient_id | str | 患者ID |
| visit_id | str | 住院次数 |
| order_no | str | 关联医嘱编号 |
| item_code | str | 计费项目编码 |
| item_name | str | 计费项目名称 |
| charge_time | datetime | 计费时间 |
| dept_code | str | 计费科室 |
| operator_code | str | 操作员 |

### nursing_records（护理执行记录）

| 字段 | 类型 | 说明 |
|------|------|------|
| patient_id | str | 患者ID |
| visit_id | str | 住院次数 |
| order_no | str | 关联医嘱编号 |
| item_code | str | 执行项目编码 |
| item_name | str | 执行项目名称 |
| execute_time | datetime | 执行时间 |
| nurse_code | str | 护士编号 |
| dept_code | str | 执行科室 |

## 矛盾类型说明

| 类型 | 描述 | 可疑等级 |
|------|------|----------|
| T1 | 计费时间 < 医嘱开立时间 | 高 |
| T2 | 计费时间 < 护理执行时间 | 高 |
| T3 | 医嘱取消后24h内仍有计费 | 中 |
| T4 | 同一患者同一项目24h内重复计费 | 中 |
| T5 | 计费项目与医嘱项目不一致 | 低 |

## API 接口文档

Web 服务启动后，所有 API 均以 `/api/` 为前缀。

### 检测相关

#### POST /api/detect

触发一次矛盾检测。

**请求体：**
```json
{
  "input_dir": "data/",
  "dept_filter": ["D001", "D002"],
  "type_filter": ["T1", "T2", "T3"]
}
```

**响应：**
```json
{
  "task_id": "abc123",
  "status": "started",
  "message": "检测任务已启动"
}
```

#### GET /api/progress?task_id=xxx

查询检测进度。

**响应：**
```json
{
  "task_id": "abc123",
  "status": "running",
  "progress": 65,
  "message": "正在检测 T2 规则..."
}
```

### 结果相关

#### GET /api/results

获取检测结果列表（支持分页和过滤）。

**查询参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| page | int | 页码 (默认: 1) |
| page_size | int | 每页数量 (默认: 20) |
| dept | string | 科室代码 |
| type | string | 矛盾类型 (T1-T5) |
| start_date | string | 开始日期 (YYYY-MM-DD) |
| end_date | string | 结束日期 (YYYY-MM-DD) |
| min_severity | string | 最低可疑等级 (high/medium/low) |

**响应：**
```json
{
  "total": 156,
  "page": 1,
  "page_size": 20,
  "results": [
    {
      "id": "R001",
      "type": "T1",
      "patient_id": "P10001",
      "visit_id": "V001",
      "order_no": "O12345",
      "dept_code": "D001",
      "doctor_code": "DOC001",
      "order_time": "2024-01-15T08:30:00",
      "charge_time": "2024-01-15T08:00:00",
      "severity": "high",
      "description": "计费时间早于医嘱开立时间",
      "status": "new"
    }
  ]
}
```

#### GET /api/summary

获取检测结果汇总统计。

**响应：**
```json
{
  "total_anomalies": 156,
  "by_type": {
    "T1": 45,
    "T2": 38,
    "T3": 22,
    "T4": 35,
    "T5": 16
  },
  "by_severity": {
    "high": 83,
    "medium": 57,
    "low": 16
  },
  "by_dept": {
    "D001": 42,
    "D002": 38
  },
  "detection_time": "2024-01-20T10:30:00"
}
```

#### GET /api/depts

获取所有科室列表。

**响应：**
```json
{
  "depts": [
    {"code": "D001", "name": "内科"},
    {"code": "D002", "name": "外科"},
    {"code": "D003", "name": "儿科"}
  ]
}
```

### 导出相关

#### GET /api/export

导出检测报告。

**查询参数：**
| 参数 | 类型 | 说明 |
|------|------|------|
| format | string | 导出格式: csv/md/json |
| dept | string | 按科室过滤 |
| type | string | 按类型过滤 |

**响应：** 文件下载

### 数据质量

#### GET /api/quality

获取数据质量报告。

**响应：**
```json
{
  "total_issues": 23,
  "issues": [
    {
      "type": "NULL_TIMESTAMP",
      "table": "orders",
      "count": 5,
      "description": "医嘱表中存在空值时间戳"
    },
    {
      "type": "ORPHAN_CHARGE",
      "table": "charges",
      "count": 8,
      "description": "存在无关联医嘱的计费记录"
    }
  ]
}
```

### WebSocket 实时推送

#### /ws/progress

实时推送检测进度。

**消息格式：**
```json
{
  "type": "progress",
  "task_id": "abc123",
  "progress": 75,
  "current_rule": "T3",
  "message": "正在检测..."
}
```

### 错误码

| 错误码 | 说明 |
|--------|------|
| 1001 | 数据目录不存在 |
| 1002 | 数据文件格式错误 |
| 1003 | 检测任务已存在 |
| 2001 | 参数错误 |
| 2002 | 导出格式不支持 |
| 3001 | 服务器内部错误 |

## 常见问题解答

### Q1: 如何确定本工具检测的准确性？

本工具基于预定义的5种矛盾规则进行检测，结果仅作为"可疑清单"供人工核查。规则定义如下：
- T1/T2：时间戳逻辑矛盾（高可信度）
- T3：时序违反（需结合业务判断）
- T4：重复计费（需排除合理补计费）
- T5：项目编码不一致（需确认对照表是否更新）

**建议**：将检测结果导出后，由信息科和医务科联合逐条核实。

### Q2: 支持哪些数据源的接入？

当前版本支持：
- CSV 文件（orders.csv、charges.csv、nursing_records.csv）
- SQLite 数据库（历史记录存储）

如需对接 HIS 数据库，建议：
1. 通过医院信息科导出 CSV 文件
2. 或编写数据转换脚本，将 HIS 数据转换为 CSV 格式

### Q3: 如何处理大量数据（10万+记录）？

建议使用 CLI 模式进行大批量检测：
```bash
python -m src.cli detect --input-dir data/ --verbose
```

性能优化措施：
- T4 规则使用哈希索引
- 时间范围查询已优化
- 支持分批处理

### Q4: 如何自定义矛盾检测规则？

可在 `config.yaml` 中配置各规则的开关和阈值：
```yaml
rules:
  T1:
    enabled: true
    severity: high
  T2:
    enabled: true
    severity: high
  T3:
    enabled: true
    window_hours: 24
  T4:
    enabled: true
    window_hours: 24
  T5:
    enabled: true
```

### Q5: Web界面突然无法访问？

检查步骤：
1. 确认服务是否仍在运行（`ps aux | grep serve`）
2. 检查端口是否被占用：`lsof -i :5000`
3. 查看日志文件 `logs/app.log`
4. 重启服务：`python -m src.cli serve --port 5000`

### Q6: 导出的报告格式如何选择？

| 格式 | 适用场景 |
|------|----------|
| CSV | 导入 Excel 进一步分析 |
| JSON | 程序进一步处理 |
| Markdown | 直接查阅或打印 |

### Q7: 如何获取历史对比数据？

使用 CLI 命令：
```bash
python -m src.cli history --list
python -m src.cli history --compare 1,2
```

或使用 Web 界面的"历史对比"功能。

### Q8: 数据隐私如何保障？

- 所有数据均在本地处理，不上传任何数据
- 日志中已自动脱敏（患者ID、医生ID等）
- 建议在医院内网环境下使用

## 适用场景

- 医院信息科日常数据质量巡检
- 医务科医保结算前自查
- 医保飞行检查前数据准备
- 科室绩效考核数据核实

## Docker 部署

### 快速启动

```bash
# 构建并启动容器
docker-compose up -d

# 查看日志
docker-compose logs -f

# 停止服务
docker-compose down
```

### 访问服务

启动后访问：http://localhost:5000

### 数据持久化

Docker 部署时会挂载以下目录，确保数据持久化：

| 宿主机目录 | 容器内目录 | 说明 |
|-----------|-----------|------|
| `./data` | `/app/data` | CSV 数据文件和 SQLite 数据库 |
| `./logs` | `/app/logs` | 日志文件 |
| `./output` | `/app/output` | 导出的报告文件 |

### 生成模拟数据并检测

```bash
# 进入容器
docker-compose exec audit bash

# 生成模拟数据
python -m src.cli generate-data --output data/

# 运行检测
python -m src.cli detect --input-dir data/ --verbose

# 启动 Web 服务（后台已运行）
python -m src.cli serve --host 0.0.0.0 --port 5000
```

### 自定义配置

1. 复制 `config.yaml` 到宿主机
2. 编辑 `config.yaml` 自定义检测规则和科室配置
3. 在 `docker-compose.yml` 中取消注释配置文件挂载

### 使用 Docker CLI

```bash
# 构建镜像
docker build -t order-billing-audit .

# 运行容器
docker run -d \
  --name order-billing-audit \
  -p 5000:5000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/logs:/app/logs \
  order-billing-audit

# 查看日志
docker logs -f order-billing-audit

# 进入容器
docker exec -it order-billing-audit bash

# 停止并删除
docker stop order-billing-audit && docker rm order-billing-audit
```

### 健康检查

容器内置健康检查，自动检测服务是否正常运行：

```bash
# 检查容器健康状态
docker inspect --format='{{.State.Health.Status}}' order-billing-audit
```

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
