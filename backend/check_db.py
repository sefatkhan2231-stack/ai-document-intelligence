from sqlalchemy import text
from app.database.session import SessionLocal

db = SessionLocal()

try:
    print("DATABASE:")
    print(db.execute(text(
        "SELECT current_database(), current_schema()"
    )).one())

    print("\nOWNER_ID COLUMN:")
    result = db.execute(text("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
        AND table_name = 'documents'
        AND column_name = 'owner_id'
    """))
    print(result.all())

    print("\nDOCUMENTS TABLE:")
    print(db.execute(text(
        "SELECT to_regclass('public.documents')"
    )).scalar())

finally:
    db.close()