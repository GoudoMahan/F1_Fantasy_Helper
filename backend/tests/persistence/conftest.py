from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db import Base


@pytest.fixture
def session() -> Iterator[Session]:
    # Arrange
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    # Act
    with Session(engine) as database_session:
        yield database_session

    # Assert
    Base.metadata.drop_all(engine)
