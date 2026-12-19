/* global echarts */

// Outils partagés par les pages du dashboard autres que la page hebdomadaire (satellite.js).
// Les textes venant des données sont insérés avec textContent (jamais innerHTML), ou échappés dans
// les info-bulles des graphiques. `app.js` garde ses propres copies : à fusionner un jour.

export const IGN =
  "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0" +
  "&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM" +
  "&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/png";
export const GRIS = { axe: "#c9c8c2", grille: "#ecebe6", texte: "#52514e" };
export const TRAIT = "path://M0,4 L14,4 L14,6 L0,6 Z"; // clé de légende des courbes
export const MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
export const MOIS_LONGS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];

export const nombre = (v, chiffres = 2) =>
  v === null || v === undefined ? "—" : new Intl.NumberFormat("fr-FR", { maximumFractionDigits: chiffres }).format(v);
export const echapper = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

export function el(balise, attributs = {}, ...enfants) {
  const e = document.createElement(balise);
  for (const [cle, valeur] of Object.entries(attributs)) {
    if (cle === "class") e.className = valeur;
    else if (cle === "style") Object.assign(e.style, valeur);
    else if (cle.startsWith("on")) e.addEventListener(cle.slice(2), valeur);
    else if (valeur !== null && valeur !== undefined && valeur !== false) e.setAttribute(cle, valeur === true ? "" : valeur);
  }
  for (const enfant of enfants.flat()) {
    if (enfant !== null && enfant !== undefined && enfant !== false) e.append(enfant instanceof Node ? enfant : String(enfant));
  }
  return e;
}

// --- Source des données : l'API (local) ou les fichiers exportés (GitHub Pages, make site) ---

export const STATIQUE = Boolean(window.OBSERVATOIRE?.statique);
export async function api(chemin) {
  const reponse = await fetch(chemin);
  if (!reponse.ok) throw new Error(`${chemin} : erreur ${reponse.status}`);
  return reponse.json();
}
const memoire = new Map();
export const fichier = (chemin) => {
  if (!memoire.has(chemin)) memoire.set(chemin, api(chemin));
  return memoire.get(chemin);
};

export function alerte(message) {
  const bloc = document.getElementById("alerte");
  bloc.hidden = !message;
  bloc.textContent = message || "";
}

// --- Réglages gardés dans le navigateur (mêmes clés que la page hebdomadaire) ---------------

export const reglage = {
  lire(cle) { try { return localStorage.getItem(`observatoire.${cle}`); } catch { return null; } },
  ecrire(cle, valeur) { try { localStorage.setItem(`observatoire.${cle}`, valeur); } catch { /* réglage non conservé */ } },
};

export function initialiserLegende() {
  const bouton = document.getElementById("bascule-legende"), bloc = document.getElementById("legende");
  const afficher = (visible) => {
    bloc.hidden = !visible;
    bouton.setAttribute("aria-expanded", String(visible));
    bouton.textContent = visible ? "Masquer la légende" : "Afficher la légende";
  };
  afficher(reglage.lire("legende") !== "masquee");
  bouton.addEventListener("click", () => {
    const visible = bloc.hidden;
    afficher(visible);
    reglage.ecrire("legende", visible ? "visible" : "masquee");
  });
}

const PANNEAU = { defaut: 440, min: 300, carteMin: 320, poignee: 14, marge: 40, pas: 24 };

/** Poignée entre la carte et le panneau ; `redimensionner` est appelé quand la largeur change. */
export function initialiserSeparateur(redimensionner) {
  const principal = document.querySelector(".principal"), poignee = document.getElementById("separateur");
  const maximum = () => Math.max(PANNEAU.min, principal.clientWidth - PANNEAU.marge - PANNEAU.poignee - PANNEAU.carteMin);
  let largeur = PANNEAU.defaut;
  const appliquer = (souhaitee) => {
    largeur = Math.round(Math.min(maximum(), Math.max(PANNEAU.min, souhaitee)));
    principal.style.setProperty("--largeur-panneau", `${largeur}px`);
    poignee.setAttribute("aria-valuemin", String(PANNEAU.min));
    poignee.setAttribute("aria-valuemax", String(maximum()));
    poignee.setAttribute("aria-valuenow", String(largeur));
    redimensionner();
  };
  const memoriser = () => reglage.ecrire("largeurPanneau", String(largeur));
  const enregistree = Number(reglage.lire("largeurPanneau"));
  appliquer(enregistree > 0 ? enregistree : PANNEAU.defaut);

  poignee.addEventListener("pointerdown", (e) => {
    poignee.setPointerCapture(e.pointerId);
    poignee.classList.add("actif");
    document.body.classList.add("redimensionnement");
  });
  poignee.addEventListener("pointermove", (e) => {
    if (!poignee.hasPointerCapture(e.pointerId)) return;
    const bord = principal.getBoundingClientRect().right - PANNEAU.marge / 2;
    appliquer(bord - e.clientX - PANNEAU.poignee / 2);
  });
  const relacher = (e) => {
    if (!poignee.hasPointerCapture(e.pointerId)) return;
    poignee.releasePointerCapture(e.pointerId);
    poignee.classList.remove("actif");
    document.body.classList.remove("redimensionnement");
    memoriser();
  };
  poignee.addEventListener("pointerup", relacher);
  poignee.addEventListener("pointercancel", relacher);
  poignee.addEventListener("dblclick", () => { appliquer(PANNEAU.defaut); memoriser(); });
  poignee.addEventListener("keydown", (e) => {
    const pas = e.shiftKey ? 4 * PANNEAU.pas : PANNEAU.pas;
    const cible = { ArrowLeft: largeur + pas, ArrowRight: largeur - pas, Home: PANNEAU.min, End: maximum(), Enter: PANNEAU.defaut }[e.key];
    if (cible === undefined) return;
    e.preventDefault();
    appliquer(cible);
    memoriser();
  });
  window.addEventListener("resize", () => appliquer(largeur));
}

export function ajusterEmprise(carte, collection) {
  const coins = [Infinity, Infinity, -Infinity, -Infinity];
  const parcourir = (c) => (typeof c[0] === "number"
    ? (coins[0] = Math.min(coins[0], c[0]), coins[1] = Math.min(coins[1], c[1]),
       coins[2] = Math.max(coins[2], c[0]), coins[3] = Math.max(coins[3], c[1]))
    : c.forEach(parcourir));
  collection.features.forEach((f) => parcourir(f.geometry.coordinates));
  const legende = document.getElementById("legende").offsetWidth;
  carte.fitBounds([[coins[0], coins[1]], [coins[2], coins[3]]], { padding: { top: 30, bottom: 30, right: 50, left: legende + 30 }, duration: 0 });
}

// --- Tableaux et graphiques ----------------------------------------------------------------

export function tableau(entetes, lignes, colonnesNombres = []) {
  return el("div", { class: "tableau" }, el("table", {},
    el("thead", {}, el("tr", {}, entetes.map((t, i) => el("th", { class: colonnesNombres.includes(i) ? "nombre" : null }, t)))),
    el("tbody", {}, lignes.map((l) => el("tr", {}, l.map((v, i) => el("td", { class: colonnesNombres.includes(i) ? "nombre" : null }, v)))))));
}

/** Graphique ECharts et son tableau (accessibilité : aucune valeur réservée à l'info-bulle). */
export function blocGraphique(titre, construire, lignesTableau, entetes, colonnesNombres, taille) {
  const zone = el("div", { class: taille ? `graphique ${taille}` : "graphique" });
  let ouvert = false;
  const conteneurTableau = el("div");
  const bouton = el("button", { class: "bouton", "aria-pressed": "false", onclick: () => {
    ouvert = !ouvert;
    bouton.setAttribute("aria-pressed", String(ouvert));
    conteneurTableau.replaceChildren(...(ouvert ? [tableau(entetes, lignesTableau().slice().reverse(), colonnesNombres)] : []));
  } }, "Tableau");
  requestAnimationFrame(() => construire(echarts.init(zone, null, { renderer: "svg" })));
  return [el("div", { class: "outils" }, el("h3", { style: { margin: 0 } }, titre), el("span", { class: "espace" }), bouton), zone, conteneurTableau];
}
