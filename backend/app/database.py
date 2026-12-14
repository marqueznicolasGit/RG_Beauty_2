"""Conexión a PostgreSQL (SQLAlchemy) y a MongoDB (PyMongo)."""
from pymongo import MongoClient
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker

from . import config

engine = create_engine(
    URL.create(
        "postgresql+psycopg",
        username=config.DB_USER,
        password=config.DB_PASSWORD,
        host=config.DB_HOST,
        port=config.DB_PORT,
        database=config.DB_NAME,
    ),
    pool_pre_ping=True,
)
Sesion = sessionmaker(bind=engine, expire_on_commit=False)

mongo = MongoClient(config.MONGO_URL, serverSelectionTimeoutMS=2000)[config.MONGO_DB]


def get_db():
    with Sesion() as db:
        yield db
