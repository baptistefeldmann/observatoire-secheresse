"""Tendance des crues d'hiver par marais (`idx.crue_tendance`, D16) : surface d'hiver médiane,
pente de Theil-Sen (hectares par an) avec son intervalle à 95 % et test de Kendall.
Chargée depuis `data/satellite/crue_tendance.parquet` (`make crue-mois`).

Revision ID: 0007
Revises: 0006
Create Date: 2026-11-26
"""

from __future__ import annotations

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE idx.crue_tendance (
            marais          text NOT NULL,       -- identifiant du marais (config)
            variante        text NOT NULL,       -- référence sèche publiée (D16)
            n_hivers        integer NOT NULL,
            premier_hiver   smallint NOT NULL,   -- année de décembre
            dernier_hiver   smallint NOT NULL,
            mediane_ha      double precision,
            pente_ha_par_an double precision,    -- NULL sous le nombre minimal d'hivers
            pente_ic95_bas  double precision,
            pente_ic95_haut double precision,
            tau_kendall     double precision,
            p_kendall       double precision,
            PRIMARY KEY (marais, variante)
        );
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE idx.crue_tendance;")
