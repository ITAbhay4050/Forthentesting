import pyodbc
import sqlite3
import pandas as pd
import os
import time
import traceback

# =========================================================
# CONFIGURATION
# =========================================================

# 🔹 Live SQL Server details
SERVER = "192.168.1.4,1433"   # <-- apna actual live DB server/IP
USERNAME = "sa"         # <-- apna SQL username
PASSWORD = "nipl@12345"         # <-- apna SQL password

# 🔹 SQLite output files
SQLITE_APP_PRO = "app_db.sqlite3"
SQLITE_MUNIM006 = "munim006_db.sqlite3"
SQLITE_MUNIM010 = "munim010_db.sqlite3"

# 🔹 Copy mode
# True  = copy ALL tables from database
# False = copy only selected tables
COPY_ALL_APP_PRO = True
COPY_ALL_MUNIM006 = False
COPY_ALL_MUNIM010 = False

# 🔹 Chunk size for large tables
CHUNK_SIZE = 5000

# =========================================================
# REQUIRED TABLES (your project-based tables)
# =========================================================

MUNIM006_TABLES = [
    "SalesInvoice",
    "SalesInvoiceDetails",
    "ItemMaster",
    "SalesInvoiceBatchDetails",
    "AccountMaster",
]

MUNIM010_TABLES = [
    "SalesInvoiceBatchDetails",
    "SalesInvoiceDetails",
    "SalesInvoice",
    "ItemMaster",
    "AccountMaster",
    "DispatchDetails",
    "DispatchBatchDetails",
    "DispatchBatchDetailsUDF",
    "Dispatch",
]

# =========================================================
# SQL SERVER CONNECTION
# =========================================================

def connect_sql_server(database_name):
    print(f"🔌 Connecting to SQL Server DB: {database_name}")
    conn = pyodbc.connect(
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={SERVER};"
        f"DATABASE={database_name};"
        f"UID={USERNAME};"
        f"PWD={PASSWORD};"
        f"TrustServerCertificate=yes;"
    )
    return conn

# =========================================================
# SQLITE CONNECTION
# =========================================================

def connect_sqlite(sqlite_file):
    print(f"🗄️ Connecting to SQLite file: {sqlite_file}")
    return sqlite3.connect(sqlite_file)

# =========================================================
# GET ALL TABLES FROM SQL SERVER DATABASE
# =========================================================

def get_all_tables(sql_conn):
    query = """
        SELECT TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_NAME
    """
    df = pd.read_sql(query, sql_conn)
    return df["TABLE_NAME"].tolist()

# =========================================================
# GET TABLE ROW COUNT
# =========================================================

def get_table_count(sql_conn, table_name):
    try:
        query = f"SELECT COUNT(*) AS total_count FROM [{table_name}]"
        df = pd.read_sql(query, sql_conn)
        return int(df.iloc[0]["total_count"])
    except:
        return None

# =========================================================
# CLEAN SQLITE FILE (optional)
# =========================================================

def remove_old_sqlite(sqlite_file):
    if os.path.exists(sqlite_file):
        os.remove(sqlite_file)
        print(f"🗑️ Old SQLite file deleted: {sqlite_file}")

# =========================================================
# COPY TABLE (CHUNK-WISE SAFE)
# =========================================================

def copy_table(sql_conn, sqlite_conn, table_name):
    try:
        print(f"\n📦 Copying table: {table_name}")

        total_rows = get_table_count(sql_conn, table_name)
        if total_rows is not None:
            print(f"   Total rows in source: {total_rows}")

        query = f"SELECT * FROM [{table_name}]"

        first_chunk = True
        copied_rows = 0

        for chunk in pd.read_sql(query, sql_conn, chunksize=CHUNK_SIZE):
            chunk.to_sql(
                table_name,
                sqlite_conn,
                if_exists="replace" if first_chunk else "append",
                index=False
            )
            copied_rows += len(chunk)
            first_chunk = False
            print(f"   ➜ Copied {copied_rows} rows...")

        print(f"   ✅ {table_name} copied successfully! Total copied: {copied_rows}")

    except Exception as e:
        print(f"   ❌ Error copying table {table_name}: {e}")
        print(traceback.format_exc())

# =========================================================
# COPY FULL DATABASE
# =========================================================

def copy_database(source_db, sqlite_file, tables=None, copy_all=False):
    print("\n" + "=" * 100)
    print(f"🚀 STARTING COPY: {source_db}  -->  {sqlite_file}")
    print("=" * 100)

    start_time = time.time()

    try:
        # Delete old sqlite file for fresh copy
        remove_old_sqlite(sqlite_file)

        # Connect
        sql_conn = connect_sql_server(source_db)
        sqlite_conn = connect_sqlite(sqlite_file)

        # Decide tables
        if copy_all:
            tables_to_copy = get_all_tables(sql_conn)
            print(f"📋 Found {len(tables_to_copy)} tables in {source_db}")
        else:
            tables_to_copy = tables
            print(f"📋 Selected {len(tables_to_copy)} tables in {source_db}")

        # Copy tables
        for i, table in enumerate(tables_to_copy, start=1):
            print(f"\n🔢 [{i}/{len(tables_to_copy)}]")
            copy_table(sql_conn, sqlite_conn, table)

        sql_conn.close()
        sqlite_conn.close()

        elapsed = round(time.time() - start_time, 2)
        print(f"\n🎉 {source_db} copied successfully into {sqlite_file}")
        print(f"⏱️ Time taken: {elapsed} seconds")

    except Exception as e:
        print(f"\n❌ Failed to copy database {source_db}: {e}")
        print(traceback.format_exc())

# =========================================================
# VERIFY SQLITE TABLES
# =========================================================

def verify_sqlite(sqlite_file, limit=20):
    print("\n" + "=" * 100)
    print(f"🔍 VERIFYING SQLITE FILE: {sqlite_file}")
    print("=" * 100)

    try:
        conn = sqlite3.connect(sqlite_file)
        cursor = conn.cursor()

        # Get tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = cursor.fetchall()

        if not tables:
            print("❌ No tables found.")
            conn.close()
            return

        print(f"📋 Total tables found: {len(tables)}\n")

        for idx, table in enumerate(tables[:limit], start=1):
            table_name = table[0]
            try:
                cursor.execute(f"SELECT COUNT(*) FROM '{table_name}'")
                count = cursor.fetchone()[0]
                print(f"{idx}. ✅ {table_name}: {count} rows")
            except Exception as e:
                print(f"{idx}. ❌ {table_name}: verification failed -> {e}")

        if len(tables) > limit:
            print(f"\n... and {len(tables) - limit} more tables")

        conn.close()

    except Exception as e:
        print(f"❌ Verification failed for {sqlite_file}: {e}")
        print(traceback.format_exc())

# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":
    print("\n🔥 STARTING SAFE DATA TRANSFER (READ ONLY)")
    print("⚠️ Live SQL Server database will NOT be modified.\n")

    # -----------------------------------------------------
    # 1) Copy App_pro
    # -----------------------------------------------------
    copy_database(
        source_db="App_pro",
        sqlite_file=SQLITE_APP_PRO,
        tables=None,
        copy_all=COPY_ALL_APP_PRO
    )

    # -----------------------------------------------------
    # 2) Copy Munim006
    # -----------------------------------------------------
    copy_database(
        source_db="Munim006",
        sqlite_file=SQLITE_MUNIM006,
        tables=MUNIM006_TABLES,
        copy_all=COPY_ALL_MUNIM006
    )

    # -----------------------------------------------------
    # 3) Copy Munim010
    # -----------------------------------------------------
    copy_database(
        source_db="Munim010",
        sqlite_file=SQLITE_MUNIM010,
        tables=MUNIM010_TABLES,
        copy_all=COPY_ALL_MUNIM010
    )

    # -----------------------------------------------------
    # 4) Verify SQLite files
    # -----------------------------------------------------
    verify_sqlite(SQLITE_APP_PRO)
    verify_sqlite(SQLITE_MUNIM006)
    verify_sqlite(SQLITE_MUNIM010)

    print("\n✅ ALL DONE!")
    print("🛡️ Live database was NOT modified.")
    print("📁 SQLite files created:")
    print(f"   - {SQLITE_APP_PRO}")
    print(f"   - {SQLITE_MUNIM006}")
    print(f"   - {SQLITE_MUNIM010}\n")