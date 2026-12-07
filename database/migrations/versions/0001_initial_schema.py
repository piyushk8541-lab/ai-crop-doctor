"""Initial AI Crop Doctor schema (7 core tables).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-07
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "farmers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=160), nullable=False, unique=True),
        sa.Column("phone", sa.String(length=24), nullable=True),
        sa.Column("password_hash", sa.String(length=256), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="farmer"),
        sa.Column("district", sa.String(length=80), nullable=False, server_default="Patna"),
        sa.Column("state", sa.String(length=80), nullable=False, server_default="Bihar"),
        sa.Column("location_lat", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("location_lng", sa.Numeric(precision=7, scale=2), nullable=True),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="hi"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_farmers_district", "farmers", ["district"])
    op.create_index("ix_farmers_role", "farmers", ["role"])

    op.create_table(
        "crops",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=40), nullable=False, unique=True),
        sa.Column("name_en", sa.String(length=80), nullable=False),
        sa.Column("name_hi", sa.String(length=80), nullable=False),
        sa.Column("scientific_name", sa.String(length=120), nullable=True),
        sa.Column("season", sa.String(length=40), nullable=False, server_default="Kharif/Rabi"),
        sa.Column("major_districts", sa.Text(), nullable=True),
        sa.Column("description_en", sa.Text(), nullable=True),
        sa.Column("description_hi", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "fields",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("farmer_id", sa.Integer(), sa.ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("crop_id", sa.Integer(), sa.ForeignKey("crops.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("area_hectares", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("crop_type", sa.String(length=60), nullable=False),
        sa.Column("district", sa.String(length=80), nullable=False, server_default="Patna"),
        sa.Column("boundary_geojson", sa.Text(), nullable=True),
        sa.Column("sowing_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_fields_farmer_id", "fields", ["farmer_id"])

    op.create_table(
        "disease_detections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("farmer_id", sa.Integer(), sa.ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("field_id", sa.Integer(), sa.ForeignKey("fields.id", ondelete="SET NULL"), nullable=True),
        sa.Column("crop_id", sa.Integer(), sa.ForeignKey("crops.id", ondelete="SET NULL"), nullable=True),
        sa.Column("crop_name", sa.String(length=80), nullable=False, server_default="Unknown"),
        sa.Column("district", sa.String(length=80), nullable=False, server_default="Patna"),
        sa.Column("disease_key", sa.String(length=120), nullable=False),
        sa.Column("disease_name", sa.String(length=160), nullable=False),
        sa.Column("disease_name_hi", sa.String(length=160), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False, server_default="unknown"),
        sa.Column("is_uncertain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("model_mode", sa.String(length=32), nullable=False, server_default="demo"),
        sa.Column("model_version", sa.String(length=40), nullable=False, server_default="v1.0-demo"),
        sa.Column("image_filename", sa.String(length=255), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=False),
        sa.Column("symptoms_en", sa.Text(), nullable=True),
        sa.Column("symptoms_hi", sa.Text(), nullable=True),
        sa.Column("treatment_en", sa.Text(), nullable=True),
        sa.Column("treatment_hi", sa.Text(), nullable=True),
        sa.Column("prevention_en", sa.Text(), nullable=True),
        sa.Column("prevention_hi", sa.Text(), nullable=True),
        sa.Column("top_predictions_json", sa.Text(), nullable=True),
        sa.Column("visual_metrics_json", sa.Text(), nullable=True),
        sa.Column("citations_json", sa.Text(), nullable=True),
        sa.Column("weather_context_json", sa.Text(), nullable=True),
        sa.Column("agent_trace_json", sa.Text(), nullable=True),
        sa.Column("requires_human_verification", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("verification_status", sa.String(length=24), nullable=False, server_default="auto"),
        sa.Column("verified_by", sa.Integer(), sa.ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("verification_notes", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_disease_detections_severity", "disease_detections", ["severity"])
    op.create_index("ix_disease_detections_verification_status", "disease_detections", ["verification_status"])
    op.create_index("ix_disease_detections_detected_at", "disease_detections", ["detected_at"])

    op.create_table(
        "advisories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("farmer_id", sa.Integer(), sa.ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("detection_id", sa.Integer(), sa.ForeignKey("disease_detections.id", ondelete="SET NULL"), nullable=True),
        sa.Column("crop_context", sa.String(length=80), nullable=True),
        sa.Column("district", sa.String(length=80), nullable=True),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="hi"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("needs_clarification", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("llm_mode", sa.String(length=40), nullable=False, server_default="verified_local_rag"),
        sa.Column("sources_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("farmer_id", sa.Integer(), sa.ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("detection_id", sa.Integer(), sa.ForeignKey("disease_detections.id", ondelete="SET NULL"), nullable=True),
        sa.Column("district", sa.String(length=80), nullable=False, server_default="Patna"),
        sa.Column("crop_name", sa.String(length=80), nullable=True),
        sa.Column("alert_type", sa.String(length=50), nullable=False),
        sa.Column("title_en", sa.String(length=180), nullable=False),
        sa.Column("title_hi", sa.String(length=180), nullable=True),
        sa.Column("message_en", sa.Text(), nullable=False),
        sa.Column("message_hi", sa.Text(), nullable=True),
        sa.Column("severity", sa.String(length=24), nullable=False, server_default="moderate"),
        sa.Column("channel", sa.String(length=32), nullable=False, server_default="in_app"),
        sa.Column("requires_human_verification", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_alerts_unread_sent", "alerts", ["is_read", "sent_at"])

    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("doc_key", sa.String(length=120), nullable=False, unique=True),
        sa.Column("crop", sa.String(length=80), nullable=False),
        sa.Column("crop_hi", sa.String(length=80), nullable=True),
        sa.Column("disease_key", sa.String(length=120), nullable=True),
        sa.Column("title_en", sa.String(length=220), nullable=False),
        sa.Column("title_hi", sa.String(length=220), nullable=True),
        sa.Column("source", sa.String(length=200), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("source_type", sa.String(length=80), nullable=False, server_default="ICAR / Government"),
        sa.Column("region", sa.String(length=160), nullable=True, server_default="Bihar"),
        sa.Column("keywords_json", sa.Text(), nullable=True),
        sa.Column("content_en", sa.Text(), nullable=False),
        sa.Column("content_hi", sa.Text(), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("knowledge_documents")
    op.drop_index("idx_alerts_unread_sent", table_name="alerts")
    op.drop_table("alerts")
    op.drop_table("advisories")
    op.drop_index("ix_disease_detections_detected_at", table_name="disease_detections")
    op.drop_index("ix_disease_detections_verification_status", table_name="disease_detections")
    op.drop_index("ix_disease_detections_severity", table_name="disease_detections")
    op.drop_table("disease_detections")
    op.drop_index("ix_fields_farmer_id", table_name="fields")
    op.drop_table("fields")
    op.drop_table("crops")
    op.drop_index("ix_farmers_role", table_name="farmers")
    op.drop_index("ix_farmers_district", table_name="farmers")
    op.drop_table("farmers")
