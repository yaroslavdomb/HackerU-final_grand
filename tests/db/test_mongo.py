from unittest.mock import MagicMock, patch

from src.db import mongo
from src.db.mongo import MongoManager


def make_manager() -> MongoManager:
    return MongoManager(url="mongodb://test", db_name="test_db", timeout_ms=123)


@patch("src.db.mongo.MongoClient")
def test_connect_creates_client_with_params(mock_client_cls: MagicMock) -> None:
    manager = make_manager()

    client = manager.connect()

    mock_client_cls.assert_called_once_with("mongodb://test", serverSelectionTimeoutMS=123)
    assert client is mock_client_cls.return_value


@patch("src.db.mongo.MongoClient")
def test_connect_reuses_existing_client(mock_client_cls: MagicMock) -> None:
    manager = make_manager()

    first = manager.connect()
    second = manager.connect()

    assert first is second
    mock_client_cls.assert_called_once()


@patch("src.db.mongo.MongoClient")
def test_close_closes_and_resets_client(mock_client_cls: MagicMock) -> None:
    manager = make_manager()
    manager.connect()

    manager.close()

    mock_client_cls.return_value.close.assert_called_once()
    manager.connect()
    assert mock_client_cls.call_count == 2


@patch("src.db.mongo.MongoClient")
def test_close_without_client_does_nothing(mock_client_cls: MagicMock) -> None:
    manager = make_manager()

    manager.close()

    mock_client_cls.return_value.close.assert_not_called()


@patch("src.db.mongo.MongoClient")
def test_get_database_returns_db_by_name(mock_client_cls: MagicMock) -> None:
    manager = make_manager()

    db = manager.get_database()

    mock_client_cls.return_value.__getitem__.assert_called_once_with("test_db")
    assert db is mock_client_cls.return_value.__getitem__.return_value


def test_get_mongo_db_uses_global_manager() -> None:
    with patch.object(mongo.mongo_manager, "get_database") as mock_get_db:
        result = mongo.get_mongo_db()

    mock_get_db.assert_called_once_with()
    assert result is mock_get_db.return_value
