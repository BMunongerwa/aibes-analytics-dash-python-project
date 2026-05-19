"""
Test script to debug debtors query issues
"""
import sys
sys.path.insert(0, r'c:\Users\Stm.lab comp\Desktop\AIEBAS DASHBOARD\aibesdashenv')

from apps.db_connection import get_db_engine
from sqlalchemy import text, inspect
import pandas as pd
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def test_database_connection():
    """Test database connection"""
    print("\n=== Testing Database Connection ===")
    engine = get_db_engine()
    
    if not engine:
        print("❌ Failed to get database engine")
        return False
    
    print("✅ Database engine created successfully")
    
    try:
        with engine.connect() as conn:
            print("✅ Connected to database")
            
            # Get list of all tables
            inspector = inspect(engine)
            tables = inspector.get_table_names()
            print(f"\n📋 Available tables ({len(tables)}):")
            for table in tables:
                print(f"  - {table}")
            
            # Check if Debtors table exists
            debtors_exists = any(t.lower() == 'debtors' for t in tables)
            if debtors_exists:
                print("\n✅ Debtors table found")
                
                # Get column information for Debtors table
                columns = inspector.get_columns('Debtors' if 'Debtors' in tables else 'debtors')
                print(f"\n📊 Debtors table columns ({len(columns)}):")
                for col in columns:
                    print(f"  - {col['name']}: {col['type']}")
                
                # Try to fetch data
                print("\n=== Testing Query ===")
                query = "SELECT COUNT(*) as count FROM Debtors"
                result = pd.read_sql(text(query), conn)
                print(f"✅ Total records in Debtors: {result['count'].values[0]}")
                
                # Try to fetch sample data
                sample_query = "SELECT * FROM Debtors LIMIT 5"
                sample = pd.read_sql(text(sample_query), conn)
                print(f"\n✅ Sample data fetched ({len(sample)} rows):")
                print(sample.to_string())
                
            else:
                print("\n❌ Debtors table NOT found")
                return False
            
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # This script should be run from Flask app context
    # For now, we'll just set up dummy session
    from flask import Flask
    
    app = Flask(__name__)
    app.secret_key = 'test-secret-key'
    
    # Simulate a session with connection string
    with app.test_request_context():
        from flask import session
        
        # You'll need to set the connection string here manually
        # For example: session['db_connection_string'] = 'mysql+pymysql://user:pass@localhost/database'
        
        print("Note: Set session['db_connection_string'] in Flask context")
        print("This test requires an active database connection")
        
        # Try to run the test
        success = test_database_connection()
        
        if success:
            print("\n✅ All tests passed!")
        else:
            print("\n❌ Tests failed")
            sys.exit(1)
