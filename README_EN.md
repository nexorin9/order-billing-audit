# Order-Billing Temporal Contradiction Detector

Detects contradiction patterns between three timestamps in hospital HIS: order creation time, billing time, and nursing execution time, outputting a ledger-style suspicious items list.

## Project Background

In hospital information systems, timestamps for orders, billing, and nursing execution should follow a strict sequence. When the following situations occur, there may be billing errors or item substitution risks:

- **T1**: Billing time earlier than order creation time
- **T2**: Billing time earlier than nursing execution time
- **T3**: Billing still occurs within 24 hours after order cancellation
- **T4**: Duplicate billing for the same patient and item within 24 hours
- **T5**: Billing item code does not match order item code

This tool helps hospital IT and medical departments quickly scan data, locate suspicious records, and generate verification checklists.

## Features

- **Five Major Contradiction Detections**: Covers main scenarios for billing timestamp auditing
- **Ledger-Style Reports**: Outputs contradiction lists following Chinese ledger conventions
- **CLI Tool**: Fast command-line scanning for batch detection
- **Web Interface**: Visual browsing, filtering, and export
- **Historical Comparison**: Records detection results over time to track rectification progress
- **Simulated Data**: Includes data generator for testing and demos

## Tech Stack

- Python 3.10+
- pandas (data processing)
- Click (CLI)
- Flask (Web interface)
- SQLite (historical records)

## Installation

```bash
cd order-billing-audit
pip install -r requirements.txt
```

## Quick Start

### 1. Generate Simulated Data

```bash
python -m src.cli generate-data --output data/
```

### 2. Run Detection

```bash
python -m src.cli detect --input-dir data/
```

### 3. Generate Report

```bash
python -m src.cli report --output report.md --format md
```

### 4. Start Web Interface

```bash
python -m src.cli serve --port 5000
```

Then visit http://localhost:5000

## CLI Reference

### Main Commands

```bash
# Generate simulated data
python -m src.cli generate-data --output data/

# Run detection
python -m src.cli detect --input-dir data/

# Generate report
python -m src.cli report --output report.md --format md

# Start web service
python -m src.cli serve --port 5000

# View history
python -m src.cli history --list

# Data quality check
python -m src.cli quality --input-dir data/
```

### generate-data Command

```bash
python -m src.cli generate-data [OPTIONS]

Options:
  --output TEXT        Output directory path [required]
  --orders INTEGER     Number of orders to generate (default: 1000)
  --charges INTEGER    Number of billing records to generate (default: 5000)
  --nursing INTEGER    Number of nursing records to generate (default: 2000)
  --seed INTEGER       Random seed for reproducibility
  --verbose            Show verbose output
```

### detect Command

```bash
python -m src.cli detect [OPTIONS]

Options:
  --input-dir TEXT     Input data directory [required]
  --output-dir TEXT    Output directory (default: ./output)
  --dept-filter TEXT   Filter by department code (comma-separated)
  --type-filter TEXT   Filter by contradiction type (T1,T2,T3,T4,T5)
  --start-date TEXT    Start date (YYYY-MM-DD)
  --end-date TEXT      End date (YYYY-MM-DD)
  --verbose            Show verbose output
  --log-level TEXT     Log level (DEBUG/INFO/WARNING/ERROR)
```

### report Command

```bash
python -m src.cli report [OPTIONS]

Options:
  --input-dir TEXT     Detection results directory [required]
  --output TEXT        Output file path [required]
  --format TEXT        Output format: md/csv/json (default: md)
  --dept TEXT          Group by department
  --type TEXT          Group by contradiction type
  --verbose            Show verbose output
```

### history Command

```bash
python -m src.cli history [OPTIONS]

Options:
  --list               List all historical detection records
  --compare TEXT       Compare two detection results (format: id1,id2)
  --since TEXT          Show records within specified days
  --limit INTEGER       Number of records to show (default: 10)
```

### serve Command

```bash
python -m src.cli serve [OPTIONS]

Options:
  --host TEXT          Listen address (default: 127.0.0.1)
  --port INTEGER       Listen port (default: 5000)
  --debug              Enable debug mode
  --log-level TEXT     Log level
```

### quality Command

```bash
python -m src.cli quality [OPTIONS]

Options:
  --input-dir TEXT     Input data directory [required]
  --output TEXT        Output report path
  --format TEXT        Output format: md/json (default: md)
```

## Data Format

### orders (Orders Table)

| Field | Type | Description |
|------|------|------|
| patient_id | str | Patient ID |
| visit_id | str | Visit ID |
| order_no | str | Order Number |
| item_code | str | Item Code |
| item_name | str | Item Name |
| order_time | datetime | Order Creation Time |
| dept_code | str | Ordering Department |
| doctor_code | str | Ordering Doctor |
| status | str | Status (ACTIVE/CANCELLED) |

### charges (Billing Table)

| Field | Type | Description |
|------|------|------|
| patient_id | str | Patient ID |
| visit_id | str | Visit ID |
| order_no | str | Related Order Number |
| item_code | str | Billing Item Code |
| item_name | str | Billing Item Name |
| charge_time | datetime | Billing Time |
| dept_code | str | Billing Department |
| operator_code | str | Operator |

### nursing_records (Nursing Execution Records)

| Field | Type | Description |
|------|------|------|
| patient_id | str | Patient ID |
| visit_id | str | Visit ID |
| order_no | str | Related Order Number |
| item_code | str | Execution Item Code |
| item_name | str | Execution Item Name |
| execute_time | datetime | Execution Time |
| nurse_code | str | Nurse ID |
| dept_code | str | Execution Department |

## Contradiction Type Definitions

| Type | Description | Suspicion Level |
|------|------|----------|
| T1 | Billing time < Order creation time | High |
| T2 | Billing time < Nursing execution time | High |
| T3 | Billing within 24h after order cancellation | Medium |
| T4 | Duplicate billing for same patient/item within 24h | Medium |
| T5 | Billing item does not match order item | Low |

## API Documentation

After starting the web service, all APIs are prefixed with `/api/`.

### Detection

#### POST /api/detect

Trigger a contradiction detection.

**Request Body:**
```json
{
  "input_dir": "data/",
  "dept_filter": ["D001", "D002"],
  "type_filter": ["T1", "T2", "T3"]
}
```

**Response:**
```json
{
  "task_id": "abc123",
  "status": "started",
  "message": "Detection task started"
}
```

#### GET /api/progress?task_id=xxx

Query detection progress.

**Response:**
```json
{
  "task_id": "abc123",
  "status": "running",
  "progress": 65,
  "message": "Detecting rule T2..."
}
```

### Results

#### GET /api/results

Get detection results list (supports pagination and filtering).

**Query Parameters:**
| Parameter | Type | Description |
|------|------|------|
| page | int | Page number (default: 1) |
| page_size | int | Page size (default: 20) |
| dept | string | Department code |
| type | string | Contradiction type (T1-T5) |
| start_date | string | Start date (YYYY-MM-DD) |
| end_date | string | End date (YYYY-MM-DD) |
| min_severity | string | Minimum suspicion level (high/medium/low) |

**Response:**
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
      "description": "Billing time earlier than order creation time",
      "status": "new"
    }
  ]
}
```

#### GET /api/summary

Get detection results summary statistics.

**Response:**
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

Get all departments list.

**Response:**
```json
{
  "depts": [
    {"code": "D001", "name": "Internal Medicine"},
    {"code": "D002", "name": "Surgery"},
    {"code": "D003", "name": "Pediatrics"}
  ]
}
```

### Export

#### GET /api/export

Export detection report.

**Query Parameters:**
| Parameter | Type | Description |
|------|------|------|
| format | string | Export format: csv/md/json |
| dept | string | Filter by department |
| type | string | Filter by type |

**Response:** File download

### Data Quality

#### GET /api/quality

Get data quality report.

**Response:**
```json
{
  "total_issues": 23,
  "issues": [
    {
      "type": "NULL_TIMESTAMP",
      "table": "orders",
      "count": 5,
      "description": "Null timestamp exists in orders table"
    },
    {
      "type": "ORPHAN_CHARGE",
      "table": "charges",
      "count": 8,
      "description": "Billing records exist without related orders"
    }
  ]
}
```

### WebSocket Real-time Push

#### /ws/progress

Real-time push of detection progress.

**Message Format:**
```json
{
  "type": "progress",
  "task_id": "abc123",
  "progress": 75,
  "current_rule": "T3",
  "message": "Detecting..."
}
```

### Error Codes

| Error Code | Description |
|--------|------|
| 1001 | Data directory does not exist |
| 1002 | Data file format error |
| 1003 | Detection task already exists |
| 2001 | Parameter error |
| 2002 | Export format not supported |
| 3001 | Server internal error |

## FAQ

### Q1: How to determine the accuracy of this tool's detection?

This tool detects based on 5 predefined contradiction rules, and results are only used as a "suspicious list" for manual verification. Rule definitions:
- T1/T2: Timestamp logic contradictions (high confidence)
- T3: Sequence violations (requires business judgment)
- T4: Duplicate billing (requires excluding legitimate supplementary billing)
- T5: Item code inconsistency (requires confirming if mapping table is updated)

**Recommendation**: Export detection results and have IT and medical departments jointly verify each record.

### Q2: What data sources are supported?

Current version supports:
- CSV files (orders.csv, charges.csv, nursing_records.csv)
- SQLite database (historical record storage)

For HIS database integration, recommended approach:
1. Export CSV files through hospital IT department
2. Or write a data conversion script to convert HIS data to CSV format

### Q3: How to handle large datasets (100k+ records)?

Recommended to use CLI mode for large batch detection:
```bash
python -m src.cli detect --input-dir data/ --verbose
```

Performance optimizations:
- T4 rule uses hash indexing
- Time range queries optimized
- Supports batch processing

### Q4: How to customize contradiction detection rules?

Configure rule switches and thresholds in `config.yaml`:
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

### Q5: Web interface suddenly inaccessible?

Troubleshooting steps:
1. Confirm service is running (`ps aux | grep serve`)
2. Check if port is occupied: `lsof -i :5000`
3. Check log file `logs/app.log`
4. Restart service: `python -m src.cli serve --port 5000`

### Q6: How to choose export report format?

| Format | Use Case |
|------|----------|
| CSV | Import to Excel for further analysis |
| JSON | Further programmatic processing |
| Markdown | Direct viewing or printing |

### Q7: How to get historical comparison data?

Using CLI commands:
```bash
python -m src.cli history --list
python -m src.cli history --compare 1,2
```

Or use the "History Comparison" feature in the web interface.

### Q8: How is data privacy protected?

- All data is processed locally, no data uploaded
- Patient IDs, doctor IDs, etc. are automatically masked in logs
- Recommended to use within hospital intranet

## Use Cases

- Hospital IT department routine data quality inspection
- Medical department self-inspection before medical insurance settlement
- Data preparation before medical insurance spot check
- Department performance evaluation data verification

## Docker Deployment

### Quick Start

```bash
# Build and start containers
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Access Service

After startup, visit: http://localhost:5000

### Data Persistence

Docker deployment mounts the following directories to ensure data persistence:

| Host Directory | Container Directory | Description |
|-----------|-----------|------|
| `./data` | `/app/data` | CSV data files and SQLite database |
| `./logs` | `/app/logs` | Log files |
| `./output` | `/app/output` | Exported report files |

### Generate Simulated Data and Detect

```bash
# Enter container
docker-compose exec audit bash

# Generate simulated data
python -m src.cli generate-data --output data/

# Run detection
python -m src.cli detect --input-dir data/ --verbose

# Start web service (already running in background)
python -m src.cli serve --host 0.0.0.0 --port 5000
```

### Custom Configuration

1. Copy `config.yaml` to host machine
2. Edit `config.yaml` to customize detection rules and department configuration
3. Uncomment config file mount in `docker-compose.yml`

### Using Docker CLI

```bash
# Build image
docker build -t order-billing-audit .

# Run container
docker run -d \
  --name order-billing-audit \
  -p 5000:5000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/logs:/app/logs \
  order-billing-audit

# View logs
docker logs -f order-billing-audit

# Enter container
docker exec -it order-billing-audit bash

# Stop and remove
docker stop order-billing-audit && docker rm order-billing-audit
```

### Health Check

Container has built-in health check that automatically detects if service is running normally:

```bash
# Check container health status
docker inspect --format='{{.State.Health.Status}}' order-billing-audit
```

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
