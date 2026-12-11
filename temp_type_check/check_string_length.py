"""Read-only: String column max length vs model definition.

For each String(n) column in the SQLAlchemy models,
prints the maximum data length found in SQLite versus n.
Flags any column where max length exceeds n.

Prints: table.column  |  max_data_length  |  model_size  |  flag
Never prints actual data values.
"""
import sys
sys.path.insert(0, 'C:/Users/Xaverine/Videos/TalentMatch/backend')
from app.models import Base as AppBase
from sqlalchemy import create_engine, MetaData, func
from collections import Counter

# --- 1. Build String(n) column list from the models ---
string_cols = []  # (table_name, column_name, model_size)

for table in AppBase.metadata.sorted_tables:
    for column in table.columns:
        # Get the declared size from the model
        if hasattr(column.type, 'length') and column.type.length:
            string_cols.append((table.name, column.name, column.type.length))
        elif "String" in str(column.type):
            # No explicit size - still a String column
            string_cols.append((table.name, column.name, "UNLIMITED"))

# --- 2. Reflect SQLite ---
sqlite_engine = create_engine("sqlite:///C:/Users/Xaverine/Videos/TalentMatch/backend/talentmatch.db")
source_metadata = MetaData()
source_metadata.reflect(bind=sqlite_engine, only=[s[0] for s in string_cols])

# --- 3. For each String column, find max data length ---
print("=== String Column Max Length vs Model Definition ===")
for table_name, col_name, model_size in string_cols:
    if table_name not in source_metadata.tables:
        continue
    table = source_metadata.tables[table_name]
    
    if col_name not in table.columns:
        continue
    
    # Get the max length of data in this column
    max_len = 0
    try:
        with sqlite_engine.connect() as conn:
            # Use func.length to get the length of the string data
            result = conn.execute(
                func.max(func.length(table.c[col_name]))
            ).scalar()
            if result is not None:
                max_len = int(result)
    except Exception as e:
        max_len = "ERROR"
        print(f"  {table_name}.{col_name:25s} | ERROR: {str(e)[:20]}")
    
    # Determine display size
    display_size = f"{model_size}" if model_size != "UNLIMITED" else "UNLIMITED"
    flag = ""
    if model_size != "UNLIMITED" and isinstance(max_len, int) and max_len > model_size:
        flag = " ** EXCEEDS MODEL SIZE **"
    
    print(f"{table_name}.{col_name:25s} | {max_len:3d}                 | {display_size:12s}{flag}")