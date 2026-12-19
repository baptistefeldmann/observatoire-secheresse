"""API de l'observatoire (SPEC §8.1), en lecture seule sur PostGIS (rôle `lecteur`).

Lancement : service `api` de docker-compose (`make up`), port 8010 limité à la machine ;
documentation interactive sur `/docs`. Les semaines sont des semaines ISO « AAAA-Www », les
géométries du GeoJSON en WGS84."""

from __future__ import annotations

import json
from datetime import date
from functools import lru_cache
from pathlib import Path as Chemin
from statistics import NormalDist
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Path, Query
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Connection, Engine, create_engine, text

from api import requetes
from pipeline.calendrier import dimanche
from pipeline.config import Config, Environnement, charger_config

MOTIF_SEMAINE = r"^\d{4}-W(0[1-9]|[1-4]\d|5[0-3])$"
Semaine = Annotated[str, Query(pattern=MOTIF_SEMAINE, description="Semaine ISO, ex. 2026-W39")]
IndiceZone = Literal["composite", "spi_1", "spi_3", "spi_6", "ips", "debit", "onde"]
MOTIF_MOIS = r"^\d{4}-(0[1-9]|1[0-2])$"
MoisSatellite = Annotated[str, Query(pattern=MOTIF_MOIS, description="Mois civil, ex. 2026-07")]
IndiceSatellite = Literal["ndvi", "ndmi"]
INDICES_ZONE = {  # indice de stress de la zone (D20) -> libellé
    "global": "Global (toutes les classes)",
    "foret": "Forêts",
    "culture": "Cultures et prairies",
}
Source = Literal["piezo", "hydro", "onde", "retenue"]
PREMIERE, DERNIERE = "0000-W01", "9999-W53"

app = FastAPI(
    title="Observatoire de la sécheresse",
    description="Indices hebdomadaires de sécheresse par zone et par station (lecture seule). "
    "Dashboard : /dashboard/.",
    version="1.0",
)
# Dashboard (SPEC §8.2) servi par l'API : même origine, donc pas de réglage CORS
DASHBOARD = Chemin(__file__).resolve().parents[1] / "dashboard"
app.mount("/dashboard", StaticFiles(directory=DASHBOARD, html=True), name="dashboard")


@lru_cache
def config() -> Config:
    return charger_config()


@lru_cache
def moteur() -> Engine:
    return create_engine(Environnement().url_lecteur, pool_pre_ping=True)


def connexion(base: Annotated[Engine, Depends(moteur)]) -> Any:
    with base.connect() as c:
        yield c


Base = Annotated[Connection, Depends(connexion)]
Configuration = Annotated[Config, Depends(config)]


def _lignes(base: Connection, requete: str, **parametres: Any) -> list[dict[str, Any]]:
    return [dict(r) for r in base.execute(text(requete), parametres).mappings()]


def _derniere_semaine(base: Connection) -> str:
    semaine: str | None = base.execute(
        text("SELECT max(semaine) FROM idx.composite_zone")
    ).scalar_one()
    if semaine is None:
        raise HTTPException(503, "aucun indice en base : lancer make indices puis make db-rebuild")
    return str(semaine)


def _collection(lignes: list[dict[str, Any]]) -> dict[str, Any]:
    """FeatureCollection GeoJSON ; la colonne `geometrie` porte la géométrie."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": json.loads(ligne.pop("geometrie")),
                "properties": ligne,
            }
            for ligne in lignes
        ],
    }


def _composite(detail: dict[str, Any] | None) -> dict[str, Any]:
    detail = detail or {}
    return {
        "n_composantes": detail.get("n_composantes"),
        "partiel": detail.get("partiel"),
        "manquantes": detail.get("manquantes"),
        "composantes": detail.get("composantes"),
        "valeur_brute": detail.get("valeur_brute"),  # avant restandardisation (D10)
        "reference": detail.get("reference"),  # semaines de référence de la zone (D10, D12)
    }


# --- Généralités -----------------------------------------------------------------------------


@app.get("/", summary="Territoire et état des données")
def accueil(base: Base, cfg: Configuration) -> dict[str, Any]:
    territoire = cfg.projet.territoire
    return {
        "territoire": territoire.nom,
        "slug": territoire.slug,
        "version_methodo": cfg.projet.indices.version_methodo,
        "derniere_semaine": _derniere_semaine(base),
        "documentation": "/docs",
        "dashboard": "/dashboard/",
        "avertissement": cfg.projet.publication.avertissement,
        "sources": cfg.projet.publication.sources,
    }


@app.get("/sante", summary="Disponibilité de la base")
def sante(base: Base) -> dict[str, str]:
    base.execute(text("SELECT 1"))
    return {"base": "ok"}


@app.get("/classes", summary="Échelle à 7 classes : seuils, libellés, couleurs")
def classes(cfg: Configuration) -> dict[str, Any]:
    return {
        "seuils": cfg.classes.seuils,
        "classes": [c.model_dump() for c in cfg.classes.classes],
    }


@app.get("/semaines", summary="Semaines disponibles, de la plus récente à la plus ancienne")
def semaines(base: Base) -> dict[str, Any]:
    liste = [r["semaine"] for r in _lignes(base, requetes.SEMAINES)]
    return {"derniere": liste[0] if liste else None, "semaines": liste}


# --- Zones -----------------------------------------------------------------------------------


@app.get("/zones", summary="Zones (GeoJSON) avec l'indice composite d'une semaine")
def zones(base: Base, cfg: Configuration, semaine: Semaine | None = None) -> dict[str, Any]:
    """Semaine la plus récente par défaut. Une zone sans composite cette semaine-là garde ses
    propriétés, avec un indice vide."""
    semaine = semaine or _derniere_semaine(base)
    lignes = _lignes(
        base, requetes.ZONES, semaine=semaine, tolerance=cfg.projet.api.simplification_m
    )
    for ligne in lignes:
        ligne["semaine"] = semaine
        ligne.update(_composite(ligne.pop("detail")))
    return _collection(lignes)


@app.get("/zones/{zone_id}/series", summary="Série hebdomadaire d'un indice de zone")
def serie_zone(
    base: Base,
    zone_id: Annotated[str, Path(description="Identifiant de zone, ex. SUD_VENDEE")],
    indice: IndiceZone = "composite",
    debut: Semaine | None = None,
    fin: Semaine | None = None,
) -> dict[str, Any]:
    zone = _lignes(base, requetes.ZONE, zone_id=zone_id)
    if not zone:
        raise HTTPException(404, f"zone inconnue : {zone_id}")
    bornes = {"zone_id": zone_id, "debut": debut or PREMIERE, "fin": fin or DERNIERE}
    if indice == "composite":
        points = _lignes(base, requetes.SERIE_COMPOSITE, **bornes)
        for point in points:
            point.update(_composite(point.pop("detail")))
    else:
        points = _lignes(base, requetes.SERIE_INDICE_ZONE, indice=indice, **bornes)
    return {"zone_id": zone_id, "libelle": zone[0]["libelle"], "indice": indice, "points": points}


# --- Stations --------------------------------------------------------------------------------


@app.get("/stations", summary="Stations (GeoJSON) avec leur indice ou dernier relevé")
def stations(
    base: Base, source: Source | None = None, semaine: Semaine | None = None
) -> dict[str, Any]:
    """Piézomètre et station hydrométrique : indice de la semaine. Retenue et station ONDE :
    dernier relevé ou dernière observation au dimanche de la semaine."""
    semaine = semaine or _derniere_semaine(base)
    lignes = _lignes(
        base, requetes.STATIONS, semaine=semaine, dimanche=dimanche(semaine), source=source
    )
    for ligne in lignes:
        ligne["semaine"] = semaine
    return _collection(lignes)


@app.get("/stations/{station_id:path}/series", summary="Chronique brute, indice et normale")
def serie_station(
    base: Base,
    station_id: Annotated[str, Path(description="Ex. piezo:05634X0013/SF3")],
    debut: Annotated[date | None, Query(description="Première date de la chronique")] = None,
    fin: Annotated[date | None, Query(description="Dernière date de la chronique")] = None,
) -> dict[str, Any]:
    """Chronique brute (niveau, débit journalier, remplissage, modalité ONDE), indices
    hebdomadaires de la période et enveloppe de la normale (minimum, médiane, maximum)."""
    trouvee = _lignes(base, requetes.STATION, station_id=station_id)
    if not trouvee:
        raise HTTPException(404, f"station inconnue : {station_id}")
    station = _collection(trouvee)["features"][0]
    source = station["properties"]["source"]
    debut, fin = debut or date(1900, 1, 1), fin or date(2999, 12, 31)
    requete, grandeur, unite = requetes.CHRONIQUES[source]
    chronique = _lignes(base, requete, station_id=station_id, debut=debut, fin=fin)

    semaine_debut = f"{debut.isocalendar()[0]:04d}-W{debut.isocalendar()[1]:02d}"
    semaine_fin = f"{fin.isocalendar()[0]:04d}-W{fin.isocalendar()[1]:02d}"
    indices = _lignes(
        base, requetes.INDICES_STATION, station_id=station_id, debut=semaine_debut, fin=semaine_fin
    )
    enveloppe: dict[str, Any]
    if source == "retenue":
        enveloppe = {
            "indice": "remplissage", "pas": "semaine", "unite": "%",
            "points": _lignes(base, requetes.ENVELOPPE_RETENUE, station_id=station_id,
                              annee=date.today().isocalendar()[0]),
        }  # fmt: skip
    else:
        points = _lignes(base, requetes.ENVELOPPE_STATION, station_id=station_id)
        enveloppe = {
            "indice": points[0]["indice"] if points else None,
            "pas": points[0]["pas"] if points else None,
            "unite": unite,
            "points": points,
        }
    return {
        "station": station,
        "chronique": {"grandeur": grandeur, "unite": unite, "points": chronique},
        "indices": indices,
        "enveloppe": enveloppe,
    }


# --- Brique satellite (V2) : NDVI et NDMI par zone et classe d'occupation du sol, crue -------


def _aucune_donnee_satellite() -> HTTPException:
    return HTTPException(
        503, "aucune donnée satellite : lancer make satellite puis make db-rebuild"
    )


def _classes_ocs(cfg: Config) -> list[dict[str, Any]]:
    ocs = cfg.nomenclature_ocs
    return [
        {"id": c.id, "nom": c.nom, "type": type_}
        for type_, classes in (("foret", ocs.foret.classes), ("culture", ocs.cultures.classes))
        for c in classes
    ]


@app.get("/satellite", summary="Brique satellite : mois, classes d'occupation du sol, marais")
def satellite(base: Base, cfg: Configuration) -> dict[str, Any]:
    """NDVI et NDMI sont publiés par zone et par classe (comparés à la même classe, D15 et D18),
    la surface de crue par marais, de décembre à mars (D16). Mensuel : hors semaine ISO."""
    mois = _lignes(base, requetes.SATELLITE_MOIS)
    if not mois:
        raise _aucune_donnee_satellite()
    crue = cfg.projet.satellite.crue
    reference = cfg.projet.periode_reference
    return {
        "version_methodo": cfg.projet.satellite.version_methodo,
        "derniere": mois[0]["mois"],
        "mois": [m["mois"] for m in mois],
        "provisoires": [m["mois"] for m in mois if m["provisoire"]],
        "classes_ocs": _classes_ocs(cfg),
        "indice_zone": {
            "indice": cfg.projet.satellite.indice_zone.indice,
            "mois": cfg.projet.satellite.indice_zone.mois,
            "indices": [{"id": i, "nom": n} for i, n in INDICES_ZONE.items()],
        },
        "marais": [{"id": m.id, "nom": m.nom} for m in crue.marais],
        "references": {
            "ndvi_ndmi": {"debut": reference.sentinel2.debut, "fin": reference.sentinel2.fin},
            "crue": {"debut": reference.sentinel1.debut, "fin": reference.sentinel1.fin},
        },
    }


@app.get("/satellite/mois/{mois}", summary="NDVI et NDMI d'un mois, par zone et classe")
def satellite_mois(
    base: Base,
    mois: Annotated[str, Path(pattern=MOTIF_MOIS, description="Ex. 2026-07")],
) -> dict[str, Any]:
    """`lignes` : une ligne par zone, indice et classe d'occupation du sol. Sans valeur (`valeur`
    vide), `motif` dit pourquoi : pixels valides ou référence insuffisants, groupe trop petit.
    `zones` : l'indice de stress de la végétation de chaque zone (D20), de avril à octobre."""
    lignes = _lignes(base, requetes.SATELLITE_DU_MOIS, mois=mois)
    if not lignes:
        raise HTTPException(404, f"aucune donnée satellite pour {mois}")
    zones = _lignes(base, requetes.SATELLITE_ZONES_DU_MOIS, mois=mois)
    return {"mois": mois, "lignes": lignes, "zones": zones}


@app.get("/satellite/zones/{zone_id}/series", summary="Série mensuelle d'une zone et d'une classe")
def satellite_serie(
    base: Base,
    cfg: Configuration,
    zone_id: Annotated[str, Path(description="Identifiant de zone, ex. SUD_VENDEE")],
    classe_ocs: Annotated[str, Query(description="Ex. pin_maritime, ble_tendre")],
    indice: IndiceSatellite = "ndvi",
    debut: MoisSatellite = "0000-01",
    fin: MoisSatellite = "9999-12",
) -> dict[str, Any]:
    zone = _lignes(base, requetes.ZONE, zone_id=zone_id)
    if not zone:
        raise HTTPException(404, f"zone inconnue : {zone_id}")
    if classe_ocs not in {c["id"] for c in _classes_ocs(cfg)}:
        raise HTTPException(404, f"classe d'occupation du sol inconnue : {classe_ocs}")
    points = _lignes(
        base, requetes.SATELLITE_SERIE, zone_id=zone_id, indice=indice, classe_ocs=classe_ocs,
        debut=debut, fin=fin,
    )  # fmt: skip
    return {
        "zone_id": zone_id, "libelle": zone[0]["libelle"], "indice": indice,
        "classe_ocs": classe_ocs, "points": points,
    }  # fmt: skip


@app.get(
    "/satellite/zones/{zone_id}/indice", summary="Indice de stress de la végétation d'une zone"
)
def satellite_indice_zone(
    base: Base,
    zone_id: Annotated[str, Path(description="Identifiant de zone, ex. SUD_VENDEE")],
    debut: MoisSatellite = "0000-01",
    fin: MoisSatellite = "9999-12",
) -> dict[str, Any]:
    """Série mensuelle des trois indices de la zone (global, forêts, cultures et prairies) :
    moyenne des valeurs centrées réduites du NDMI des classes, pondérée par la surface, puis
    restandardisée sur la référence de la zone (D20) ; publiée d'avril à octobre."""
    zone = _lignes(base, requetes.ZONE, zone_id=zone_id)
    if not zone:
        raise HTTPException(404, f"zone inconnue : {zone_id}")
    points = _lignes(base, requetes.SATELLITE_ZONE_SERIE, zone_id=zone_id, debut=debut, fin=fin)
    series: dict[str, list[dict[str, Any]]] = {i: [] for i in INDICES_ZONE}
    for p in points:
        series[p["indice"]].append({k: v for k, v in p.items() if k != "indice"})
    return {"zone_id": zone_id, "libelle": zone[0]["libelle"], "series": series}


@app.get("/satellite/crue", summary="Surface de crue des marais, de décembre à mars")
def satellite_crue(base: Base, cfg: Configuration) -> dict[str, Any]:
    """Surface en hectares (Sentinel-1, une orbite : D16, Q18), jamais un taux. Le rang situe le
    mois parmi les mêmes mois de la référence (1 = le moins inondé) ; pas de classe ni de
    valeur centrée réduite. Hors période de référence : le rang compte la valeur en plus.
    `tendance` : pente de Theil-Sen des surfaces d'hiver (ha par an, intervalle à 95 %) et test
    de Kendall (D16) ; vide si le calcul n'a pas eu lieu. `regimes` (Marais poitevin seulement) :
    surface par régime de l'EPMP (mouillé, intermédiaire, desséché, autres), médiane des passages
    du mois pour chacun : leur somme s'écarte un peu du total."""
    lignes = _lignes(base, requetes.SATELLITE_CRUE)
    if not lignes:
        raise _aucune_donnee_satellite()
    marais = cfg.projet.satellite.crue.marais
    series: dict[str, list[dict[str, Any]]] = {m.id: [] for m in marais}
    for ligne in lignes:
        series.setdefault(ligne["marais"], []).append(
            {k: v for k, v in ligne.items() if k != "marais"}
        )
    reference = cfg.projet.periode_reference.sentinel1
    tendances = {
        t["marais"]: {k: v for k, v in t.items() if k != "marais"}
        for t in _lignes(
            base, requetes.SATELLITE_TENDANCE, variante=cfg.projet.satellite.crue.reference.variante
        )
    }
    return {
        "reference": {"debut": reference.debut, "fin": reference.fin},
        "marais": [
            {"id": m.id, "nom": m.nom, "tendance": tendances.get(m.id), "points": series[m.id]}
            for m in marais
        ],
    }


# --- Synthèse --------------------------------------------------------------------------------


@app.get("/recurrence", summary="Part des semaines en classe 1 par zone et par année")
def recurrence(base: Base, cfg: Configuration) -> dict[str, Any]:
    """Indicateur de récurrence des sécheresses (D10) : sur une échelle fixe dans le temps, la
    part des semaines en classe 1 vaut `part_attendue_classe_1` sur la période de référence et
    augmente si les sécheresses se multiplient. Années ISO ; la dernière peut être incomplète."""
    derniere = _derniere_semaine(base)
    annee = int(derniere[:4])
    semaines_annee = date(annee, 12, 28).isocalendar().week
    zones: dict[str, dict[str, Any]] = {}
    for ligne in _lignes(base, requetes.RECURRENCE):
        zone = zones.setdefault(
            ligne["zone_id"],
            {"zone_id": ligne["zone_id"], "libelle": ligne["libelle"], "annees": []},
        )
        zone["reference"] = ligne["reference"] or zone.get("reference")
        zone["annees"].append(
            {k: ligne[k] for k in ("annee", "n_semaines", "n_classe_1", "n_classes_1_2",
                                   "n_partielles")}
        )  # fmt: skip
    seuils = cfg.classes.seuils
    return {
        "derniere_semaine": derniere,
        "annee_incomplete": annee if int(derniere[6:]) < semaines_annee else None,
        "part_attendue_classe_1": round(NormalDist().cdf(seuils[0]), 4),
        "part_attendue_classes_1_2": round(NormalDist().cdf(seuils[1]), 4),
        "zones": list(zones.values()),
    }


@app.get("/semaines/{semaine}/synthese", summary="Synthèse départementale d'une semaine")
def synthese(
    base: Base,
    cfg: Configuration,
    semaine: Annotated[str, Path(pattern=MOTIF_SEMAINE, description="Ex. 2026-W39")],
) -> dict[str, Any]:
    composites = _lignes(base, requetes.SYNTHESE_COMPOSITE, semaine=semaine)
    if not composites:
        raise HTTPException(404, f"aucun indice pour la semaine {semaine}")
    for ligne in composites:
        ligne.update(_composite(ligne.pop("detail")))
    repartition: dict[int, int] = {}
    for ligne in composites:
        repartition[ligne["classe"]] = repartition.get(ligne["classe"], 0) + 1
    annee, numero = int(semaine[:4]), int(semaine[6:])
    retenues = _lignes(base, requetes.SYNTHESE_RETENUES, annee=annee, numero=numero)[0]
    onde = _lignes(base, requetes.SYNTHESE_ONDE, semaine=semaine)
    for ligne in onde:
        ligne.update(ligne.pop("detail") or {})
    fin_semaine = dimanche(semaine)
    return {
        "semaine": semaine,
        "debut": date.fromordinal(fin_semaine.toordinal() - 6),
        "fin": fin_semaine,
        "version_methodo": cfg.projet.indices.version_methodo,
        "composite": {
            "zones": composites,
            "repartition": dict(sorted(repartition.items())),
            "zones_seches": sum(n for c, n in repartition.items() if c <= 2),
        },
        "stations": _lignes(base, requetes.SYNTHESE_STATIONS, semaine=semaine),
        "onde": onde,
        "retenues": {"total": retenues["courant"], "enveloppe": retenues["enveloppe"]},
    }
