"""[V2.3] Agrégats mensuels de la brique satellite : zone × classe × mois, référence, rang.

Lit les composites de `rasters/mensuel/` et les classes de `rasters/classes/`, applique les règles
de classes et les seuils de D17, puis écrit `data/satellite/satellite_mois.parquet` (GeoParquet de
référence, versionné par DVC ; PostGIS n'en est qu'une copie de service).

Pour chaque zone, classe d'occupation du sol et mois :

1. **Pixels du domaine** : ceux de la classe de l'année (dernière année disponible après 2025),
   moins ceux que les règles 2 et 3 écartent (forêt seulement) ;
2. **pixel valide** : au moins `dates_min_pixel` dates valides dans le mois ;
3. **valeur** : médiane de l'indice sur les pixels valides ; la zone n'est publiée que si la part
   de pixels valides atteint `pixels_min_zone_pct` ;
4. **anomalie** : écart à la médiane de la même classe, dans la même zone et le même mois civil,
   sur les années de la référence (`periode_reference.sentinel2`, figée, D10) ; au moins
   `annees_ref_min` années publiées ;
5. **rang** de la valeur dans cet échantillon (Gringorten, comme D9), valeur centrée réduite et
   classe de `config/classes.yaml`.

Règle 2 (par année) : un pixel de forêt dont le NDVI d'été de l'année est sous `ndvi_ete_min` n'est
plus un arbre ; quand l'été de l'année n'est pas encore calculé, on garde l'écart de l'année
précédente. Règle 3 (une fois pour toutes, médiane des années de référence) : un pixel dont l'écart
de NDVI entre l'été et l'hiver contredit le feuillage de sa classe est écarté.

[V2.5, D20] Indice de stress de la végétation par zone (`satellite_zone.parquet`) : moyenne des
valeurs centrées réduites du NDMI des classes de la zone, pondérée par leur surface, restandardisée
sur la référence de la zone ; trois indices (global, forêts, cultures et prairies), d'avril à
octobre.

Les surfaces de crue (marais, décembre à mars seulement, D16) sont ajoutées sans classe : valeur
brute en hectares et rang parmi les mêmes mois des années de référence de Sentinel-1.
"""

from __future__ import annotations

import json
import logging
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from pipeline.config import ClasseCulture, ClasseForet, Config, StatistiquesSatellite
from pipeline.indices.commun import classer, detail_json, z_probabilite, z_rang
from pipeline.raster.classes import chemin_classes
from pipeline.raster.composite import NODATA_INDICE, NODATA_N, dossier_mensuel, dossier_satellite

log = logging.getLogger(__name__)

NDVI, NDMI, CRUE = "ndvi", "ndmi", "crue"
MOIS_CRUE = (12, 1, 2, 3)  # D16 : seule la fenêtre d'hiver se lit
REGIMES_CRUE = (
    "mouille",
    "intermediaire",
    "desseche",
    "autres",
)  # colonnes `ha_<régime>` de crue_mois
LARGEUR = 20001  # valeurs entières de −10000 à 10000 (indice × 10000)
DECALAGE = 10000
INDICES_ZONE = {  # indice de zone (D20) -> types de classes fusionnés
    "global": ("foret", "culture"),
    "foret": ("foret",),
    "culture": ("culture",),
}
COLONNES_ZONE = [
    "zone_id",
    "mois",
    "indice",
    "valeur_brute",
    "rang",
    "n_annees_ref",
    "valeur",
    "classe",
    "couverture_pct",
    "n_classes",
    "hors_reference",
    "detail",
    "version_methodo",
]
COLONNES = [
    "emprise",
    "mois",
    "indice",
    "classe_ocs",
    "valeur_brute",
    "rang",
    "n_annees_ref",
    "valeur",
    "classe",
    "n_pixels",
    "pct_valides",
    "hors_reference",
    "detail",
    "version_methodo",
]


# --- Médiane par groupe ----------------------------------------------------------------------


def medianes_par_groupe(
    cles: NDArray[np.integer[Any]], valeurs: NDArray[np.int16], n_groupes: int
) -> tuple[NDArray[np.float64], NDArray[np.int64]]:
    """Médiane exacte (et effectif) de valeurs entières par groupe, par histogramme.

    Les indices sont des entiers de −10 000 à 10 000 : un comptage par groupe donne la médiane
    sans trier des dizaines de millions de pixels. Un groupe vide a une médiane `nan`."""
    comptes = np.bincount(
        cles.astype(np.int64) * LARGEUR + (valeurs.astype(np.int64) + DECALAGE),
        minlength=n_groupes * LARGEUR,
    ).reshape(n_groupes, LARGEUR)
    cumul = comptes.cumsum(axis=1)
    effectifs = cumul[:, -1]
    bas = (effectifs - 1) // 2
    haut = effectifs // 2
    v_bas = np.argmax(cumul > bas[:, None], axis=1)
    v_haut = np.argmax(cumul > haut[:, None], axis=1)
    mediane = ((v_bas + v_haut) / 2 - DECALAGE) / 10000
    return np.where(effectifs > 0, mediane, np.nan), effectifs


# --- Lecture des rasters ------------------------------------------------------------------------


def _lire(chemin: Path) -> NDArray[Any] | None:
    import rasterio

    if not chemin.is_file():
        return None
    with rasterio.open(chemin) as src:
        return np.asarray(src.read(1)).ravel()


def _mois_disponibles(config: Config) -> dict[tuple[int, int], dict[str, Any]]:
    """Mois écrits (rapport.json présent) : année, mois -> rapport."""
    resultat: dict[tuple[int, int], dict[str, Any]] = {}
    for dossier in sorted(dossier_mensuel(config).glob("[0-9]*-[0-9]*")):
        fichier = dossier / "rapport.json"
        if fichier.is_file():
            rapport = json.loads(fichier.read_text(encoding="utf-8"))
            resultat[(int(rapport["annee"]), int(rapport["mois"]))] = rapport
    return resultat


def _classes_de(config: Config, annee: int) -> tuple[NDArray[np.uint8], int]:
    """Classes de l'année, ou de la plus récente disponible avant elle."""
    for a in range(annee, annee - 10, -1):
        chemin = chemin_classes(config, a)
        if chemin.is_file():
            tableau = _lire(chemin)
            assert tableau is not None
            return tableau.astype(np.uint8), a
    raise FileNotFoundError(f"aucune classe pour {annee} : lancer `make classes`")


def _zones(
    config: Config, forme: tuple[int, int], transform: Any
) -> tuple[NDArray[np.uint8], list[str]]:
    import geopandas as gpd
    from rasterio.features import rasterize

    zones = gpd.read_parquet(config.projet.chemins.data / "referentiels" / "zones.parquet")
    raster = rasterize(
        [(g, i + 1) for i, g in enumerate(zones.geometry)],
        out_shape=forme,
        transform=transform,
        fill=0,
        dtype="uint8",
    )
    return raster.ravel(), zones["zone_id"].astype(str).tolist()


# --- Règles de classes (D15, D17) ---------------------------------------------------------------


class Regles:
    """NDVI d'été et d'hiver des pixels de forêt contrôlés, puis exclusions des règles 2 et 3."""

    def __init__(self, config: Config, mois: dict[tuple[int, int], dict[str, Any]]) -> None:
        self.config = config
        self.mois = mois
        regles = config.nomenclature_ocs.regles
        self.regles = regles
        self.controlees = [c for c in config.nomenclature_ocs.foret.classes if c.controle_foret]
        ref = config.projet.periode_reference.sentinel2
        self.annees_ref = list(range(ref.debut, ref.fin + 1))
        self.annees = sorted({a for a, _ in mois})
        self.ete: dict[int, NDArray[np.float32]] = {}
        self.gap: NDArray[np.float32] | None = None
        self.univers: NDArray[np.int64] | None = None

    def _moyenne(self, annee: int, mois_liste: list[int]) -> NDArray[np.float32] | None:
        assert self.univers is not None
        piles = []
        for m in mois_liste:
            if (annee, m) not in self.mois:
                continue
            brut = _lire(dossier_mensuel(self.config) / f"{annee}-{m:02d}" / "ndvi.tif")
            if brut is None:
                continue
            v = brut[self.univers].astype(np.float32) / 10000
            v[brut[self.univers] == NODATA_INDICE] = np.nan
            piles.append(v)
        if not piles:
            return None
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            return np.asarray(np.nanmean(np.stack(piles), axis=0), dtype=np.float32)

    def preparer(self, classes_par_annee: dict[int, NDArray[np.uint8]]) -> None:
        """Pixels de forêt contrôlés (toutes années), NDVI d'été par année et écart de référence."""
        codes = [c.code for c in self.controlees]
        univers = np.zeros(next(iter(classes_par_annee.values())).shape, dtype=bool)
        for cl in classes_par_annee.values():
            univers |= np.isin(cl, codes)
        self.univers = np.flatnonzero(univers).astype(np.int64)
        log.info("règles 2 et 3 : %d pixels de forêt contrôlés", len(self.univers))
        ecarts = []
        for annee in self.annees:
            ete = self._moyenne(annee, self.regles.mois_ete)
            if ete is not None:
                self.ete[annee] = ete
            if annee in self.annees_ref and ete is not None:
                hiver = self._moyenne(annee, self.regles.mois_hiver)
                if hiver is not None:
                    ecarts.append(ete - hiver)
        if ecarts:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                self.gap = np.asarray(np.nanmedian(np.stack(ecarts), axis=0), dtype=np.float32)

    def exclus(
        self, annee: int, classes: NDArray[np.uint8], pixels: NDArray[np.int64]
    ) -> NDArray[np.bool_]:
        """Pixels (indices à plat, triés) que les règles 2 et 3 écartent pour `annee`."""
        assert self.univers is not None
        exclu = np.zeros(len(pixels), dtype=bool)
        cl = classes[pixels]
        # position des pixels de forêt dans l'univers
        pos = np.searchsorted(self.univers, pixels)
        pos[pos >= len(self.univers)] = 0
        dans = self.univers[pos] == pixels
        # règle 2 : l'été de l'année, à défaut le dernier connu
        disponibles = [a for a in self.ete if a <= annee]
        ete = self.ete[max(disponibles)] if disponibles else None
        for c in self.controlees:
            ici = dans & (cl == c.code)
            if not ici.any():
                continue
            if ete is not None:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", RuntimeWarning)
                    exclu[ici] |= ete[pos[ici]] < self.regles.ndvi_ete_min
            if self.gap is not None:
                exclu[ici] |= self._incoherent(c, self.gap[pos[ici]])
        return exclu

    def _incoherent(self, classe: ClasseForet, ecart: NDArray[np.float32]) -> NDArray[np.bool_]:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            if classe.feuillage == "persistant":
                return np.asarray(ecart >= self.regles.feuillage_ecart_max)
            if classe.feuillage == "caduc":
                return np.asarray(ecart < self.regles.feuillage_ecart_min)
        return np.zeros(len(ecart), dtype=bool)


# --- Agrégats ---------------------------------------------------------------------------------


def marquer_publication(table: pd.DataFrame, stat: StatistiquesSatellite) -> pd.DataFrame:
    """Colonnes `trop_petit` et `publie` (D17, D18).

    Un groupe zone × classe est trop petit si sa taille médiane sur les années est sous
    `pixels_min_groupe` (la règle 2 la fait varier d'une année à l'autre : la médiane évite qu'un
    groupe voisin du seuil soit publié certaines années seulement). Un groupe publié a de plus
    assez de pixels valides et une médiane."""
    table = table.copy()
    taille = table.groupby(["zone_id", "classe_ocs"])["n_pixels"].transform("median")
    table["trop_petit"] = taille < stat.pixels_min_groupe
    table["publie"] = (
        (table["pct_valides"] >= stat.pixels_min_zone_pct)
        & table["mediane"].notna()
        & ~table["trop_petit"]
    )
    return table


def agreger(config: Config) -> pd.DataFrame:
    """Une ligne par zone, classe, indice et mois : médiane, pixels, part de pixels valides."""
    import rasterio

    mois = _mois_disponibles(config)
    if not mois:
        raise FileNotFoundError("aucun composite : lancer `make composites`")
    stat = config.projet.satellite.statistiques
    nomen = config.nomenclature_ocs
    classes: list[ClasseForet | ClasseCulture] = [
        *nomen.foret.classes,
        *nomen.cultures.classes,
    ]
    slots = np.full(256, -1, dtype=np.int64)
    for i, c in enumerate(classes):
        slots[c.code] = i
    with rasterio.open(
        dossier_mensuel(config) / f"{min(mois)[0]}-{min(mois)[1]:02d}" / "ndvi.tif"
    ) as src:
        forme, transform = (src.height, src.width), src.transform
    zones, zone_ids = _zones(config, forme, transform)
    classes_par_annee = {a: _classes_de(config, a)[0].ravel() for a in sorted({a for a, _ in mois})}
    regles = Regles(config, mois)
    regles.preparer(classes_par_annee)
    n_groupes = len(zone_ids) * len(classes)
    lignes: list[pd.DataFrame] = []
    cache: dict[int, tuple[NDArray[np.int64], NDArray[np.int64], NDArray[np.int64]]] = {}
    for (annee, m), rapport in sorted(mois.items()):
        if annee not in cache:
            cl = classes_par_annee[annee]
            pixels = np.flatnonzero((zones > 0) & (slots[cl] >= 0)).astype(np.int64)
            garde = ~regles.exclus(annee, cl, pixels)
            pixels = pixels[garde]
            cles = (zones[pixels].astype(np.int64) - 1) * len(classes) + slots[cl[pixels]]
            cache = {annee: (pixels, cles, np.bincount(cles, minlength=n_groupes))}
        pixels, cles, n_pixels = cache[annee]
        dossier = dossier_mensuel(config) / f"{annee}-{m:02d}"
        n_obs = _lire(dossier / "n_obs.tif")
        assert n_obs is not None
        no = n_obs[pixels]
        for indice in (NDVI, NDMI):
            brut = _lire(dossier / f"{indice}.tif")
            assert brut is not None
            v = brut[pixels]
            valide = (v != NODATA_INDICE) & (no != NODATA_N) & (no >= stat.dates_min_pixel)
            med, n_valides = medianes_par_groupe(cles[valide], v[valide], n_groupes)
            lignes.append(
                pd.DataFrame(
                    {
                        "zone_id": np.repeat(zone_ids, len(classes)),
                        "classe_ocs": [c.id for c in classes] * len(zone_ids),
                        "indice": indice,
                        "mois": f"{annee}-{m:02d}",
                        "annee": annee,
                        "mois_civil": m,
                        "mediane": med,
                        "n_pixels": n_pixels,
                        "n_valides": n_valides,
                        "complet": bool(rapport["complet"]),
                    }
                )
            )
        log.info("%d-%02d agrégé", annee, m)
    table = pd.concat(lignes, ignore_index=True)
    table = table[table["n_pixels"] > 0].reset_index(drop=True)
    table["pct_valides"] = 100 * table["n_valides"] / table["n_pixels"]
    table = marquer_publication(table, stat)
    return table


# --- Référence et rang ----------------------------------------------------------------------------


def _rang_dans(
    valeur: float, reference: NDArray[np.float64], dans_reference: bool
) -> tuple[float, float]:
    """(rang, valeur centrée réduite) de `valeur` parmi les années de référence triées.

    Pour une année de la référence, la valeur est l'un des éléments de l'échantillon : on la
    situe parmi eux (Gringorten, (i − 0,44) / (n + 0,12)). Hors référence, on l'ajoute à
    l'échantillon comme pour les indices hebdomadaires (D9)."""
    n = len(reference)
    inferieurs = int(np.searchsorted(reference, valeur, side="left"))
    egaux = int(np.searchsorted(reference, valeur, side="right")) - inferieurs
    if dans_reference:
        rang = inferieurs + (egaux + 1) / 2
        z = float(z_probabilite(np.array([(rang - 0.44) / (n + 0.12)]))[0])
        return rang, z
    return inferieurs + 1 + egaux / 2, z_rang(valeur, reference)


def classer_serie(
    config: Config,
    table: pd.DataFrame,
    cles: list[str],
    colonne: str,
    periode: tuple[int, int],
    annees_min: int,
) -> pd.DataFrame:
    """Ajoute médiane de référence, anomalie, rang, `z` et classe à chaque ligne publiée.

    `cles` identifie une série (zone, classe, indice) ; le mois civil s'y ajoute. `colonne` est la
    valeur à situer."""
    debut, fin = periode
    resultat = table.copy()
    mises: dict[Any, tuple[float, float, float, float, int, bool]] = {}
    for _, groupe in resultat[resultat["publie"]].groupby([*cles, "mois_civil"]):
        ref = groupe[(groupe["annee"] >= debut) & (groupe["annee"] <= fin)]
        echantillon = np.sort(ref[colonne].to_numpy(dtype=float))
        if len(echantillon) < annees_min:
            continue
        mediane = float(np.median(echantillon))
        for index, annee, valeur in zip(
            groupe.index, groupe["annee"], groupe[colonne].to_numpy(dtype=float), strict=True
        ):
            dans = debut <= int(annee) <= fin
            rang, z = _rang_dans(float(valeur), echantillon, dans)
            mises[index] = (mediane, float(valeur) - mediane, rang, z, len(echantillon), not dans)
    colonnes = ["mediane_ref", "anomalie", "rang", "z", "n_annees_ref", "hors_reference"]
    if mises:
        maj = pd.DataFrame.from_dict(mises, orient="index", columns=colonnes)
    else:
        maj = pd.DataFrame(columns=colonnes)
    for col in colonnes:
        resultat[col] = maj[col].reindex(resultat.index)
    resultat["hors_reference"] = resultat["hors_reference"].fillna(False).astype(bool)
    return resultat


def _ndvi_ndmi(config: Config, agregats: pd.DataFrame) -> pd.DataFrame:
    ref = config.projet.periode_reference.sentinel2
    stat = config.projet.satellite.statistiques
    classee = classer_serie(
        config,
        agregats,
        ["zone_id", "classe_ocs", "indice"],
        "mediane",
        (ref.debut, ref.fin),
        stat.annees_ref_min,
    )
    classee["valeur"] = classee["z"].clip(-3, 3)
    classee["classe"] = classer(classee["valeur"], config.classes).astype("Int64")
    sortie = pd.DataFrame(
        {
            "emprise": classee["zone_id"],
            "mois": classee["mois"],
            "indice": classee["indice"],
            "classe_ocs": classee["classe_ocs"],
            "valeur_brute": classee["anomalie"],
            "rang": classee["rang"],
            "n_annees_ref": classee["n_annees_ref"].astype("Int64"),
            "valeur": classee["valeur"],
            "classe": classee["classe"],
            "n_pixels": classee["n_pixels"].astype("Int64"),
            "pct_valides": classee["pct_valides"].round(2),
            "hors_reference": classee["hors_reference"],
        }
    )
    details = []
    for mediane, ref_med, n_valides, publie, petit, anomalie, complet in zip(
        classee["mediane"].to_numpy(dtype=float),
        classee["mediane_ref"].to_numpy(dtype=float),
        classee["n_valides"].to_numpy(dtype=int),
        classee["publie"].to_numpy(dtype=bool),
        classee["trop_petit"].to_numpy(dtype=bool),
        classee["anomalie"].to_numpy(dtype=float),
        classee["complet"].to_numpy(dtype=bool),
        strict=True,
    ):
        d: dict[str, Any] = {
            "mediane": None if np.isnan(mediane) else round(float(mediane), 4),
            "mediane_ref": None if np.isnan(ref_med) else round(float(ref_med), 4),
            "n_valides": int(n_valides),
        }
        if petit:
            d["motif"] = "groupe trop petit"
        elif not publie:
            d["motif"] = "pixels valides insuffisants"
        elif np.isnan(anomalie):
            d["motif"] = "référence insuffisante"
        if not complet:
            d["provisoire"] = bool(config.projet.satellite.statistiques.mois_en_cours_provisoire)
        details.append(detail_json(d))
    sortie["detail"] = details
    # une zone non publiée n'a ni valeur ni rang
    non_publie = ~classee["publie"].to_numpy()
    for col in ("valeur_brute", "rang", "valeur"):
        sortie.loc[non_publie, col] = np.nan
    sortie.loc[non_publie, "classe"] = pd.NA
    return sortie


def _regimes_crue(config: Config, c: pd.DataFrame) -> dict[tuple[str, str], dict[str, float]]:
    """Surface de crue par régime de l'EPMP (ha, médiane des passages du mois, comme le total) par
    (marais, mois). Vide pour un marais sans découpage (un seul bloc) ou si `publier_regimes` est
    faux. Les médianes sont calculées régime par régime : leur somme s'écarte un peu du total."""
    colonnes = {r: f"ha_{r}" for r in REGIMES_CRUE if f"ha_{r}" in c.columns}
    if not config.projet.satellite.crue.publier_regimes or not colonnes:
        return {}
    avec = {m.id for m in config.projet.satellite.crue.marais if m.regimes}
    sortie: dict[tuple[str, str], dict[str, float]] = {}
    for z, mois, *valeurs in zip(
        c["zone_id"], c["mois"], *[c[col] for col in colonnes.values()], strict=True
    ):
        if z in avec and not any(np.isnan(v) for v in valeurs):
            sortie[(z, mois)] = {
                r: round(float(v), 1) for r, v in zip(colonnes, valeurs, strict=True)
            }
    return sortie


def _crue(config: Config, crue_mois: pd.DataFrame) -> pd.DataFrame:
    """Surfaces de crue de décembre à mars (ha) et rang parmi les années de référence."""
    ref = config.projet.periode_reference.sentinel1
    variante = config.projet.satellite.crue.reference.variante
    c = crue_mois[crue_mois["variante"] == variante].copy()
    c["annee"] = c["mois"].str[:4].astype(int)
    c["mois_civil"] = c["mois"].str[5:7].astype(int)
    c = c[c["mois_civil"].isin(MOIS_CRUE) & c["surface_ha"].notna()].copy()
    c["publie"] = True
    c = c.rename(columns={"marais": "zone_id"}).reset_index(drop=True)
    classee = classer_serie(config, c, ["zone_id"], "surface_ha", (ref.debut, ref.fin), 5)
    regimes = _regimes_crue(config, c)
    return pd.DataFrame(
        {
            "emprise": classee["zone_id"],
            "mois": classee["mois"],
            "indice": CRUE,
            "classe_ocs": pd.Series([None] * len(classee), dtype="object"),
            "valeur_brute": classee["surface_ha"],
            "rang": classee["rang"],
            "n_annees_ref": classee["n_annees_ref"].astype("Int64"),
            "valeur": np.nan,
            "classe": pd.array([pd.NA] * len(classee), dtype="Int64"),
            "n_pixels": pd.array([pd.NA] * len(classee), dtype="Int64"),
            "pct_valides": classee["pct_valides"],
            "hors_reference": classee["hors_reference"],
            "detail": [
                detail_json(
                    {
                        "n_passages": int(n),
                        "mediane_ref": None if np.isnan(m) else round(float(m), 1),
                        **({"regimes": regimes[(z, mois)]} if (z, mois) in regimes else {}),
                    }
                )
                for z, mois, n, m in zip(
                    classee["zone_id"],
                    classee["mois"],
                    classee["n_passages"],
                    classee["mediane_ref"],
                    strict=True,
                )
            ],
        }
    )


def construire(config: Config) -> pd.DataFrame:
    """Table complète `satellite_mois` (NDVI, NDMI par zone × classe ; crue par marais)."""
    agregats = agreger(config)
    table = _ndvi_ndmi(config, agregats)
    crue = dossier_satellite(config) / "crue_mois.parquet"
    if crue.is_file():
        table = pd.concat([table, _crue(config, pd.read_parquet(crue))], ignore_index=True)
    table["version_methodo"] = config.projet.satellite.version_methodo
    return table.sort_values(["indice", "emprise", "classe_ocs", "mois"], ignore_index=True)[
        COLONNES
    ]


def indice_zone(config: Config, table: pd.DataFrame) -> pd.DataFrame:
    """[D20] Indice de stress de la végétation par zone, à partir de `satellite_mois`.

    Pour chaque zone et chaque mois de la saison (`indice_zone.mois`) : moyenne des valeurs
    centrées réduites des classes publiées, pondérée par la surface de la classe (taille médiane
    du groupe sur les années). Les groupes sous `pixels_min_groupe` n'entrent pas dans le poids.
    La zone-mois est publiée si les classes présentes pèsent au moins `couverture_min_pct` du
    poids de la zone ; la moyenne est ensuite située sur la référence de la zone (rang de
    Gringorten, comme D10 pour le composite), puis classée. Trois indices : global, forêts,
    cultures et prairies."""
    cfg = config.projet.satellite.indice_zone
    stat = config.projet.satellite.statistiques
    ref = config.projet.periode_reference.sentinel2
    types = {c.id: "foret" for c in config.nomenclature_ocs.foret.classes} | {
        c.id: "culture" for c in config.nomenclature_ocs.cultures.classes
    }
    d = table[(table["indice"] == cfg.indice) & table["classe_ocs"].notna()].copy()
    d["annee"] = d["mois"].str[:4].astype(int)
    d["mois_civil"] = d["mois"].str[5:7].astype(int)
    d = d[d["mois_civil"].isin(cfg.mois)].copy()
    d["type"] = d["classe_ocs"].map(types)
    d["poids"] = d.groupby(["emprise", "classe_ocs"])["n_pixels"].transform(
        lambda s: float(s.astype(float).median())
    )
    d = d[d["poids"] >= stat.pixels_min_groupe].copy()
    d["provisoire"] = [bool(json.loads(t).get("provisoire", False)) for t in d["detail"]]
    morceaux: list[pd.DataFrame] = []
    for nom, de_types in INDICES_ZONE.items():
        s = d[d["type"].isin(de_types)]
        if s.empty:
            continue
        attendu = s.drop_duplicates(["emprise", "classe_ocs"]).groupby("emprise")["poids"].sum()
        publiees = s[s["valeur"].notna()]
        publiees = publiees.assign(wz=publiees["poids"] * publiees["valeur"])
        g = s.groupby(["emprise", "mois", "annee", "mois_civil"], as_index=False).agg(
            n_attendues=("classe_ocs", "nunique"), provisoire=("provisoire", "any")
        )
        p = publiees.groupby(["emprise", "mois"], as_index=False).agg(
            wz=("wz", "sum"), w=("poids", "sum"), n_classes=("classe_ocs", "size")
        )
        g = g.merge(p, on=["emprise", "mois"], how="left")
        for colonne in ("wz", "w", "n_classes"):
            g[colonne] = g[colonne].fillna(0.0)
        g["couverture_pct"] = 100 * g["w"] / g["emprise"].map(attendu)
        g["brut"] = g["wz"] / g["w"].where(g["w"] > 0)
        g["publie"] = (g["couverture_pct"] >= cfg.couverture_min_pct) & g["brut"].notna()
        g = g.rename(columns={"emprise": "zone_id"})
        g = classer_serie(config, g, ["zone_id"], "brut", (ref.debut, ref.fin), stat.annees_ref_min)
        g["valeur"] = g["z"].clip(-3, 3)
        g["classe"] = classer(g["valeur"], config.classes).astype("Int64")
        g["indice"] = nom
        morceaux.append(g)
    if not morceaux:
        return pd.DataFrame(columns=COLONNES_ZONE)
    z = pd.concat(morceaux, ignore_index=True)
    sans_valeur = ~z["publie"].to_numpy() | z["valeur"].isna().to_numpy()
    for colonne in ("valeur", "rang"):
        z.loc[sans_valeur, colonne] = np.nan
    z.loc[sans_valeur, "classe"] = pd.NA
    details = []
    for brut, attendues, publie, n_classes, valeur, provisoire in zip(
        z["brut"].to_numpy(dtype=float),
        z["n_attendues"].to_numpy(dtype=int),
        z["publie"].to_numpy(dtype=bool),
        z["n_classes"].to_numpy(dtype=int),
        z["valeur"].to_numpy(dtype=float),
        z["provisoire"].to_numpy(dtype=bool),
        strict=True,
    ):
        d_: dict[str, Any] = {
            "moyenne": None if np.isnan(brut) else round(float(brut), 4),
            "n_classes_attendues": int(attendues),
        }
        if not publie:
            d_["motif"] = "couverture insuffisante" if n_classes else "aucune classe publiée"
        elif np.isnan(valeur):
            d_["motif"] = "référence insuffisante"
        if provisoire and stat.mois_en_cours_provisoire:
            d_["provisoire"] = True
        details.append(detail_json(d_))
    z["detail"] = details
    sortie = pd.DataFrame(
        {
            "zone_id": z["zone_id"],
            "mois": z["mois"],
            "indice": z["indice"],
            "valeur_brute": z["brut"],
            "rang": z["rang"],
            "n_annees_ref": z["n_annees_ref"].astype("Int64"),
            "valeur": z["valeur"],
            "classe": z["classe"],
            "couverture_pct": z["couverture_pct"].round(2),
            "n_classes": z["n_classes"].astype(int),
            "hors_reference": z["hors_reference"],
            "detail": z["detail"],
            "version_methodo": config.projet.satellite.version_methodo,
        }
    )
    return sortie.sort_values(["indice", "zone_id", "mois"], ignore_index=True)[COLONNES_ZONE]


def calculer(config: Config) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Écrit `satellite_mois.parquet` et `satellite_zone.parquet` ; renvoie les deux tables."""
    table = construire(config)
    zones = indice_zone(config, table)
    sortie = dossier_satellite(config)
    sortie.mkdir(parents=True, exist_ok=True)
    table.to_parquet(sortie / "satellite_mois.parquet", index=False)
    zones.to_parquet(sortie / "satellite_zone.parquet", index=False)
    return table, zones
