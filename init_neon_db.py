"""
Neon PostgreSQL Database Initialization Script
Creates all required tables for FastMail application
Run this script once after setting up your Neon database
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

def init_database():
    """Initialize the Neon PostgreSQL database with all required tables"""
    
    # Get database URL from environment
    database_url = os.getenv('DATABASE_URL')
    
    if not database_url:
        print("ERROR: DATABASE_URL not found in environment variables")
        print("Please set DATABASE_URL in your .env file")
        sys.exit(1)
    
    # Handle both postgres:// and postgresql:// schemes
    if database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    
    print("Connecting to Neon PostgreSQL...")
    print(f"   Host: {database_url.split('@')[1].split('/')[0] if '@' in database_url else 'unknown'}")
    
    try:
        # Create engine
        engine = create_engine(database_url)
        
        # Test connection
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version();"))
            version = result.fetchone()[0]
            print(f"SUCCESS: Connected successfully!")
            print(f"   PostgreSQL version: {version.split(',')[0]}")
        
        print("\nCreating database tables...\n")
        
        # Create all tables
        with engine.connect() as conn:
            # Users table
            print("   Creating 'users' table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    email VARCHAR(255) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    public_key TEXT NOT NULL,
                    private_key TEXT NOT NULL,
                    display_name VARCHAR(255),
                    avatar_url VARCHAR(500),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            
            # Emails table
            print("   Creating 'emails' table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS emails (
                    id SERIAL PRIMARY KEY,
                    sender_id INTEGER REFERENCES users(id),
                    sender_email VARCHAR(255) NOT NULL,
                    recipient_email VARCHAR(255) NOT NULL,
                    subject VARCHAR(500),
                    encrypted_body TEXT NOT NULL,
                    encrypted_body_sender TEXT,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_read BOOLEAN DEFAULT FALSE,
                    is_starred BOOLEAN DEFAULT FALSE,
                    folder VARCHAR(50) DEFAULT 'inbox',
                    thread_id INTEGER,
                    parent_email_id INTEGER REFERENCES emails(id),
                    is_draft BOOLEAN DEFAULT FALSE,
                    sender_folder VARCHAR(50) DEFAULT 'sent'
                );
            """))
            
            # Contacts table
            print("   Creating 'contacts' table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS contacts (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id) NOT NULL,
                    contact_email VARCHAR(255) NOT NULL,
                    contact_name VARCHAR(255),
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            
            # Attachments table
            print("   Creating 'attachments' table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS attachments (
                    id SERIAL PRIMARY KEY,
                    email_id INTEGER REFERENCES emails(id) NOT NULL,
                    filename VARCHAR(500) NOT NULL,
                    encrypted_data TEXT NOT NULL,
                    file_size VARCHAR(50),
                    mime_type VARCHAR(100),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """))
            
            # Create indexes for better performance
            print("   Creating indexes...")
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_emails_recipient ON emails(recipient_email);
                CREATE INDEX IF NOT EXISTS idx_emails_sender ON emails(sender_email);
                CREATE INDEX IF NOT EXISTS idx_emails_folder ON emails(folder);
                CREATE INDEX IF NOT EXISTS idx_emails_timestamp ON emails(timestamp DESC);
                CREATE INDEX IF NOT EXISTS idx_contacts_user ON contacts(user_id);
                CREATE INDEX IF NOT EXISTS idx_attachments_email ON attachments(email_id);
            """))
            
            # Commit all changes
            conn.commit()
        
        print("\nSUCCESS: Database initialization completed successfully!")
        print("\nDatabase Statistics:")
        
        # Get table counts
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT 
                    schemaname,
                    tablename
                FROM pg_catalog.pg_tables
                WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
                ORDER BY tablename;
            """))
            tables = result.fetchall()
            
            print(f"   Total tables created: {len(tables)}")
            for schema, table in tables:
                print(f"   - {table}")
        
        print("\nYour Neon database is ready to use!")
        print("   You can now deploy your application to Vercel.")
        
    except Exception as e:
        print(f"\nERROR: Database initialization failed")
        print(f"   {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    print("=" * 60)
    print("  FastMail - Neon PostgreSQL Database Initialization")
    print("=" * 60)
    print()
    
    init_database()
