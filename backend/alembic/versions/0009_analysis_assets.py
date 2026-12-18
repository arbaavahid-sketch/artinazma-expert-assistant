"""Persist uploaded document text and generated image data with question ownership."""
from alembic import op
import sqlalchemy as sa

revision = "0009_analysis_assets"
down_revision = "0008_guest_identities"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "analysis_assets",
        sa.Column("question_id", sa.Integer, sa.ForeignKey("expert_questions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("customer_id", sa.Integer, nullable=False),
        sa.Column("media_type", sa.Text, nullable=False),
        sa.Column("content", sa.LargeBinary, nullable=False),
    )


def downgrade():
    op.drop_table("analysis_assets")
