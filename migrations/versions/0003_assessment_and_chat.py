"""deterministic assessment provenance and chat tables"""

import sqlalchemy as sa
from alembic import op

revision = "0003_assessment_and_chat"
down_revision = "0002_history_user_created_index"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Existing rows were produced by the former LLM route analysis. Label them
    # explicitly instead of presenting old predictions as deterministic results.
    op.add_column(
        "route_analysis_history",
        sa.Column(
            "assessment_source",
            sa.String(32),
            nullable=False,
            server_default="legacy-ai",
        ),
    )
    op.add_column(
        "route_analysis_history",
        sa.Column("assessment_version", sa.String(32), nullable=True),
    )
    op.alter_column(
        "route_analysis_history",
        "model",
        existing_type=sa.String(64),
        nullable=True,
    )
    op.alter_column(
        "route_analysis_history",
        "assessment_source",
        existing_type=sa.String(32),
        server_default=None,
    )

    op.create_table(
        "chat_conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_chat_conversations_user_created",
        "chat_conversations",
        ["user_id", "created_at"],
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "conversation_id",
            sa.Integer(),
            sa.ForeignKey("chat_conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_chat_messages_conversation_created",
        "chat_messages",
        ["conversation_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_chat_messages_conversation_created", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_index("ix_chat_conversations_user_created", table_name="chat_conversations")
    op.drop_table("chat_conversations")

    op.execute("UPDATE route_analysis_history SET model = 'legacy-ai' WHERE model IS NULL")
    op.alter_column(
        "route_analysis_history",
        "model",
        existing_type=sa.String(64),
        nullable=False,
    )
    op.drop_column("route_analysis_history", "assessment_version")
    op.drop_column("route_analysis_history", "assessment_source")
