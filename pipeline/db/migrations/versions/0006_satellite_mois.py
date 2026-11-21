"""Agrégats mensuels de la brique satellite (`idx.satellite_mois`, D18) : NDVI et NDMI par zone et
par classe d'occupation du sol (anomalie, rang, classe), surface de crue par marais (hectares,
rang).
Chargée depuis `data/satellite/satellite_mois.parquet` (`make satellite`).

`emprise` désigne une zone du projet pour le NDVI et le NDMI, un marais de la configuration pour la
crue : pas de clé étrangère vers `ref.zone`. Hors composite (`idx.composite_zone` n'en dépend pas).

Revision ID: 0006
Revises: 0005
Create Date: 2026-11-21
"""

from __future__ import annotations

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE idx.satellite_mois (
            emprise         text NOT NULL,       -- zone_id (NDVI, NDMI) ou marais (crue)
            mois            text NOT NULL CHECK (mois ~ '^[0-9]{4}-[0-9]{2}$'),
            indice          text NOT NULL CHECK (indice IN ('ndvi', 'ndmi', 'crue')),
            classe_ocs      text,                -- NULL pour la crue
            valeur_brute    double precision,    -- anomalie (NDVI, NDMI) ou surface de crue en ha
            rang            double precision,    -- 1 = la plus sèche (ou la moins inondée)
            n_annees_ref    integer,
            valeur          double precision,    -- valeur centrée réduite (NDVI, NDMI seulement)
            classe          smallint CHECK (classe BETWEEN 1 AND 7),
            n_pixels        integer,
            pct_valides     double precision,
            hors_reference  boolean NOT NULL DEFAULT false,
            detail          jsonb,
            version_methodo text NOT NULL
        );
        -- une clé primaire n'admet pas de NULL : la crue n'a pas de classe d'occupation du sol
        CREATE UNIQUE INDEX ON idx.satellite_mois (emprise, mois, indice, coalesce(classe_ocs, ''));
        CREATE INDEX ON idx.satellite_mois (mois);
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE idx.satellite_mois;")
