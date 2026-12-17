from sqlalchemy import text
from database import Base, engine
from models import User, Report

# Create new tables, including users
Base.metadata.create_all(bind=engine)

# Safely add user_id to the existing reports table
with engine.begin() as connection:
    connection.execute(text("""
        ALTER TABLE reports
        ADD COLUMN IF NOT EXISTS user_id INTEGER
        REFERENCES users(id)
    """))

print("MediTranslate database migration completed successfully!")