"""Read-only: count Boolean column values across ALL rows.

For each Boolean column in the SQLAlchemy models, scans ALL rows in SQLite
and counts by Python type: bool, int, NoneType.

Flags: any column with any int value (Boolean corruption).
Never prints actual data values - only type names and counts.
"""
import sys
sys.path.insert(0, 'C:/Users/Xaverine/Videos/TalentMatch/backend')
from app.models import Base as AppBase
from sqlalchemy import create_engine, MetaData, select
from collections import Counter

# --- 1. Build list of Boolean columns from the models ---
registered_tables = {t.name: t for t in AppBase.metadata.sorted_tables}

bool_model_cols = {}  # table_name -> [col_name, ...]

for table in AppBase.metadata.sorted_tables:
    model_table_name = table.name
    bool_cols = []
    for column in table.columns:
        col_type_upper = str(column.type).upper()
        if "BOOLEAN" in col_type_upper:
            bool_cols.append(column.name)
    if bool_cols:
        bool_model_cols[model_table_name] = bool_cols

# --- 2. Reflect the SQLite database ---
sqlite_engine = create_engine("sqlite:///C:/Users/Xaverine/Videos/TalentMatch/backend/talentmatch.db")
source_metadata = MetaData()
source_metadata.reflect(bind=sqlite_engine, only=sorted(registered_tables.keys()))

# --- 3. For each Boolean column, count all rows by Python type ---
print("=== Boolean Columns: Row count by Python type ===")
for table_name in sorted(registered_tables.keys()):
    if table_name not in source_metadata.tables:
        continue
    table = source_metadata.tables[table_name]
    model_bool_cols = bool_model_cols.get(table_name, [])
    if not model_bool_cols:
        continue
    for column in table.columns:
        col_name = column.name
        if col_name not in model_bool_cols:
            continue

        # Count all rows by Python type
        type_counter = Counter()
        try:
            with sqlite_engine.connect() as conn:
                stmt = select(table)
                result = conn.execute(stmt).mappings()
                for row in result:
                    val = row.get(col_name, None)
                    if val is None:
                        type_counter["NoneType"] += 1
                    else:
                        type_counter[type(val).__name__] += 1
        except Exception as e:
            print(f"  {table_name}.{col_name:25s} | ERROR: {str(e)[:30]}")
            continue

        # Check for corruption: any int value
        has_int = type_counter.get("int", 0) > 0
        has_bool = type_counter.get("bool", 0) > 0

        # Print: table.column  |  counts by type  |  corruption flag
        counts_str = ", ".join(f"{k}: {v}" for k, v in sorted(type_counter.items()))
        corruption = ""
        if has_int:
            corruption = " ** BOOLEAN-CORRUPTED **"

        print(f"{table_name}.{col_name:25s} | {counts_str:40s}{corruption}")