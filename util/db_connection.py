"""Singleton-style database connection provider for FleetFlow."""

from typing import Any, Optional

import mysql.connector
from mysql.connector import Error as MySQLError

from exception.fleet_exceptions import FleetFlowError
from util.property_util import PropertyUtil


class DBConnection:
    """Manages the shared MySQL connection created from external properties."""

    connection: Optional[Any] = None

    @staticmethod
    def get_connection(properties_path: Optional[str] = None) -> Any:
        """Return an active MySQL connection, creating it if needed.

        Args:
            properties_path: Optional path to a properties file.

        Returns:
            Active ``mysql.connector`` connection object.

        Raises:
            FleetFlowError: If reading properties or connecting to MySQL fails.
        """
        if DBConnection.connection is not None:
            try:
                if DBConnection.connection.is_connected():
                    return DBConnection.connection
            except MySQLError:
                DBConnection.connection = None

        prop_string = PropertyUtil.get_property_string(properties_path)
        config = PropertyUtil.parse_property_string(prop_string)

        try:
            DBConnection.connection = mysql.connector.connect(
                host=config["host"],
                database=config["database"],
                user=config["user"],
                password=config["password"],
                port=config["port"],
                autocommit=False,
            )
            return DBConnection.connection
        except MySQLError as exc:
            raise FleetFlowError(
                f"Unable to connect to MySQL database '{config['database']}' "
                f"at {config['host']}:{config['port']}.",
                cause=exc,
            ) from exc

    @staticmethod
    def close_connection() -> None:
        """Close the cached connection if it is currently open."""
        if DBConnection.connection is not None:
            try:
                if DBConnection.connection.is_connected():
                    DBConnection.connection.close()
            finally:
                DBConnection.connection = None

    @staticmethod
    def create_new_connection(properties_path: Optional[str] = None) -> Any:
        """Create a dedicated connection (used for concurrent worker threads)."""
        prop_string = PropertyUtil.get_property_string(properties_path)
        config = PropertyUtil.parse_property_string(prop_string)
        try:
            return mysql.connector.connect(
                host=config["host"],
                database=config["database"],
                user=config["user"],
                password=config["password"],
                port=config["port"],
                autocommit=False,
            )
        except MySQLError as exc:
            raise FleetFlowError(
                f"Unable to open worker MySQL connection to '{config['database']}'.",
                cause=exc,
            ) from exc
