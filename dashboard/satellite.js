// Observatoire de la sécheresse : page « Satellite » (brique V2, architecture_v2.md).
// NDVI et NDMI mensuels par zone et par classe d'occupation du sol (comparés à la même classe, au même
// mois, sur 2018-2025), surface de crue des marais de décembre à mars. Hors composite hebdomadaire.
// Lit l'API de la même origine, ou les fichiers exportés (version publique, make site).

/* global echarts */

import * as maplibregl from "https://cdn.jsdelivr.net/npm/maplibre-gl@6.13.0/dist/maplibre-gl.mjs";
import {
  IGN, GRIS, TRAIT, MOIS, MOIS_LONGS, nombre, echapper, el, STATIQUE, api, fichier, alerte,
  initialiserLegende, initialiserSeparateur, ajusterEmprise, tableau, blocGraphique,
} from "./commun.js";

const INDICES = { ndvi: "NDVI", ndmi: "NDMI" };
const MOTIFS = {
  "pixels valides insuffisants": "trop peu de pixels sans nuage",
  "référence insuffisante": "référence trop courte pour situer la valeur",
  "groupe trop petit": "groupe d'occupation du sol trop petit",
  "couverture insuffisante": "classes présentes trop peu étendues dans la zone",
  "aucune classe publiée": "aucune classe publiée ce mois-ci",
};
const PLAGES = { "2 ans": 24, "5 ans": 60, Tout: 1200 }; // en mois
const SANS_VALEUR = "#c8c8c2";

const etat = {
  territoire: "", version: "", classes: [], seuils: [], mois: [], provisoires: new Set(), classesOcs: [], marais: [],
  references: null, zones: null, crue: null, courant: null, lignes: [], zonesIndice: [], indiceZone: null,
  indice: "ndmi", classeOcs: null,
  selection: null, plage: "5 ans",
};
let carte;
const bulle = new maplibregl.Popup({ closeButton: false, closeOnClick: false, offset: 10 });

// --- Outils --------------------------------------------------------------------------------

const moisLibelle = (m) => `${MOIS_LONGS[Number(m.slice(5)) - 1]} ${m.slice(0, 4)}`;
const moisCourt = (m) => `${MOIS[Number(m.slice(5)) - 1]} ${m.slice(0, 4)}`;
const dateMois = (m) => new Date(Date.UTC(Number(m.slice(0, 4)), Number(m.slice(5)) - 1, 1));
function decalerMois(m, pas) {
  const total = Number(m.slice(0, 4)) * 12 + Number(m.slice(5)) - 1 + pas;
  return `${Math.floor(total / 12)}-${String((total % 12) + 1).padStart(2, "0")}`;
}
const rangTexte = (l) => (l.rang == null ? "—" : `${nombre(l.rang, 1)} sur ${l.n_annees_ref + (l.hors_reference ? 1 : 0)}`);
const classeOcs = (id) => etat.classesOcs.find((c) => c.id === id);
const ZONE = "zone:"; // préfixe des choix « indice de la zone » (fusion des classes, D20)
const modeZone = () => etat.classeOcs?.startsWith(ZONE);
const sousIndice = () => etat.classeOcs.slice(ZONE.length);
const nomIndiceZone = (id) => etat.indiceZone.indices.find((i) => i.id === id)?.nom ?? id;
const nomOcs = (id) => (id?.startsWith(ZONE) ? nomIndiceZone(id.slice(ZONE.length)) : classeOcs(id)?.nom ?? id);
const nomChoix = () => (modeZone() ? `Stress de la végétation (${INDICES[etat.indice]}) : ${nomOcs(etat.classeOcs)}` : `${INDICES[etat.indice]} · ${nomOcs(etat.classeOcs)}`);
const libelleAnnee = (m) => `${moisLibelle(m)}${etat.provisoires.has(m) ? " (provisoire)" : ""}`;

// --- Source des données --------------------------------------------------------------------

const source = STATIQUE ? {
  generalites: () => Promise.all(["accueil", "classes", "satellite/accueil", "zones"].map((n) => fichier(`donnees/${n}.${n === "zones" ? "geojson" : "json"}`))),
  async mois(mois) {
    const annee = await fichier(`donnees/satellite/mois/${mois.slice(0, 4)}.json`);
    if (!annee[mois]) throw new Error(`mois ${mois} absent de l'export`);
    // lignes de classe d'occupation du sol, et indice de la zone (sans classe)
    return { lignes: annee[mois].filter((l) => l.classe_ocs), zones: annee[mois].filter((l) => !l.classe_ocs) };
  },
  async serieZone(zoneId) {
    return (await fichier(`donnees/satellite/series/${zoneId}.json`)).zone ?? { global: [], foret: [], culture: [] };
  },
  async serie(zoneId, indice, classe) {
    return (await fichier(`donnees/satellite/series/${zoneId}.json`))[indice]?.[classe] ?? [];
  },
  crue: () => fichier("donnees/satellite/crue.json"),
} : {
  generalites: () => Promise.all([api("/"), api("/classes"), api("/satellite"), api("/zones")]),
  async mois(mois) { const r = await api(`/satellite/mois/${mois}`); return { lignes: r.lignes, zones: r.zones }; },
  async serieZone(zoneId) { return (await api(`/satellite/zones/${zoneId}/indice`)).series; },
  async serie(zoneId, indice, classe) {
    return (await api(`/satellite/zones/${zoneId}/series?indice=${indice}&classe_ocs=${classe}`)).points;
  },
  crue: () => api("/satellite/crue"),
};

// --- Classes de la zone --------------------------------------------------------------------

const classe = (n) => etat.classes.find((c) => c.classe === n);
const couleurClasse = (n) => classe(n)?.couleur ?? SANS_VALEUR;

function puceClasse(n, valeur) {
  if (!n) return el("span", { class: "classe" }, el("span", { class: "pastille", style: { background: SANS_VALEUR } }), "sans valeur");
  return el("span", { class: "classe" },
    el("span", { class: "pastille", style: { background: couleurClasse(n) } }),
    `${n} – ${classe(n).libelle}`, valeur !== undefined && valeur !== null ? ` (${nombre(valeur)})` : "");
}

const puceClasseCourte = (n) => el("span", { class: "classe", title: `${n} – ${classe(n).libelle}` },
  el("span", { class: "pastille", style: { background: couleurClasse(n) } }), String(n));

const expressionClasse = () => [
  "match", ["coalesce", ["get", "classe"], 0],
  ...etat.classes.flatMap((c) => [c.classe, c.couleur]), SANS_VALEUR,
];

function piecesClasses() {
  const s = etat.seuils;
  return etat.classes.map((c, i) => ({
    ...(i > 0 ? { gt: s[i - 1] } : {}), ...(i < s.length ? { lte: s[i] } : {}), color: c.couleur,
  }));
}

// --- Lignes du mois ------------------------------------------------------------------------

const lignesChoisies = () => (modeZone()
  ? etat.zonesIndice.filter((l) => l.indice === sousIndice())
  : etat.lignes.filter((l) => l.indice === etat.indice && l.classe_ocs === etat.classeOcs));
const ligneDeZone = (zoneId) => lignesChoisies().find((l) => l.zone_id === zoneId);

// --- Carte ---------------------------------------------------------------------------------

function initialiserCarte() {
  carte = new maplibregl.Map({
    container: "carte",
    style: {
      version: 8,
      sources: { ign: { type: "raster", tiles: [IGN], tileSize: 256, maxzoom: 18, attribution: "© IGN – Plan IGN" } },
      layers: [{ id: "ign", type: "raster", source: "ign", paint: { "raster-saturation": -0.3 } }],
    },
    center: [-1.3, 46.65], zoom: 8, attributionControl: { compact: true },
  });
  carte.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
  return new Promise((resolve) => carte.on("load", () => { ajouterCouches(); resolve(); }));
}

function ajouterCouches() {
  carte.addSource("zones", { type: "geojson", data: { type: "FeatureCollection", features: [] }, promoteId: "zone_id" });
  carte.addLayer({
    id: "zones", type: "fill", source: "zones",
    paint: {
      "fill-color": expressionClasse(),
      "fill-opacity": ["case", ["boolean", ["feature-state", "survol"], false], 0.85, 0.68],
    },
  });
  carte.addLayer({
    id: "zones-contour", type: "line", source: "zones",
    paint: { "line-color": "#2d2d2b", "line-width": ["case", ["boolean", ["feature-state", "selection"], false], 3, 0.8] },
  });
  let survolee = null;
  carte.on("mousemove", (e) => {
    const [objet] = carte.queryRenderedFeatures(e.point, { layers: ["zones"] });
    if (survolee !== null) carte.setFeatureState({ source: "zones", id: survolee }, { survol: false });
    survolee = null;
    if (!objet) { bulle.remove(); carte.getCanvas().style.cursor = ""; return; }
    carte.getCanvas().style.cursor = "pointer";
    survolee = objet.properties.zone_id;
    carte.setFeatureState({ source: "zones", id: survolee }, { survol: true });
    bulle.setLngLat(e.lngLat).setDOMContent(contenuBulle(objet.properties)).addTo(carte);
  });
  carte.getCanvas().addEventListener("mouseleave", () => bulle.remove());
  carte.on("click", (e) => {
    const [objet] = carte.queryRenderedFeatures(e.point, { layers: ["zones"] });
    if (objet) selectionner(objet.properties.zone_id);
  });
}

function contenuBulle(p) {
  const lignes = [nomChoix()];
  if (p.classe) {
    lignes.push(`${p.classe} – ${classe(p.classe).libelle} (${nombre(p.valeur)})`);
    lignes.push(modeZone() ? `Rang ${rangTexte(p)} · ${p.n_classes} classes, ${nombre(p.couverture_pct, 0)} % de la zone`
      : `Anomalie : ${nombre(p.valeur_brute, 3)} · rang ${rangTexte(p)}`);
  } else {
    lignes.push(`Pas de valeur : ${MOTIFS[p.motif] ?? (modeZone() ? "publié d'avril à octobre" : "absente de ce mois")}`);
  }
  return el("div", {}, el("div", { class: "bulle-titre" }, p.libelle), ...lignes.map((l) => el("div", { class: "bulle-ligne" }, l)));
}

function colorerCarte() {
  const parZone = new Map(lignesChoisies().map((l) => [l.zone_id, l]));
  carte.getSource("zones").setData({
    type: "FeatureCollection",
    features: etat.zones.features.map((f) => ({
      ...f, properties: { zone_id: f.properties.zone_id, libelle: f.properties.libelle, ...(parZone.get(f.properties.zone_id) ?? {}) },
    })),
  });
}

function legende() {
  document.getElementById("legende").replaceChildren(
    el("h3", {}, `Classe de la zone : ${nomChoix()}`),
    el("ul", {}, etat.classes.map((c) => el("li", {}, el("span", { class: "pastille", style: { background: c.couleur } }), `${c.classe} – ${c.libelle}`)),
      el("li", {}, el("span", { class: "pastille", style: { background: SANS_VALEUR } }), "Sans valeur ce mois-ci")),
    el("p", { class: "note" }, modeZone()
      ? `Classe 1 : stress de la végétation très au-dessus de la normale de la zone, au même mois. Moyenne des classes d'occupation du sol (${INDICES[etat.indice]}), pondérée par leur surface ; publiée de ${MOIS_LONGS[etat.indiceZone.mois[0] - 1]} à ${MOIS_LONGS[etat.indiceZone.mois.at(-1) - 1]}.`
      : "Classe 1 : végétation très en dessous de la normale de la même classe d'occupation du sol, au même mois."),
  );
}

// --- Chiffres clés -------------------------------------------------------------------------

function derniereCrue(marais) {
  return marais.points.filter((p) => p.mois <= etat.courant && p.valeur_brute != null).at(-1);
}

function tuiles() {
  const choisies = lignesChoisies();
  const publiees = choisies.filter((l) => l.classe);
  const seches = publiees.filter((l) => l.classe <= 2).length;
  const sans = choisies.filter((l) => !l.classe);
  const motifs = new Map();
  for (const l of sans) motifs.set(l.motif, (motifs.get(l.motif) ?? 0) + 1);
  const [motif] = [...motifs].sort((a, b) => b[1] - a[1])[0] ?? [];
  const tuile = (libelle, valeur, detail) => el("div", { class: "tuile" },
    el("div", { class: "tuile-libelle" }, libelle), el("div", { class: "tuile-valeur" }, valeur),
    el("div", { class: "tuile-detail" }, detail));
  document.getElementById("tuiles").replaceChildren(
    tuile(`Zones en classes 1-2 · ${nomChoix()}`, publiees.length ? `${seches} / ${publiees.length}` : "—",
      choisies.length ? libelleAnnee(etat.courant) : `indice de zone publié de ${MOIS_LONGS[etat.indiceZone.mois[0] - 1]} à ${MOIS_LONGS[etat.indiceZone.mois.at(-1) - 1]}`),
    tuile("Zones sans valeur", choisies.length ? `${sans.length} / ${choisies.length}` : "—",
      motif ? MOTIFS[motif] ?? motif : choisies.length ? "toutes les zones ont une valeur" : "hors saison"),
    ...(etat.crue?.marais ?? []).map((m) => {
      const p = derniereCrue(m);
      return tuile(`Dernière crue publiée : ${m.nom}`, p ? `${nombre(p.valeur_brute, 0)} ha` : "—",
        p ? `${moisLibelle(p.mois)} · rang ${rangTexte(p)}` : "décembre à mars seulement");
    }),
  );
}

// --- Panneau : synthèse du mois, zone ------------------------------------------------------

function selectionner(zoneId) {
  if (etat.selection) carte.setFeatureState({ source: "zones", id: etat.selection }, { selection: false });
  etat.selection = zoneId;
  afficherPanneau();
  memoriser();
}

async function afficherPanneau() {
  const panneau = document.getElementById("panneau");
  panneau.querySelectorAll(".graphique").forEach((g) => echarts.getInstanceByDom(g)?.dispose());
  if (etat.selection) carte.setFeatureState({ source: "zones", id: etat.selection }, { selection: true });
  try {
    const blocs = etat.selection ? await panneauZone(etat.selection) : panneauSynthese();
    panneau.replaceChildren(...blocs.filter(Boolean));
  } catch (erreur) {
    panneau.replaceChildren(el("p", { class: "note" }, `Données indisponibles : ${erreur.message}`), retour());
  }
}

const retour = () => el("button", { class: "lien", onclick: () => selectionner(null) }, "← Synthèse du mois");

const complet = (tableauEl) => { tableauEl.classList.add("complet"); return tableauEl; };

function choisirClasse(id) {
  etat.classeOcs = id;
  document.getElementById("classe-ocs").value = id;
  synchroniserIndice();
  rafraichir();
}

// L'indice de la zone (D20) est fixé par la configuration : le choix NDVI / NDMI ne vaut que pour une classe
function synchroniserIndice() {
  const choix = document.getElementById("indice");
  if (modeZone()) etat.indice = etat.indiceZone.indice;
  choix.value = etat.indice;
  choix.disabled = modeZone();
}

const grille = (de, a) => { const m = []; for (let x = de; x <= a; x = decalerMois(x, 1)) m.push(x); return m; };

function panneauSynthese() {
  const lignes = etat.lignes.filter((l) => l.indice === etat.indice);
  const mediane = (v) => { const t = v.slice().sort((a, b) => a - b); return t.length ? (t[Math.floor((t.length - 1) / 2)] + t[Math.ceil((t.length - 1) / 2)]) / 2 : null; };
  const rangees = etat.classesOcs.map((c) => {
    const l = lignes.filter((x) => x.classe_ocs === c.id), publiees = l.filter((x) => x.classe);
    return [
      el("button", { class: "lien", onclick: () => choisirClasse(c.id) }, c.nom),
      `${publiees.length} / ${l.length}`, publiees.length ? publiees.filter((x) => x.classe <= 2).length : "—",
      nombre(mediane(publiees.map((x) => x.valeur_brute)), 3),
    ];
  });
  const titre = el("div", { class: "panneau-entete" }, el("div", {}, el("h2", {}, modeZone() ? `Stress de la végétation, ${moisLibelle(etat.courant)}` : `${INDICES[etat.indice]} de ${moisLibelle(etat.courant)}`),
    el("p", { class: "meta" }, `${etat.territoire}${etat.provisoires.has(etat.courant) ? " · mois en cours, provisoire" : ""}`)));
  const blocs = [
    titre,
    ...blocsZones(),
    el("p", { class: "note" }, `Chaque classe d'occupation du sol est comparée à elle-même, au même mois, sur ${etat.references.ndvi_ndmi.debut}-${etat.references.ndvi_ndmi.fin}. Cliquer sur une classe pour la voir sur la carte.`),
    el("h3", {}, `Classes d'occupation du sol (${INDICES[etat.indice]})`),
    complet(tableau(["Classe", "Zones", "Cl. 1-2", "Anomalie médiane"], rangees, [1, 2, 3])),
    el("p", { class: "note" }, "Zones : publiées / présentes. Cl. 1-2 : nombre de zones où la végétation est très en dessous ou en dessous de la normale."),
  ];
  blocs.push(...blocsCrue());
  return blocs;
}

function blocsZones() {
  // Indice de stress de la végétation de chaque zone (D20), de la plus sèche à la plus humide
  const de = (zoneId, indice) => etat.zonesIndice.find((l) => l.zone_id === zoneId && l.indice === indice);
  const marque = (l) => (l?.classe ? el("span", { class: "classe", title: `${l.classe} – ${classe(l.classe).libelle}` },
    el("span", { class: "pastille", style: { background: couleurClasse(l.classe) } }), nombre(l.valeur, 2)) : el("span", { class: "meta", title: MOTIFS[l?.motif] ?? "" }, "—"));
  if (!etat.zonesIndice.length) {
    return [el("p", { class: "note" }, `L'indice de stress de la végétation par zone est publié de ${MOIS_LONGS[etat.indiceZone.mois[0] - 1]} à ${MOIS_LONGS[etat.indiceZone.mois.at(-1) - 1]} : pas de valeur en ${moisLibelle(etat.courant)}.`)];
  }
  const zones = etat.zones.features.map((f) => f.properties).sort((a, b) => (de(a.zone_id, "global")?.valeur ?? 9) - (de(b.zone_id, "global")?.valeur ?? 9));
  const rangees = zones.map((z) => [
    el("button", { class: "lien", onclick: () => selectionner(z.zone_id) }, nomCourt(z.libelle)),
    marque(de(z.zone_id, "global")), marque(de(z.zone_id, "foret")), marque(de(z.zone_id, "culture")),
  ]);
  return [
    el("h3", {}, `Stress de la végétation par zone (${INDICES[etat.indiceZone.indice]})`),
    complet(tableau(["Zone", "Global", "Forêts", "Cultures"], rangees)),
    el("p", { class: "note" }, "Du plus sec au plus humide. Moyenne des classes d'occupation du sol, pondérée par leur surface, située sur la référence de la zone : classe 1 = très sec."),
  ];
}

const nomCourt = (libelle) => libelle.replace(/^Bocage - /, "").split(",")[0];

function blocsCrue() {
  if (!etat.crue) return [];
  const blocs = [el("h2", { style: { marginTop: "22px" } }, "Crue des marais en hiver"),
    el("p", { class: "note" }, `Surface inondée en hectares (Sentinel-1, de décembre à mars). Le rang situe le mois parmi les mêmes mois de ${etat.references.crue.debut}-${etat.references.crue.fin} : 1 = le moins inondé. Barre claire : hiver hors de cette période.`)];
  for (const m of etat.crue.marais) {
    const points = m.points.filter((p) => p.mois <= etat.courant);
    if (!points.length) continue;
    const [titre, ...reste] = blocGraphique(m.nom, (g) => grapheCrue(g, points), () => points.map((p) => [moisCourt(p.mois), nombre(p.valeur_brute, 0), nombre(p.mediane_ref, 0), rangTexte(p)]),
      ["Mois", "Surface (ha)", "Médiane de la référence (ha)", "Rang"], [1, 2]);
    blocs.push(titre, noteTendance(m.tendance), ...reste);
    blocs.push(...blocsRegimes(m, points));
  }
  return blocs;
}

// Régimes hydrauliques de l'EPMP (Q14) : le détail sous le total, pour le Marais poitevin seulement.
const REGIMES = [
  ["mouille", "Mouillé", "#2a78d6"], ["intermediaire", "Intermédiaire", "#4aa89a"],
  ["desseche", "Desséché", "#e3a23a"], ["autres", "Autres", "#9a9a96"],
];

function blocsRegimes(marais, points) {
  const avec = points.filter((p) => p.regimes);
  if (!avec.length) return [];
  const [titre, ...reste] = blocGraphique(`${marais.nom} : par régime`, (g) => grapheRegimes(g, avec),
    () => avec.map((p) => [moisCourt(p.mois), ...REGIMES.map(([cle]) => nombre(p.regimes[cle], 0))]),
    ["Mois", ...REGIMES.map(([, nom]) => nom)], [1, 2, 3, 4]);
  return [titre, el("p", { class: "note" },
    "Surface par régime des grandes entités de l'Établissement public du Marais poitevin (EPMP), en hectares : marais mouillé, intermédiaire, desséché, et autres (le reste du domaine). La médiane de chaque régime est calculée séparément : leur somme peut s'écarter de quelques pourcents du total ci-dessus. Découpage de l'EPMP, dont la licence de réutilisation est en cours de confirmation."), ...reste];
}

function grapheRegimes(instance, points) {
  instance.setOption({
    animation: false, grid: { left: 52, right: 14, top: 40, bottom: 46 },
    legend: { top: 0, left: 0, icon: "roundRect", itemWidth: 12, itemHeight: 10, textStyle: { color: GRIS.texte } },
    xAxis: { type: "category", data: points.map((p) => moisCourt(p.mois)), axisLabel: { color: GRIS.texte, rotate: 60, hideOverlap: true, fontSize: 10 }, axisLine: { lineStyle: { color: GRIS.axe } } },
    yAxis: { type: "value", min: 0, axisLabel: { color: GRIS.texte, formatter: "{value} ha" }, splitLine: { lineStyle: { color: GRIS.grille } } },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, formatter: (params) => {
      const p = points[params[0].dataIndex];
      const somme = REGIMES.reduce((s, [cle]) => s + p.regimes[cle], 0);
      return `<b>${echapper(moisLibelle(p.mois))}</b>` + REGIMES.map(([cle, nom]) => `<br>${echapper(nom)} : ${nombre(p.regimes[cle], 0)} ha`).join("")
        + `<br>Somme : ${nombre(somme, 0)} ha · total publié : ${nombre(p.valeur_brute, 0)} ha`;
    } },
    series: REGIMES.map(([cle, nom, couleur]) => ({
      name: nom, type: "bar", stack: "regimes", barMaxWidth: 14, color: couleur, itemStyle: { color: couleur },
      data: points.map((p) => p.regimes[cle]),
    })),
  });
}

function noteTendance(t) {
  // Tendance des surfaces d'hiver (D16) : pente de Theil-Sen et test de Kendall sur les hivers complets
  if (!t || t.pente_ha_par_an == null) return null;
  const signe = (v) => `${v > 0 ? "+" : ""}${nombre(v, 1)}`;
  const significative = t.p_kendall < 0.05;
  return el("p", { class: "note" },
    `Hivers ${t.premier_hiver}-${t.dernier_hiver + 1} (${t.n_hivers} hivers complets) : surface médiane ${nombre(t.mediane_ha, 0)} ha, `,
    `tendance ${signe(t.pente_ha_par_an)} ha par an (intervalle à 95 % : ${signe(t.pente_ic95_bas)} à ${signe(t.pente_ic95_haut)}), test de Kendall p = ${nombre(t.p_kendall, 2)} : `,
    el("b", {}, significative ? "tendance détectable." : "aucune tendance détectable."));
}

function grapheCrue(instance, points) {
  instance.setOption({
    animation: false, grid: { left: 52, right: 14, top: 40, bottom: 46 },
    legend: { top: 0, left: 0, icon: TRAIT, itemWidth: 14, textStyle: { color: GRIS.texte } },
    xAxis: { type: "category", data: points.map((p) => moisCourt(p.mois)), axisLabel: { color: GRIS.texte, rotate: 60, hideOverlap: true, fontSize: 10 }, axisLine: { lineStyle: { color: GRIS.axe } } },
    yAxis: { type: "value", min: 0, axisLabel: { color: GRIS.texte, formatter: "{value} ha" }, splitLine: { lineStyle: { color: GRIS.grille } } },
    tooltip: { trigger: "axis", formatter: (params) => {
      const p = points[params[0].dataIndex];
      return `<b>${echapper(moisLibelle(p.mois))}</b><br>Surface : <b>${nombre(p.valeur_brute, 0)} ha</b><br>Médiane de la référence : ${nombre(p.mediane_ref, 0)} ha<br>Rang : ${echapper(rangTexte(p))}`;
    } },
    series: [
      { name: "Surface de crue", type: "bar", barMaxWidth: 14, data: points.map((p) => ({ value: p.valeur_brute, itemStyle: { color: p.hors_reference ? "#9ec3ee" : "#2a78d6" } })) },
      { name: "Médiane de la référence", type: "line", showSymbol: false, lineStyle: { width: 1.5, color: "#52514e", type: "dashed" }, color: "#52514e", data: points.map((p) => p.mediane_ref) },
    ],
  });
}

const axeTemps = () => ({
  type: "time", axisLine: { lineStyle: { color: GRIS.axe } }, splitLine: { show: false },
  axisLabel: { color: GRIS.texte, hideOverlap: true, formatter: (v) => { const d = new Date(v); return d.getMonth() === 0 ? String(d.getFullYear()) : MOIS[d.getMonth()]; } },
});

function grapheSerie(instance, points) {
  const donnee = (garder) => points.map((p) => [dateMois(p.mois), garder(p) && p.valeur != null ? p.valeur : null, p]);
  instance.setOption({
    animation: false, grid: { left: 36, right: 14, top: 30, bottom: 26 },
    legend: { top: 0, left: 0, icon: TRAIT, itemWidth: 14, textStyle: { color: GRIS.texte } },
    xAxis: axeTemps(),
    yAxis: { type: "value", min: -3, max: 3, interval: 1, axisLabel: { color: GRIS.texte }, splitLine: { lineStyle: { color: GRIS.grille } } },
    visualMap: { show: false, type: "piecewise", dimension: 1, seriesIndex: 0, pieces: piecesClasses() },
    tooltip: { trigger: "axis", axisPointer: { type: "line", lineStyle: { color: "#9a9993" } }, formatter: (params) => {
      const p = params[0].value[2];
      const ligne = p.classe ? `${p.classe} – ${echapper(classe(p.classe).libelle)} (${nombre(p.valeur)})` : echapper(MOTIFS[p.motif] ?? "pas de valeur");
      return `<b>${echapper(moisLibelle(p.mois))}</b>${p.provisoire ? " (provisoire)" : ""}<br>${ligne}<br>Anomalie : ${nombre(p.valeur_brute, 3)} · rang ${echapper(rangTexte(p))}`;
    } },
    series: [
      { name: "Valeur", type: "line", data: donnee((p) => !p.hors_reference), showSymbol: true, symbolSize: 5, lineStyle: { width: 2 },
        markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: GRIS.axe, width: 1 }, data: etat.seuils.map((s) => ({ yAxis: s })) },
        markArea: { silent: true, itemStyle: { color: "rgba(77,175,74,0.08)" }, data: [[{ yAxis: etat.seuils[2] }, { yAxis: etat.seuils[3] }]] } },
      { name: "Hors référence", type: "line", data: donnee((p) => p.hors_reference), showSymbol: true, symbolSize: 8,
        lineStyle: { width: 0 }, itemStyle: { color: "#ffffff", borderColor: "#2d2d2b", borderWidth: 1.5 }, color: "#2d2d2b" },
    ],
  });
}

function rangeesClasses(zoneId) {
  return etat.classesOcs.map((c) => {
    const l = etat.lignes.find((x) => x.zone_id === zoneId && x.indice === etat.indice && x.classe_ocs === c.id);
    if (!l) return null;
    return [el("button", { class: `lien${c.id === etat.classeOcs ? " selection" : ""}`, onclick: () => choisirClasse(c.id) }, c.nom),
      l.classe ? puceClasseCourte(l.classe) : el("span", { class: "meta", title: MOTIFS[l.motif] ?? "" }, "sans valeur"),
      l.valeur_brute == null ? "—" : `${nombre(l.valeur_brute, 3)} (${rangTexte(l)})`];
  }).filter(Boolean);
}

const COULEURS_ZONE = { global: "#2a78d6", foret: "#1baf7a", culture: "#eb6834" };

function grapheZone(instance, series, choix, debut, fin) {
  // Les mois hors saison n'ont pas de point : on les remplit de vides pour ne pas relier octobre à avril
  const donnee = (indice, garder = () => true) => grille(debut, fin).map((m) => {
    const p = (series[indice] ?? []).find((x) => x.mois === m);
    return [dateMois(m), p && p.valeur != null && garder(p) ? p.valeur : null, p ?? { mois: m }];
  });
  const autres = Object.keys(COULEURS_ZONE).filter((i) => i !== choix);
  instance.setOption({
    animation: false, grid: { left: 36, right: 14, top: 36, bottom: 26 },
    legend: { top: 0, left: 0, icon: TRAIT, itemWidth: 14, textStyle: { color: GRIS.texte }, data: [nomIndiceZone(choix), ...autres.map(nomIndiceZone), "Hors référence"] },
    xAxis: axeTemps(),
    yAxis: { type: "value", min: -3, max: 3, interval: 1, axisLabel: { color: GRIS.texte }, splitLine: { lineStyle: { color: GRIS.grille } } },
    visualMap: { show: false, type: "piecewise", dimension: 1, seriesIndex: 0, pieces: piecesClasses() },
    tooltip: { trigger: "axis", axisPointer: { type: "line", lineStyle: { color: "#9a9993" } }, formatter: (params) => {
      const lignes = params.filter((q) => q.seriesName !== "Hors référence" && q.value[1] !== null).map((q) => {
        const p = q.value[2];
        return `${echapper(q.seriesName)} : ${p.classe ? `${p.classe} – ${echapper(classe(p.classe).libelle)} (${nombre(p.valeur)})` : echapper(MOTIFS[p.motif] ?? "pas de valeur")}`;
      });
      return `<b>${echapper(moisLibelle(params[0].value[2].mois))}</b><br>${lignes.join("<br>") || "pas de valeur (hors saison)"}`;
    } },
    series: [
      { name: nomIndiceZone(choix), type: "line", data: donnee(choix, (p) => !p.hors_reference), showSymbol: true, symbolSize: 5, lineStyle: { width: 2.5 },
        markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: GRIS.axe, width: 1 }, data: etat.seuils.map((v) => ({ yAxis: v })) },
        markArea: { silent: true, itemStyle: { color: "rgba(77,175,74,0.08)" }, data: [[{ yAxis: etat.seuils[2] }, { yAxis: etat.seuils[3] }]] } },
      ...autres.map((i) => ({ name: nomIndiceZone(i), type: "line", data: donnee(i), showSymbol: false, color: COULEURS_ZONE[i], lineStyle: { width: 1.3, opacity: 0.8 } })),
      { name: "Hors référence", type: "line", data: donnee(choix, (p) => p.hors_reference), showSymbol: true, symbolSize: 8,
        lineStyle: { width: 0 }, itemStyle: { color: "#ffffff", borderColor: "#2d2d2b", borderWidth: 1.5 }, color: "#2d2d2b" },
    ],
  });
}

async function panneauZoneIndice(zoneId, zone) {
  // Indice de stress de la végétation de la zone (D20) : série des trois indices, puis détail par classe
  const series = await source.serieZone(zoneId);
  const choix = sousIndice();
  const debut = decalerMois(etat.courant, 1 - PLAGES[etat.plage]);
  const dans = (indice) => (series[indice] ?? []).filter((p) => p.mois >= debut && p.mois <= etat.courant);
  const ligne = etat.zonesIndice.find((l) => l.zone_id === zoneId && l.indice === choix);
  return [
    el("div", { class: "panneau-entete" }, el("div", {}, el("h2", {}, zone.libelle),
      el("p", { class: "meta" }, `${nomChoix()} · ${libelleAnnee(etat.courant)}`)), retour()),
    el("p", {}, puceClasse(ligne?.classe, ligne?.valeur)),
    ligne ? el("p", { class: "note" }, ligne.classe
      ? `Moyenne des ${ligne.n_classes} classes d'occupation du sol publiées (${nombre(ligne.couverture_pct, 0)} % de la surface de la zone) : ${nombre(ligne.valeur_brute, 3)}. Rang ${rangTexte(ligne)} parmi les années de référence, 1 = le plus sec.`
      : `Pas de valeur : ${MOTIFS[ligne.motif] ?? "absente de ce mois"}.`)
      : el("p", { class: "note" }, `Indice publié de ${MOIS_LONGS[etat.indiceZone.mois[0] - 1]} à ${MOIS_LONGS[etat.indiceZone.mois.at(-1) - 1]} ; pas de valeur en ${moisLibelle(etat.courant)}.`),
    el("div", { class: "outils" }, el("span", { class: "meta" }, "Période :"),
      Object.keys(PLAGES).map((p) => el("button", { class: "bouton", "aria-pressed": String(p === etat.plage), onclick: () => { etat.plage = p; afficherPanneau(); } }, p))),
    ...blocGraphique("Stress de la végétation de la zone", (g) => grapheZone(g, series, choix, debut, etat.courant),
      () => dans(choix).map((p) => [moisCourt(p.mois), nombre(p.valeur_brute, 3), nombre(p.valeur), rangTexte(p), p.classe ? `${p.classe} – ${classe(p.classe).libelle}` : "—"]),
      ["Mois", "Moyenne des classes", "Valeur", "Rang", "Classe"], [1, 2]),
    el("p", { class: "note" }, "Trait épais : l'indice choisi, coloré par classe ; traits fins : les deux autres. Bande verte : normale (classe 4). Cercle blanc : mois hors de la période de référence."),
    el("h3", {}, `Détail par classe, ${moisLibelle(etat.courant)} (${INDICES[etat.indice]})`),
    complet(tableau(["Occupation du sol", "Classe", "Anomalie (rang)"], rangeesClasses(zoneId), [2])),
  ];
}

async function panneauZone(zoneId) {
  const zone = etat.zones.features.find((f) => f.properties.zone_id === zoneId).properties;
  if (modeZone()) return panneauZoneIndice(zoneId, zone);
  const serie = await source.serie(zoneId, etat.indice, etat.classeOcs);
  const debut = decalerMois(etat.courant, 1 - PLAGES[etat.plage]);
  const points = serie.filter((p) => p.mois >= debut && p.mois <= etat.courant);
  const ligne = ligneDeZone(zoneId);
  const de = (l) => (l?.classe ? `${nombre(l.mediane, 3)} (référence ${nombre(l.mediane_ref, 3)})` : "—");
  const rangees = rangeesClasses(zoneId);
  return [
    el("div", { class: "panneau-entete" }, el("div", {}, el("h2", {}, zone.libelle),
      el("p", { class: "meta" }, `${INDICES[etat.indice]} · ${nomOcs(etat.classeOcs)} · ${libelleAnnee(etat.courant)}`)), retour()),
    el("p", {}, puceClasse(ligne?.classe, ligne?.valeur)),
    ligne ? el("p", { class: "note" }, `${INDICES[etat.indice]} médian : ${de(ligne)}. Anomalie : ${nombre(ligne.valeur_brute, 3)}, rang ${rangTexte(ligne)} parmi les années de référence ; ${nombre(ligne.n_pixels, 0)} pixels de 10 m, dont ${nombre(ligne.pct_valides, 0)} % valides (assez d'images sans nuage).`)
      : el("p", { class: "note" }, "Cette classe n'existe pas dans la zone."),
    ligne && !ligne.classe ? el("p", { class: "note" }, `Pas de valeur : ${MOTIFS[ligne.motif] ?? "absente de ce mois"}.`) : null,
    el("div", { class: "outils" }, el("span", { class: "meta" }, "Période :"),
      Object.keys(PLAGES).map((p) => el("button", { class: "bouton", "aria-pressed": String(p === etat.plage), onclick: () => { etat.plage = p; afficherPanneau(); } }, p))),
    ...blocGraphique(`${INDICES[etat.indice]} : ${nomOcs(etat.classeOcs)}`, (g) => grapheSerie(g, points),
      () => points.map((p) => [moisCourt(p.mois), nombre(p.mediane, 3), nombre(p.valeur_brute, 3), rangTexte(p), p.classe ? `${p.classe} – ${classe(p.classe).libelle}` : "—"]),
      ["Mois", `${INDICES[etat.indice]} médian`, "Anomalie", "Rang", "Classe"], [1, 2, 3]),
    el("p", { class: "note" }, "Bande verte : normale (classe 4). Traits fins : seuils des classes. Cercle blanc : mois hors de la période de référence."),
    el("h3", {}, `Toutes les classes, ${moisLibelle(etat.courant)}`),
    complet(tableau(["Occupation du sol", "Classe", "Anomalie (rang)"], rangees, [2])),
    el("p", { class: "note" }, "Rang : 1 = la valeur la plus basse de la référence."),
  ];
}

// --- Adresse de la page : mois, indice, classe, zone (lien partageable) ---------------------

function memoriser() {
  const parametres = new URLSearchParams({ mois: etat.courant, indice: etat.indice, classe: etat.classeOcs });
  if (etat.selection) parametres.set("zone", etat.selection);
  history.replaceState(null, "", `#${parametres}`);
}

function lireAdresse() {
  const p = new URLSearchParams(location.hash.slice(1));
  if (INDICES[p.get("indice")]) etat.indice = p.get("indice");
  const choix = p.get("classe");
  if (classeOcs(choix) || (choix?.startsWith(ZONE) && etat.indiceZone.indices.some((i) => i.id === choix.slice(ZONE.length)))) etat.classeOcs = choix;
  if (!etat.classeOcs) etat.classeOcs = `${ZONE}global`; // par défaut : l'indice de stress de la végétation de la zone
  etat.selection = etat.zones.features.some((f) => f.properties.zone_id === p.get("zone")) ? p.get("zone") : null;
  if (etat.mois.includes(p.get("mois"))) return p.get("mois");
  // sans mois demandé, le dernier de la saison de l'indice de zone (le mois en cours en est souvent hors)
  const saison = (m) => etat.indiceZone.mois.includes(Number(m.slice(5)));
  return (modeZone() && etat.mois.find(saison)) || etat.mois[0];
}

// --- Chargement d'un mois ------------------------------------------------------------------

async function chargerMois(mois) {
  etat.courant = mois;
  document.getElementById("mois").value = mois;
  const i = etat.mois.indexOf(mois);
  document.getElementById("mois-suivant").disabled = i <= 0;
  document.getElementById("mois-precedent").disabled = i === etat.mois.length - 1;
  document.getElementById("panneau").style.opacity = 0.55;
  try {
    ({ lignes: etat.lignes, zones: etat.zonesIndice } = await source.mois(mois));
    alerte("");
    rafraichir();
  } catch (erreur) {
    alerte(`Chargement impossible : ${erreur.message}`);
  } finally {
    document.getElementById("panneau").style.opacity = 1;
  }
}

function rafraichir() {
  colorerCarte();
  legende();
  tuiles();
  afficherPanneau();
  memoriser();
}

function piedDePage(accueil) {
  const bandeau = document.getElementById("bandeau");
  bandeau.hidden = !(STATIQUE && accueil.avertissement);
  bandeau.textContent = accueil.avertissement ?? "";
  document.getElementById("lien-api").hidden = STATIQUE;
  document.getElementById("sources").textContent = (accueil.sources ?? []).length ? `Sources : ${accueil.sources.join(" · ")}.` : "";
}

// --- Démarrage -----------------------------------------------------------------------------

async function demarrer() {
  try {
    const [accueil, classes, sat, zones] = await source.generalites();
    Object.assign(etat, {
      territoire: accueil.territoire, classes: classes.classes, seuils: classes.seuils, mois: sat.mois, provisoires: new Set(sat.provisoires),
      classesOcs: sat.classes_ocs, marais: sat.marais, references: sat.references, version: sat.version_methodo, zones,
      indiceZone: sat.indice_zone,
    });
    etat.crue = await source.crue().catch(() => null); // facultatif : le reste s'affiche sans
    piedDePage(accueil);
  } catch (erreur) {
    alerte(`Données satellite indisponibles : ${erreur.message}`);
    return;
  }
  document.getElementById("titre").textContent = `Observatoire de la sécheresse – ${etat.territoire}`;
  document.title = `Satellite – ${etat.territoire}`;
  document.getElementById("pied-methode").textContent = `Méthode satellite ${etat.version} · dernier mois calculé ${libelleAnnee(etat.mois[0])}`;

  const choixMois = document.getElementById("mois");
  choixMois.replaceChildren(...etat.mois.map((m) => el("option", { value: m }, libelleAnnee(m))));
  const decaler = (pas) => { const i = etat.mois.indexOf(etat.courant) + pas; if (i >= 0 && i < etat.mois.length) chargerMois(etat.mois[i]); };
  document.getElementById("mois-precedent").addEventListener("click", () => decaler(1));
  document.getElementById("mois-suivant").addEventListener("click", () => decaler(-1));
  document.getElementById("mois-dernier").addEventListener("click", () => chargerMois(etat.mois[0]));
  choixMois.addEventListener("change", () => chargerMois(choixMois.value));
  document.getElementById("choix-mois").addEventListener("submit", (e) => e.preventDefault());

  const groupe = (type, titre) => el("optgroup", { label: titre }, etat.classesOcs.filter((c) => c.type === type).map((c) => el("option", { value: c.id }, c.nom)));
  const choixClasse = document.getElementById("classe-ocs");
  choixClasse.replaceChildren(
    el("optgroup", { label: "Indice de la zone (classes fusionnées)" }, etat.indiceZone.indices.map((i) => el("option", { value: `${ZONE}${i.id}` }, i.nom))),
    groupe("foret", "Forêts, par classe"), groupe("culture", "Cultures et prairies, par classe"));
  choixClasse.addEventListener("change", () => choisirClasse(choixClasse.value));
  const choixIndice = document.getElementById("indice");
  choixIndice.addEventListener("change", () => { etat.indice = choixIndice.value; rafraichir(); });
  document.getElementById("choix-sat").addEventListener("submit", (e) => e.preventDefault());

  const mois = lireAdresse();
  choixClasse.value = etat.classeOcs;
  synchroniserIndice();
  initialiserLegende();
  initialiserSeparateur(() => carte?.resize());
  await initialiserCarte();
  await chargerMois(mois);
  ajusterEmprise(carte, etat.zones);
  let redimensionne = false;
  new ResizeObserver(() => {
    if (redimensionne) return;
    redimensionne = true;
    requestAnimationFrame(() => {
      redimensionne = false;
      document.querySelectorAll(".graphique").forEach((g) => echarts.getInstanceByDom(g)?.resize());
    });
  }).observe(document.getElementById("panneau"));
}

demarrer();
