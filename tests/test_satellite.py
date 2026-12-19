"""Agrégats de la brique satellite (V2.3) : médiane par histogramme, rang dans la référence,
règles 2 et 3, surfaces de crue. Aucun raster réel : tableaux synthétiques."""

from __future__ import annotations

import json
from collections.abc import Sequence

import numpy as np
import pandas as pd
import pytest

from pipeline.config import Config
from pipeline.indices import satellite


def test_mediane_par_histogramme_egale_numpy() -> None:
    rng = np.random.default_rng(1)
    cles = rng.integers(0, 5, 2000)
    valeurs = rng.integers(-3000, 9500, 2000).astype(np.int16)
    med, n = satellite.medianes_par_groupe(cles, valeurs, 7)
    for g in range(5):
        assert med[g] == pytest.approx(np.median(valeurs[cles == g]) / 10000)
        assert n[g] == (cles == g).sum()
    assert np.isnan(med[5]) and np.isnan(med[6]) and n[5] == 0  # groupes vides


def test_mediane_effectif_pair_moyenne_des_deux_valeurs_centrales() -> None:
    med, _ = satellite.medianes_par_groupe(
        np.zeros(4, dtype=int), np.array([1000, 2000, 3000, 9000], dtype=np.int16), 1
    )
    assert med[0] == pytest.approx(0.25)


def test_rang_annee_de_la_reference_sans_double_compte() -> None:
    ref = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8])
    rang, z = satellite._rang_dans(0.1, ref, dans_reference=True)
    assert rang == 1
    assert z == pytest.approx(-1.48, abs=0.01)  # (1 − 0,44) / 8,12 = 0,069
    # hors référence : la valeur est ajoutée à l'échantillon (D9)
    rang_h, z_h = satellite._rang_dans(0.05, ref, dans_reference=False)
    assert rang_h == 1 and z_h == pytest.approx(-1.48 - 0.0, abs=0.12)


def _serie(valeurs: dict[int, float], annee_ref: tuple[int, int] = (2018, 2025)) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "zone_id": "Z",
            "classe_ocs": "pin",
            "indice": "ndvi",
            "annee": list(valeurs),
            "mois_civil": 7,
            "mediane": list(valeurs.values()),
            "publie": True,
        }
    )


def test_classer_serie_anomalie_rang_et_hors_reference(config: Config) -> None:
    valeurs = {2018 + k: 0.70 + 0.01 * k for k in range(8)}  # 8 années de référence
    valeurs[2026] = 0.60
    t = _serie(valeurs)
    r = satellite.classer_serie(
        config, t, ["zone_id", "classe_ocs", "indice"], "mediane", (2018, 2025), 6
    )
    mediane = np.median([v for a, v in valeurs.items() if a <= 2025])
    seche = r[r["annee"] == 2026].iloc[0]
    assert seche["mediane_ref"] == pytest.approx(mediane)
    assert seche["anomalie"] == pytest.approx(0.60 - mediane)
    assert bool(seche["hors_reference"]) and seche["rang"] == 1
    plus_basse_ref = r[r["annee"] == 2018].iloc[0]
    assert not plus_basse_ref["hors_reference"] and plus_basse_ref["rang"] == 1
    assert plus_basse_ref["n_annees_ref"] == 8


def test_reference_insuffisante_pas_de_rang(config: Config) -> None:
    t = _serie({2018: 0.7, 2019: 0.71, 2020: 0.72, 2026: 0.5})  # 3 années < 6
    r = satellite.classer_serie(
        config, t, ["zone_id", "classe_ocs", "indice"], "mediane", (2018, 2025), 6
    )
    assert r["rang"].isna().all() and r["anomalie"].isna().all()


def test_ligne_non_publiee_ignoree_de_la_reference(config: Config) -> None:
    valeurs = {2018 + k: 0.70 + 0.01 * k for k in range(8)}
    t = _serie(valeurs)
    t.loc[t["annee"] == 2025, "publie"] = False
    r = satellite.classer_serie(
        config, t, ["zone_id", "classe_ocs", "indice"], "mediane", (2018, 2025), 6
    )
    assert r.loc[r["annee"] == 2025, "rang"].isna().all()
    assert (r.loc[r["annee"] != 2025, "n_annees_ref"] == 7).all()


def test_crue_publiee_de_decembre_a_mars_seulement(config: Config) -> None:
    lignes = []
    for annee in range(2015, 2027):
        for mois in range(1, 13):
            lignes.append(
                {
                    "marais": "marais_poitevin",
                    "variante": "fixe",
                    "mois": f"{annee}-{mois:02d}",
                    "surface_ha": 100.0 + annee - 2015 + mois,
                    "n_passages": 3,
                    "pct_valides": 100.0,
                }
            )
    sortie = satellite._crue(config, pd.DataFrame(lignes))
    assert set(sortie["mois"].str[5:7]) == {"12", "01", "02", "03"}
    assert (sortie["indice"] == "crue").all() and sortie["classe"].isna().all()
    derniere = sortie[sortie["mois"] == "2025-12"].iloc[0]
    assert derniere["valeur_brute"] == 100 + 10 + 12 and derniere["rang"] == 11  # la plus haute
    assert bool(sortie.loc[sortie["mois"] == "2026-01", "hors_reference"].iloc[0])


def _crue_avec_regimes() -> pd.DataFrame:
    lignes = []
    for marais, avec in (("marais_poitevin", True), ("marais_breton", False)):
        for annee in range(2015, 2027):
            for mois in (12, 1):
                ligne = {
                    "marais": marais, "variante": "fixe", "mois": f"{annee}-{mois:02d}",
                    "surface_ha": 100.0, "n_passages": 3, "pct_valides": 100.0,
                    "ha_mouille": 60.04 if avec else np.nan,
                    "ha_intermediaire": 25.0 if avec else np.nan,
                    "ha_desseche": 10.0 if avec else np.nan,
                    "ha_autres": 4.0 if avec else np.nan,
                }  # fmt: skip
                lignes.append(ligne)
    lignes[0]["ha_desseche"] = np.nan  # un mois à régimes incomplets : pas de détail
    return pd.DataFrame(lignes)


def test_crue_par_regime_du_marais_poitevin_seulement(config: Config) -> None:
    sortie = satellite._crue(config, _crue_avec_regimes())
    detail = sortie.assign(d=sortie["detail"].map(json.loads))
    poitevin = detail[detail["emprise"] == "marais_poitevin"]
    assert poitevin["d"].iloc[1]["regimes"] == {
        "mouille": 60.0, "intermediaire": 25.0, "desseche": 10.0, "autres": 4.0,
    }  # fmt: skip
    assert "regimes" not in poitevin["d"].iloc[0]  # un régime manque ce mois-là
    assert all("regimes" not in d for d in detail[detail["emprise"] == "marais_breton"]["d"])


def test_crue_sans_regime_si_publication_retiree(config: Config) -> None:
    """Licence de l'EPMP refusée (Q17) : le détail par régime disparaît de la table."""
    crue = config.projet.satellite.crue.model_copy(update={"publier_regimes": False})
    sat = config.projet.satellite.model_copy(update={"crue": crue})
    projet = config.projet.model_copy(update={"satellite": sat})
    sortie = satellite._crue(config.model_copy(update={"projet": projet}), _crue_avec_regimes())
    assert not sortie["detail"].str.contains("regimes").any()
    assert sortie["valeur_brute"].notna().any()  # les totaux restent


def _regles(
    config: Config, ete: float, gap: float, ete_precedent: float | None = None
) -> tuple[satellite.Regles, np.ndarray, np.ndarray]:
    """Un pixel de forêt (position 5 d'une grille de 10) dans chaque classe contrôlée."""
    regles = satellite.Regles(config, {})
    codes = [c.code for c in regles.controlees]
    classes = np.zeros(10 * len(codes), dtype=np.uint8)
    pixels = np.array([5 + 10 * k for k in range(len(codes))], dtype=np.int64)
    classes[pixels] = codes
    regles.univers = pixels
    n = len(pixels)
    regles.ete = {2025: np.full(n, ete, dtype=np.float32)}
    if ete_precedent is not None:
        regles.ete = {2024: np.full(n, ete_precedent, dtype=np.float32)}
    regles.gap = np.full(n, gap, dtype=np.float32)
    return regles, classes, pixels


def test_regle_2_ndvi_d_ete_sous_le_seuil(config: Config) -> None:
    regles, classes, pixels = _regles(config, ete=0.30, gap=0.10)
    exclu = regles.exclus(2025, classes, pixels)
    # écart de 0,10 : dans la bande morte ; seul le NDVI d'été retire les pixels
    assert exclu.all()
    regles, classes, pixels = _regles(config, ete=0.80, gap=0.10)
    assert not regles.exclus(2025, classes, pixels).any()


def test_regle_3_bande_morte_et_feuillage(config: Config) -> None:
    for gap, persistant_exclu, caduc_exclu in [
        (0.20, True, False),  # écart fort : un « persistant » est suspect
        (0.03, False, True),  # écart faible : un « caduc » est suspect
        (0.12, False, False),  # bande morte : personne n'est écarté
    ]:
        regles, classes, pixels = _regles(config, ete=0.85, gap=gap)
        exclu = regles.exclus(2025, classes, pixels)
        for c, e in zip(regles.controlees, exclu, strict=True):
            attendu = {
                "persistant": persistant_exclu,
                "caduc": caduc_exclu,
                "mixte": False,
            }[str(c.feuillage)]
            assert bool(e) == attendu, (c.id, gap)


def test_regle_2_dernier_ete_connu_quand_celui_de_l_annee_manque(config: Config) -> None:
    regles, classes, pixels = _regles(config, ete=0.80, gap=0.10, ete_precedent=0.30)
    assert regles.exclus(2026, classes, pixels).all()  # l'été 2026 n'est pas calculé : 2024


def test_groupe_de_moins_de_500_pixels_jamais_publie(config: Config) -> None:
    """Un groupe zone × classe sous `pixels_min_groupe` n'est pas publié, même complet ; la taille
    retenue est la médiane des années (un groupe voisin du seuil ne change pas d'année en année)."""
    stat = config.projet.satellite.statistiques
    assert stat.pixels_min_groupe == 500
    lignes = []
    for zone, tailles in {
        "petit": [3, 3, 3],
        "limite": [490, 510, 520],
        "grand": [5000] * 3,
    }.items():
        for annee, n in zip((2018, 2019, 2020), tailles, strict=True):
            lignes.append(
                {"zone_id": zone, "classe_ocs": "c", "mois": f"{annee}-07", "n_pixels": n,
                 "pct_valides": 100.0, "mediane": 0.5}
            )  # fmt: skip
    sortie = satellite.marquer_publication(pd.DataFrame(lignes), stat)
    par_zone = sortie.groupby("zone_id")[["trop_petit", "publie"]].agg(["min", "max"])
    assert not par_zone.loc["petit", ("publie", "max")]
    assert par_zone.loc["petit", ("trop_petit", "min")]
    assert par_zone.loc["limite", ("publie", "min")] and par_zone.loc["limite", ("publie", "max")]
    assert par_zone.loc["grand", ("publie", "min")]


# --- Indice de stress de la végétation par zone (D20) -------------------------------------------


def _classes_zone(
    annees: range, par_classe: dict[str, tuple[int, Sequence[float | None]]], mois: str = "07"
) -> pd.DataFrame:
    """Table `satellite_mois` réduite au NDMI d'une zone : par classe, la taille (pixels) et la
    valeur centrée réduite de chaque année (None : non publiée)."""
    lignes = []
    for classe, (taille, valeurs) in par_classe.items():
        for annee, v in zip(annees, valeurs, strict=True):
            lignes.append(
                {"emprise": "Z", "mois": f"{annee}-{mois}", "indice": "ndmi", "classe_ocs": classe,
                 "valeur": v, "n_pixels": taille, "detail": "{}"}
            )  # fmt: skip
    table = pd.DataFrame(lignes)
    table["n_pixels"] = table["n_pixels"].astype("Int64")
    return table


def test_indice_de_zone_moyenne_ponderee_par_la_surface(config: Config) -> None:
    annees = range(2018, 2027)  # 8 années de référence puis 2026
    table = _classes_zone(
        annees,
        {
            "pin_maritime": (1000, [-2.0] * 9),  # forêt
            "ble_tendre": (3000, [1.0] * 9),  # culture
            "orge": (100, [3.0] * 9),  # sous pixels_min_groupe : sans poids
        },
    )
    z = satellite.indice_zone(config, table)
    assert set(z["indice"]) == {"global", "foret", "culture"}
    pris = z[(z["indice"] == "global") & (z["mois"] == "2020-07")].iloc[0]
    assert pris["valeur_brute"] == pytest.approx((1000 * -2.0 + 3000 * 1.0) / 4000)  # 0,25
    assert pris["n_classes"] == 2 and pris["couverture_pct"] == pytest.approx(100)
    culture = z[(z["indice"] == "culture") & (z["mois"] == "2020-07")].iloc[0]
    assert culture["valeur_brute"] == pytest.approx(1.0)


def test_indice_de_zone_restandardise_sur_la_reference(config: Config) -> None:
    annees = range(2018, 2027)
    forets = [-1.0, -0.5, 0.0, 0.5, 1.0, -2.0, 2.0, 0.2, -1.5]  # 2026 : -1,5
    table = _classes_zone(annees, {"pin_maritime": (2000, forets), "ble_tendre": (2000, [0.0] * 9)})
    z = satellite.indice_zone(config, table)
    g = z[z["indice"] == "global"].set_index("mois")
    plus_bas, plus_haut = g.loc["2023-07"], g.loc["2024-07"]
    assert plus_bas["rang"] == 1  # le plus bas des 8 ans (-1,0 après pondération)
    assert plus_bas["valeur"] < -1 and plus_bas["classe"] <= 2 and plus_haut["valeur"] > 1
    assert not plus_bas["hors_reference"] and g.loc["2026-07"]["hors_reference"]
    assert g.loc["2026-07"]["n_annees_ref"] == 8
    assert g["valeur"].abs().max() <= 3


def test_indice_de_zone_couverture_minimale_et_saison(config: Config) -> None:
    annees = range(2018, 2027)
    publiees = [-1.0] * 9
    table = _classes_zone(
        annees, {"pin_maritime": (1000, publiees), "ble_tendre": (3000, [None] * 9)}
    )
    z = satellite.indice_zone(config, table)
    g = z[z["indice"] == "global"]
    assert g["valeur"].isna().all()  # la forêt ne pèse que 25 % du poids de la zone, minimum 50 %
    assert (g["couverture_pct"] == 25).all() and "couverture insuffisante" in g["detail"].iloc[0]
    assert z[z["indice"] == "foret"]["valeur_brute"].notna().all()  # forêts seules : 100 %
    hiver = _classes_zone(annees, {"pin_maritime": (1000, publiees)}, mois="01")
    assert satellite.indice_zone(config, hiver).empty  # hors saison (avril à octobre)
