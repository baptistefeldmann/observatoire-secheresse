"""Chargement PostGIS. Le test d'intégration demande une base PostGIS jetable, fournie par
`make test-db` (variable SECHERESSE_TEST_POSTGRES_URL). Sans elle, il est ignoré : les tests
n'exigent ni réseau ni service externe.
"""

from __future__ import annotations

import os
from datetime import date

import geopandas as gpd
import pandas as pd
import pytest
import shapely
from shapely.geometry import Point
from sqlalchemy import text

from pipeline import ingestion, referentiels
from pipeline.config import Config
from pipeline.db import chargement
from pipeline.db.connexion import moteur
from pipeline.http import ClientHttp

URL_TEST = os.environ.get("SECHERESSE_TEST_POSTGRES_URL")


def test_csv_pour_copy() -> None:
    table = gpd.GeoDataFrame(
        {"id": ["a", "b"], "json": ['{"x": 1}', None], "actif": [True, False]},
        geometry=[Point(1, 2), Point(3, 4)],
        crs=2154,
    )
    lignes = chargement.vers_csv(table, ("id", "json", "actif", "geom"), 2154).splitlines()
    assert lignes[1].startswith(r"b,\N,False,")
    geom = shapely.from_wkb(lignes[0].rsplit(",", 1)[1])
    assert shapely.get_srid(geom) == 2154 and geom.equals(Point(1, 2))


def test_csv_sans_geometrie() -> None:
    table = pd.DataFrame({"station_id": ["x"], "date": [date(2026, 9, 1)], "v": [float("nan")]})
    assert chargement.vers_csv(table, ("station_id", "date", "v"), None) == "x,2026-09-01,\\N\n"


def _zones_du_fichier(config: Config, ponderations: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "zone_id": [z.zone_id for z in config.zonage.zones],
            "ponderations": [ponderations] * len(config.zonage.zones),
        }
    )


def test_ponderations_lues_dans_la_configuration(
    config: Config, caplog: pytest.LogCaptureFixture
) -> None:
    """Les poids de zones.parquet, copiés au moment de `make referentiels`, sont ignorés au
    chargement : seuls ceux de config/zones.yaml comptent (D11, D12)."""
    perimes = '{"ips": 0.5, "spi_3": 0.5}'
    attendu = '{"ips": 0.6, "spi_3": 0.4}'
    with caplog.at_level("WARNING"):
        zones = chargement.ponderations_de_la_configuration(
            _zones_du_fichier(config, perimes), config
        )
    assert list(zones["ponderations"]) == [attendu]
    assert "périmés pour ILE_NOIRMOUTIER" in caplog.text

    caplog.clear()
    with caplog.at_level("WARNING"):
        chargement.ponderations_de_la_configuration(_zones_du_fichier(config, attendu), config)
    assert caplog.text == ""  # poids à jour : aucun avertissement


def test_ponderations_zones_differentes(config: Config) -> None:
    zones = _zones_du_fichier(config, "{}")
    zones["zone_id"] = "AUTRE_ZONE"
    with pytest.raises(ValueError, match=r"relancer make referentiels"):
        chargement.ponderations_de_la_configuration(zones, config)


@pytest.mark.skipif(URL_TEST is None, reason="SECHERESSE_TEST_POSTGRES_URL non définie")
def test_reconstruction_depuis_data(config: Config, client: ClientHttp) -> None:
    referentiels.construire(config, client, date(2026, 9, 30))
    ingestion.ingerer(config, client, date(2026, 9, 30), date(2026, 9, 1))
    base = moteur(URL_TEST)
    projet = chargement.projet_qgis(config)  # projet QGIS versionné (contenu factice)
    projet.parent.mkdir(parents=True)
    projet.write_bytes(b"PK projet")

    satellite = config.projet.chemins.data / "satellite" / "satellite_mois.parquet"
    satellite.parent.mkdir(parents=True)
    pd.DataFrame(  # une ligne de NDVI et une ligne de crue (sans classe d'occupation du sol)
        {
            "emprise": ["ILE_NOIRMOUTIER", "marais_breton"],
            "mois": ["2025-07", "2025-01"],
            "indice": ["ndvi", "crue"],
            "classe_ocs": ["pin_maritime", None],
            "valeur_brute": [-0.04, 312.5],
            "rang": [2.0, 7.0],
            "n_annees_ref": pd.array([8, 11], dtype="Int64"),
            "valeur": [-0.9, None],
            "classe": pd.array([2, pd.NA], dtype="Int64"),
            "n_pixels": pd.array([2500, pd.NA], dtype="Int64"),
            "pct_valides": [98.0, 100.0],
            "hors_reference": [False, False],
            "detail": ['{"mediane": 0.7}', '{"n_passages": 3}'],
            "version_methodo": ["D18", "D18"],
        }
    ).to_parquet(satellite)

    pd.DataFrame(  # un marais avec tendance, un sans (hivers trop peu nombreux)
        {
            "marais": ["marais_poitevin", "marais_breton"], "variante": ["fixe", "fixe"],
            "n_hivers": [11, 3], "premier_hiver": [2015, 2022], "dernier_hiver": [2025, 2024],
            "mediane_ha": [504.3, 300.0], "pente_ha_par_an": [12.8, None],
            "pente_ic95_bas": [-63.0, None], "pente_ic95_haut": [81.9, None],
            "tau_kendall": [0.09, None], "p_kendall": [0.76, None],
        }
    ).to_parquet(satellite.parent / "crue_tendance.parquet")  # fmt: skip

    pd.DataFrame(  # indice de zone : global publié, forêts sans valeur (couverture)
        {
            "zone_id": ["ILE_NOIRMOUTIER", "ILE_NOIRMOUTIER"], "mois": ["2025-07", "2025-07"],
            "indice": ["global", "foret"], "valeur_brute": [-0.6, None], "rang": [2.0, None],
            "n_annees_ref": pd.array([8, pd.NA], dtype="Int64"), "valeur": [-0.9, None],
            "classe": pd.array([2, pd.NA], dtype="Int64"), "couverture_pct": [100.0, 20.0],
            "n_classes": [10, 1], "hors_reference": [False, False],
            "detail": ['{"n_classes_attendues": 10}', '{"motif": "couverture insuffisante"}'],
            "version_methodo": ["D20", "D20"],
        }
    ).to_parquet(satellite.parent / "satellite_zone.parquet")  # fmt: skip

    effectifs = chargement.reconstruire(config, base)
    assert effectifs[chargement.PROJETS_QGIS] == 1
    assert effectifs["idx.satellite_zone"] == 2
    assert effectifs["idx.satellite_mois"] == 2
    assert effectifs["idx.crue_tendance"] == 2
    assert effectifs["ref.zone"] == 1
    with base.connect() as connexion:  # poids de la configuration, non ceux du fichier
        poids: dict[str, float] = connexion.execute(
            text("SELECT ponderations FROM ref.zone WHERE zone_id = 'ILE_NOIRMOUTIER'")
        ).scalar_one()
        assert poids == {"spi_3": 0.4, "ips": 0.6}
    assert effectifs["obs.piezo_jour"] == 9
    assert effectifs["obs.meteo_jour"] > 0
    premiere = chargement.empreinte(base)

    # « make db-rebuild reconstruit PostGIS à l'identique à partir des seuls Parquet » (SPEC §12)
    chargement.reconstruire(config, base)
    assert chargement.empreinte(base) == premiere

    with base.connect() as connexion:
        srid: list[int] = list(
            connexion.execute(text("SELECT DISTINCT ST_SRID(geom) FROM ref.station")).scalars()
        )
        assert srid == [2154]
        rattachee: str = connexion.execute(
            text("SELECT zone_id FROM ref.station WHERE station_id = 'piezo:05068X0028/SP010'")
        ).scalar_one()
        assert rattachee == "ILE_NOIRMOUTIER"
        # vues de restitution (migration 0003) : présentes, interrogeables, géométrie typée
        vues: list[str] = list(
            connexion.execute(
                text("SELECT f_table_name FROM geometry_columns WHERE f_table_schema = 'carto'")
            ).scalars()
        )
        assert sorted(vues) == [
            "v_composite_zone", "v_indice_station", "v_indice_zone", "v_onde_zone", "v_retenue",
        ]  # fmt: skip
        for vue in vues:
            connexion.execute(text(f"SELECT * FROM carto.{vue} WHERE derniere LIMIT 1")).all()
        nom, contenu = connexion.execute(
            text("SELECT name, content FROM carto.qgis_projects")
        ).one()
        assert (nom, bytes(contenu)) == ("secheresse_vendee", b"PK projet")
