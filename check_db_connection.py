"""
Database Connection and Health Check Script
Verifies connection to Neon PostgreSQL and validates table structure
"""

import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Configure UTF-8 output for Windows
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

# Load environment variables
load_dotenv()

def check_connection():
    """Check database connection and verify setup"""
    
    database_url = os.getenv('DATABASE_URL')
    
    if not database_url:
        print("ERROR: DATABASE_URL not found in environment variables")
        print("Please set DATABASE_URL in your .env file")
        sys.exit(1)
    
    # Handle both postgres:// and postgresql:// schemes
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    
    print("Testing database connection...")
    print(f"   Database: {database_url.split('@')[1].split('/')[1].split('?')[0] if '@' in database_url else 'unknown'}")
    
    try:
        engine = create_engine(database_url)
        
        # Test connection
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version();"))
            version = result.fetchone()[0]
            print(f"\nSUCCESS: Connection successful!")
            print(f"   PostgreSQL version: {version.split(',')[0]}")
            
            # Check if tables exist
            print("\nChecking tables...")
            result = conn.execute(text("""
                SELECT tablename 
                FROM pg_catalog.pg_tables 
                WHERE schemaname = 'public'
                ORDER BY tablename;
            """))
            tables = [row[0] for row in result.fetchall()]
            
            expected_tables = ['users', 'emails', 'contacts', 'attachments']
            missing_tables = []
            
            for table in expected_tables:
                if table in tables:
                    # Get row count
                    count_result = conn.execute(text(f"SELECT COUNT(*) FROM {table};"))
                    count = count_result.fetchone()[0]
                    print(f"   [OK] {table} ({count} rows)")
                else:
                    print(f"   [MISSING] {table}")
                    missing_tables.append(table)
            
            # Check indexes
            print("\nChecking indexes...")
            result = conn.execute(text("""
                SELECT indexname 
                FROM pg_indexes 
                WHERE schemaname = 'public'
                AND indexname LIKE 'idx_%'
                ORDER BY indexname;
            """))
            indexes = [row[0] for row in result.fetchall()]
            
            print(f"   Found {len(indexes)} custom indexes")
            for idx in indexes[:5]:  # Show first 5
                print(f"   - {idx}")
            if len(indexes) > 5:
                print(f"   ... and {len(indexes) - 5} more")
            
            # Summary
            print("\n" + "="*60)
            if missing_tables:
                print(f"WARNING: {len(missing_tables)} table(s) missing")
                print("   Run 'python init_neon_db.py' to create tables")
            else:
                print("SUCCESS: Database is fully configured and ready!")
            print("="*60)
            
    except Exception as e:
        print(f"\nERROR: Connection failed: {str(e)}")
        print("\nTroubleshooting:")
        print("  1. Verify DATABASE_URL in .env file")
        print("  2. Check Neon database is running")
        print("  3. Verify network connectivity")
        sys.exit(1)

if __name__ == "__main__":
    print("=" * 60)
    print("  FastMail - Database Health Check")
    print("=" * 60)
    print()
    check_connection()
