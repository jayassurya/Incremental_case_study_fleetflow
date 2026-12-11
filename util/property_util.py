"""Property file loader for FleetFlow database configuration."""

from pathlib import Path
from typing import Dict, Optional

from exception.fleet_exceptions import FleetFlowError


class PropertyUtil:
    """Reads database connection properties from an external .properties file."""

    _DEFAULT_PROPERTIES_PATH: Path = Path(__file__).resolve().parent / "db.properties"
    _REQUIRED_KEYS = ("hostname", "dbname", "username", "password", "port")

    @staticmethod
    def get_property_string(properties_path: Optional[str] = None) -> str:
        """Read database connection settings and return a formatted connection string.

        Args:
            properties_path: Optional override path to the ``db.properties`` file.

        Returns:
            Semicolon-delimited connection string containing hostname, dbname,
            username, password, and port.

        Raises:
            FleetFlowError: If the properties file cannot be read or lacks required keys.
        """
        path = Path(properties_path) if properties_path else PropertyUtil._DEFAULT_PROPERTIES_PATH
        try:
            raw_lines = path.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            raise FleetFlowError(
                f"Failed to read database properties file at '{path}'.",
                cause=exc,
            ) from exc

        props: Dict[str, str] = {}
        for line in raw_lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or stripped.startswith(";"):
                continue
            if "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            props[key.strip().lower()] = value.strip()

        missing = [key for key in PropertyUtil._REQUIRED_KEYS if key not in props]
        if missing:
            raise FleetFlowError(
                f"Missing required database properties in '{path}': {', '.join(missing)}"
            )

        try:
            port_num = int(props["port"])
            if port_num <= 0 or port_num > 65535:
                raise ValueError(f"Port out of range: {port_num}")
        except ValueError as exc:
            raise FleetFlowError(
                f"Invalid port value '{props['port']}' in '{path}'.",
                cause=exc,
            ) from exc

        return (
            f"hostname={props['hostname']};"
            f"dbname={props['dbname']};"
            f"username={props['username']};"
            f"password={props['password']};"
            f"port={port_num}"
        )

    @staticmethod
    def parse_property_string(property_string: str) -> Dict[str, object]:
        """Parse a connection string produced by ``get_property_string`` into connector kwargs."""
        parsed: Dict[str, str] = {}
        for token in property_string.split(";"):
            if "=" in token:
                key, value = token.split("=", 1)
                parsed[key.strip()] = value.strip()

        return {
            "host": parsed["hostname"],
            "database": parsed["dbname"],
            "user": parsed["username"],
            "password": parsed["password"],
            "port": int(parsed["port"]),
        }
