"""Indice de stress de la végétation par zone (`idx.satellite_zone`, D20) : moyenne pondérée par
la surface des valeurs centrées réduites du NDMI des classes d'occupation du sol, restandardisée
sur la référence de la zone. Trois indices : global, forêts, cultures et prairies (avril à octobre).
Chargée depuis `data/satellite/satellite_zone.parquet` (`make satellite`).

Revision ID: 0008
Revises: 0007
Create Date: 2026-11-26
"""

from __future__ import annotations

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE idx.satellite_zone (
            zone_id         text NOT NULL REFERENCES ref.zone,
            mois            text NOT NULL CHECK (mois ~ '^[0-9]{4}-[0-9]{2}$'),
            indice          text NOT NULL CHECK (indice IN ('global', 'foret', 'culture')),
            valeur_brute    double precision,    -- moyenne pondérée des valeurs des classes
            rang            double precision,    -- rang parmi la référence (1 = le plus sec)
            n_annees_ref    integer,
            valeur          double precision,    -- valeur centrée réduite (référence de la zone)
            classe          smallint CHECK (classe BETWEEN 1 AND 7),
            couverture_pct  double precision,    -- part du poids des classes de la zone présente
            n_classes       integer,
            hors_reference  boolean NOT NULL DEFAULT false,
            detail          jsonb,
            version_methodo text NOT NULL,
            PRIMARY KEY (zone_id, mois, indice)
        );
        CREATE INDEX ON idx.satellite_zone (mois);
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE idx.satellite_zone;")
