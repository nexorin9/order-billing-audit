"""
模拟数据生成器 - 医嘱计费时空矛盾检测器
生成模拟的 orders、charges、nursing_records 数据
包含正常数据和矛盾数据（T1-T5 各类型矛盾）
"""
import os
import random
from datetime import datetime, timedelta
from typing import List, Tuple

import pandas as pd
from faker import Faker

from models import (
    Order, Charge, NursingRecord,
    ORDER_STATUS_ACTIVE, ORDER_STATUS_CANCELLED,
    CHARGE_STATUS_NORMAL, NURSING_STATUS_EXECUTED,
    ORDER_COLUMNS, CHARGE_COLUMNS, NURSING_RECORD_COLUMNS
)

# 设置随机种子以便复现
random.seed(42)
faker = Faker('zh_CN')  # 使用中文 Faker

# ============== 配置常量 ==============

# 科室列表
DEPT_CODES = [
    "D001", "D002", "D003", "D004", "D005",
    "D006", "D007", "D008", "D009", "D010"
]
DEPT_NAMES = {
    "D001": "内科", "D002": "外科", "D003": "儿科", "D004": "妇产科", "D005": "骨科",
    "D006": "神经科", "D007": "心内科", "D008": "呼吸科", "D009": "消化科", "D010": "ICU"
}

# 医生列表（每个科室约10名医生）
DOCTOR_CODES = [f"DOC{D:03d}" for D in range(1, 101)]
DOCTOR_NAMES = {doc: faker.name() for doc in DOCTOR_CODES}

# 护士列表（每个科室约15名护士）
NURSE_CODES = [f"NUR{D:03d}" for D in range(1, 151)]
NURSE_NAMES = {nurse: faker.name() for nurse in NURSE_CODES}

# 操作员列表
OPERATOR_CODES = [f"OP{D:03d}" for D in range(1, 51)]

# 常见医嘱项目
ORDER_ITEMS = [
    ("I001", "血常规检查"),
    ("I002", "尿常规检查"),
    ("I003", "生化全套"),
    ("I004", "凝血功能检查"),
    ("I005", "心电图"),
    ("I006", "胸部X光片"),
    ("I007", "腹部B超"),
    ("I008", "CT检查"),
    ("I009", "MRI检查"),
    ("I010", "输液治疗"),
    ("I011", "肌肉注射"),
    ("I012", "雾化吸入"),
    ("I013", "换药服务"),
    ("I014", "留置针护理"),
    ("I015", "心电监护"),
    ("I016", "吸氧治疗"),
    ("I017", "血糖监测"),
    ("I018", "血压监测"),
    ("I019", "入院护理"),
    ("I020", "出院指导"),
]

# 计费项目（有些与医嘱一致，有些不一致）
CHARGE_ITEMS = ORDER_ITEMS + [
    ("C001", "材料费-留置针"),
    ("C002", "材料费-注射器"),
    ("C003", "材料费-输液器"),
    ("C004", "护理费-一级护理"),
    ("C005", "护理费-二级护理"),
    ("C006", "床位费-普通病房"),
    ("C007", "床位费-ICU"),
    ("C008", "检查费-图文报告"),
    ("C009", "治疗费-清创"),
    ("C010", "化验费-快速诊断"),
]


def generate_patients(n: int = 100) -> pd.DataFrame:
    """生成患者基本信息

    Args:
        n: 患者数量

    Returns:
        患者信息 DataFrame
    """
    patients = []
    for i in range(1, n + 1):
        patient_id = f"P{i:06d}"
        patients.append({
            "patient_id": patient_id,
            "name": faker.name(),
            "gender": random.choice(["男", "女"]),
            "age": random.randint(18, 85),
            "id_card": faker.ssn(),
            "phone": faker.phone_number(),
        })
    return pd.DataFrame(patients)


def generate_orders(
    n: int = 500,
    start_date: datetime = None,
    end_date: datetime = None
) -> Tuple[pd.DataFrame, dict]:
    """生成医嘱数据

    Args:
        n: 医嘱数量
        start_date: 开始日期
        end_date: 结束日期

    Returns:
        (医嘱 DataFrame, 取消医嘱的 order_no 集合)
    """
    if start_date is None:
        start_date = datetime.now() - timedelta(days=30)
    if end_date is None:
        end_date = datetime.now()

    orders = []
    cancelled_order_nos = set()

    for i in range(1, n + 1):
        patient_id = f"P{random.randint(1, 100):06d}"
        visit_id = f"V{patient_id[1:]}{random.randint(1, 5):02d}"
        order_no = f"O{i:08d}"
        item_code, item_name = random.choice(ORDER_ITEMS)

        # 医嘱时间在日期范围内随机
        order_time = start_date + timedelta(
            seconds=random.randint(0, int((end_date - start_date).total_seconds()))
        )

        dept_code = random.choice(DEPT_CODES)
        doctor_code = random.choice(DOCTOR_CODES)

        # 10% 的医嘱会被取消
        if random.random() < 0.10:
            status = ORDER_STATUS_CANCELLED
            cancelled_order_nos.add(order_no)
        else:
            status = ORDER_STATUS_ACTIVE

        orders.append({
            "patient_id": patient_id,
            "visit_id": visit_id,
            "order_no": order_no,
            "item_code": item_code,
            "item_name": item_name,
            "order_time": order_time,
            "dept_code": dept_code,
            "doctor_code": doctor_code,
            "status": status
        })

    return pd.DataFrame(orders), cancelled_order_nos


def generate_charges(
    n: int = 600,
    orders_df: pd.DataFrame = None,
    cancelled_order_nos: set = None,
    start_date: datetime = None,
    end_date: datetime = None,
    conflict_ratios: dict = None
) -> pd.DataFrame:
    """生成计费数据

    Args:
        n: 计费记录数量
        orders_df: 医嘱 DataFrame
        cancelled_order_nos: 已取消医嘱编号集合
        start_date: 开始日期
        end_date: 结束日期
        conflict_ratios: 各类矛盾比例 {"T1": 0.10, "T2": 0.10, "T3": 0.05, "T4": 0.08, "T5": 0.07}

    Returns:
        计费 DataFrame
    """
    if conflict_ratios is None:
        conflict_ratios = {"T1": 0.10, "T2": 0.10, "T3": 0.05, "T4": 0.08, "T5": 0.07}

    if start_date is None:
        start_date = datetime.now() - timedelta(days=30)
    if end_date is None:
        end_date = datetime.now()

    charges = []
    active_orders = orders_df[orders_df["status"] == ORDER_STATUS_ACTIVE]

    # 用于T4检测：记录近期计费用于生成重复计费
    recent_charges = []  # (patient_id, item_code, charge_time)

    for i in range(1, n + 1):
        # 决定是否生成矛盾数据
        conflict_type = None
        rand = random.random()
        cumulative = 0
        for ct, ratio in conflict_ratios.items():
            cumulative += ratio
            if rand < cumulative:
                conflict_type = ct
                break

        patient_id = f"P{random.randint(1, 100):06d}"
        visit_id = f"V{patient_id[1:]}{random.randint(1, 5):02d}"

        if conflict_type in ("T1", "T2", "T5") and len(active_orders) > 0:
            # T1/T2/T5：基于已有医嘱生成矛盾计费
            order_row = active_orders.sample(1).iloc[0]
            order_no = order_row["order_no"]
            order_time = order_row["order_time"]
            dept_code = order_row["dept_code"]

            if conflict_type == "T1":
                # T1: 计费时间 < 医嘱开立时间（提前计费）
                charge_time = order_time - timedelta(hours=random.randint(1, 48))
                item_code, item_name = order_row["item_code"], order_row["item_name"]
            elif conflict_type == "T2":
                # T2: 护理执行后计费，但这里模拟：计费时间 < 医嘱时间（类似T1但独立发生）
                charge_time = order_time - timedelta(hours=random.randint(1, 24))
                item_code, item_name = order_row["item_code"], order_row["item_name"]
            else:  # T5
                # T5: 计费项目与医嘱项目不一致
                charge_time = order_time + timedelta(hours=random.randint(1, 12))
                # 选择一个不一致的计费项目
                wrong_items = [c for c in CHARGE_ITEMS if c[0] != order_row["item_code"]]
                item_code, item_name = random.choice(wrong_items)

            charges.append({
                "patient_id": patient_id,
                "visit_id": visit_id,
                "order_no": order_no,
                "item_code": item_code,
                "item_name": item_name,
                "charge_time": charge_time,
                "dept_code": dept_code,
                "operator_code": random.choice(OPERATOR_CODES),
                "status": CHARGE_STATUS_NORMAL
            })

        elif conflict_type == "T3" and cancelled_order_nos:
            # T3: 医嘱取消后24h内仍有计费
            cancelled_orders = [o for o in orders_df.itertuples() if o.order_no in cancelled_order_nos]
            if cancelled_orders:
                order = random.choice(cancelled_orders)
                # 计费时间在取消后，但在24小时内
                charge_time = order.order_time + timedelta(hours=random.randint(1, 23))
                charges.append({
                    "patient_id": order.patient_id,
                    "visit_id": order.visit_id,
                    "order_no": order.order_no,
                    "item_code": order.item_code,
                    "item_name": order.item_name,
                    "charge_time": charge_time,
                    "dept_code": order.dept_code,
                    "operator_code": random.choice(OPERATOR_CODES),
                    "status": CHARGE_STATUS_NORMAL
                })

        elif conflict_type == "T4":
            # T4: 同一患者同一项目24h内重复计费
            patient_id = f"P{random.randint(1, 100):06d}"
            item_code, item_name = random.choice(ORDER_ITEMS)
            # 生成一个基础时间
            base_time = start_date + timedelta(
                seconds=random.randint(0, int((end_date - start_date - timedelta(hours=24)).total_seconds()))
            )
            # 第一次计费
            charges.append({
                "patient_id": patient_id,
                "visit_id": f"V{patient_id[1:]}{random.randint(1, 5):02d}",
                "order_no": f"O{random.randint(1, 500):08d}",
                "item_code": item_code,
                "item_name": item_name,
                "charge_time": base_time,
                "dept_code": random.choice(DEPT_CODES),
                "operator_code": random.choice(OPERATOR_CODES),
                "status": CHARGE_STATUS_NORMAL
            })
            # 24小时内第二次计费
            charges.append({
                "patient_id": patient_id,
                "visit_id": f"V{patient_id[1:]}{random.randint(1, 5):02d}",
                "order_no": f"O{random.randint(1, 500):08d}",
                "item_code": item_code,
                "item_name": item_name,
                "charge_time": base_time + timedelta(hours=random.randint(1, 23)),
                "dept_code": random.choice(DEPT_CODES),
                "operator_code": random.choice(OPERATOR_CODES),
                "status": CHARGE_STATUS_NORMAL
            })

        else:
            # 正常计费
            if len(active_orders) > 0:
                order_row = active_orders.sample(1).iloc[0]
                order_no = order_row["order_no"]
                order_time = order_row["order_time"]
                item_code, item_name = order_row["item_code"], order_row["item_name"]
                dept_code = order_row["dept_code"]
            else:
                order_no = f"O{random.randint(1, 500):08d}"
                order_time = start_date + timedelta(days=random.randint(0, 29))
                item_code, item_name = random.choice(ORDER_ITEMS)
                dept_code = random.choice(DEPT_CODES)

            charge_time = order_time + timedelta(hours=random.randint(1, 72))

            charges.append({
                "patient_id": patient_id,
                "visit_id": visit_id,
                "order_no": order_no,
                "item_code": item_code,
                "item_name": item_name,
                "charge_time": charge_time,
                "dept_code": dept_code,
                "operator_code": random.choice(OPERATOR_CODES),
                "status": CHARGE_STATUS_NORMAL
            })

    return pd.DataFrame(charges)


def generate_nursing_records(
    n: int = 400,
    orders_df: pd.DataFrame = None,
    start_date: datetime = None,
    end_date: datetime = None
) -> pd.DataFrame:
    """生成护理执行记录数据

    Args:
        n: 护理记录数量
        orders_df: 医嘱 DataFrame
        start_date: 开始日期
        end_date: 结束日期

    Returns:
        护理记录 DataFrame
    """
    if start_date is None:
        start_date = datetime.now() - timedelta(days=30)
    if end_date is None:
        end_date = datetime.now()

    nursing_records = []
    active_orders = orders_df[orders_df["status"] == ORDER_STATUS_ACTIVE]

    for i in range(1, n + 1):
        patient_id = f"P{random.randint(1, 100):06d}"
        visit_id = f"V{patient_id[1:]}{random.randint(1, 5):02d}"

        if len(active_orders) > 0:
            order_row = active_orders.sample(1).iloc[0]
            order_no = order_row["order_no"]
            item_code, item_name = order_row["item_code"], order_row["item_name"]
            dept_code = order_row["dept_code"]
            order_time = order_row["order_time"]
        else:
            order_no = f"O{random.randint(1, 500):08d}"
            item_code, item_name = random.choice(ORDER_ITEMS)
            dept_code = random.choice(DEPT_CODES)
            order_time = start_date + timedelta(days=random.randint(0, 29))

        # 护理执行时间在医嘱之后
        execute_time = order_time + timedelta(hours=random.randint(1, 48))

        nurse_code = random.choice(NURSE_CODES)

        nursing_records.append({
            "patient_id": patient_id,
            "visit_id": visit_id,
            "order_no": order_no,
            "item_code": item_code,
            "item_name": item_name,
            "execute_time": execute_time,
            "nurse_code": nurse_code,
            "dept_code": dept_code,
            "status": NURSING_STATUS_EXECUTED
        })

    return pd.DataFrame(nursing_records)


def save_to_csv(
    orders_df: pd.DataFrame,
    charges_df: pd.DataFrame,
    nursing_records_df: pd.DataFrame,
    patients_df: pd.DataFrame,
    output_dir: str = None
) -> dict:
    """将模拟数据写入 CSV 文件

    Args:
        orders_df: 医嘱 DataFrame
        charges_df: 计费 DataFrame
        nursing_records_df: 护理记录 DataFrame
        patients_df: 患者 DataFrame
        output_dir: 输出目录

    Returns:
        保存的文件路径字典
    """
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(__file__), "..", "data")

    os.makedirs(output_dir, exist_ok=True)

    file_paths = {}

    # 保存患者信息
    patients_file = os.path.join(output_dir, "patients.csv")
    patients_df.to_csv(patients_file, index=False, encoding="utf-8")
    file_paths["patients"] = patients_file

    # 保存医嘱
    orders_file = os.path.join(output_dir, "orders.csv")
    orders_df.to_csv(orders_file, index=False, encoding="utf-8")
    file_paths["orders"] = orders_file

    # 保存计费
    charges_file = os.path.join(output_dir, "charges.csv")
    charges_df.to_csv(charges_file, index=False, encoding="utf-8")
    file_paths["charges"] = charges_file

    # 保存护理记录
    nursing_records_file = os.path.join(output_dir, "nursing_records.csv")
    nursing_records_df.to_csv(nursing_records_file, index=False, encoding="utf-8")
    file_paths["nursing_records"] = nursing_records_file

    return file_paths


def generate_all_data(
    n_patients: int = 100,
    n_orders: int = 500,
    n_charges: int = 600,
    n_nursing_records: int = 400,
    output_dir: str = None,
    conflict_ratios: dict = None
) -> dict:
    """生成所有模拟数据

    Args:
        n_patients: 患者数量
        n_orders: 医嘱数量
        n_charges: 计费记录数量
        n_nursing_records: 护理记录数量
        output_dir: 输出目录
        conflict_ratios: 各类矛盾比例

    Returns:
        包含所有 DataFrame 和文件路径的字典
    """
    if conflict_ratios is None:
        conflict_ratios = {"T1": 0.10, "T2": 0.10, "T3": 0.05, "T4": 0.08, "T5": 0.07}

    print("正在生成患者信息...")
    patients_df = generate_patients(n_patients)

    print("正在生成医嘱数据...")
    start_date = datetime.now() - timedelta(days=30)
    end_date = datetime.now()
    orders_df, cancelled_order_nos = generate_orders(n_orders, start_date, end_date)

    print("正在生成计费数据（含矛盾记录）...")
    charges_df = generate_charges(
        n_charges, orders_df, cancelled_order_nos,
        start_date, end_date, conflict_ratios
    )

    print("正在生成护理执行记录...")
    nursing_records_df = generate_nursing_records(n_nursing_records, orders_df, start_date, end_date)

    print("正在保存数据到 CSV...")
    file_paths = save_to_csv(orders_df, charges_df, nursing_records_df, patients_df, output_dir)

    # 统计各类矛盾数量
    print("\n=== 数据生成完成 ===")
    print(f"患者数量: {len(patients_df)}")
    print(f"医嘱数量: {len(orders_df)} (已取消: {len(cancelled_order_nos)})")
    print(f"计费记录数量: {len(charges_df)}")
    print(f"护理记录数量: {len(nursing_records_df)}")

    return {
        "patients": patients_df,
        "orders": orders_df,
        "charges": charges_df,
        "nursing_records": nursing_records_df,
        "cancelled_order_nos": cancelled_order_nos,
        "file_paths": file_paths
    }


if __name__ == "__main__":
    # 直接运行时生成测试数据
    result = generate_all_data()
    print("\n生成的文件:")
    for name, path in result["file_paths"].items():
        print(f"  {name}: {path}")