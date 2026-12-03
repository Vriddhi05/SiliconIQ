import os
from pathlib import Path
from alembic import context
from sqlalchemy import engine_from_config, pool
config = context.config
target_metadata = None
db_path = Path(os.getenv("SILICONIQ_DB_PATH", ".data/siliconiq.db"))
db_path.parent.mkdir(parents=True, exist_ok=True)
config.set_main_option("sqlalchemy.url", "sqlite:///" + db_path.as_posix().replace("%", "%%"))
def run_migrations_offline():
    context.configure(url=config.get_main_option("sqlalchemy.url"), literal_binds=True, dialect_opts={"paramstyle":"named"})
    with context.begin_transaction(): context.run_migrations()
def run_migrations_online():
    connectable = engine_from_config(config.get_section(config.config_ini_section), prefix="sqlalchemy.", poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection)
        with context.begin_transaction(): context.run_migrations()
if context.is_offline_mode(): run_migrations_offline()
else: run_migrations_online()
