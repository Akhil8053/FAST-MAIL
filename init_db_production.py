#!/usr/bin/env python3
"""
Production database initialization script for Vercel deployment.
This script initializes the database schema on PostgreSQL.
Run this ONCE after setting up your database.
"""

import os
import sys
from app import app, db

def init_production_db():
    """Initialize the production database."""
    
    # Check if DATABASE_URL is set
    db_url = os.environ.get('DATABASE_URL')
    if not db_url:
        print("ERROR: DATABASE_URL environment variable is not set!")
        print("Please set it to your PostgreSQL connection string.")
        sys.exit(1)
    
    if db_url.startswith('sqlite'):
        print("WARNING: SQLite detected. This won't work on Vercel!")
        print("Please use PostgreSQL for production deployment.")
        sys.exit(1)
    
    print(f"Connecting to database...")
    print(f"Database URI: {db_url[:30]}...")  # Show only first 30 chars for security
    
    try:
        with app.app_context():
            # Create all tables
            print("Creating database tables...")
            db.create_all()
            print("✓ Database tables created successfully!")
            
            # Verify tables were created
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"\n✓ Created tables: {', '.join(tables)}")
            
            print("\n✅ Production database initialization complete!")
            print("\nNext steps:")
            print("1. Deploy your app to Vercel")
            print("2. Add DATABASE_URL and SECRET_KEY to Vercel environment variables")
            print("3. Your FastMail app will be ready to use!")
            
    except Exception as e:
        print(f"\n❌ Error initializing database: {e}")
        sys.exit(1)

if __name__ == '__main__':
    init_production_db()
