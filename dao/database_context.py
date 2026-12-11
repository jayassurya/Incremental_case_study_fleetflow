"""Database context managing MySQL connections, transactions, and queries."""

from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

from mysql.connector import Error as MySQLError

from exception.fleet_exceptions import FleetFlowError
from util.db_connection import DBConnection


class DatabaseContext:
    """Manages connection lifecycle, transaction boundaries, and parameterized queries."""

    def __init__(self, connection: Optional[Any] = None) -> None:
        self._connection = connection

    @property
    def connection(self) -> Any:
        """Return the active connection, opening one via DBConnection if needed."""
        if self._connection is None:
            self._connection = DBConnection.get_connection()
        return self._connection

    def begin_transaction(self) -> None:
        """Start an explicit database transaction if not already active."""
        try:
            conn = self.connection
            if hasattr(conn, "in_transaction") and not conn.in_transaction:
                conn.start_transaction()
        except MySQLError as exc:
            raise FleetFlowError("Failed to start database transaction.", cause=exc) from exc

    def commit(self) -> None:
        """Commit the active transaction."""
        try:
            self.connection.commit()
        except MySQLError as exc:
            raise FleetFlowError("Failed to commit database transaction.", cause=exc) from exc

    def rollback(self) -> None:
        """Roll back the active transaction."""
        try:
            if self._connection is not None:
                self._connection.rollback()
        except MySQLError as exc:
            raise FleetFlowError("Failed to roll back database transaction.", cause=exc) from exc

    @contextmanager
    def transaction(self) -> Iterator["DatabaseContext"]:
        """Context manager ensuring commit on success and rollback on error."""
        conn = self.connection
        already_in_tx = bool(getattr(conn, "in_transaction", False))
        if not already_in_tx:
            self.begin_transaction()
        try:
            yield self
            if not already_in_tx:
                self.commit()
        except Exception:
            if not already_in_tx:
                self.rollback()
            raise

    def fetch_all(
        self, query: str, params: Optional[Sequence[Any]] = None
    ) -> List[Dict[str, Any]]:
        """Execute a parameterized SELECT query and return all rows as dictionaries."""
        cursor = None
        try:
            cursor = self.connection.cursor(dictionary=True)
            cursor.execute(query, tuple(params) if params else ())
            return list(cursor.fetchall())
        except MySQLError as exc:
            raise FleetFlowError(
                f"Database query failed: {exc}", cause=exc
            ) from exc
        finally:
            if cursor is not None:
                cursor.close()

    def fetch_one(
        self, query: str, params: Optional[Sequence[Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """Execute a parameterized SELECT query and return a single row or None."""
        cursor = None
        try:
            cursor = self.connection.cursor(dictionary=True)
            cursor.execute(query, tuple(params) if params else ())
            return cursor.fetchone()
        except MySQLError as exc:
            raise FleetFlowError(
                f"Database query failed: {exc}", cause=exc
            ) from exc
        finally:
            if cursor is not None:
                cursor.close()

    def execute(
        self, query: str, params: Optional[Sequence[Any]] = None
    ) -> Tuple[int, int]:
        """Execute a parameterized INSERT/UPDATE/DELETE statement.

        Returns:
            Tuple of ``(affected_row_count, last_insert_id)``.
        """
        cursor = None
        try:
            cursor = self.connection.cursor()
            cursor.execute(query, tuple(params) if params else ())
            rowcount = cursor.rowcount
            last_id = cursor.lastrowid or 0
            return rowcount, last_id
        except MySQLError as exc:
            raise FleetFlowError(
                f"Database write operation failed: {exc}", cause=exc
            ) from exc
        finally:
            if cursor is not None:
                cursor.close()

    def close(self) -> None:
        """Close the managed connection if open."""
        if self._connection is not None:
            try:
                if hasattr(self._connection, "is_connected") and self._connection.is_connected():
                    self._connection.close()
            finally:
                self._connection = None
