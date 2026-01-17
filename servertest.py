import sqlite3
import pandas as pd
import json

DB_PATH = "/Users/rishabhraizada/Desktop/AIonOS Uniform/Forcasting/database/uniform_master_v2.db"

def extract_database_schema():
    """Extract all table names and their schemas"""
    
    print("="*80)
    print("📊 DATABASE SCHEMA EXTRACTION")
    print("="*80)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = cursor.fetchall()
    
    print(f"Found {len(tables)} tables:")
    print("-"*80)
    
    schema_dict = {}
    
    for i, (table_name,) in enumerate(tables, 1):
        print(f"\n{i:3d}. TABLE: {table_name}")
        
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = cursor.fetchall()
        
        cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        row_count = cursor.fetchone()[0]
        
        print(f"     Rows: {row_count:,}")
        print(f"     Columns ({len(columns)}):")
        
        column_info = []
        for col in columns:
            col_id, col_name, col_type, not_null, default_val, pk = col
            column_info.append({
                "name": col_name,
                "type": col_type,
                "not_null": bool(not_null),
                "default": default_val,
                "primary_key": bool(pk)
            })
            print(f"       - {col_name} ({col_type})")
        
        # Get sample data (first 3 rows)
        try:
            sample_df = pd.read_sql(f"SELECT * FROM {table_name} LIMIT 3", conn)
            print(f"     Sample data (first 3 rows):")
            for idx, row in sample_df.iterrows():
                sample_row = {}
                for col in sample_df.columns:
                    sample_row[col] = str(row[col])[:50]  # Truncate long values
                print(f"       Row {idx+1}: {sample_row}")
        except Exception as e:
            print(f"     Could not fetch sample: {str(e)[:100]}")
        
        schema_dict[table_name] = {
            "row_count": row_count,
            "columns": column_info
        }
    
    # Also get foreign key relationships
    print("\n" + "="*80)
    print("🔗 FOREIGN KEY RELATIONSHIPS")
    print("-"*80)
    
    for table_name, _ in tables:
        cursor.execute(f"PRAGMA foreign_key_list({table_name})")
        fks = cursor.fetchall()
        if fks:
            print(f"\n{table_name}:")
            for fk in fks:
                print(f"  → References {fk[2]}.{fk[3]} (from {fk[0]}.{fk[4]})")
    
    conn.close()
    
    # Save to JSON file
    with open("database_schema.json", "w") as f:
        json.dump(schema_dict, f, indent=2)
    
    print("\n" + "="*80)
    print("✅ Schema saved to 'database_schema.json'")
    print("="*80)
    
    return schema_dict

def list_tables_by_category():
    """List tables grouped by category"""
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [t[0] for t in cursor.fetchall()]
    conn.close()
    
    print("\n" + "="*80)
    print("📋 TABLES BY CATEGORY")
    print("="*80)
    
    categories = {
        "Employee": [],
        "Inventory/Stock": [],
        "Entitlement": [],
        "Purchase/Pipeline": [],
        "Movement/Transaction": [],
        "Other": []
    }
    
    for table in tables:
        table_lower = table.lower()
        
        if any(keyword in table_lower for keyword in ['employee', 'emp']):
            categories["Employee"].append(table)
        elif any(keyword in table_lower for keyword in ['inventory', 'stock', 'grn']):
            categories["Inventory/Stock"].append(table)
        elif 'entitlement' in table_lower:
            categories["Entitlement"].append(table)
        elif any(keyword in table_lower for keyword in ['purchase', 'pipeline', 'po']):
            categories["Purchase/Pipeline"].append(table)
        elif any(keyword in table_lower for keyword in ['movement', 'transaction', 'issue']):
            categories["Movement/Transaction"].append(table)
        else:
            categories["Other"].append(table)
    
    for category, table_list in categories.items():
        if table_list:
            print(f"\n{category}:")
            for table in table_list:
                print(f"  - {table}")

if __name__ == "__main__":
    schema = extract_database_schema()
    list_tables_by_category()
    
    print("\n" + "="*80)
    print("📋 ALL TABLE NAMES (for copying):")
    print("="*80)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [t[0] for t in cursor.fetchall()]
    conn.close()
    
    print("[\n" + ",\n".join(f'  "{table}"' for table in tables) + "\n]")