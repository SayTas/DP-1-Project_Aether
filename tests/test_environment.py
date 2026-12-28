import sqlite3
import sys


def test_python_version():
    assert sys.version_info[:2] == (3, 12)


def test_sqlite_fts5_available():
    connection = sqlite3.connect(":memory:")

    try:
        connection.execute(
            "CREATE VIRTUAL TABLE test_search USING fts5(content)"
        )

        connection.execute(
            "INSERT INTO test_search VALUES (?)",
            ("Aether search engine",),
        )

        result = connection.execute(
            "SELECT content FROM test_search "
            "WHERE test_search MATCH ?",
            ("Aether",),
        ).fetchone()

        assert result == ("Aether search engine",)

    finally:
        connection.close()
