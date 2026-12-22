import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from mapu_api.core.database import Base
from mapu_api.modules.assignments import models as _assignment_models  # noqa: F401
from mapu_api.modules.consent import models as _consent_models  # noqa: F401
from mapu_api.modules.gappa import models as _gappa_models  # noqa: F401
from mapu_api.modules.geospatial import models as _geospatial_models  # noqa: F401
from mapu_api.modules.identity import models as _identity_models  # noqa: F401
from mapu_api.modules.imports import models as _import_models  # noqa: F401
from mapu_api.modules.organisation import models as _models  # noqa: F401
from mapu_api.modules.questionnaires import models as _questionnaire_models  # noqa: F401
from mapu_api.modules.research_summaries import models as _research_summary_models  # noqa: F401
from mapu_api.modules.surveys import models as _survey_models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
url = os.environ.get("MAPU_DATABASE_URL")
if not url:
    raise RuntimeError("MAPU_DATABASE_URL is required for Alembic operations")
config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
