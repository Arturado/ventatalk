"""plan_type: agrega el valor 'max'

El modelo PlanType define starter | pro | max, pero la migración inicial creó
el enum como starter | pro | business y ninguna migración lo corrigió.
En una base nueva, cualquier negocio con plan 'max' fallaba al insertarse.

Revision ID: 009_plan_type_max
Revises: 008_catalog_product_url
"""
from alembic import op

revision = "009_plan_type_max"
down_revision = "008_catalog_product_url"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ADD VALUE no puede ejecutarse dentro de una transacción en algunas versiones
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE plan_type ADD VALUE IF NOT EXISTS 'max'")


def downgrade() -> None:
    # PostgreSQL no permite quitar valores de un enum; no-op intencional.
    pass
