"""MongoDB Atlas connection and database initialization module."""

from datetime import datetime, timezone
from pathlib import Path
import os

import certifi
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import ConnectionFailure, PyMongoError

# Load .env from the project root directory
ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

MONGODB_URI = os.getenv("MONGODB_URI")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "Compliance_Monitor_Portal_DB")

_client: MongoClient | None = None


def get_client() -> MongoClient:
    """Return a singleton MongoClient connected to MongoDB Atlas."""
    global _client
    if _client is None:
        if not MONGODB_URI:
            raise ValueError("MONGODB_URI is not set in the .env file.")
        _client = MongoClient(
            MONGODB_URI,
            tlsCAFile=certifi.where(),
            serverSelectionTimeoutMS=10000,
        )
    return _client


def get_db() -> Database:
    """Return the Compliance_Monitor_Portal_DB database instance."""
    return get_client()[MONGODB_DB_NAME]


def ping_db() -> dict:
    """Verify live connectivity to MongoDB Atlas."""
    return get_client().admin.command("ping")


def init_db() -> dict:
    """
    Verify connectivity and materialize the database on MongoDB Atlas
    (MongoDB only displays a database after at least one collection/document exists).
    """
    ping_db()
    db = get_db()

    meta_col = db["portal_metadata"]
    now = datetime.now(timezone.utc)

    meta_col.update_one(
        {"_id": "database_info"},
        {
            "$setOnInsert": {
                "project_name": "Compliance Monitoring Portal for Data Privacy (EU GDPR & India DPDP Act, 2023)",
                "database_name": MONGODB_DB_NAME,
                "srs_version": "1.0",
                "created_at": now,
            },
            "$set": {"last_verified_at": now},
        },
        upsert=True,
    )

    databases = get_client().list_database_names()
    collections = db.list_collection_names()
    return {
        "connected": True,
        "database_name": MONGODB_DB_NAME,
        "database_exists": MONGODB_DB_NAME in databases,
        "all_databases": databases,
        "collections": collections,
    }


def close_client() -> None:
    """Close the MongoDB client connection if open."""
    global _client
    if _client is not None:
        _client.close()
        _client = None


if __name__ == "__main__":
    try:
        result = init_db()
        print("MongoDB Atlas connection successful!")
        print(f"Database created/verified: {result['database_name']} (exists={result['database_exists']})")
        print(f"Collections in DB: {result['collections']}")
        print(f"Cluster databases: {result['all_databases']}")
    except (ConnectionFailure, PyMongoError, ValueError) as exc:
        print(f"MongoDB connection failed: {exc}")
        raise SystemExit(1)
    finally:
        close_client()
