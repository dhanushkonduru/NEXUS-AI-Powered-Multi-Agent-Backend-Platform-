"""Initial schema — Phase 1 + Phase 2 tables.

Revision ID: 001_initial_schema
Revises: -
Create Date: 2026-03-08

Creates all NEXUS tables:
- users: Platform users with hashed API keys
- pipelines: Reusable pipeline configurations (DAG of agents)
- pipeline_runs: Individual pipeline executions with full status tracking
- agent_runs: Audit records for individual agent executions
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = "001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── Users ────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_api_key", sa.String(512), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=True),
        sa.Column("display_name", sa.String(100), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"])

    # ── Pipelines ────────────────────────────────────────────
    op.create_table(
        "pipelines",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("config_json", postgresql.JSONB(), server_default="{}", nullable=False,
                  comment="DAG definition: nodes, edges, parallel groups"),
        sa.Column("version", sa.Integer(), server_default="1", nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=op.f("fk_pipelines_created_by_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pipelines")),
    )

    # ── Pipeline Runs ────────────────────────────────────────
    op.create_table(
        "pipeline_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("pipeline_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.Enum("PENDING", "RUNNING", "PAUSED", "COMPLETED", "FAILED", "CANCELLED",
                                    name="pipeline_status"), server_default="PENDING", nullable=True),
        sa.Column("input_data", postgresql.JSONB(), server_default="{}", nullable=False,
                  comment="User-supplied input for this run (e.g. topic, params)"),
        sa.Column("final_output", postgresql.JSONB(), nullable=True,
                  comment="Aggregated output after all agents complete"),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("total_tokens_used", sa.Integer(), server_default="0", nullable=True),
        sa.Column("total_duration_ms", sa.Integer(), server_default="0", nullable=True),
        sa.Column("celery_task_id", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["pipeline_id"], ["pipelines.id"],
                                name=op.f("fk_pipeline_runs_pipeline_id_pipelines"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pipeline_runs")),
    )
    op.create_index(op.f("ix_pipeline_runs_pipeline_id"), "pipeline_runs", ["pipeline_id"])
    op.create_index(op.f("ix_pipeline_runs_status"), "pipeline_runs", ["status"])
    op.create_index(op.f("ix_pipeline_runs_celery_task_id"), "pipeline_runs", ["celery_task_id"])

    # ── Agent Runs ───────────────────────────────────────────
    op.create_table(
        "agent_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("pipeline_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_name", sa.String(100), nullable=False),
        sa.Column("status", sa.Enum("PENDING", "RUNNING", "COMPLETED", "FAILED", "RETRYING", "SKIPPED",
                                    name="agent_status"), server_default="PENDING", nullable=True),
        sa.Column("input_data", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column("output_data", postgresql.JSONB(), nullable=True),
        sa.Column("tokens_used", sa.Integer(), server_default="0", nullable=True),
        sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("retry_count", sa.Integer(), server_default="0", nullable=True),
        sa.Column("quality_score", sa.Float(), nullable=True,
                  comment="Self-evaluation score (0-1) used for conditional routing"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["pipeline_run_id"], ["pipeline_runs.id"],
                                name=op.f("fk_agent_runs_pipeline_run_id_pipeline_runs"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_runs")),
    )
    op.create_index(op.f("ix_agent_runs_pipeline_run_id"), "agent_runs", ["pipeline_run_id"])
    op.create_index(op.f("ix_agent_runs_agent_name"), "agent_runs", ["agent_name"])


def downgrade() -> None:
    op.drop_table("agent_runs")
    op.drop_table("pipeline_runs")
    op.drop_table("pipelines")
    op.drop_table("users")
    op.execute("DROP TYPE IF EXISTS agent_status")
    op.execute("DROP TYPE IF EXISTS pipeline_status")
