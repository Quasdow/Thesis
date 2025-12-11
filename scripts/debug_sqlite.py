"""
Quick debug script for SQLite get_table_schema issue
Run: python scripts/debug_sqlite.py
"""
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

print("=" * 50)
print("SQLite get_table_schema() Debug")
print("=" * 50)

# Check file content
sqlite_file = project_root / "src/mcp_server/database_connectors/sqlite_connector.py"
print(f"\nFile: {sqlite_file}")
print(f"Exists: {sqlite_file.exists()}")

if sqlite_file.exists():
    content = sqlite_file.read_text()
    
    # Check for key patterns
    checks = [
        ("PRAGMA in readonly_prefixes", "PRAGMA" in content and "readonly_prefixes" in content),
        ("table_info without brackets", 'PRAGMA table_info({table_name})' in content),
        ("Fixed column access pattern", 'row.get("name")' in content),
    ]
    
    print("\nFile content checks:")
    for name, passed in checks:
        status = "[OK]" if passed else "[X]"
        print(f"  {status} {name}")

# Test actual functionality
print("\n" + "-" * 50)
print("Testing SQLite connector...")

from src.mcp_server.database_connectors import (
    SQLiteConnector, ConnectionConfig, DatabaseType, QueryMode
)

config = ConnectionConfig(db_type=DatabaseType.SQLITE, file_path=':memory:')
conn = SQLiteConnector(config, QueryMode.READ_WRITE)
conn.connect()

# Create test table
conn.execute_query('CREATE TABLE test_users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT)')
conn.execute_query("INSERT INTO test_users (name, email) VALUES ('Alice', 'alice@test.com')")

# Test PRAGMA
print("\nTesting PRAGMA table_info...")
pragma_result = conn.execute_query('PRAGMA table_info(test_users)')
print(f"  Success: {pragma_result.success}")
print(f"  Row count: {pragma_result.row_count}")
print(f"  Data: {pragma_result.data[:2] if pragma_result.data else 'None'}...")

# Test get_table_schema
print("\nTesting get_table_schema...")
schema = conn.get_table_schema('test_users')
print(f"  Columns found: {len(schema.columns)}")

if schema.columns:
    print(f"  Column names: {[c['name'] for c in schema.columns]}")
    print("\n  [OK] get_table_schema() working correctly!")
else:
    print("\n  [X] get_table_schema() returned 0 columns")
    print("\n  Debug info:")
    print(f"  - Check if file was copied correctly from outputs/database_connectors/")

conn.disconnect()
print("\n" + "=" * 50)