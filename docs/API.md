# 医嘱计费时空矛盾检测器 - API 接口文档

## 概述

本系统提供 RESTful API 接口，用于医嘱计费时空矛盾的检测、查询、导出等功能。所有 API 均支持 CORS，默认返回 JSON 格式（除 `/ws/progress` 外）。

**基础 URL**: `http://localhost:5000/api/`

**通用响应格式**:
```json
{
  "success": true,
  "data": {...}
}
```

**错误响应格式**:
```json
{
  "success": false,
  "error": "错误描述"
}
```

---

## 页面路由

| 路由 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 首页 - 矛盾列表和检测入口 |
| `/report` | GET | 报告页面 - 汇总/科室/时段报告 |
| `/detail` | GET | 详情页面 - 矛盾记录详情 |
| `/compare` | GET | 对比页面 - 历史对比视图 |

---

## 检测相关 API

### POST /api/detect

触发数据检测。

**请求参数** (Query):

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| input_dir | string | 否 | 数据目录路径（默认使用项目默认目录） |
| reload_data | boolean | 否 | 是否重新加载数据（默认 true） |

**响应示例**:
```json
{
  "success": true,
  "message": "检测完成",
  "summary": {
    "T1": {"count": 13, "high": 8, "medium": 3, "low": 2},
    "T2": {"count": 14, "high": 6, "medium": 5, "low": 3},
    "T3": {"count": 1, "high": 1, "medium": 0, "low": 0},
    "T4": {"count": 1, "high": 1, "medium": 0, "low": 0},
    "T5": {"count": 5, "high": 2, "medium": 2, "low": 1},
    "total": 34
  },
  "data_info": {
    "orders_count": 100,
    "charges_count": 120,
    "nursing_records_count": 80,
    "date_range": {
      "start": "2026-03-01",
      "end": "2026-04-05"
    }
  }
}
```

---

### GET /api/progress

获取检测进度（轮询端点）。

**响应示例**:
```json
{
  "success": true,
  "stage": "complete",
  "progress": 100,
  "message": "检测完成",
  "error": null,
  "start_time": "2026-04-05T13:22:37.123456",
  "end_time": "2026-04-05T13:22:37.456789"
}
```

**stage 状态说明**:

| 状态值 | 说明 |
|--------|------|
| idle | 空闲状态 |
| loading | 正在加载数据 |
| detecting | 正在检测 |
| enriching | 正在整理结果 |
| complete | 检测完成 |
| error | 检测出错 |

---

### GET /api/info

获取检测器基本信息。

**响应示例**:
```json
{
  "success": true,
  "data_info": {
    "orders_count": 100,
    "charges_count": 120,
    "nursing_records_count": 80,
    "date_range": {
      "start": "2026-03-01",
      "end": "2026-04-05"
    }
  },
  "loaded": true
}
```

---

## 结果查询 API

### GET /api/results

获取矛盾检测结果（分页、过滤）。

**请求参数** (Query):

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| conflict_type | string | 否 | 矛盾类型过滤（T1/T2/T3/T4/T5） |
| severity | string | 否 | 可疑等级过滤（high/medium/low） |
| dept_code | string | 否 | 科室代码过滤 |
| order_no | string | 否 | 医嘱编号过滤（用于详情页） |
| page | int | 否 | 页码（默认 1） |
| page_size | int | 否 | 每页数量（默认 50） |
| start_date | string | 否 | 开始日期（YYYY-MM-DD） |
| end_date | string | 否 | 结束日期（YYYY-MM-DD） |

**响应示例**:
```json
{
  "success": true,
  "data": [
    {
      "conflict_type": "T1",
      "conflict_desc": "计费时间早于医嘱开立时间",
      "severity": "high",
      "order_no": "ORD20260405001",
      "patient_id": "P001",
      "visit_id": 1,
      "dept_code": "D001",
      "dept_name": "内科",
      "item_code": "ITEM001",
      "item_name": "血常规检查",
      "order_time": "2026-04-05 09:00:00",
      "charge_time": "2026-04-05 08:30:00",
      "execute_time": null,
      "shift": "白班",
      "is_weekend": false
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 50,
    "total": 34,
    "total_pages": 1
  }
}
```

---

### GET /api/summary

获取汇总统计数据。

**响应示例**:
```json
{
  "success": true,
  "summary": {
    "T1": {"count": 13, "high": 8, "medium": 3, "low": 2},
    "T2": {"count": 14, "high": 6, "medium": 5, "low": 3},
    "T3": {"count": 1, "high": 1, "medium": 0, "low": 0},
    "T4": {"count": 1, "high": 1, "medium": 0, "low": 0},
    "T5": {"count": 5, "high": 2, "medium": 2, "low": 1},
    "total": 34
  }
}
```

---

### GET /api/depts

获取科室列表及矛盾统计。

**响应示例**:
```json
{
  "success": true,
  "depts": [
    {"code": "D001", "name": "内科", "count": 15},
    {"code": "D002", "name": "外科", "count": 12},
    {"code": "D003", "name": "儿科", "count": 7}
  ]
}
```

---

## 数据质量 API

### GET /api/quality

获取数据质量报告。

**请求参数** (Query):

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| issue_type | string | 否 | 问题类型过滤 |
| severity | string | 否 | 严重等级过滤 |
| format | string | 否 | 返回格式（summary/report，默认 summary） |

**响应示例**:
```json
{
  "success": true,
  "summary": {
    "NULL_TIMESTAMP": 5,
    "CROSS_DAY_ORDER": 2,
    "MULTIPLE_VISITS": 3,
    "ORPHAN_CHARGE": 1,
    "TIME_INCONSISTENCY": 10,
    "total": 21
  },
  "issues": [
    {
      "issue_type": "NULL_TIMESTAMP",
      "severity": "high",
      "description": "空值时间戳",
      "count": 5,
      "examples": [...]
    }
  ]
}
```

---

## 导出 API

### GET /api/export

导出矛盾报告。

**请求参数** (Query):

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| format | string | 否 | 导出格式（csv/md/json，默认 csv） |
| type | string | 否 | 报告类型（ledger/summary/dept/time，默认 ledger） |
| conflict_type | string | 否 | 矛盾类型过滤 |
| severity | string | 否 | 可疑等级过滤 |
| dept_code | string | 否 | 科室过滤 |

**响应**: 返回文件下载

---

## 原始记录 API

### GET /api/related-records

获取矛盾相关的原始记录（医嘱、计费、护理执行）。

**请求参数** (Query):

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| order_no | string | **是** | 医嘱编号 |
| patient_id | string | 否 | 患者ID |
| visit_id | int | 否 | 住院次数 |
| item_code | string | 否 | 项目编码 |
| charge_time | string | 否 | 计费时间 |

**响应示例**:
```json
{
  "success": true,
  "order_record": {
    "patient_id": "P001",
    "visit_id": 1,
    "order_no": "ORD20260405001",
    "item_code": "ITEM001",
    "item_name": "血常规检查",
    "order_time": "2026-04-05 09:00:00",
    "dept_code": "D001",
    "doctor_code": "DOC001",
    "status": "active"
  },
  "charge_record": {
    "patient_id": "P001",
    "visit_id": 1,
    "order_no": "ORD20260405001",
    "item_code": "ITEM001",
    "item_name": "血常规检查",
    "charge_time": "2026-04-05 08:30:00",
    "dept_code": "D001",
    "operator_code": "OP001"
  },
  "nursing_records": [
    {
      "patient_id": "P001",
      "visit_id": 1,
      "order_no": "ORD20260405001",
      "item_code": "ITEM001",
      "item_name": "血常规检查",
      "execute_time": "2026-04-05 10:00:00",
      "nurse_code": "NUR001",
      "dept_code": "D001"
    }
  ]
}
```

---

## WebSocket 接口

### GET /ws/progress

WebSocket 进度推送端点（简化实现，实际使用轮询 `/api/progress`）。

**响应示例**:
```json
{
  "stage": "idle",
  "progress": 100,
  "message": "等待检测任务"
}
```

**注意**: 本系统采用简化 WebSocket 实现，实际项目中建议使用专业的 WebSocket 服务器（如 socket.io）结合 Redis pub/sub 实现实时推送。

---

## 历史对比 API

### GET /api/history

获取历史检测记录。

**请求参数** (Query):

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| limit | int | 否 | 返回记录数量限制（默认 10） |
| conflict_type | string | 否 | 按矛盾类型过滤 |
| dept_code | string | 否 | 按科室过滤 |
| since | string | 否 | 只返回指定时间之后的数据 |

**响应示例**:
```json
{
  "success": true,
  "runs": [
    {
      "id": 1,
      "created_at": "2026-04-05T13:22:37",
      "total_conflicts": 34,
      "T1_count": 13,
      "T2_count": 14,
      "T3_count": 1,
      "T4_count": 1,
      "T5_count": 5
    }
  ],
  "conflicts": [...]
}
```

---

### GET /api/compare

对比两次检测结果。

**请求参数** (Query):

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| run_id1 | int | **是** | 第一次检测记录的 ID |
| run_id2 | int | **是** | 第二次检测记录的 ID |

**响应示例**:
```json
{
  "success": true,
  "run1": {
    "id": 1,
    "created_at": "2026-04-05T13:22:37",
    "total_conflicts": 34
  },
  "run2": {
    "id": 2,
    "created_at": "2026-04-05T14:30:00",
    "total_conflicts": 30
  },
  "new_conflicts": [...],
  "resolved_conflicts": [...],
  "unchanged_conflicts": [...],
  "summary": {
    "new_count": 5,
    "resolved_count": 9,
    "unchanged_count": 25
  }
}
```

---

### GET /api/run/<int:run_id>

获取指定检测记录的详细信息。

**响应示例**:
```json
{
  "success": true,
  "run": {
    "id": 1,
    "created_at": "2026-04-05T13:22:37",
    "total_conflicts": 34,
    "T1_count": 13,
    "T2_count": 14,
    "T3_count": 1,
    "T4_count": 1,
    "T5_count": 5
  },
  "conflicts": [...]
}
```

---

### POST /api/save

保存当前检测结果到历史记录。

**响应示例**:
```json
{
  "success": true,
  "run_id": 3,
  "message": "保存成功"
}
```

---

## 错误码说明

| HTTP 状态码 | 错误码 | 说明 |
|-------------|--------|------|
| 400 | Bad Request | 请求参数错误或缺少必需参数 |
| 404 | Not Found | 请求的资源不存在 |
| 500 | Internal Server Error | 服务器内部错误 |

**常见错误消息**:

| 错误消息 | 说明 |
|----------|------|
| 缺少必需参数: order_no | 缺少必需参数 order_no |
| 缺少必需参数: run_id1 和 run_id2 | 对比功能缺少必需参数 |
| 没有可保存的检测结果 | 没有可保存的检测结果 |
| 不支持的格式: xxx | 不支持的导出格式 |
| 资源不存在 | 请求的资源不存在 |
| 服务器内部错误 | 服务器内部错误 |

---

## 矛盾类型说明

| 类型 | 描述 | 严重等级 |
|------|------|----------|
| T1 | 计费时间早于医嘱开立时间 | 高危 |
| T2 | 计费时间早于护理执行时间 | 高危 |
| T3 | 医嘱取消后24小时内仍有计费 | 高危 |
| T4 | 同一患者同一项目24小时内重复计费 | 中危 |
| T5 | 计费项目与医嘱项目不一致 | 中危 |

---

## 使用示例

### cURL 示例

```bash
# 触发检测
curl "http://localhost:5000/api/detect"

# 获取汇总统计
curl "http://localhost:5000/api/summary"

# 获取矛盾列表（分页）
curl "http://localhost:5000/api/results?page=1&page_size=100"

# 按科室过滤
curl "http://localhost:5000/api/results?dept_code=D001"

# 按矛盾类型过滤
curl "http://localhost:5000/api/results?conflict_type=T1"

# 导出为 CSV
curl "http://localhost:5000/api/export?format=csv" -o conflicts.csv

# 导出为 Markdown 报告
curl "http://localhost:5000/api/export?format=md&type=summary" -o summary.md

# 获取历史记录
curl "http://localhost:5000/api/history?limit=5"

# 对比两次检测
curl "http://localhost:5000/api/compare?run_id1=1&run_id2=2"
```

### JavaScript 示例

```javascript
// 获取汇总统计
async function getSummary() {
  const response = await fetch('/api/summary');
  const data = await response.json();
  console.log(data.summary);
}

// 触发检测并轮询进度
async function runDetection() {
  // 触发检测
  await fetch('/api/detect');

  // 轮询进度
  while (true) {
    const response = await fetch('/api/progress');
    const data = await response.json();

    if (data.stage === 'complete') {
      console.log('检测完成');
      break;
    } else if (data.stage === 'error') {
      console.error('检测失败:', data.error);
      break;
    }

    console.log(`进度: ${data.progress}% - ${data.message}`);
    await new Promise(r => setTimeout(r, 500));
  }
}

// 获取矛盾列表
async function getResults(page = 1, pageSize = 50) {
  const response = await fetch(`/api/results?page=${page}&page_size=${pageSize}`);
  const data = await response.json();
  return data.data;
}
```
