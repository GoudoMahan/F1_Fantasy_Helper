from pathlib import Path

from app.config import Settings


def test_settings_allow_explicit_database_url_override(
    monkeypatch,
    tmp_path: Path,
) -> None:
    # Arrange
    database_url = f"sqlite+pysqlite:///{(tmp_path / 'isolated.db').as_posix()}"
    monkeypatch.setenv("F1FH_DATABASE_URL", database_url)

    # Act
    configured = Settings(_env_file=None)

    # Assert
    assert configured.database_url == database_url
