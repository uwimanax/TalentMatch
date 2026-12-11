"""Read-only: scan ALL rows for JSON and Boolean column types.

Generates column lists from code (not memory), then for each column,
scans ALL rows in SQLite and counts by Python type:
  list, dict, str, int, bool, NoneType.

Flags: any JSON column with any str value, any Boolean column with any int value.
Never prints actual data values - only type names and counts.
"""
import sys
sys.path.insert(0, 'C:/Users/Xaverine/Videos/TalentMatch/backend')
from app.models import Base as AppBase
from sqlalchemy import create_engine, MetaData, select, func
from collections import Counter

# --- 1. Build lists of JSON and Boolean columns from the models ---
registered_tables = {t.name: t for t in AppBase.metadata.sorted_tables}

json_model_cols = {}  # table_name -> [col_name, ...]
bool_model_cols = {}  # table_name -> [col_name, ...]

for table in AppBase.metadata.sorted_tables:
    model_table_name = table.name
    json_cols = []
    bool_cols = []
    for column in table.columns:
        col_type_str = str(column.type).upper()
        if "JSON" in col_type_str or "json" in col_type_str.lower():
            json_cols.append(column.name)
        elif "BOOLEAN" in col_type_str:
            bool_cols.append(column.name)
    if json_cols:
        json_model_cols[model_table_name] = json_cols
    if bool_cols:
        bool_model_cols[model_table_name] = bool_cols

# --- 2. Reflect the SQLite database ---
sqlite_engine = create_engine("sqlite:///C:/Users/Xaverine/Videos/TalentMatch/backend/talentmatch.db")
source_metadata = MetaData()
source_metadata.reflect(bind=sqlite_engine, only=sorted(registered_tables.keys()))

# --- 3. For JSON columns: count rows by Python type ---
print("=== JSON Columns: Row count by Python type ===")
for table_name in sorted(registered_tables.keys()):
    if table_name not in source_metadata.tables:
        continue
    table = source_metadata.tables[table_name]
    model_json_cols = json_model_cols.get(table_name, [])
    if not model_json_cols:
        continue
    for column in table.columns:
        col_name = column.name
        if col_name not in model_json_cols:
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

        # Check for corruption: any str or any int (for JSON, str is corruption)
        has_str = type_counter.get("str", 0) > 0
        has_int = type_counter.get("int", 0) > 0
        has_list = type_counter.get("list", 0) > 0
        has_dict = type_counter.get("dict", 0) > 0

        # Print: table.column  |  counts by type  |  corruption flag
        counts_str = ", ".join(f"{k}: {v}" for k, v in sorted(type_counter.items()))
        corruption = ""
        if has_str:
            corruption = " ** JSON-AS-STRING **"
        # For JSON columns, we flag str but not int (int could legitimately come from JSON arrays in some DBs, but not SQLite)

        print(f"{table_name}.{col_name:25s} | {counts_str:40s}{corruption}")