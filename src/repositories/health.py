from pymongo.database import Database
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session


class HealthRepository:
    """Checks the connection to PostgreSQL and MongoDB.

    Database errors are not caught here; the services turn them into their own errors.

    Args:
        session:  PostgreSQL session.
        mongo_db: MongoDB database.
    """
    def __init__(self, session: Session, mongo_db: Database[dict[str, object]]) -> None:
        self.session = session
        self.mongo_db = mongo_db

    def check_postgres(self) -> tuple[str | None, list[str]]:
        """Returns the database name and its table names."""
        self.session.execute(text("SELECT 1"))
        inspector = inspect(self.session.bind)
        tables = inspector.get_table_names() if inspector else []
        database = self.session.bind.engine.url.database if self.session.bind else None
        return database, tables

    def check_mongo(self) -> tuple[str, list[str]]:
        """Returns the database name and its collection names."""
        self.mongo_db.command("ping")
        return self.mongo_db.name, self.mongo_db.list_collection_names()
