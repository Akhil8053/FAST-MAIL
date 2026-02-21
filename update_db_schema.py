from app import app, db
from sqlalchemy import text, inspect

def migrate_db():
    print(f"Connecting to database via App Config...")
    
    with app.app_context():
        try:
            inspector = inspect(db.engine)
            columns = [col['name'] for col in inspector.get_columns('emails')]
            
            if 'sender_folder' in columns:
                print("Column 'sender_folder' already exists.")
                return

            print("Adding 'sender_folder' column to 'emails' table...")
            with db.engine.connect() as conn:
                conn.execute(text("ALTER TABLE emails ADD COLUMN sender_folder VARCHAR(50) DEFAULT 'sent'"))
                conn.execute(text("UPDATE emails SET sender_folder = 'sent'"))
                conn.commit()
                print("Column added successfully!")
                
        except Exception as e:
            print(f"Error updating schema: {e}")

if __name__ == '__main__':
    migrate_db()
