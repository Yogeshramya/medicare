"""MongoDB connection pooling, index setup, and transaction helpers."""

from __future__ import annotations

import time
from contextlib import contextmanager
from datetime import timezone
from typing import Any, Iterator

from bson import ObjectId
from bson.codec_options import CodecOptions
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.client_session import ClientSession
from pymongo.database import Database
from pymongo.errors import ConnectionFailure, OperationFailure, PyMongoError, ServerSelectionTimeoutError

from config import IS_SERVERLESS, get_settings
from utils.logger import get_logger

logger = get_logger(__name__)


class DatabaseUnavailableError(RuntimeError):
    """Raised when MongoDB cannot be reached or an operation fails transiently."""


def to_object_id(value: str | ObjectId, field_name: str = "id") -> ObjectId:
    """Convert a string or ObjectId into a valid BSON ObjectId."""
    if isinstance(value, ObjectId):
        return value
    if not isinstance(value, str) or not ObjectId.is_valid(value.strip()):
        raise ValueError(f"Invalid {field_name}: '{value}'")
    return ObjectId(value.strip())


class MongoManager:
    """Thread-safe MongoDB client manager with pooling and automatic retry."""

    def __init__(self, uri: str | None = None, db_name: str | None = None) -> None:
        self._uri = uri
        self._db_name = db_name
        self._client: MongoClient | None = None
        self._db: Database | None = None
        self._indexes_ready = False
        self._supports_transactions: bool | None = None

    def connect(self, client_override: MongoClient | None = None) -> Database:
        """Initialize connection pool (or bind a test client) and verify connectivity."""
        if self._db is not None and client_override is None:
            return self._db

        settings = get_settings()
        target_db_name = self._db_name or settings.database_name

        if client_override is not None:
            self._client = client_override
            self._db = self._client[target_db_name]
            self._supports_transactions = False
            self.ensure_indexes(self._db)
            return self._db

        settings.validate_required_for_runtime()
        uri = self._uri or settings.mongodb_uri
        last_error: Exception | None = None
        for attempt in range(1, 4):
            try:
                client = MongoClient(
                    uri,
                    maxPoolSize=10 if IS_SERVERLESS else 30,
                    minPoolSize=0 if IS_SERVERLESS else 2,
                    serverSelectionTimeoutMS=5000,
                    connectTimeoutMS=5000,
                    socketTimeoutMS=15000,
                    retryWrites=True,
                    tz_aware=True,
                    tzinfo=timezone.utc,
                )
                client.admin.command("ping")
                self._client = client
                codec_options = CodecOptions(tz_aware=True, tzinfo=timezone.utc)
                self._db = client.get_database(target_db_name, codec_options=codec_options)
                self._supports_transactions = self._detect_transaction_support(client)
                self.ensure_indexes(self._db)
                logger.info("Connected to MongoDB database '%s' (transactions=%s)", target_db_name, self._supports_transactions)
                return self._db
            except (ConnectionFailure, ServerSelectionTimeoutError, PyMongoError) as exc:
                last_error = exc
                logger.warning("MongoDB connection attempt %s/3 failed: %s", attempt, type(exc).__name__)
                if attempt < 3:
                    time.sleep(0.5 * attempt)

        raise DatabaseUnavailableError(
            "Unable to connect to MongoDB. Please check your internet connection and MONGODB_URI."
        ) from last_error

    @staticmethod
    def _detect_transaction_support(client: MongoClient) -> bool:
        try:
            hello = client.admin.command("hello")
            return bool(hello.get("setName") or hello.get("msg") == "isdbgrid")
        except PyMongoError:
            return False

    def get_db(self) -> Database:
        """Return active database handle, connecting lazily if needed."""
        if self._db is None:
            return self.connect()
        return self._db

    def ping(self) -> bool:
        """Check whether MongoDB is currently reachable."""
        try:
            db = self.get_db()
            db.command("ping")
            return True
        except Exception:
            return False

    def close(self) -> None:
        """Close the MongoDB client cleanly."""
        if self._client is not None:
            self._client.close()
        self._client = None
        self._db = None
        self._indexes_ready = False
        self._supports_transactions = None

    def ensure_indexes(self, db: Database) -> None:
        """Create required unique, compound, and partial indexes idempotently."""
        if self._indexes_ready:
            return

        db.users.create_index([("email", ASCENDING)], unique=True, name="uniq_user_email")
        db.settings.create_index([("user_id", ASCENDING)], unique=True, name="uniq_settings_user_id")
        db.patients.create_index([("user_id", ASCENDING)], name="idx_patients_user_id")

        db.medicines.create_index(
            [("user_id", ASCENDING), ("patient_id", ASCENDING), ("active", ASCENDING)],
            name="idx_medicines_user_patient_active",
        )

        db.medication_logs.create_index(
            [("medicine_id", ASCENDING), ("scheduled_at", ASCENDING)],
            unique=True,
            name="uniq_log_medicine_scheduled_at",
        )
        db.medication_logs.create_index(
            [("user_id", ASCENDING), ("patient_id", ASCENDING), ("local_date", ASCENDING), ("status", ASCENDING)],
            name="idx_logs_user_patient_date_status",
        )
        db.medication_logs.create_index(
            [("user_id", ASCENDING), ("status", ASCENDING), ("scheduled_at", ASCENDING)],
            name="idx_logs_user_status_scheduled_at",
        )

        try:
            db.stock_transactions.create_index(
                [("medication_log_id", ASCENDING)],
                unique=True,
                partialFilterExpression={
                    "transaction_type": "Consumption",
                    "medication_log_id": {"$type": "objectId"},
                },
                name="uniq_consumption_per_log",
            )
        except OperationFailure:
            # Fallback if an older/mock engine rejects $type in partialFilterExpression
            db.stock_transactions.create_index(
                [("medication_log_id", ASCENDING)],
                unique=True,
                partialFilterExpression={"transaction_type": "Consumption"},
                name="uniq_consumption_per_log",
            )

        db.stock_transactions.create_index(
            [("user_id", ASCENDING), ("patient_id", ASCENDING), ("medicine_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_stock_tx_lookup",
        )
        db.health_records.create_index(
            [("user_id", ASCENDING), ("patient_id", ASCENDING), ("record_type", ASCENDING), ("recorded_at", DESCENDING)],
            name="idx_health_records_lookup",
        )
        self._indexes_ready = True

    @contextmanager
    def transaction_session(self) -> Iterator[ClientSession | None]:
        """Yield a MongoDB transaction session when supported, else None for idempotent fallback."""
        if self._client is None or not self._supports_transactions:
            yield None
            return

        session = self._client.start_session()
        try:
            with session.start_transaction():
                yield session
        except OperationFailure as exc:
            # Graceful fallback if deployment refuses multi-doc transactions (e.g. standalone)
            if getattr(exc, "code", None) in {20, 263}:
                self._supports_transactions = False
                yield None
            else:
                raise
        finally:
            session.end_session()


mongo_manager = MongoManager()


def get_db() -> Database:
    """FastAPI dependency that returns the active medicare_db handle."""
    return mongo_manager.get_db()


def serialize_doc(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert ObjectIds inside a MongoDB document to string fields safely."""
    if doc is None:
        return None
    result: dict[str, Any] = {}
    for key, value in doc.items():
        if key == "_id":
            result["id"] = str(value)
        elif isinstance(value, ObjectId):
            result[key] = str(value)
        elif isinstance(value, dict):
            result[key] = serialize_doc(value)
        elif isinstance(value, list):
            result[key] = [
                serialize_doc(item) if isinstance(item, dict) else (str(item) if isinstance(item, ObjectId) else item)
                for item in value
            ]
        else:
            result[key] = value
    return result
