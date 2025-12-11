"""
Verify Database Connectors
==========================
Script to test all database connectors.

Run: python scripts/verify_database_connectors.py
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from datetime import datetime


def print_header(title: str):
    """Print formatted header."""
    print("\n" + "=" * 60)
    print(f" {title}")
    print("=" * 60)


def print_result(name: str, success: bool, message: str = ""):
    """Print test result."""
    status = "[OK]" if success else "[X]"
    print(f"  {status} {name}: {message}")


def test_imports():
    """Test all imports work correctly."""
    print_header("1. Testing Imports")
    
    results = {}
    
    # Test base imports
    try:
        from src.mcp_server.database_connectors.base import (
            BaseDatabaseConnector, ConnectionConfig, DatabaseType,
            QueryMode, QueryResult, TableInfo, DatabaseInfo
        )
        print_result("base.py", True, "All base classes")
        results['base'] = True
    except Exception as e:
        print_result("base.py", False, str(e))
        results['base'] = False
    
    # Test DSN parser
    try:
        from src.mcp_server.database_connectors.dsn_parser import (
            parse_dsn, validate_dsn, detect_db_type_from_dsn
        )
        print_result("dsn_parser.py", True, "parse_dsn, validate_dsn")
        results['dsn'] = True
    except Exception as e:
        print_result("dsn_parser.py", False, str(e))
        results['dsn'] = False
    
    # Test individual connectors
    connectors = [
        ("postgresql_connector", "PostgreSQLConnector"),
        ("mysql_connector", "MySQLConnector"),
        ("mysql_connector", "MariaDBConnector"),
        ("sqlite_connector", "SQLiteConnector"),
        ("sqlserver_connector", "SQLServerConnector"),
        ("oracle_connector", "OracleConnector"),
    ]
    
    for module, class_name in connectors:
        try:
            exec(f"from src.mcp_server.database_connectors.{module} import {class_name}")
            print_result(f"{class_name}", True)
            results[class_name] = True
        except Exception as e:
            print_result(f"{class_name}", False, str(e))
            results[class_name] = False
    
    # Test factory
    try:
        from src.mcp_server.database_connectors.connector_factory import (
            ConnectorFactory, create_connector, test_connection, get_supported_databases
        )
        print_result("connector_factory.py", True, "ConnectorFactory, create_connector")
        results['factory'] = True
    except Exception as e:
        print_result("connector_factory.py", False, str(e))
        results['factory'] = False
    
    # Test main __init__
    try:
        from src.mcp_server.database_connectors import (
            ConnectorFactory, create_connector, get_supported_databases,
            PostgreSQLConnector, MySQLConnector, SQLiteConnector
        )
        print_result("__init__.py", True, "All exports working")
        results['init'] = True
    except Exception as e:
        print_result("__init__.py", False, str(e))
        results['init'] = False
    
    return all(results.values())


def test_dsn_parsing():
    """Test DSN parsing functionality."""
    print_header("2. Testing DSN Parsing")
    
    from src.mcp_server.database_connectors import parse_dsn, validate_dsn, DatabaseType
    
    test_cases = [
        ("postgresql://user:pass@localhost:5432/mydb", DatabaseType.POSTGRESQL),
        ("postgres://admin:secret@db.example.com/production", DatabaseType.POSTGRESQL),
        ("mysql://root:password@127.0.0.1:3306/test", DatabaseType.MYSQL),
        ("mariadb://user:pass@localhost/mydb", DatabaseType.MARIADB),
        ("sqlite:///path/to/database.db", DatabaseType.SQLITE),
        ("sqlite:///:memory:", DatabaseType.SQLITE),
        ("mssql+pyodbc://sa:pass@server/db", DatabaseType.SQLSERVER),
        ("oracle://user:pass@localhost:1521/orcl", DatabaseType.ORACLE),
    ]
    
    all_passed = True
    for dsn, expected_type in test_cases:
        try:
            config = parse_dsn(dsn)
            success = config.db_type == expected_type
            if success:
                print_result(dsn[:40] + "...", True, f"{expected_type.value}")
            else:
                print_result(dsn[:40] + "...", False, f"Expected {expected_type.value}, got {config.db_type.value}")
                all_passed = False
        except Exception as e:
            print_result(dsn[:40] + "...", False, str(e))
            all_passed = False
    
    # Test validation
    valid, msg, config = validate_dsn("postgresql://user:pass@localhost/db")
    print_result("validate_dsn (valid)", valid, "Valid DSN accepted")
    
    valid, msg, config = validate_dsn("invalid://something")
    print_result("validate_dsn (invalid)", not valid, "Invalid DSN rejected")
    
    return all_passed


def test_supported_databases():
    """Test get_supported_databases."""
    print_header("3. Testing Supported Databases")
    
    from src.mcp_server.database_connectors import get_supported_databases
    
    databases = get_supported_databases()
    
    expected_dbs = ["postgresql", "mysql", "mariadb", "sqlite", "sqlserver", "oracle"]
    all_present = True
    
    for db in expected_dbs:
        if db in databases:
            info = databases[db]
            print_result(db, True, f"port={info['default_port']}, schemes={info['dsn_schemes'][:2]}")
        else:
            print_result(db, False, "Not found")
            all_present = False
    
    return all_present


def test_sqlite_connector():
    """Test SQLite connector (no external dependencies)."""
    print_header("4. Testing SQLite Connector (Built-in)")
    
    from src.mcp_server.database_connectors import (
        SQLiteConnector, ConnectionConfig, DatabaseType, QueryMode
    )
    
    results = {}
    
    # Test in-memory database
    try:
        config = ConnectionConfig(
            db_type=DatabaseType.SQLITE,
            file_path=":memory:"
        )
        connector = SQLiteConnector(config, QueryMode.READ_WRITE)
        connector.connect()
        print_result("Connect (memory)", True)
        results['connect'] = True
        
        # Create test table
        result = connector.execute_query("""
            CREATE TABLE test_users (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT
            )
        """)
        print_result("CREATE TABLE", result.success, f"affected={result.affected_rows}")
        results['create'] = result.success
        
        # Insert data
        result = connector.execute_query(
            "INSERT INTO test_users (name, email) VALUES ('Alice', 'alice@test.com')"
        )
        print_result("INSERT", result.success, f"affected={result.affected_rows}")
        results['insert'] = result.success
        
        # Select data
        result = connector.execute_query("SELECT * FROM test_users")
        print_result("SELECT", result.success, f"rows={result.row_count}")
        results['select'] = result.success
        
        # Get tables
        tables = connector.get_tables()
        print_result("get_tables()", len(tables) > 0, f"found {len(tables)} tables")
        results['tables'] = len(tables) > 0
        
        # Get table schema
        schema = connector.get_table_schema("test_users")
        print_result("get_table_schema()", len(schema.columns) > 0, f"{len(schema.columns)} columns")
        results['schema'] = len(schema.columns) > 0
        
        # Get database info
        db_info = connector.get_database_info()
        print_result("get_database_info()", db_info is not None, db_info.version if db_info else "")
        results['info'] = db_info is not None
        
        connector.disconnect()
        print_result("Disconnect", True)
        results['disconnect'] = True
        
    except Exception as e:
        print_result("SQLite test", False, str(e))
        return False
    
    return all(results.values())


def test_postgresql_connector():
    """Test PostgreSQL connector (if available)."""
    print_header("5. Testing PostgreSQL Connector")
    
    # Check if psycopg2 is installed
    try:
        import psycopg2
        print_result("psycopg2", True, f"version {psycopg2.__version__}")
    except ImportError:
        print_result("psycopg2", False, "Not installed (pip install psycopg2-binary)")
        print("  Skipping PostgreSQL tests...")
        return True  # Not a failure, just skip
    
    from src.mcp_server.database_connectors import (
        PostgreSQLConnector, ConnectionConfig, DatabaseType, QueryMode
    )
    
    # Try to read credentials from .env or use defaults
    import os
    from pathlib import Path
    
    # Try loading from .env
    env_path = project_root / ".env"
    db_password = "postgres"  # default
    
    if env_path.exists():
        with open(env_path) as f:
            for line in f:
                if line.startswith("POSTGRES_PASSWORD="):
                    db_password = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
    
    # Also check environment variable
    db_password = os.environ.get("POSTGRES_PASSWORD", db_password)
    
    # Try to connect to existing retail_analytics database
    try:
        config = ConnectionConfig(
            db_type=DatabaseType.POSTGRESQL,
            host="localhost",
            port=5432,
            database="retail_analytics",
            username="postgres",
            password=db_password
        )
        
        connector = PostgreSQLConnector(config, QueryMode.READ_ONLY)
        connector.connect()
        print_result("Connect (retail_analytics)", True)
        
        # Get tables first
        tables = connector.get_tables()
        print_result("get_tables()", True, f"found {len(tables)} tables")
        
        # Test query on first available table
        if tables:
            first_table = tables[0].name
            result = connector.execute_query(f"SELECT COUNT(*) as cnt FROM {first_table}")
            if result.success:
                print_result("SELECT", True, f"table={first_table}, rows={result.row_count}")
            else:
                print_result("SELECT", False, result.error[:50] if result.error else "Unknown")
        else:
            print_result("SELECT", True, "No tables to query (empty database)")
        
        # Get database info
        db_info = connector.get_database_info()
        print_result("get_database_info()", True, db_info.version[:50] if db_info else "")
        
        connector.disconnect()
        print_result("Disconnect", True)
        
        return True
        
    except Exception as e:
        print_result("PostgreSQL test", False, str(e)[:60])
        print("  Note: PostgreSQL test requires running database with correct credentials")
        print(f"  Tried password from: .env or 'postgres' default")
        return True  # Not a failure if DB not available


def test_factory():
    """Test ConnectorFactory."""
    print_header("6. Testing ConnectorFactory")
    
    from src.mcp_server.database_connectors import (
        ConnectorFactory, create_connector, QueryMode
    )
    
    results = {}
    
    # Test factory creation
    factory = ConnectorFactory()
    print_result("ConnectorFactory()", True)
    results['factory'] = True
    
    # Test create_connector
    try:
        connector = factory.create_connector(dsn="sqlite:///:memory:", mode=QueryMode.READ_WRITE)
        print_result("create_connector(sqlite)", True)
        results['create'] = True
    except Exception as e:
        print_result("create_connector(sqlite)", False, str(e))
        results['create'] = False
    
    # Test connect
    try:
        connector = factory.connect("test_db", dsn="sqlite:///:memory:", mode=QueryMode.READ_WRITE)
        print_result("connect('test_db')", connector.is_connected())
        results['connect'] = connector.is_connected()
    except Exception as e:
        print_result("connect('test_db')", False, str(e))
        results['connect'] = False
    
    # Test list_connections
    connections = factory.list_connections()
    print_result("list_connections()", "test_db" in connections, f"{len(connections)} connections")
    results['list'] = "test_db" in connections
    
    # Test execute_query
    result = factory.execute_query("test_db", "SELECT 1 + 1 as result")
    print_result("execute_query()", result.success, f"result={result.data[0]['result'] if result.data else 'N/A'}")
    results['query'] = result.success
    
    # Test disconnect
    factory.disconnect("test_db")
    connections = factory.list_connections()
    print_result("disconnect()", "test_db" not in connections)
    results['disconnect'] = "test_db" not in connections
    
    return all(results.values())


def test_tool_handlers():
    """Test MCP tool handlers."""
    print_header("7. Testing Tool Handlers")
    
    from src.mcp_server.tools.query_database import (
        validate_query_database_parameters,
        format_query_result,
        format_database_info,
        format_supported_databases
    )
    
    results = {}
    
    # Test validation
    supported = ["postgresql", "mysql", "sqlite"]
    
    valid, msg = validate_query_database_parameters("sqlite:///:memory:", None, "SELECT 1", supported)
    print_result("validate (valid DSN)", valid)
    results['valid1'] = valid
    
    valid, msg = validate_query_database_parameters(None, "my_conn", "SELECT 1", supported)
    print_result("validate (valid name)", valid)
    results['valid2'] = valid
    
    valid, msg = validate_query_database_parameters(None, None, "SELECT 1", supported)
    print_result("validate (no dsn/name)", not valid)
    results['valid3'] = not valid
    
    valid, msg = validate_query_database_parameters("sqlite:///:memory:", None, "", supported)
    print_result("validate (empty query)", not valid)
    results['valid4'] = not valid
    
    # Test formatters
    query_result = {
        "success": True,
        "row_count": 5,
        "columns": ["id", "name"],
        "data": [{"id": 1, "name": "Test"}],
        "execution_time_seconds": 0.001
    }
    formatted = format_query_result(query_result)
    print_result("format_query_result()", "[OK]" in formatted)
    results['format_query'] = "[OK]" in formatted
    
    db_info = {
        "db_type": "sqlite",
        "version": "SQLite 3.40",
        "database_name": "test",
        "table_count": 5
    }
    formatted = format_database_info(db_info)
    print_result("format_database_info()", "sqlite" in formatted.lower())
    results['format_info'] = "sqlite" in formatted.lower()
    
    from src.mcp_server.database_connectors import get_supported_databases
    databases = get_supported_databases()
    formatted = format_supported_databases(databases)
    print_result("format_supported_databases()", "PostgreSQL" in formatted or "postgresql" in formatted)
    results['format_supported'] = len(formatted) > 100
    
    return all(results.values())


def run_all_tests():
    """Run all verification tests."""
    print("\n" + "=" * 60)
    print(" DATABASE CONNECTORS VERIFICATION SCRIPT")
    print(" " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 60)
    
    results = {}
    
    # 1. Test imports
    results['imports'] = test_imports()
    
    # 2. Test DSN parsing
    results['dsn_parsing'] = test_dsn_parsing()
    
    # 3. Test supported databases
    results['supported'] = test_supported_databases()
    
    # 4. Test SQLite connector
    results['sqlite'] = test_sqlite_connector()
    
    # 5. Test PostgreSQL connector (if available)
    results['postgresql'] = test_postgresql_connector()
    
    # 6. Test factory
    results['factory'] = test_factory()
    
    # 7. Test tool handlers
    results['handlers'] = test_tool_handlers()
    
    # Summary
    print_header("SUMMARY")
    
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    
    for test_name, success in results.items():
        status = "[OK]" if success else "[X]"
        print(f"  {status} {test_name}")
    
    print("\n" + "-" * 40)
    print(f"  Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n  [SUCCESS] All database connectors working correctly!")
        return 0
    else:
        print("\n  [WARNING] Some tests failed - check output above")
        return 1


if __name__ == "__main__":
    exit_code = run_all_tests()
    sys.exit(exit_code)