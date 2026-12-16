from sqlalchemy import text
from app.database.session import SessionLocal

db = SessionLocal()

try:
    db.execute(text(
        "ALTER TABLE public.documents ADD COLUMN IF NOT EXISTS owner_id VARCHAR(36)"
    ))
    db.execute(text(
        "CREATE INDEX IF NOT EXISTS ix_documents_owner_id ON public.documents (owner_id)"
    ))
    db.commit()
    print("Migration successful.")
finally:
    db.close()