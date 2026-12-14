from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy 2.x ORM models.
    
    All application entity models inherit from this declarative base.
    Tables and schema migrations are managed strictly through Alembic.
    """
    pass


__all__ = ["Base"]
