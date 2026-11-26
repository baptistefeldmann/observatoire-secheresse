# ruff: noqa
"""Spike V2.5 (jetable) : indice de stress de la végétation par zone, fusion des classes.

Chiffre les options de fusion sur les valeurs publiées de `data/satellite/satellite_mois.parquet` :
indice (NDVI, NDMI, moyenne des deux), poids des classes (surface, égaux, forêt/culture 50/50), sous-indices
forêt et cultures. Chaque option est restandardisée sur la référence de la zone (comme D10 pour le composite),
puis confrontée au composite hebdomadaire (corrélation de rang) et aux arrêtés sécheresse (AUC).
Résultats dans docs/spikes/07_v2_chiffrage.md (section 4.7)."""

from __future__ import annotations

import sys
from itertools import product

import numpy as np
import pandas as pd
from scipy.stats import rankdata, spearmanr

from pipeline.calendrier import dimanche
from pipeline.config import charger_config
from pipeline.indices import satellite

config = charger_config()
stat = config.projet.satellite.statistiques
REF = (
    config.projet.periode_reference.sentinel2.debut,
    config.projet.periode_reference.sentinel2.fin,
)
DATA = config.projet.chemins.data

sat = pd.read_parquet(DATA / "satellite" / "satellite_mois.parquet")
sat = sat[sat["indice"].isin(["ndvi", "ndmi"])].rename(columns={"emprise": "zone_id"})
type_ocs = {c.id: "foret" for c in config.nomenclature_ocs.foret.classes} | {
    c.id: "culture" for c in config.nomenclature_ocs.cultures.classes
}
sat["type"] = sat["classe_ocs"].map(type_ocs)
sat["z"] = sat["valeur"]  # valeur centrée réduite de la classe, vide si non publiée
# poids : taille médiane du groupe zone × classe (pixels)
taille = sat.groupby(["zone_id", "classe_ocs"])["n_pixels"].median().rename("taille")
sat = sat.join(taille, on=["zone_id", "classe_ocs"])
sat["annee"] = sat["mois"].str[:4].astype(int)
sat["mois_civil"] = sat["mois"].str[5:].astype(int)


def fusion(
    base: pd.DataFrame, indice: str, poids: str, types: tuple[str, ...], couverture_min: float
) -> pd.DataFrame:
    """Moyenne pondérée des z des classes, par zone et mois, puis restandardisation sur la référence."""
    d = base[base["type"].isin(types)].copy()
    if indice == "moyenne":
        d = d.groupby(
            ["zone_id", "mois", "annee", "mois_civil", "classe_ocs", "type", "taille"],
            as_index=False,
        )["z"].mean()
        d["z_ok"] = d["z"].notna()
    else:
        d = d[d["indice"] == indice].copy()
        d["z_ok"] = d["z"].notna()
    if poids == "surface":
        d["w"] = d["taille"]
    elif poids == "egaux":
        d["w"] = 1.0
    elif (
        poids == "foret_culture"
    ):  # moitié du poids à la forêt, moitié aux cultures, puis par surface dans chaque type
        total_type = d.groupby(["zone_id", "type"])["taille"].transform("sum").drop_duplicates()
        d["w"] = d["taille"] / d.groupby(["zone_id", "mois", "type"])["taille"].transform(
            "sum"
        ).clip(lower=1)
        # poids total d'un type = 1/2 (si les deux types existent dans la zone) : normalisé plus bas
        d["w"] = d["w"] * 0.5
    d["wz"] = d["w"] * d["z"].fillna(0)
    d["wok"] = d["w"].where(d["z_ok"], 0.0)
    # poids total attendu : toutes les classes de la zone (pas seulement celles du mois)
    attendu = (
        d.drop_duplicates(["zone_id", "classe_ocs"])
        .groupby("zone_id")["w"]
        .sum()
        .rename("w_attendu")
    )
    if poids == "foret_culture":
        attendu = (
            d.groupby(["zone_id", "mois"])["w"]
            .sum()
            .groupby("zone_id")
            .median()
            .rename("w_attendu")
        )
    g = d.groupby(["zone_id", "mois", "annee", "mois_civil"], as_index=False).agg(
        wz=("wz", "sum"), wok=("wok", "sum")
    )
    g = g.join(attendu, on="zone_id")
    g["couverture"] = g["wok"] / g["w_attendu"]
    g["brut"] = g["wz"] / g["wok"].where(g["wok"] > 0)
    g["publie"] = (g["couverture"] >= couverture_min) & g["brut"].notna()
    g = satellite.classer_serie(config, g, ["zone_id"], "brut", REF, stat.annees_ref_min)
    g.loc[~g["publie"], ["z", "rang"]] = np.nan
    return g


# --- Confrontation aux arrêtés et au composite -------------------------------------------------


def mois_de(semaine: str) -> str:
    return dimanche(semaine).strftime("%Y-%m")


comp = pd.concat(
    [pd.read_parquet(f) for f in sorted((DATA / "indices").glob("composite_zone_*.parquet"))]
)
comp["mois"] = comp["semaine"].map(mois_de)
comp = (
    comp.groupby(["zone_id", "mois"], as_index=False)["valeur"]
    .mean()
    .rename(columns={"valeur": "composite"})
)
arr = pd.read_parquet(DATA / "validation" / "restrictions_zone.parquet")
arr["mois"] = arr["semaine"].map(mois_de)
arr = arr.groupby(["zone_id", "mois"], as_index=False)["niveau"].max()


def auc(valeur: pd.Series, positif: pd.Series) -> float:
    """Probabilité qu'un mois sous restriction soit plus sec (valeur plus basse) qu'un mois sans."""
    v, p = valeur.to_numpy(float), positif.to_numpy(bool)
    if p.sum() < 5 or (~p).sum() < 5:
        return float("nan")
    r = rankdata(v)
    u = r[p].sum() - p.sum() * (p.sum() + 1) / 2  # statistique U des mois positifs
    return float(1 - u / (p.sum() * (~p).sum()))


def mesures(g: pd.DataFrame, nom: str) -> dict[str, object]:
    pub = g[g["publie"] & g["z"].notna()]
    saison = pub[pub["mois_civil"].between(5, 10)]
    tous = g[g["wok"] > 0]
    m = saison.merge(comp, on=["zone_id", "mois"]).dropna(subset=["z", "composite"])
    rho = spearmanr(m["z"], m["composite"]).statistic if len(m) > 10 else float("nan")
    a = saison.merge(arr, on=["zone_id", "mois"])
    # années (juillet-septembre, moyenne des zones) : la sécheresse de 2022 doit sortir, 2021 être humide
    ete = pub[pub["mois_civil"].between(7, 9)].groupby("annee")["z"].mean()
    return {
        "option": nom,
        "publié_%": round(100 * len(g[g["publie"] & g["z"].notna()]) / len(g), 1),
        "publié_mai_oct_%": round(100 * len(saison) / len(g[g["mois_civil"].between(5, 10)]), 1),
        "ρ composite": round(float(rho), 2),
        "AUC ≥vigilance": round(auc(a["z"], a["niveau"] >= 1), 3),
        "AUC ≥alerte": round(auc(a["z"], a["niveau"] >= 2), 3),
        "été 2021": round(float(ete.get(2021, np.nan)), 2),
        "été 2022": round(float(ete.get(2022, np.nan)), 2),
        "été 2025": round(float(ete.get(2025, np.nan)), 2),
        "été 2026": round(float(ete.get(2026, np.nan)), 2),
    }


if __name__ == "__main__":
    couv = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
    lignes = []
    for indice, poids in product(
        ("ndvi", "ndmi", "moyenne"), ("surface", "egaux", "foret_culture")
    ):
        g = fusion(sat, indice, poids, ("foret", "culture"), couv)
        lignes.append(mesures(g, f"{indice} / {poids}"))
    for types in (("foret",), ("culture",)):
        for indice in ("ndvi", "ndmi", "moyenne"):
            g = fusion(sat, indice, "surface", types, couv)
            lignes.append(mesures(g, f"{indice} / surface / {types[0]} seul"))
    # référence : le composite lui-même, mensualisé
    pub = comp.merge(arr, on=["zone_id", "mois"])
    pub = pub[
        pub["mois"].str[5:].astype(int).between(5, 10) & (pub["mois"].str[:4].astype(int) >= 2018)
    ]
    lignes.append(
        {
            "option": "composite hebdo (mensualisé, repère)",
            "AUC ≥vigilance": round(auc(pub["composite"], pub["niveau"] >= 1), 3),
            "AUC ≥alerte": round(auc(pub["composite"], pub["niveau"] >= 2), 3),
        }
    )
    pd.set_option("display.width", 220)
    print(f"couverture minimale du poids des classes : {couv:.0%}\n")
    print(pd.DataFrame(lignes).to_string(index=False))
