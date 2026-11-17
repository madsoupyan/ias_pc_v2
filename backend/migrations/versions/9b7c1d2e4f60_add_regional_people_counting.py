"""add regional people counting

Revision ID: 9b7c1d2e4f60
Revises: fdc562f19b98
Create Date: 2026-11-05 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "9b7c1d2e4f60"
down_revision = "fdc562f19b98"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("cameras", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "region_count",
                sa.Integer(),
                nullable=False,
                server_default="0",
            )
        )
        for index in range(1, 5):
            batch_op.add_column(
                sa.Column(f"region_{index}_name", sa.String(length=80), nullable=True)
            )
            batch_op.add_column(
                sa.Column(f"region_{index}_dwell", sa.Integer(), nullable=True)
            )
            batch_op.add_column(
                sa.Column(f"region_{index}_people", sa.Integer(), nullable=True)
            )


def downgrade():
    with op.batch_alter_table("cameras", schema=None) as batch_op:
        for index in range(1, 5):
            batch_op.drop_column(f"region_{index}_people")
            batch_op.drop_column(f"region_{index}_dwell")
            batch_op.drop_column(f"region_{index}_name")
        batch_op.drop_column("region_count")
