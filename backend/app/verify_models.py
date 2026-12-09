from sqlalchemy import inspect

from backend.app.database import engine
from backend.app.models import Document, DocumentChunk


inspector = inspect(engine)

print("Database tables:")

for table in inspector.get_table_names():
    print("-", table)

print("\nDocument model:", Document.__tablename__)
print("Chunk model:", DocumentChunk.__tablename__)

print("\nSQLAlchemy model verification successful!")