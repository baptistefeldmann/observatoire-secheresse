# ruff: noqa
"""V2.3 : test de l'hypothèse « hiver sans crue, été sec » (jetable ; résultats : docs/spikes/07_v2_chiffrage.md,
section 4.6).

Pour chaque marais et chaque été N (2018 à 2026) : surface de crue de l'hiver précédent (médiane des mois
de décembre N-1 à mars N, ha) comparée à l'état de l'été N (juillet à septembre) :
 - NDVI et NDMI de la zone du marais (valeur centrée réduite, moyenne des classes de prairies, puis de toutes les classes) ;
 - composite hydrologique de la zone et sa composante nappes (IPS) ;
 - semaines sous restriction d'eau (arrêtés, niveau >= 1).
Spearman (rang), avec n = 9 étés : le test ne peut détecter qu'une relation très forte.
"""

import glob, json, sys, os
import numpy as np, pandas as pd
from scipy import stats

sys.path.insert(0, os.getcwd())
sat = pd.read_parquet("data/satellite/satellite_mois.parquet")
crue = pd.read_parquet("data/satellite/crue_mois.parquet")
crue = crue[(crue.variante == "fixe")].copy()
crue["an"] = crue.mois.str[:4].astype(int)
crue["m"] = crue.mois.str[5:7].astype(int)
crue = crue[crue.m.isin([12, 1, 2, 3])]
crue["ete"] = np.where(crue.m == 12, crue.an + 1, crue.an)
hiver = (
    crue.groupby(["marais", "ete"])
    .agg(crue_ha=("surface_ha", "median"), n=("m", "nunique"))
    .reset_index()
)
hiver = hiver[hiver.n == 4]

zone_de = {"marais_poitevin": "MARAIS_POITEVIN", "marais_breton": "MARAIS_BRETON"}
v = sat[sat.indice.isin(["ndvi", "ndmi"]) & sat.valeur.notna()].copy()
v["an"] = v.mois.str[:4].astype(int)
v["m"] = v.mois.str[5:7].astype(int)
v = v[v.m.isin([7, 8])]
prairies = ["prairies_permanentes", "prairies_temporaires"]

files = sorted(glob.glob("data/indices/composite_zone_20*.parquet"))
comp = pd.concat(
    [pd.read_parquet(f, columns=["zone_id", "semaine", "valeur", "detail"]) for f in files]
)
comp["an"] = comp.semaine.str[:4].astype(int)
comp["w"] = comp.semaine.str[6:].astype(int)
comp = comp[(comp.w >= 27) & (comp.w <= 39)]
comp["ips"] = comp.detail.map(
    lambda d: (
        (json.loads(d).get("composantes", {}).get("ips", {}) or {}).get("valeur")
        if isinstance(d, str)
        else None
    )
)
rest = pd.read_parquet("data/validation/restrictions_zone.parquet")
rest["an"] = rest.semaine.str[:4].astype(int)
rest["w"] = rest.semaine.str[6:].astype(int)
rest = rest[(rest.w >= 27) & (rest.w <= 39)]

lignes = []
for marais, zone in zone_de.items():
    h = hiver[hiver.marais == marais].set_index("ete").crue_ha
    for an in range(2018, 2027):
        if an not in h.index:
            continue
        r = {"marais": marais, "ete": an, "crue_hiver_ha": h[an]}
        for ind in ("ndvi", "ndmi"):
            z = v[(v.emprise == zone) & (v.indice == ind) & (v.an == an)]
            r[f"{ind}_prairies"] = z[z.classe_ocs.isin(prairies)].valeur.mean()
            r[f"{ind}_toutes"] = z.valeur.mean()
        c = comp[(comp.zone_id == zone) & (comp.an == an)]
        r["composite"] = c.valeur.mean()
        r["ips_nappes"] = c.ips.astype(float).mean()
        q = rest[(rest.zone_id == zone) & (rest.an == an)]
        r["semaines_restriction"] = (q.niveau >= 1).sum() if len(q) else np.nan
        lignes.append(r)
t = pd.DataFrame(lignes)
pd.set_option("display.width", 220, "display.max_columns", 30)
print(t.round(2).to_string(index=False))
t.to_csv("rasters/mensuel/_analyse/hypothese_crue_ete.csv", index=False)
print("\nSpearman (crue de l'hiver précédent contre l'état de l'été) : rho, p, n")
res = []
for marais in zone_de:
    s = t[t.marais == marais]
    for col in [
        "ndvi_prairies",
        "ndmi_prairies",
        "ndvi_toutes",
        "ndmi_toutes",
        "composite",
        "ips_nappes",
        "semaines_restriction",
    ]:
        x = s[["crue_hiver_ha", col]].dropna()
        if len(x) >= 5:
            rho, p = stats.spearmanr(x.crue_hiver_ha, x[col])
            res.append(
                dict(marais=marais, variable=col, n=len(x), rho=round(rho, 2), p=round(p, 3))
            )
print(pd.DataFrame(res).to_string(index=False))
