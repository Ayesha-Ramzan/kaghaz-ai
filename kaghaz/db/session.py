from pathlib import Path

from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import Session, sessionmaker


def make_sessionmaker(database_url: str) -> sessionmaker[Session]:
    url = make_url(database_url)
    if url.get_backend_name() == "sqlite" and url.database and url.database != ":memory:":
        # SQLite creates the file but not its directory (`data/` is gitignored).
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)
    return sessionmaker(create_engine(url), expire_on_commit=False)
