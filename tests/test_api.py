"""API (SPEC §8.1). Validation des paramètres sans base ; réponses sur une base PostGIS jetable
fournie par `make test-db` (variable SECHERESSE_TEST_POSTGRES_URL), ignorées sans elle."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api import app as api
from api import export
from pipeline import ingestion, referentiels, schema, stockage
from pipeline.config import Config
from pipeline.db import chargement
from pipeline.db.connexion import moteur
from pipeline.http import ClientHttp

URL_TEST = os.environ.get("SECHERESSE_TEST_POSTGRES_URL")
PIEZO = "piezo:05068X0028/SP010"
SEMAINE = "2026-W39"


@pytest.fixture
def client_api(config: Config) -> Iterator[TestClient]:
    """Client sans base : la connexion est factice, une requête qui l'utilise échoue. Les
    paramètres sont validés avant tout accès à la base (erreur 422)."""
    api.app.dependency_overrides[api.config] = lambda: config
    api.app.dependency_overrides[api.connexion] = lambda: None
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def test_classes_depuis_la_configuration(client_api: TestClient) -> None:
    reponse = client_api.get("/classes")
    assert reponse.status_code == 200
    classes = reponse.json()["classes"]
    assert [c["classe"] for c in classes] == list(range(1, 8))
    assert classes[3] == {"classe": 4, "libelle": "Normal", "couleur": "#4daf4a"}


def test_dashboard_servi_par_l_api(client_api: TestClient) -> None:
    page = client_api.get("/dashboard/")
    assert page.status_code == 200 and "app.js" in page.text
    script = client_api.get("/dashboard/app.js")
    assert script.status_code == 200 and "javascript" in script.headers["content-type"]


@pytest.mark.parametrize(
    "chemin",
    [
        "/zones?semaine=2026-W54",
        "/zones?semaine=2026-39",
        "/zones/Z/series?indice=pluie",
        "/stations?source=puits",
        "/semaines/2026-W60/synthese",
        "/stations/piezo:X/series?debut=hier",
        "/satellite/mois/2026-13",
        "/satellite/zones/Z/series?classe_ocs=pin_maritime&indice=evi",
        "/satellite/zones/Z/series",  # classe d'occupation du sol obligatoire
        "/satellite/zones/Z/series?classe_ocs=pin_maritime&debut=2026",
        "/satellite/zones/Z/indice?fin=2026",
    ],
)
def test_parametres_invalides(client_api: TestClient, chemin: str) -> None:
    assert client_api.get(chemin).status_code == 422


# --- Sur une base jetable --------------------------------------------------------------------


def _indices_synthetiques(config: Config) -> None:
    """Quelques indices de la semaine pour la zone et le piézomètre des fixtures."""
    dossier = config.projet.chemins.data / "indices"
    commun = {"semaine": SEMAINE, "version_methodo": "D9"}
    tables: dict[str, tuple[dict[str, str], list[str], list[dict[str, object]]]] = {
        "indice_station": (schema.IDX_STATION, ["station_id", "semaine", "indice"], [
            {**commun, "station_id": PIEZO, "indice": "ips", "valeur": -1.5, "classe": 1,
             "periode_ref": "1991-2020", "hors_reference": False,
             "date_mesure": date(2026, 9, 25), "dans_composite": True},
        ]),
        "indice_zone": (schema.IDX_ZONE, ["zone_id", "semaine", "indice"], [
            {**commun, "zone_id": "ILE_NOIRMOUTIER", "indice": "spi_3", "valeur": -2.0,
             "classe": 1, "n_stations": None, "detail": "{}"},
        ]),
        "composite_zone": (schema.IDX_COMPOSITE, ["zone_id", "semaine"], [
            {**commun, "zone_id": "ILE_NOIRMOUTIER", "valeur": -1.7, "classe": 1,
             "detail": json.dumps({"n_composantes": 2, "partiel": False, "manquantes": []})},
        ]),
    }  # fmt: skip
    for nom, (colonnes, cles, lignes) in tables.items():
        table = schema.normaliser_observations(pd.DataFrame(lignes), colonnes, cles)
        stockage.ecrire_parquet(table, dossier / f"{nom}_2026.parquet")
    _satellite_synthetique(config)
    enveloppe = pd.DataFrame(
        [{"station_id": PIEZO, "indice": "ips", "pas": "mois", "periode": 9, "minimum": 0.5,
          "mediane": 1.0, "maximum": 1.5, "n_annees": 20, "periode_ref": "1991-2020",
          "hors_reference": False}]
    )  # fmt: skip
    normales = config.projet.chemins.data / "normales"
    stockage.ecrire_parquet(enveloppe, normales / "enveloppe_station.parquet")


def _satellite_synthetique(config: Config) -> None:
    """Deux mois de NDVI (dont un provisoire) pour la zone des fixtures, et un hiver de crue."""

    def ligne(
        emprise: str, mois: str, indice: str, classe_ocs: str | None, **valeurs: object
    ) -> dict[str, object]:
        base: dict[str, object] = {
            "emprise": emprise, "mois": mois, "indice": indice, "classe_ocs": classe_ocs,
            "valeur_brute": None, "rang": None, "n_annees_ref": None, "valeur": None,
            "classe": None, "n_pixels": None, "pct_valides": 100.0, "hors_reference": False,
            "version_methodo": "D20",
        }  # fmt: skip
        return base | valeurs

    zone = "ILE_NOIRMOUTIER"
    lignes = [
        ligne(zone, "2026-06", "ndvi", "pin_maritime", valeur_brute=-0.02, rang=3.0, n_annees_ref=8,
              valeur=-0.4, classe=3, n_pixels=2500, hors_reference=True,
              detail=json.dumps({"mediane": 0.7, "mediane_ref": 0.72, "n_valides": 2400})),
        ligne(zone, "2026-07", "ndvi", "pin_maritime", valeur_brute=-0.09, rang=1.0, n_annees_ref=8,
              valeur=-1.8, classe=1, n_pixels=2500, hors_reference=True,
              detail=json.dumps({"mediane": 0.6, "mediane_ref": 0.69, "n_valides": 2300,
                                 "provisoire": True})),
        ligne(zone, "2026-07", "ndvi", "orge", pct_valides=40.0, n_pixels=179,
              detail=json.dumps({"mediane": 0.5, "mediane_ref": 0.5, "n_valides": 70,
                                 "motif": "groupe trop petit", "provisoire": True})),
        ligne(zone, "2026-07", "ndmi", "pin_maritime", valeur_brute=-0.05, rang=2.0, n_annees_ref=8,
              valeur=-1.1, classe=2, n_pixels=2500, hors_reference=True,
              detail=json.dumps({"mediane": 0.3, "mediane_ref": 0.35, "n_valides": 2300,
                                 "provisoire": True})),
        ligne("marais_poitevin", "2026-01", "crue", None, valeur_brute=907.9, rang=9.0,
              n_annees_ref=11, hors_reference=True,
              detail=json.dumps({"mediane_ref": 505.4, "n_passages": 4,
                                 "regimes": {"mouille": 700.0, "intermediaire": 120.5,
                                             "desseche": 70.0, "autres": 9.0}})),
    ]  # fmt: skip
    zone_indice = pd.DataFrame(  # indice de zone (D20) : global en juillet 2026, forêts sans valeur
        [
            {"zone_id": zone, "mois": "2026-07", "indice": "global", "valeur_brute": -0.7,
             "rang": 1.0, "n_annees_ref": 8, "valeur": -1.5, "classe": 1, "couverture_pct": 100.0,
             "n_classes": 2, "hors_reference": True, "version_methodo": "D20",
             "detail": json.dumps({"provisoire": True})},
            {"zone_id": zone, "mois": "2026-07", "indice": "foret", "valeur_brute": None,
             "rang": None, "n_annees_ref": None, "valeur": None, "classe": None,
             "couverture_pct": 10.0, "n_classes": 1, "hors_reference": False,
             "version_methodo": "D20",
             "detail": json.dumps({"motif": "couverture insuffisante", "provisoire": True})},
            {"zone_id": zone, "mois": "2026-06", "indice": "global", "valeur_brute": -0.2,
             "rang": 3.0, "n_annees_ref": 8, "valeur": -0.4, "classe": 3, "couverture_pct": 100.0,
             "n_classes": 2, "hors_reference": True, "version_methodo": "D20",
             "detail": json.dumps({})},
        ]
    ).astype({"n_annees_ref": "Int64", "classe": "Int64"})  # fmt: skip
    stockage.ecrire_parquet(
        zone_indice, config.projet.chemins.data / "satellite" / "satellite_zone.parquet"
    )
    tendance = pd.DataFrame(
        [{"marais": "marais_poitevin", "variante": "fixe", "n_hivers": 11, "premier_hiver": 2015,
          "dernier_hiver": 2025, "mediane_ha": 504.3, "pente_ha_par_an": 12.8,
          "pente_ic95_bas": -63.0, "pente_ic95_haut": 81.9, "tau_kendall": 0.09, "p_kendall": 0.76}]
    )  # fmt: skip
    stockage.ecrire_parquet(
        tendance, config.projet.chemins.data / "satellite" / "crue_tendance.parquet"
    )
    table = pd.DataFrame(lignes).astype(
        {"n_annees_ref": "Int64", "classe": "Int64", "n_pixels": "Int64"}
    )
    stockage.ecrire_parquet(
        table, config.projet.chemins.data / "satellite" / "satellite_mois.parquet"
    )


@pytest.fixture
def client_base(config: Config, client: ClientHttp, client_api: TestClient) -> TestClient:
    if URL_TEST is None:
        pytest.skip("SECHERESSE_TEST_POSTGRES_URL non définie")
    referentiels.construire(config, client, date(2026, 9, 30))
    ingestion.ingerer(config, client, date(2026, 9, 30), date(2026, 9, 1))
    _indices_synthetiques(config)
    base = moteur(URL_TEST)
    chargement.reconstruire(config, base)
    api.app.dependency_overrides.pop(api.connexion)  # vraie connexion, sur la base jetable
    api.app.dependency_overrides[api.moteur] = lambda: base
    return client_api


def test_zones_en_geojson_wgs84(client_base: TestClient) -> None:
    collection = client_base.get("/zones").json()
    assert collection["type"] == "FeatureCollection" and len(collection["features"]) == 1
    zone = collection["features"][0]
    assert zone["properties"]["semaine"] == SEMAINE  # dernière semaine par défaut
    assert (zone["properties"]["classe"], zone["properties"]["n_composantes"]) == (1, 2)
    longitude, latitude = zone["geometry"]["coordinates"][0][0][0]
    assert -3 < longitude < -1 and 46 < latitude < 48  # degrés, et non Lambert 93


def test_recurrence(client_base: TestClient) -> None:
    r = client_base.get("/recurrence").json()
    assert r["derniere_semaine"] == SEMAINE and r["annee_incomplete"] == 2026
    assert r["part_attendue_classe_1"] == pytest.approx(0.1003, abs=1e-4)
    assert r["part_attendue_classes_1_2"] == pytest.approx(0.2005, abs=1e-4)
    (zone,) = r["zones"]
    assert zone["zone_id"] == "ILE_NOIRMOUTIER" and zone["annees"] == [
        {"annee": 2026, "n_semaines": 1, "n_classe_1": 1, "n_classes_1_2": 1, "n_partielles": 0}
    ]


def test_zone_sans_indice_cette_semaine(client_base: TestClient) -> None:
    zone = client_base.get("/zones?semaine=2020-W10").json()["features"][0]
    assert zone["properties"]["valeur"] is None and zone["properties"]["zone_id"]


def test_series_de_zone(client_base: TestClient) -> None:
    composite = client_base.get("/zones/ILE_NOIRMOUTIER/series").json()
    assert [p["semaine"] for p in composite["points"]] == [SEMAINE]
    spi = client_base.get("/zones/ILE_NOIRMOUTIER/series?indice=spi_3").json()
    assert spi["points"][0]["valeur"] == -2.0
    assert client_base.get("/zones/AILLEURS/series").status_code == 404


def test_stations_et_serie(client_base: TestClient) -> None:
    piezos = client_base.get("/stations?source=piezo").json()["features"]
    avec_indice = next(f for f in piezos if f["properties"]["station_id"] == PIEZO)
    assert avec_indice["properties"]["classe"] == 1
    serie = client_base.get(f"/stations/{PIEZO}/series").json()
    assert serie["chronique"]["grandeur"] == "niveau_ngf" and serie["chronique"]["points"]
    assert serie["indices"][0]["semaine"] == SEMAINE
    assert serie["enveloppe"]["pas"] == "mois" and serie["enveloppe"]["points"][0]["mediane"] == 1.0
    assert client_base.get("/stations/piezo:INCONNU/series").status_code == 404


def test_synthese_de_la_semaine(client_base: TestClient) -> None:
    synthese = client_base.get(f"/semaines/{SEMAINE}/synthese").json()
    assert synthese["composite"]["repartition"] == {"1": 1}
    assert synthese["composite"]["zones_seches"] == 1
    assert synthese["fin"] == "2026-09-27"
    assert client_base.get("/semaines/2020-W10/synthese").status_code == 404
    assert client_base.get("/").json()["derniere_semaine"] == SEMAINE


# --- Export statique (GitHub Pages) ----------------------------------------------------------


def test_dernier_releve_au_dimanche() -> None:
    points = [{"date": "2026-09-20", "valeur": 1}, {"date": "2026-09-25", "valeur": 2},
              {"date": "2026-10-05", "valeur": 3}]  # fmt: skip
    semaines = ["2026-W37", "2026-W38", "2026-W39", "2026-W40"]
    resultat = export.derniers_au_dimanche(points, semaines)
    assert "2026-W37" not in resultat  # aucun relevé avant le 13 septembre
    assert [resultat[s]["valeur"] for s in semaines[1:]] == [1, 2, 2]  # le 5/10 est en W41


def test_satellite_accueil_et_mois(client_base: TestClient) -> None:
    accueil = client_base.get("/satellite").json()
    assert accueil["derniere"] == "2026-07" and accueil["mois"] == ["2026-07", "2026-06"]
    assert accueil["provisoires"] == ["2026-07"] and accueil["version_methodo"] == "D20"
    assert "pin_maritime" in {c["id"] for c in accueil["classes_ocs"]}
    assert [m["id"] for m in accueil["marais"]] == ["marais_poitevin", "marais_breton"]
    assert accueil["references"]["ndvi_ndmi"] == {"debut": 2018, "fin": 2025}
    assert accueil["indice_zone"]["indice"] == "ndmi"
    assert accueil["indice_zone"]["mois"] == [4, 5, 6, 7, 8, 9, 10]
    assert [i["id"] for i in accueil["indice_zone"]["indices"]] == ["global", "foret", "culture"]
    lignes = client_base.get("/satellite/mois/2026-07").json()["lignes"]
    assert [(r["indice"], r["classe_ocs"]) for r in lignes] == [
        ("ndmi", "pin_maritime"), ("ndvi", "orge"), ("ndvi", "pin_maritime"),
    ]  # la crue n'est pas un indice de zone  # fmt: skip
    pin = next(r for r in lignes if r["indice"] == "ndvi" and r["classe_ocs"] == "pin_maritime")
    assert (pin["classe"], pin["rang"], pin["mediane_ref"], pin["provisoire"]) == (
        1,
        1.0,
        0.69,
        True,
    )
    orge = next(r for r in lignes if r["classe_ocs"] == "orge")
    assert orge["motif"] == "groupe trop petit" and orge["classe"] is None
    zones = client_base.get("/satellite/mois/2026-07").json()["zones"]
    assert [(z["indice"], z["classe"]) for z in zones] == [("foret", None), ("global", 1)]
    assert zones[1]["rang"] == 1.0 and zones[1]["provisoire"] is True
    assert zones[0]["motif"] == "couverture insuffisante"
    assert client_base.get("/satellite/mois/2019-07").status_code == 404


def test_satellite_indice_de_zone(client_base: TestClient) -> None:
    indice = client_base.get("/satellite/zones/ILE_NOIRMOUTIER/indice").json()
    assert set(indice["series"]) == {"global", "foret", "culture"}
    assert [p["mois"] for p in indice["series"]["global"]] == ["2026-06", "2026-07"]
    assert indice["series"]["culture"] == [] and "indice" not in indice["series"]["global"][0]
    borne = client_base.get("/satellite/zones/ILE_NOIRMOUTIER/indice?debut=2026-07").json()
    assert [p["mois"] for p in borne["series"]["global"]] == ["2026-07"]
    assert client_base.get("/satellite/zones/INCONNUE/indice").status_code == 404


def test_satellite_serie_et_crue(client_base: TestClient) -> None:
    serie = client_base.get(
        "/satellite/zones/ILE_NOIRMOUTIER/series?classe_ocs=pin_maritime&indice=ndvi"
    ).json()
    assert [p["mois"] for p in serie["points"]] == ["2026-06", "2026-07"]
    assert serie["libelle"] and serie["points"][0]["provisoire"] is None
    borne = client_base.get(
        "/satellite/zones/ILE_NOIRMOUTIER/series?classe_ocs=pin_maritime&debut=2026-07"
    ).json()
    assert [p["mois"] for p in borne["points"]] == ["2026-07"]
    assert client_base.get("/satellite/zones/INCONNUE/series?classe_ocs=orge").status_code == 404
    assert client_base.get(
        "/satellite/zones/ILE_NOIRMOUTIER/series?classe_ocs=quinoa"
    ).status_code == 404  # fmt: skip
    crue = client_base.get("/satellite/crue").json()
    assert crue["reference"] == {"debut": 2015, "fin": 2025}
    poitevin, breton = crue["marais"]
    assert poitevin["id"] == "marais_poitevin" and breton["points"] == []
    assert (
        poitevin["tendance"]["pente_ha_par_an"] == 12.8 and poitevin["tendance"]["n_hivers"] == 11
    )
    assert "marais" not in poitevin["tendance"] and breton["tendance"] is None
    assert (poitevin["points"][0]["valeur_brute"], poitevin["points"][0]["n_passages"]) == (
        907.9,
        4,
    )
    assert poitevin["points"][0]["regimes"] == {
        "mouille": 700.0, "intermediaire": 120.5, "desseche": 70.0, "autres": 9.0,
    }  # fmt: skip


def test_page_statique_non_indexee() -> None:
    html = (api.DASHBOARD / "index.html").read_text(encoding="utf-8")
    statique = export.page_statique(html)
    assert '<meta name="robots" content="noindex, nofollow">' in statique
    assert "window.OBSERVATOIRE = { statique: true }" in statique
    assert export.nom_fichier("piezo:05634X0013/SF3") == "piezo_05634X0013_SF3"


def test_export_du_site(client_base: TestClient, tmp_path: Path) -> None:
    sortie = tmp_path / "pages"
    tailles = export.exporter(sortie, client_base)
    assert tailles["contours"] > 0 and (sortie / ".nojekyll").exists()
    semaine = json.loads((sortie / "donnees" / "semaines" / "2026.json").read_text())[SEMAINE]
    assert semaine["zones"]["ILE_NOIRMOUTIER"]["classe"] == 1
    assert semaine["stations"][PIEZO]["valeur"] == -1.5
    assert semaine["synthese"]["composite"]["zones_seches"] == 1
    stations = json.loads((sortie / "donnees" / "stations.geojson").read_text())
    fichier = next(f["properties"]["fichier"] for f in stations["features"]
                   if f["properties"]["station_id"] == PIEZO)  # fmt: skip
    serie = json.loads((sortie / "donnees" / "series" / "stations" / f"{fichier}.json").read_text())
    assert serie["chronique"]["points"] and serie["enveloppe"]["pas"] == "mois"
    # brique satellite : mois par année, séries par zone, crue ; pages et scripts copiés
    satellite = sortie / "donnees" / "satellite"
    assert json.loads((satellite / "accueil.json").read_text())["derniere"] == "2026-07"
    mois = json.loads((satellite / "mois" / "2026.json").read_text())
    assert sorted(mois) == ["2026-06", "2026-07"]
    global_ = next(r for r in mois["2026-07"] if r["indice"] == "global")  # indice de zone
    assert (global_["classe"], global_["couverture_pct"]) == (1, 100.0)
    assert "classe_ocs" not in global_
    pin = next(
        r for r in mois["2026-07"] if r["indice"] == "ndvi" and r["classe_ocs"] == "pin_maritime"
    )
    assert (pin["classe"], pin["n_pixels"]) == (1, 2500)
    series = json.loads((satellite / "series" / "ILE_NOIRMOUTIER.json").read_text())
    assert [p["mois"] for p in series["ndvi"]["pin_maritime"]] == ["2026-06", "2026-07"]
    assert "n_pixels" not in series["ndvi"]["pin_maritime"][0]  # seulement dans les lignes du mois
    assert [p["mois"] for p in series["zone"]["global"]] == ["2026-06", "2026-07"]
    assert json.loads((satellite / "crue.json").read_text())["marais"][0]["points"]
    for fichier in ("satellite.html", "satellite.js", "commun.js"):
        assert (sortie / fichier).exists()
    assert "statique: true" in (sortie / "satellite.html").read_text()
