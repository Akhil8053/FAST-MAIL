from app import app, db
import os

# Connection string provided by user
DATABASE_URL = 'postgresql://neondb_owner:npg_u69kPFLBojGX@ep-blue-rice-ahjp0v7l-pooler.c-3.us-east-1.aws.neon.tech/neondb?sslmode=require'

def init_db():
    print(f"Connecting to database: {DATABASE_URL}")
    app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    with app.app_context():
        print("Creating tables...")
        try:
            db.create_all()
            print("Tables created successfully!")
        except Exception as e:
            print(f"Error creating tables: {e}")

if __name__ == '__main__':
    init_db()
