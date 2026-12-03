"""Create local evidence and scenario event tables."""
from alembic import op
import sqlalchemy as sa
revision = "0001_evidence"
down_revision = None
branch_labels = None
depends_on = None
def upgrade():
    op.execute(sa.text("CREATE TABLE IF NOT EXISTS evidence (id VARCHAR PRIMARY KEY, asset_id VARCHAR NOT NULL, kind VARCHAR NOT NULL, created_at VARCHAR NOT NULL, sha256 VARCHAR(64) NOT NULL, payload TEXT NOT NULL)"))
    op.execute(sa.text("CREATE INDEX IF NOT EXISTS ix_evidence_asset_created ON evidence (asset_id, created_at)"))
    op.execute(sa.text("CREATE TABLE IF NOT EXISTS scenarios (id VARCHAR PRIMARY KEY, asset_id VARCHAR NOT NULL, created_at VARCHAR NOT NULL, seed INTEGER NOT NULL, payload TEXT NOT NULL)"))
    op.execute(sa.text("CREATE INDEX IF NOT EXISTS ix_scenarios_created ON scenarios (created_at)"))
def downgrade():
    op.drop_index("ix_scenarios_created", table_name="scenarios")
    op.drop_table("scenarios")
    op.drop_index("ix_evidence_asset_created", table_name="evidence")
    op.drop_table("evidence")
