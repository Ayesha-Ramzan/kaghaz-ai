from alembic import context

from kaghaz.config import get_settings
from kaghaz.db import Base, make_sessionmaker

url = context.config.get_main_option("sqlalchemy.url") or get_settings().database_url
engine = make_sessionmaker(url).kw["bind"]

with engine.connect() as connection:
    context.configure(
        connection=connection, target_metadata=Base.metadata, render_as_batch=True
    )
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
