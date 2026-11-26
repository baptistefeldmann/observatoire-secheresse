# Spike V2.0 n°7 — Chiffrage de la brique satellite (végétation et crues des marais)

Date : 2026-10-24 · Département : 85 · Scripts : [`v2_0/`](v2_0/) · Machine : 8 cœurs, 31 Go de RAM · Architecture : [`../architecture_v2.md`](../architecture_v2.md)

## Questions

Avant de coder la V2, chiffrer sur les vraies données : (1) les surfaces par classe de forêt et de culture, (2) le domaine des marais, (3) la détection de l'eau et des crues par Sentinel-1, (4) la stabilité radiométrique de Sentinel-2, (5) médiane ou moyenne, (6) l'apport du NDMI face au NDVI.

Tout est en lecture : rien n'est écrit dans `data/` ni dans la base. Les images sont lues à distance (Planetary Computer), les couches vectorielles à la Géoplateforme de l'IGN. Les sorties intermédiaires restent hors dépôt.

## 1. Classes de forêt et de culture

**BD Forêt V2** : 15 370 polygones, **54 676 ha** dans le territoire, 28 postes (3 postes ne sont pas des forêts : landes, formations herbacées, forêt sans couvert). Aucun champ de millésime dans la couche (la couche porte « 2006-2019 ») ; **le millésime de la Vendée est lu dans l'archive IGN du département (section 1.1) : prises de vues de 2006, carte diffusée en 2009**. Regroupement proposé (« purs » : pixels entièrement dans le polygone, après érosion d'un pixel de 10 m) :

| Classe | ha | ha purs | Remarque |
|---|---|---|---|
| Feuillus mélangés et autres | 26 725 | 18 554 | forêt fermée de feuillus hors chênes purs et châtaignier |
| Chênes décidus purs | 5 353 | 4 494 | |
| Pin maritime pur | 5 029 | 4 340 | conifère à feuillage persistant : cible stable |
| Mélange feuillus-conifères | 3 676 | 2 659 | |
| Landes et formations herbacées | 3 321 | 2 419 | |
| Autres conifères | 2 925 | 2 234 | pin laricio, douglas, mélanges de conifères |
| Peupleraie | 2 371 | 1 517 | culture, vallées humides : sensible à l'eau |
| *Réserve* : châtaignier pur | 2 338 | 1 856 | taillis |
| *Réserve* : forêt ouverte | 1 969 | 1 327 | couvert partiel : NDVI mêlé de sol |
| *Exclue* : forêt sans couvert (coupes) | 969 | 724 | |

**RPG 2025** : 143 551 parcelles, **461 136 ha**, taille médiane de 1,4 à 4,5 ha selon la classe ; 64 à 86 % de la surface survit à l'érosion d'un pixel.

| Classe | Parcelles | ha | ha purs |
|---|---|---|---|
| Prairies permanentes | 56 800 | 136 443 | 98 473 |
| Maïs | 16 874 | 82 861 | 67 559 |
| Blé tendre | 13 009 | 70 211 | 57 756 |
| Prairies temporaires | 16 797 | 40 222 | 30 285 |
| Fourrages | 7 631 | 32 361 | 25 932 |
| Autres céréales | 4 993 | 29 416 | 24 510 |
| Tournesol | 3 485 | 19 004 | 15 638 |
| Orge | 3 519 | 15 860 | 12 771 |
| Colza | 1 839 | 10 247 | 8 442 |

Reste, hors classes : protéagineux (7 519 ha), légumineuses à grains, oléagineux divers, gel, légumes, fibres, vignes (environ 23 000 ha en tout). Toutes les classes retenues ont plus de 1 500 ha purs, soit plus de 150 000 pixels : assez pour une statistique stable.

### 1.1 Millésime de la BD Forêt V2 pour la Vendée (2026-10-29)

Lu dans l'archive officielle du département (`BDFORET_2-0__SHP_LAMB93_D085_2014-04-01`, service de téléchargement de la Géoplateforme, métadonnées et fiche de synthèse de l'Inventaire forestier national) :

| | Vendée |
|---|---|
| Année de référence (photographies aériennes BD ORTHO® infrarouge) | **2006** |
| Cartographie du département | du 2008-03-14 au 2008-11-10 |
| Diffusion | 2009 |
| Date d'édition de l'archive (re-livraison IGN) | 2014-04-01 |
| Surface cartographiée | 54 711 ha (taux de boisement 7,6 %) |
| Seuil de cartographie | 50 ares (5 000 m²) ; type fin renseigné au-dessus de 2 ha |

La carte de la Vendée est donc **ancienne de vingt ans** en 2026 : coupes, tempêtes, plantations et défrichements depuis 2006 n'y sont pas. La couche WFS que j'utilise donne presque la même chose que l'archive de 2014 sur le domaine des deux marais (1 296 polygones et 5 925 ha, contre 1 258 polygones et 5 891 ha) mais **pas les mêmes géométries** : je n'ai pas élucidé la différence (redécoupage ou mise à jour partielle), le millésime de la WFS pour la Vendée n'est donc établi qu'à la précision de l'archive.

**Ce que Sentinel-2 d'été 2025 en reste** (script `docs/spikes/v2_0/n1_millesime_bdforet.py` : NDVI médian de juillet-août 2025, 17 scènes sur le Marais poitevin et 31 sur le Marais breton, 30 m, cœur des polygones à 30 m des bords, domaine net) :

| Classe (BD Forêt 2006) | Marais poitevin : cœur | NDVI médian | part sous 0,4 | part dans le RPG 2025 | Marais breton : cœur | NDVI médian | part sous 0,4 | part dans le RPG 2025 |
|---|---|---|---|---|---|---|---|---|
| Forêt fermée de conifères | 531 ha | 0,80 | 0,1 % | 0,0 % | 1 266 ha | 0,72 | 1,1 % | 0,0 % |
| Forêt fermée de feuillus | 637 ha | 0,88 | 0,1 % | 1,6 % | 20 ha | 0,83 | 0,9 % | 3,6 % |
| Forêt fermée mixte | 100 ha | 0,87 | 0,0 % | 0,1 % | 82 ha | 0,78 | 1,0 % | 0,0 % |
| Peupleraie | 135 ha | 0,84 | 0,3 % | **29,8 %** | 2 ha | 0,89 | 0,0 % | 0,0 % |
| Forêt fermée sans couvert arboré | 17 ha | 0,88 | 0,0 % | **19,7 %** | 3 ha | 0,74 | 0,0 % | 0,0 % |
| Forêt ouverte (feuillus, conifères, mixte) | 20 ha | 0,83 à 0,85 | 0 à 5 % | 0 à 20 % | 16 ha | 0,64 | 7,0 % | 0,0 % |
| Landes | 12 ha | 0,76 | 37 % | 34 % | 7 ha | 0,62 | 15 % | 5 % |
| Formation herbacée | 43 ha | 0,40 | 50 % | 0 % | 206 ha | 0,41 | 45 % | 0 % |

- **Les forêts fermées sont toujours vertes à cœur** : de 0,1 à 1,1 % des pixels de cœur sous un NDVI de 0,4 en été 2025, donc très peu de coupes récentes ou de défrichements qui seraient restés classés « forêt ».
- **Les peupleraies sont la classe fragile** : près de 30 % de leur cœur dans le Marais poitevin est aujourd'hui une parcelle déclarée au RPG (la peupleraie a été remplacée ou est déclarée en prairie ou en culture). Il en va de même pour 20 % de la « forêt sans couvert arboré ».
- Les landes et les formations herbacées ne sont pas des forêts (NDVI médian de 0,4 à 0,76, étalé) : à garder en classe à part ou à écarter.
- **Limites** : cœur des polygones seulement (l'érosion de 30 m écarte environ 30 % des conifères et plus de 60 % des feuillus du Marais poitevin, boisements étroits le long des canaux) ; un seul été ; un NDVI élevé ne prouve pas que la classe d'essence de 2006 soit encore la bonne ; **les forêts apparues depuis 2006 ne sont pas mesurées** (plantations, friches embroussaillées : elles sont absentes de la carte).

### 1.2 Sources de forêt plus récentes que la BD Forêt (2026-10-29)

Demande de l'utilisateur avant de retenir les règles de D15 : y a-t-il mieux que la BD Forêt de 2006 ?

| Source | Millésime | Résolution | Contenu | Licence | Accès |
|---|---|---|---|---|---|
| **OSO** (Theia, CESBIO) | 2016 à **2024** (le fichier 2024 date du 2026-10-06) | 10 m | 24 classes dont forêts de feuillus et de conifères ; **pas de classe peupleraie** | Etalab 2.0 | **Compte Dinamis-Theia nécessaire** : les fichiers répondent 403 sans signature, la signature demande une connexion OAuth2 ou une clé d'API. Non testé |
| **FORMSpoT** et **FORMS-T** (INRAE, Dinamis-Theia) | hauteur de canopée de 2014 à 2024 (1,5 m), **polygones de perturbation 2014-2024**, hauteur, biomasse et volume de bois de 2018 à 2024 (10 à 30 m) | 1,5 m à 30 m | hauteur et pertes de forêt, pas d'essence | non vérifiée | même signature : 403 sans compte. Non testé |
| **Copernicus HRL Dominant Leaf Type** | **2018** (seule version trouvée sur le serveur public de l'AEE) | 10 m | 3 classes : hors arbre, feuillus, conifères | libre d'accès (conditions non vérifiées) | public, sans compte |
| **ESA WorldCover** | 2020 et **2021** | 10 m | classe « arbres » | CC-BY-4.0 | Planetary Computer, sans compte |
| **Impact Observatory** (annuel) | 2017 à **2023** | 10 m | classe « arbres » | CC-BY-4.0 | Planetary Computer, sans compte |
| **Meta, hauteur de canopée** (v1) | images de 2009 à 2020 (80 % de 2018 à 2020, d'après des sources secondaires) | 1,2 m | hauteur, pas d'essence | non confirmée pour la v1 | AWS public, sans compte |
| OCS GE Vendée | 2019 (version simplifiée trouvée sur data.gouv.fr) | | | non précisée | non testé |

**Mesure** (`n2_sources_foret.py` et `n2b_hauteur_canopee_meta.py`, domaine net sur la grille de 30 m ; « cœur » = cœur des polygones de forêt fermée de la BD Forêt à plus de 30 m des bords : environ 1 410 ha dans le Marais poitevin, 1 390 ha dans le Marais breton) :

| Source | Marais poitevin : arbres | cœur BD Forêt encore vu comme arbre | arbres hors BD Forêt (dont dans le RPG 2025) | Marais breton : arbres | cœur encore vu | hors BD Forêt (RPG) |
|---|---|---|---|---|---|---|
| BD Forêt 2006 (forêt fermée et ouverte, peupleraie) | 3 347 ha | | | 1 990 ha | | |
| Impact Observatory 2023 | 3 109 ha | **90 %** | 653 ha (48 %) | 2 005 ha | **98 %** | 163 ha (17 %) |
| WorldCover 2021 | 5 810 ha | 96 % | 2 678 ha (51 %) | 2 215 ha | 90 % | 474 ha (17 %) |
| HRL Dominant Leaf Type 2018 | 5 254 ha | 92 % | 2 343 ha (56 %) | 2 324 ha | 87 % | 673 ha (27 %) |
| Meta, hauteur moyenne ≥ 5 m | 3 060 ha | 82 % | 590 ha (38 %) | 1 516 ha | 77 % | 89 ha (11 %) |

- **La BD Forêt de 2006 est restée cohérente avec les cartes récentes** : la plus proche en surface (Impact Observatory 2023) voit encore 90 % de ses cœurs dans le Marais poitevin et 98 % dans le Marais breton ; 143 ha et 22 ha de cœur ne sont plus des arbres. Meta voit moins d'arbres (82 % et 77 %) : hauteur moyenne de 30 m sous 5 m pour 251 ha et 325 ha de cœur, sans qu'on sache s'il s'agit de coupes, de jeunes peuplements ou d'un biais de la carte (pins des dunes du Marais breton).
- **WorldCover et HRL ajoutent 2 300 à 2 700 ha d'arbres dans le Marais poitevin** hors de la BD Forêt, dont la moitié sur des parcelles du RPG : des haies, des arbres isolés et des peupleraies du bocage, trop petits pour la BD Forêt (seuil de 50 ares). Ce ne sont pas des peuplements pour un suivi par classe de forêt.
- **Type de feuillage** : le HRL de 2018 classe en conifères 78 % (Marais poitevin) et 85 % (Marais breton) du cœur des conifères de la BD Forêt, et en feuillus 96 % du cœur des feuillus du Marais poitevin (75 % dans le Marais breton, sur 21 ha seulement). Il classe la peupleraie en feuillus (69 %, 30 % hors arbre) ; le mélange est partagé (67 % feuillus dans le Marais poitevin, 70 % conifères dans le Marais breton).
- **Sentinel-2 donne le type de feuillage sans source externe** : écart de NDVI entre l'été et l'hiver 2025 (médiane sur le cœur) : conifères −0,05 (Marais poitevin) et −0,12 (Marais breton) ; feuillus +0,27 (Marais poitevin) ; **peupleraie +0,50** (NDVI d'hiver de 0,34 : arbres nus) ; mélange +0,08 et −0,09. L'écart sépare nettement conifères, feuillus et peupleraies **dans les marais** ; la section 1.3 le mesure sur tout le département, où la peupleraie est moins nette.

**Conséquence** : aucune source ne donne mieux que la BD Forêt pour des classes de peuplement (essence, peupleraie) ; les cartes récentes servent à la **tenir à jour**. Règles retenues pour D15 : voir la section 1.3. **OSO et FORMSpoT** (pertes de forêt depuis 2014) demandent un compte Dinamis-Theia gratuit, donc un nouveau secret dans `.env` : intéressants pour une mise à jour annuelle, non testés ici faute d'accès.

### 1.3 La même mesure à l'échelle du département (2026-10-29)

Les mesures des sections 1.1 et 1.2 portent sur le domaine des marais, soit environ 5 % de la forêt de la Vendée, et ne sont pas représentatives : **le suivi NDVI et NDMI de la végétation (cultures et forêts) se fait sur tout le département, par zone du projet ; seule la surface de crue se mesure sur les deux marais**. Même mesure (script `n3_foret_departement.py`) sur le cœur des polygones de la BD Forêt de tout le département, par blocs de 40 km, NDVI de juillet-août et de janvier-février 2025, parcelles du RPG 2025, classe « arbres » d'Impact Observatory 2023 :

| Classe (BD Forêt 2006) | Cœur (département) | dont marais | NDVI d'été | NDVI d'hiver | écart été − hiver | NDVI d'été sous 0,4 | dans le RPG 2025 | encore un arbre (Impact Observatory 2023) |
|---|---|---|---|---|---|---|---|---|
| Feuillus | 12 624 ha | 665 ha | 0,90 | 0,60 à 0,65 | +0,25 | 0,4 % | 0,8 % | 90 % |
| Conifères | 4 459 ha | 1 800 ha | 0,80 | 0,84 à 0,85 | −0,06 | 0,7 % | 0,1 % | 97 % |
| Mélange feuillus-conifères | 1 341 ha | 197 ha | 0,87 | 0,77 à 0,82 | +0,08 | 0,8 % | 0,6 % | 91 % |
| Peupleraie | 455 ha | 135 ha | 0,85 | 0,35 (marais) et 0,68 (reste) | +0,49 (marais) et +0,17 (reste) | 2,1 % | 14,7 % (marais 29,6 %, reste 8,5 %) | **38 %** |

- **Les forêts du département sont bien plus que les forêts des marais** : 12 624 ha de cœur de feuillus (les chênaies, châtaigneraies et mélanges de feuillus de l'intérieur) contre 665 ha dans les marais ; la mesure faite sur les marais ne vaut donc pas pour le département. Elle tient pourtant : **les forêts fermées sont vertes à cœur partout** (moins de 1 % des pixels sous un NDVI de 0,4 en été) et **90 à 97 % de leur cœur est encore un arbre sur la carte de 2023**.
- **Les peupleraies sont la classe fragile, et la règle de l'arbre récent ne s'y applique pas** : seulement 38 % de leur cœur est un arbre pour Impact Observatory (les plantations de peupliers sont mal vues par cette carte, ou ont été coupées), 15 % est aujourd'hui une parcelle déclarée au RPG, et l'écart de NDVI entre l'été et l'hiver de 0,17 hors des marais montre que beaucoup ne sont plus des arbres nus en hiver. Pour cette classe, seuls le RPG et l'écart de NDVI entre l'été et l'hiver peuvent trancher, avec un seuil à fixer sur les données.
- **Les conifères se partagent entre les marais (1 800 ha de cœur) et le reste du département (2 659 ha)** : la cible stable des pins (section 4.1) n'est donc pas limitée aux marais.

**Règles retenues pour D15 (décision de l'utilisateur du 2026-10-29 : on garde la BD Forêt avec ces règles)** : (1) le RPG prime sur la BD Forêt quand une parcelle est déclarée ; (2) un pixel de forêt ne reste dans sa classe que s'il est encore un arbre sur la carte d'Impact Observatory 2023 (à défaut, WorldCover) **et** si son NDVI d'été n'est pas sous 0,4, **sauf pour la classe peupleraie** (la carte d'arbres n'est pas fiable pour elle) ; (3) l'écart de NDVI entre l'été et l'hiver contrôle le type de feuillage : conifères près de 0, feuillus et peupleraies nettement positifs, seuils fixés sur les données.

**Limites** : une seule année par source, ramenée au pas de 30 m (vote majoritaire pour WorldCover et Impact Observatory, plus proche voisin pour le HRL, moyenne pour Meta) ; la BD Forêt sert de référence faute de vérité de terrain, donc un « arbre hors BD Forêt » n'est pas forcément une erreur (forêt apparue depuis 2006, ou trop petite) ; mesures sur le domaine net.

### 1.4 Classes mises à la grille (V2.1b, 2026-11-14)

`make classes` (code : `pipeline/raster/classes.py`) met la BD Forêt et le RPG de chaque année (2018 à 2025) sur la grille de 10 m du projet, avec la règle 1 (le RPG prime, sur son emprise non érodée) et la partie « encore un arbre » de la règle 2 (Impact Observatory 2023). Chaque polygone est érodé d'un pixel (pixel « pur »). Sorties : `rasters/classes/ocs_<annee>_<slug>.tif` (9 343 × 14 236 pixels, entier 8 bits, environ 10 Mo par année), sources en cache dans `rasters/classes/sources/`.

**Contrôles sur les vraies données** (surfaces dans le territoire, sans l'anneau de 1 km de la grille) :

| Mesure | Spike n°7 (ha purs) | Grille | Écart |
|---|---|---|---|
| RPG 2025, prairies permanentes | 98 473 | 98 427 | −0,05 % |
| RPG 2025, maïs / blé tendre / colza | 67 559 / 57 756 / 8 442 | 67 563 / 57 713 / 8 440 | moins de 0,1 % |
| BD Forêt, feuillus mélangés / chênes / pin | 18 554 / 4 494 / 4 340 | 18 486 / 4 467 / 4 332 | moins de 0,6 % |
| Idempotence (2025 relancée) | | fichier identique à l'octet près | |

**Ce que retirent les règles (BD Forêt, territoire, ha)** : feuillus mélangés 18 486 → 13 580 (carte d'arbres) → 13 341 (RPG 2025) ; chênes 4 467 → 4 164 → 4 151 ; pin 4 332 → 4 086 ; mélange 2 654 → 2 152 → 2 137 ; autres conifères 2 230 → 1 992 ; peupleraie 1 513 → 1 344 (RPG, exemptée de la carte d'arbres) ; landes 2 419 → 2 104 (RPG).

**Point examiné : les îlots de la BD Forêt (FF1-00)** : la carte d'arbres retirait un quart des feuillus mélangés, presque tout dans un poste, **FF1-00, « feuillus purs en îlots »** (polygones de 1 ha en moyenne, 3 171 ha purs), dont **22 % seulement** des pixels sont des arbres pour Impact Observatory ; les autres postes de la classe en gardent 80 à 94 %. La part d'arbres des cœurs reste celle de D15 une fois les bords écartés (érosion de 30 m : 91 à 98 % selon la classe ; érosion de 10 m : 73 à 94 %). **Examen visuel par l'utilisateur (2026-11-14)** : la carte d'arbres est plutôt correcte, même s'il en manque ; les îlots rattrapent des bosquets et des haies qu'elle ne voit pas, avec quelques faux positifs. **Décision : les polygones FF1-00 sont ajoutés à la carte d'arbres** (`regles.arbres_complement_tfv`, reportée dans `methodologie.md`, D15, règle 2). Effet mesuré : **672 262 pixels ajoutés** (6 723 ha sur l'emprise de lecture), aucun retiré ; carte complétée écrite dans `rasters/classes/arbres_<slug>.tif` (5,2 % des pixels contre 4,7 %) ; feuillus mélangés du territoire, après RPG 2025 : **15 615 ha** (13 341 sans le complément, 18 486 pour la BD Forêt seule). Une carte d'arbres plus exhaustive et plus précise sera cherchée plus tard.

**Cohérence du RPG d'une année à l'autre** : les groupes retenus gardent les mêmes cultures de 2018 à 2025 (blé tendre BTH, colza CZH, maïs MIE et MIS, tournesol TRN) et des surfaces stables (prairies permanentes de 204 800 à 209 500 ha sur l'emprise de lecture). **Deux écarts de composition à garder en tête pour D19** : la couche 2025 (« grandes catégories ») ne donne plus que PPH pour les prairies permanentes et PTR pour les temporaires (PRL et RGA des années précédentes n'y sont plus distingués), et les **fourrages** passent de 30 000 ha (2022) à 45 000 (2023) puis 52 000 à 54 000 ha (2024-2025) sur l'emprise de lecture, sans changement visible de leurs cultures dominantes : à vérifier avant de tirer une anomalie de cette classe.

Contrôle visuel : `rasters/classes/controle_classes_2025.png` (forêt de Mervent et bocage, Marais breton) ; les chiffres de « ce que retirent les règles » ci-dessus sont ceux de la première version, sans le complément FF1-00.

## 2. Domaine des marais

Périmètres Natura 2000 ZPS (Marais poitevin et Marais breton) dans le territoire, moins les marais salants, les zones intertidales, les plages et dunes (CORINE codes 422, 423, 331) et l'estran (BD TOPO) :

| Marais | Brut (ha) | Net (ha) | Retrait (ha) |
|---|---|---|---|
| Poitevin | 41 586 | 41 326 | 260 |
| Breton | 34 378 | 32 657 | 1 721 |
| **Total** | **75 964** | **73 983** | **1 981** |

Le domaine est surtout fait de prairies permanentes (environ 31 000 ha, ce que confirment les masques RPG) ; les cultures annuelles n'y comptent que 7 000 ha. Le réseau maritime (tronçons aval des limites de salure des eaux) **n'est pas encore construit** : voir la section 6.

### 2.1 Marais mouillé, intermédiaire et desséché (Marais poitevin)

L'établissement public du Marais poitevin (EPMP) publie sur [son portail SIG](https://www.epmp-marais-poitevin.fr/data/) une couche **« Grandes entités du Marais poitevin »** (GeoPackage, mise à jour le 22 octobre 2025, EPSG:2154), qui sépare exactement ce qui manquait. Surfaces par entité :

| Entité | EPMP (ha) | Vendée (ha) | Dans le domaine Poitevin net (ha) |
|---|---|---|---|
| **Marais mouillés** | 28 257 | 16 986 | **15 519** |
| Marais intermédiaires | 18 787 | 12 170 | 9 367 |
| **Marais desséchés** | 47 240 | 34 191 | **11 402** |
| Cordons dunaires | 3 809 | 3 000 | 1 347 |
| Fonds de vallée humide | 3 564 | 1 210 | 1 061 |
| Terres hautes | 4 662 | 2 731 | 226 |
| **Slikke (vasières)** | 4 683 | 185 | **127** |
| **Schorre (prés salés)** | 1 138 | 23 | **20** |

- **94 %** du domaine de 41 326 ha est couvert par une entité. La slikke et le schorre sont les zones de marée de la baie de l'Aiguillon : **147 ha** y restent dans le domaine, à exclure. Les cordons dunaires (1 347 ha) ne sont pas des marais.
- La zone du déversoir du Lay (1 941 ha) est classée **marais mouillé** pour 1 561 ha (fonds de vallée humide 134 ha, terres hautes 62 ha).
- La couche **« Unités hydrauliques cohérentes »** découpe le marais en 267 compartiments (types MM, MI, MD) rattachés à leurs gestionnaires (associations syndicales, syndicats de marais) : un découpage plus fin si besoin.
- Les **314 échelles limnimétriques** (niveau d'eau, avec le repère en NGF) et les sondes de l'EPMP donnent les points de mesure du niveau d'eau du marais. Le fichier ne contient que les points, pas les séries : à demander à l'EPMP.
- **Licence : aucune n'est indiquée sur le portail.** Les fichiers ont servi à cette analyse. Avant de les republier ou de les intégrer à `data/`, il faut l'accord de l'EPMP (contact indiqué sur la page : Marion Dulieu, 02 51 56 56 23).
- **Marais breton : aucun équivalent trouvé.** Le SAGE de la baie de Bourgneuf (association porteuse ADBVBB) a un inventaire des zones humides par commune, sans couche téléchargeable repérée ; l'atlas des paysages décrit deux logiques hydrauliques (polders qui évacuent l'eau, marais alimentés en eau par les étiers) sans couche SIG. La Géoplateforme n'a pas de couche de zones inondables pour ce secteur.

### 2.2 Les autres couches du portail de l'EPMP (2026-10-28)

Le portail propose **19 jeux de données** (GeoPackage, aucune licence indiquée, mises à jour de mai 2019 à septembre 2026). J'ai téléchargé et ouvert les 15 qui touchent à l'eau et à la gestion, et chiffré chacun sur le domaine Poitevin net (41 326 ha).

| Couche | Contenu | Dans le domaine | Intérêt pour V2 |
|---|---|---|---|
| **Sondes limnimétriques** | 140 points de mesure du niveau d'eau : producteur (EPMP 61, IIBSN 36, Département 85 13, syndicats), télétransmission (102 oui), fréquence (une mesure par heure pour 58), « point nodal » (24), année de mise en service (renseignée pour 62 ; 36 en 2021, 7 en 2014, 7 en 2017) | 88 sondes | **Fort** : ce sont les mesures qui permettraient de valider les crues. **Les séries ne sont pas dans le fichier** |
| **Échelles limnimétriques** | 314 points (297 de niveau d'eau), cote du repère en NGF, lien avec la sonde (156) et l'unité hydraulique | 187 échelles | Même remarque : points seuls |
| **Règlements d'eau** | 43 unités hydrauliques : règlement d'eau approuvé (33 ; 14 725 ha), expérimentation (3 ; 583 ha), à poursuivre (14 ha) | 15 322 ha | Moyen : les **niveaux d'eau voulus** par saison sont dans les règlements (documents), pas dans le fichier. Ils séparent l'eau d'hiver voulue de l'eau subie |
| **Contrats de marais et protocoles** | 43 zones : contrat avec protocole définitif (14 ; 21 169 ha), expérimentation (5 ; 4 837 ha), engagé (12 ; 3 953 ha) ; année de signature connue pour 19 (2014 à 2023) | environ 31 000 ha | Moyen : un changement de gestion de l'eau (protocole appliqué à partir d'une année) peut **faire varier la crue sans lien avec le climat** ; à garder en note pour lire la tendance |
| **Unités hydrauliques cohérentes (UHC)** | 267 compartiments, type MM / MI / MD, gestionnaires, groupe territorial | 144 unités, 36 937 ha (89 %) | Faible : confirme les grandes entités (voir ci-dessous) |
| **Groupes territoriaux de gestion (GTG)** | Lay, Vendée, Sèvre niortaise, Nord Aunis | Lay 15 153 ha, Vendée 16 205 ha, Sèvre niortaise 6 257 ha, Nord Aunis 0 | Possible découpage géographique des séries, sans lien avec le régime |
| **Associations syndicales** | 36 gestionnaires de marais | 14 couvrent 34 006 ha | Faible |
| **Ouvrages hydrauliques** | 1 854 ouvrages (vantelles, buses, antolles, clapets, 35 stations de pompage) avec fonction, état et gestionnaire | 930 | Faible : aucune série d'ouvertures, explication seulement |
| **Réseau hydraulique** | 72 053 tronçons, hiérarchie : principal 3 212, primaire 2 331, secondaire 8 015, tertiaire 5 529, 52 945 non classés (BD TOPO) | tout le marais | Faible : les canaux font moins de 10 m, sous la taille d'un pixel radar |
| **Unités de gestion de l'OUGC** | 17 unités de gestion de l'irrigation (eau superficielle et nappes) | dont des unités de nappe (Lay 11 642 ha, Vendée 7 757 ha, Autizes 6 661 ha) | **Écarté** : zones hydrogéologiques, exclues par votre décision sur le domaine |
| **Zone humide (1999)** | Périmètre validé le 22 décembre 1999 | 37 336 ha, soit 90 % du domaine | Aucun : cohérent avec la ZPS retenue, mais plus ancien |
| Masses d'eau superficielles, SAGE, périmètres du bassin, PAEC, Natura 2000 | Découpages administratifs | — | Aucun |

- **Les UHC confirment les grandes entités** : sur le domaine, 97 % du marais mouillé des grandes entités (15 064 sur 15 519 ha) tombent dans des UHC de type MM, 95 % du desséché (10 880 sur 11 402 ha) dans des UHC de type MD, mais seulement **67 % de l'intermédiaire** (6 299 sur 9 367 ha) : la frontière du marais intermédiaire est floue. Les grandes entités couvrent 94 % du domaine contre 89 % pour les UHC : **on garde les grandes entités**.
- **Rien d'équivalent n'existe pour le Marais breton** dans ce portail.
- **Les séries de niveaux d'eau sont le manque principal.** Les producteurs (EPMP, IIBSN, Département 85, syndicats) sont multiples. Un avis de marché de l'EPMP (mai 2026, lot 2, référence AOO_2026-02, trouvé par recherche web, non lu en entier) prévoit la refonte de son site de visualisation des niveaux d'eau, ce qui laisse penser que les séries existent mais ne sont pas en téléchargement libre. Rien trouvé par recherche web sur data.gouv.fr ; Hub'Eau et ADES non vérifiés. À demander à l'EPMP, avec la **licence**, dans le même courrier.
- **Intérêt des séries** : les sondes de 2021 (36 de l'IIBSN) ne permettent pas de couvrir la période 2015-2026 ; celles de 2014, 2017 et 2019 (une quinzaine à l'année connue) le feraient en partie. Une validation pixel par pixel n'est pas possible, mais **un test de corrélation entre le niveau d'eau mesuré et la surface de crue du mois** l'est.

### 2.3 Exclusion de la marée : mesures (2026-10-28)

Scripts : `docs/spikes/v2_0/m0` à `m7` (jetables). Cartes de contrôle : `rasters/v2_0/maree_domaine_poitevin.png` et `maree_domaine_breton.png` (non versionnées).

**Réseau maritime (couche 1).** Tronçons hydrographiques de la BD TOPO autour du domaine (marge de 8 km) : 154 530, dont 105 439 dans le domaine (11 102 km). L'attribut `salinite` est vrai pour 9 311 tronçons, dont 1 665 dans le domaine (184 km : 38,5 km dans le Marais poitevin, 145,3 km dans le Marais breton), tous à moins de 1 766 m de la côte (135 km à moins de 500 m).

La méthode prévue, **suivre le réseau depuis la mer jusqu'à la première limite, ne tient pas telle quelle** : le réseau des marais est maillé, donc le parcours « fuit » dans les canaux. Cinq variantes, réseau atteint depuis la mer sans franchir une limite (80 tronçons bloqués par les limites) :

| Variante | Dans le domaine | Marais poitevin | Marais breton |
|---|---|---|---|
| A : tous les tronçons | 8 632 km (80 606 tronçons) | 4 334 km sur 4 590 | 4 298 km sur 6 511 |
| B : sans tronçons fictifs | 1 853 km | 198 km | 1 655 km |
| C : salé, estuaire ou large (plus de 5 m), sans fictifs | 121 km | 33 km | 88 km |
| **D : salé ou estuaire, sans fictifs** | **113 km** | **25 km** | **88 km** |
| E : large (plus de 5 m) ou estuaire, sans fictifs | 18 km | 17 km | 0 km |

Les variantes A et B sont inutilisables (le sens d'écoulement est « double sens » pour 81 413 tronçons sur 154 530). **La variante D est retenue** (2026-10-29, voir le paragraphe suivant ; C avait d'abord été retenue). Les limites de salure et transversales (49 sur la zone, 38 à moins de 2 km du domaine, 35 d'entre elles à moins de 100 m d'un tronçon non fictif) ne coïncident que rarement avec la fin des tronçons marqués salés (5 sur 49 à moins de 20 m) ; je n'ai pas isolé leur apport dans les variantes.

**Pourquoi D plutôt que C (2026-10-29).** L'utilisateur indique que, dans le Marais poitevin, le domaine maritime s'arrête au **barrage du Lay** (46,347 ; −1,336). Dans la variante C, les tronçons salés du Lay s'arrêtent bien au barrage (au plus 160 m au-delà), mais les **canaux larges non salés** (8 km de canaux de 15 à 50 m dans le Marais poitevin, 0 km dans le Marais breton) sont atteints par le maillage, y compris un tronçon isolé à 3,5 km du barrage (46,371 ; −1,366), dont la marge de 250 m retirait environ 20 ha sans raison. **Couper le graphe au barrage n'y change presque rien** (de 33,0 à 32,6 km pour des rayons de 30 à 600 m) : ces canaux restent joignables par d'autres routes. La variante D, qui ne garde que les tronçons salés ou d'estuaire, s'arrête d'elle-même au barrage (le tronçon le plus à l'amont est à 46,349 ; −1,336) et n'exige aucun point saisi à la main. Dans le Marais breton, D et C sont identiques à 2 tronçons près (0,01 km, soit 29 ha de domaine rendus). Le masque des pixels corrélés à la marée (couche 2) retire de toute façon ce qui suit la marée dans les canaux, et les contrôles ci-dessous sont refaits avec D : mêmes résultats.

**Corrélation avec la marée (couches 2 et 3).** Au lieu de l'intermittence d'été prévue, un critère direct : pour chaque pixel de 30 m, corrélation entre le radar VV (dB, étés de juin à octobre 2022-2025, 60 à 63 jours de passage par orbite) et la **hauteur de marée à l'heure du passage**. Orbites 8 et 30 pour le Marais poitevin, 81 et 30 pour le Marais breton. Marée du SHOM (REFMAR, mesures toutes les 10 minutes, brutes, pointes retirées par une médiane glissante) : La Pallice pour le Marais poitevin, Les Sables-d'Olonne pour le Marais breton. Hauteurs de 1,7 à 6,7 m, écart-type de 1,0 à 1,3 m.

- **Peu de pixels suivent la marée** : r < −0,5 pour **0,105 %** du Marais poitevin (38 ha avec l'orbite 8, 43 ha avec la 30) et **0,22 %** du Marais breton (72 et 74 ha). Avec des hauteurs mélangées au hasard : 0,001 à 0,002 %, soit 50 à 200 fois moins. Aucun pixel ne varie dans le sens inverse (r > +0,5 : 0,000 à 0,002 %).
- **Ils sont tous près du réseau maritime** (part des pixels corrélés, selon la distance au réseau D) :

| Distance | Marais poitevin (orbite 8) | Marais breton (orbite 81) |
|---|---|---|
| 0 à 30 m | 8,6 % | 7,3 % |
| 30 à 100 m | 7,4 % | 6,0 % |
| 100 à 250 m | 3,1 % | 2,9 % |
| 250 à 500 m | 0,1 % | 0,4 % |
| 500 à 1 000 m | 0,0 % | 0,6 % |
| 1 à 2 km | 0,0 % | 0,3 % |
| plus de 2 km | 0,0 % | 0,0 % |

- **Choix de la marge autour du réseau maritime** (surface retirée du domaine, surface suivant la marée qui reste) :

| Marge | Poitevin : retiré | reste | Breton : retiré | reste |
|---|---|---|---|---|
| 0 m | 71 ha | 34 ha | 236 ha | 58 ha |
| 100 m | 341 ha | 11 ha | 561 ha | 33 ha |
| **250 m** | **657 ha** | **1 ha** | **921 ha** | **23 ha** |
| 500 m | 1 048 ha | 1 ha | 1 519 ha | 21 ha |
| 1 000 m | 1 697 ha | 1 ha | 2 752 ha | 14 ha |
| *bande côtière de 500 m* | *1 770 ha* | *1 ha* | *5 941 ha* | *1 ha* |
| *bande côtière de 2 km* | *3 775 ha* | *1 ha* | *16 122 ha* | *0 ha* |

La bande côtière supprime la marée aussi bien, mais **retire beaucoup plus de domaine pour un gain minime** : dans le Marais breton, la bande de 500 m retire 5 000 ha de plus que la marge de 250 m pour 22 ha de marée en moins, et celle de 2 km 15 200 ha de plus (la moitié du domaine) pour 23 ha. La marge de 250 m autour du réseau suffit dans le Marais poitevin ; il reste dans le Marais breton 23 ha, des étiers absents du réseau, que le masque des pixels corrélés retire.

- **Test par passage** (couche 3 de l'architecture) : corrélation entre la surface détectée de chaque passage (Δ ≤ −3 dB et VV ≤ −16 dB) et la hauteur de marée. Elle est **nulle dès le domaine de départ, avant toute exclusion** : r = +0,03 (p = 0,81) dans le Marais poitevin, +0,04 (p = 0,73) dans le Marais breton (orbites 8 et 81 ; l'orbite 30 du Marais breton donne +0,06, p = 0,64). Les surfaces par passage sont de 200 à 230 ha en moyenne, de 0 à 1 480 ha (Marais poitevin) et de 0 à 1 950 ha (Marais breton).

**Domaine final (marge de 250 m validée par l'utilisateur le 2026-10-29)** : domaine net (marais salants, estran, zones intertidales, plages et dunes déjà retirés : 0 ha de plus par ces couches) **moins** le réseau maritime D avec 250 m de marge **moins** les pixels corrélés (r < −0,5 sur l'une des deux orbites, élargis de 30 m).

| | Domaine net | Retiré | Domaine final |
|---|---|---|---|
| Marais poitevin | 41 322 ha | 675 ha (1,6 %) | **40 647 ha** |
| Marais breton | 32 653 ha | 997 ha (3,1 %) | **31 656 ha** |

Dans le domaine final : 0 pixel corrélé à la marée, et corrélation par passage de +0,00 à +0,05 (p ≥ 0,71). Sur les cartes, le réseau suit le Lay jusqu'au barrage et la baie de l'Aiguillon ; **dans le Marais breton, un étier du centre du marais ressort par les données sans figurer dans le réseau** (la BD TOPO ne le marque pas salé) : la couche des données est donc nécessaire en plus du réseau.

**La forêt sort du domaine de la crue (2026-10-29).** Le périmètre Natura 2000 englobe la forêt dunaire de Longeville, la pointe d'Arçay et des boisements du marais ; ce ne sont pas des marais. La BD Forêt couvre **3 441 ha du domaine final du Marais poitevin (8,5 %)** et **2 386 ha de celui du Marais breton (7,5 %)**. Marais poitevin : feuillus 1 765 ha, conifères 739 ha, peupleraies 486 ha, mixte 197 ha, le reste en forêt ouverte, lande et formation herbacée. Marais breton : conifères 1 627 ha. Le radar y voit à peine d'eau : en hiver, 0,08 % des pixels de forêt sont détectés dans le Marais poitevin et 0,29 % dans le Marais breton (médiane des dates, Δ ≤ −3 dB), contre 2,1 % et 1,3 % pour les prairies. **Décision de l'utilisateur : la forêt reste dans le suivi NDVI et NDMI (classes de forêt) mais est retirée du domaine de la surface de crue** : **Marais poitevin 37 206 ha, Marais breton 29 270 ha**. **Les « cordons dunaires » de l'EPMP sont aussi retirés du domaine de la crue (décision de l'utilisateur, 2026-10-29)** : ils couvrent 1 274 ha du domaine final du Marais poitevin, dont 1 174 ha de forêt déjà retirée ; **100 ha de plus (0,3 %)**, d'où **37 107 ha pour le Marais poitevin** (29 270 ha pour le Marais breton, qui n'a pas de couche équivalente). La licence de l'EPMP reste à obtenir (Q17).

**Limites de ces mesures** :
1. **Étés seulement** : en hiver la crue et la marée se mêlent ; une marée de tempête dans les estuaires n'est pas couverte.
2. Résolution de 30 m (moyenne de pixels de 10 m).
3. **Marégraphes à 40 à 100 km** des marais, décalage de phase ignoré ; données brutes non validées ; l'API publique du SHOM n'est pas documentée (la licence Etalab 2.0 est indiquée par le site de REFMAR).
4. L'orbite 8 couvre 87 % du domaine du Marais poitevin (la 30 le couvre en entier).
5. Les orbites 103 et 154, sous-détectrices (Q18), ne sont pas utilisées.

## 3. Sentinel-1 : détecter l'eau et les crues

**Lecture** : 33 passages sur les deux fenêtres des marais lus en 68 secondes (environ 2 secondes par passage et par marais), VV seul. Extrapolation à environ 5 800 scènes de 2015 à 2026 : **de l'ordre de 3 heures** de lecture.

### 3.1 Un seuil fixe sur VV ne marche pas

Calibrage sur l'eau permanente connue (grandes surfaces ≥ 1 ha de la BD TOPO, 283 ha en pixels purs), terre sèche (cultures du RPG, 7 094 ha) et prairies permanentes (témoin de crue, 31 074 ha), janvier et août 2024, 2 dates par orbite relative :

| VV (dB) | Eau de référence | Terre sèche | Prairies |
|---|---|---|---|
| p10 / p50 / p90, été | −20,5 / **−15,7** / −10,5 | −13,2 / −9,9 / −7,0 | −16,0 / −13,1 / −10,1 |
| p10 / p50 / p90, hiver | −20,1 / −15,9 / −10,4 | −12,4 / −8,3 / −4,8 | −14,4 / −11,3 / −8,3 |
| Sous −16 dB, été | 47 % | 0,8 % | **9,8 %** |
| Sous −16 dB, hiver | 50 % | 0,2 % | **4,1 %** |
| Sous −18 dB, été | 31 % | 0,1 % | 1,6 % |

- **Même l'eau permanente n'est sombre que pour la moitié de ses pixels** (médiane à −15,7 dB), à cause du vent, de la végétation émergente et des mélanges de pixels.
- **Les prairies sont plus sombres en été qu'en hiver** (herbe rase et sèche) : un seuil unique les prendrait pour de l'eau et masquerait la crue. La décision Q9 « seuil par orbite sur VV » n'est **pas validée**.
- **L'orbite 132 ne voit pas l'eau** (0 % détectée en été, médiane de l'eau à −9,3 dB) : géométrie défavorable. L'orbite 154 est faible (20 %).

### 3.2 Détection par changement

Principe : un pixel est en crue si son VV d'hiver est inférieur de Δ dB à la médiane d'été du même pixel et de la même orbite, **et** inférieur à un seuil absolu ; les pixels déjà sombres en été (eau permanente) sont écartés. Surface détectée (hectares, les deux marais, médiane des passages de janvier-février 2024), avec Δ ≤ −4 dB et VV ≤ −16 dB :

| Orbite | 8 | 30 | 81 | 103 | 132 | 154 |
|---|---|---|---|---|---|---|
| Hiver (ha) | 1 262 | 1 170 | 1 152 | 826 | 0 | 168 |
| Été, le « bruit » (ha) | 396 | 918 | 1 120 | 326 | 0 | 158 |

L'été donne des détections de **plusieurs centaines d'hectares** (sol humide, travaux agricoles, pluie, vent), du même ordre que le signal d'hiver pour certaines orbites : sans autre contrôle, la méthode est bruitée. Les orbites ne concordent pas (168 ha pour la 154, 1 262 ha pour la 8).

### 3.3 Validation par Sentinel-2

Sentinel-2 sert ici de vérité de terrain uniquement : MNDWI = (B03 − B11) / (B03 + B11) > 0 sur des images claires, moins l'eau permanente d'août 2024 (251 ha), dans le Marais poitevin. Deux dates : le 6 janvier 2024 (69 % du domaine valide, environ 3 200 ha de crue) et le 13 janvier (98 %, environ 2 000 ha ; 1 800 sur les pixels communs avec un des passages), comparées aux passages radar à moins de 2 jours (orbites 81, 8 et 30).

| Variante | Précision | Rappel | Écart de surface (3 comparaisons) |
|---|---|---|---|
| **Δ ≤ −3 dB et VV ≤ −16 dB** | 0,55 | 0,51 | **+5 %, −20 %, −4 %** |
| Δ ≤ −4 dB et VV ≤ −16 dB | 0,58 | 0,48 | −8 %, −28 %, −14 % |
| VV ≤ −16 dB seul | 0,49 | 0,55 | +36 %, −10 %, +10 % |
| VV ≤ −18 dB seul | 0,72 | 0,36 | −38 %, −65 %, −29 % |

- **À l'échelle de la surface totale**, la meilleure variante (Δ ≤ −3 dB et VV ≤ −16 dB) donne à 20 % près la surface vue par Sentinel-2 sur 3 comparaisons. **Au pixel**, l'accord est moyen (F1 d'environ 0,55) : les erreurs se compensent à l'échelle du marais.
- Trois comparaisons sont trop peu pour conclure : il faut plus de dates claires, sur plusieurs hivers (2015-2026).

### 3.4 Crue du Lay du 4 février 2025 (image repérée par l'utilisateur)

Image Sentinel-2 d'une seule scène (tuile 30TXS, baseline 05.11), **sans nuage, 100 % de pixels valides**, qui montre le Lay en crue en amont du Marais poitevin, vers La Bretonnière-la-Claye et Lairoux (communes à cheval sur le périmètre Natura 2000 : 45 % de leur surface y est incluse). Fenêtre de 16 × 16 km (25 600 ha), dont 9 138 ha dans le périmètre. Crue vue par Sentinel-2 (MNDWI > 0 hors eau permanente d'août 2024, 75 ha dans la fenêtre) : **1 328 ha dans la fenêtre, 1 283 ha dans le périmètre**. Comparaison avec le passage radar de l'orbite 81, le 3 février, avec la référence d'été 2024 :

| Variante | Fenêtre : écart de surface | Précision | Rappel | Périmètre : écart | Précision | Rappel |
|---|---|---|---|---|---|---|
| **Δ ≤ −4 dB et VV ≤ −16 dB** | **+1 %** (1 339 ha) | 0,70 | 0,71 | **0 %** (1 287 ha) | 0,73 | 0,73 |
| Δ ≤ −3 dB et VV ≤ −16 dB | +12 % | 0,67 | 0,75 | +11 % | 0,70 | 0,78 |
| Δ ≤ −2 dB et VV ≤ −16 dB | +18 % | 0,65 | 0,77 | +17 % | 0,68 | 0,80 |
| VV ≤ −16 dB seul | +27 % | 0,63 | 0,80 | +25 % | 0,66 | 0,82 |
| VV ≤ −18 dB seul | −15 % | 0,77 | 0,66 | −13 % | 0,78 | 0,68 |

- **Sur une crue de rivière nette, l'accord est bien meilleur** qu'en janvier 2024 : F1 de 0,71 à 0,74 au pixel (contre 0,55), et la surface est à 1 % (fenêtre) et 0 % (périmètre) de celle de Sentinel-2 avec Δ ≤ −4 dB. Les crues diffuses de prairies, plus difficiles à voir, restent le point faible.
- La variante retenue (Δ ≤ −3 dB et VV ≤ −16 dB) donne désormais **+5 %, −20 %, −4 % et +11 à +12 %** sur 4 comparaisons : dans les 20 % de Sentinel-2.
- **Limites** : un seul passage (le 3 février, la veille de l'image), la référence d'été de 2024 ; le choix entre Δ ≤ −3 dB et Δ ≤ −4 dB change selon la date (0 % ici, −8 à −28 % en janvier 2024) : il se fixe sur l'ensemble des dates de validation, pas sur celle-ci.

### 3.5 Six autres dates de crue, indiquées par l'utilisateur

Dates : 6 février 2020, 12 décembre 2020, 8 janvier 2021, 11 janvier 2022, 6 janvier 2024, 3 mars 2024 (début de décrue). Chacune est confrontée aux passages radar à moins de 3 jours (orbites 8, 30, 81, 103 et 154 ; la 132 est écartée), avec la référence d'été de l'année précédente (pour décembre 2020, celle de l'été 2020). La zone du **déversoir du Lay** (communes de La Bretonnière-la-Claye, Lairoux, Curzon et La Couture : 1 941 ha dans le périmètre) est séparée du reste du Marais poitevin (39 382 ha). Crue vue par Sentinel-2 (MNDWI > 0 hors eau permanente de l'été précédent), part de la zone valide et hectares :

| Date | Déversoir | Reste du Marais poitevin | Marais breton |
|---|---|---|---|
| 2020-02-06 | 79 % valide, 486 ha | 62 %, 1 174 ha | 95 %, 506 ha |
| 2020-12-12 | 81 %, 289 ha | 59 %, 963 ha | 88 %, 727 ha |
| 2021-01-08 | 87 %, 300 ha | 85 %, 423 ha | 93 %, 604 ha |
| 2022-01-11 | 82 %, 188 ha | 55 %, 320 ha | **6 %** (94 % et 82 % de nuages) : inutilisable |
| 2024-01-06 | 100 %, 923 ha | 67 %, 2 296 ha | 100 %, 933 ha |
| 2024-03-03 | **26 %**, 71 ha | 56 %, 2 644 ha | 99 %, 1 204 ha |

Les comparaisons retenues (zone valide à au moins 50 %, au moins 150 ha de crue vus par Sentinel-2) sont au nombre de 14 pour le déversoir, 12 pour le reste du Marais poitevin et 14 pour le Marais breton. Médianes sur ces comparaisons, sans puis avec le **filtre spatial** du radar (médiane 3 × 3 des valeurs en dB et de la référence, puis suppression des taches de moins de 10 pixels, soit 0,1 ha) :

| Zone | Variante | Accord au pixel (F1) | Précision | Rappel | Écart de surface (médiane) |
|---|---|---|---|---|---|
| **Déversoir** | Δ ≤ −3 dB et VV ≤ −16 dB | 0,76 | 0,83 | 0,74 | −18 % |
| | idem **+ filtre** | **0,81** | **0,92** | 0,77 | −20 % |
| | Δ ≤ −2 dB et VV ≤ −16 dB + filtre | 0,81 | 0,89 | 0,79 | −15 % |
| **Reste du Marais poitevin** | Δ ≤ −3 dB et VV ≤ −16 dB | 0,42 | 0,44 | 0,33 | −21 % (de −55 % à +254 %) |
| | idem + filtre | 0,44 | **0,66** | 0,30 | −47 % |
| | Δ ≤ −2 dB et VV ≤ −16 dB + filtre | 0,46 | 0,61 | 0,34 | −41 % |
| **Marais breton** | Δ ≤ −3 dB et VV ≤ −16 dB | 0,23 | 0,20 | 0,29 | **+53 %** |
| | idem + filtre | 0,31 | **0,40** | 0,25 | −38 % |
| | Δ ≤ −2 dB et VV ≤ −16 dB + filtre | 0,31 | 0,35 | 0,29 | −21 % |

- **L'eau libre du déversoir est détectée très bien** : F1 de 0,81 avec le filtre, précision de 0,92, surface à 15-20 % de celle de Sentinel-2.
- **Le filtre spatial retire le bruit** : la précision passe de 0,44 à 0,66 dans le reste du Marais poitevin, de 0,20 à 0,40 dans le Marais breton, de 0,83 à 0,92 dans le déversoir.
- **Dans le reste du Marais poitevin et dans le Marais breton, l'accord reste faible (F1 de 0,31 à 0,46)**, mais la vérité de terrain de Sentinel-2 y est elle-même en cause (voir 3.6).

### 3.6 Contrôle visuel : la vérité de Sentinel-2 est imparfaite

Pour comprendre les écarts, j'ai affiché, sur les zones où le radar détecte le plus de crue que Sentinel-2 ne confirme pas, l'image en couleurs, le radar en dB, la crue vue par Sentinel-2 et la crue détectée par le radar. Les six vues sont dans `rasters/v2_0/` (`vis_*.png`, `vis2_*.png`, non versionnées). Trois zones de 4 km :

1. **Marais poitevin, 8 janvier 2021** (L93 374,7 / 6 602 km) : une grande prairie inondée sous peu d'eau, sombre, bordée de fossés. Le radar la détecte en bloc (202 ha bruts, 145 ha après filtre). Sentinel-2 ne marque que les fossés (20 ha avec le MNDWI, 28 ha avec un critère de proche infrarouge bas) : **le satellite optique ne voit pas l'eau sous l'herbe**, et le « faux positif » du radar est de la vraie crue.
2. **Marais breton, 8 janvier 2021** (L93 321,4 / 6 664 km) : le MNDWI classe en eau des rectangles blancs (marais salants ou serres), qui sont de **faux positifs de l'optique**. Les détections du radar y sont éparpillées pixel par pixel : du bruit de chatoiement, que le filtre réduit de 127 à 52 ha.
3. **Marais breton, 6 janvier 2024** (L93 322,4 / 6 651 km) : les deux méthodes marquent le même grand bloc de prairies inondées (S2 196 ha, radar 340 ha avec filtre, F1 de 0,64 ; précision de 0,95 contre le critère de proche infrarouge bas), avec du bruit éparpillé dans le bocage au sud.

Ces trois zones ont été choisies là où le radar « sur-détecte » le plus : elles ne sont pas représentatives. Elles montrent surtout que **Sentinel-2 est une vérité de terrain correcte pour l'eau libre et insuffisante pour les prairies inondées**, et qu'il faut une autre référence pour le marais mouillé (voir 6).

**Constat de l'utilisateur (2026-10-28), après examen des six vues** : sur ces exemples, le radar détecte bien de l'eau. Les écarts que je comptais comme « faux positifs » face à Sentinel-2 sont donc en grande partie de la vraie crue (prairies inondées sous peu d'eau). Conséquences : (1) la précision et le F1 face à Sentinel-2 des tableaux 3.5 sont des **bornes basses** hors déversoir du Lay, la vérité optique y étant elle-même incomplète ; (2) l'écart de surface négatif (−47 % dans le reste du Marais poitevin, −38 % dans le Marais breton) mesure surtout ce que Sentinel-2 ne voit pas, pas une sous-détection du radar. Le constat porte sur les trois fenêtres et sur la détection en blocs ; je n'ai pas de confirmation pixel par pixel, et les pixels éparpillés de la fenêtre du Marais breton de 2021 (section 3.6, point 2) restent à trancher.

### 3.7 Bruit d'été avec le filtre spatial

Même mesure qu'en 3.2 (surface détectée, les deux marais, médiane des passages de janvier-février 2024 contre juillet-septembre 2024), avec le filtre spatial (médiane 3 × 3, taches de moins de 10 pixels supprimées). **Le bruit d'été s'effondre (de −90 à −97 %), le signal d'hiver baisse de 30 à 75 % selon l'orbite** (une partie de ce qui est retiré en hiver est aussi du bruit : la précision face à Sentinel-2 monte, voir 3.5) :

| Variante (VV ≤ −16 dB) | | Orbite 8 | 30 | 81 | 103 | 154 |
|---|---|---|---|---|---|---|
| **Δ ≤ −3 dB, sans filtre** | hiver / été (ha) | 1 479 / 776 | 1 515 / 1 664 | 1 614 / 2 104 | 993 / 541 | 258 / 304 |
| **Δ ≤ −3 dB + filtre** | hiver / été (ha) | **1 053 / 62** | **847 / 65** | **811 / 204** | **422 / 17** | **68 / 15** |
| Δ ≤ −4 dB + filtre | hiver / été (ha) | 946 / 11 | 758 / 9 | 655 / 34 | 372 / 5 | 49 / 3 |
| Δ ≤ −2 dB + filtre | hiver / été (ha) | 1 130 / 254 | 891 / 275 | 943 / 758 | 451 / 48 | 89 / 60 |

- **Avec le filtre et Δ ≤ −3 dB, le bruit d'été est de 15 à 204 ha**, contre 304 à 2 104 ha sans filtre. Le rapport entre la surface d'hiver et celle d'été passe de 0,8 à 1,9 (sans filtre) à 4 à 25.
- **Δ ≤ −4 dB** est encore plus silencieux en été (3 à 34 ha), mais il manque davantage de crue en hiver (−27 % au déversoir contre −20 % pour Δ ≤ −3 dB). **Δ ≤ −2 dB** laisse remonter du bruit en été (jusqu'à 758 ha, orbite 81). **Δ ≤ −3 dB avec filtre est le meilleur compromis** de cette mesure.
- **Les orbites ne mesurent pas la même chose** : les chiffres de ce tableau additionnent les deux marais et comparent des orbites qui ne couvrent pas la même surface ; la section 3.8 les reprend marais par marais, sur l'emprise commune, et corrige les conclusions de cette première lecture (103 et 154 ne « sous-détectent » pas : leur emprise est différente).

### 3.8 Orbites : couverture et accord entre orbites (2026-10-30, Q18)

Mesure par `docs/spikes/v2_0/n4_orbites_couverture.py` (détection par changement avec filtre, Δ ≤ −3 dB, hivers 2023-2024 et 2024-2025, référence : été précédent), plus les emprises des scènes du STAC (2023 et 2024).

**Couverture du domaine net par orbite** (part de la surface du marais vue par un passage) :

| Orbite | Marais poitevin | Marais breton |
|---|---|---|
| 8 | 87 % | pas de passage |
| 30 | 100 % | 98 % (de 83 à 100 %) |
| **81** | **100 %** | **100 %** |
| 103 | 9 % | 100 % |
| 132 | 0,2 % | |
| 154 | | 46 % |

Un passage qui ne couvre qu'une partie du marais **sous-estime les hectares** : l'orbite 8 ne voit pas 13 % du Marais poitevin, la 154 la moitié du Marais breton.

**Surface détectée sur l'emprise commune** (médiane des passages des deux hivers, de 7 à 10 passages par orbite et par hiver ; Δ ≤ −3 dB, VV ≤ −16 dB, filtre) :

| Marais (emprise commune) | Orbite | Surface (ha) | Hiver 2023-2024 | Hiver 2024-2025 |
|---|---|---|---|---|
| Poitevin (35 981 ha, emprise de la 8) | 8 | **865** | 1 080 | 847 |
| | 81 | 514 | 514 | 522 |
| | 30 | 479 | 636 | 378 |
| Breton (15 225 ha, emprise de la 154) | 81 | **168** | 168 | 158 |
| | 103 | 138 | 119 | 222 |
| | 154 | 75 | 88 | 67 |
| | 30 | 59 | 58 | 72 |

- **La « cohérence à ± 13 % » des orbites 8, 30 et 81 de la section 3.7 était un effet du cumul des deux marais.** Marais par marais, sur la même surface, les orbites diffèrent d'un facteur de **1,7** dans le Marais poitevin (8 contre 30 et 81) à **2,9** dans le Marais breton (81 contre 30). Le classement se retrouve les deux hivers (l'orbite 30 est la plus basse dans les deux marais).
- **Les orbites 103 et 154 ne « sous-détectent » pas.** La 103 couvre tout le Marais breton et y détecte 138 ha (82 % de la 81) ; elle ne couvre que 9 % du Marais poitevin. La 154 ne couvre que 46 % du Marais breton et y détecte 75 ha, comme la 30 (59 ha) sur la même emprise. La lecture précédente (« 103 : la moitié, 154 : presque rien ») comparait des surfaces différentes.
- **Un décalage de seuil n'aligne pas les orbites avec un seul paramètre.** Pour égaler la 30 à VV ≤ −16 dB, l'orbite 8 demande un seuil d'environ −2 dB plus bas, la 81 d'environ −0,2 dB dans le Marais poitevin mais **−1,6 dB dans le Marais breton**, la 103 d'environ −1,4 dB. Le niveau de VV médian des orbites (de −11,2 à −12,6 dB en référence d'été) ne diffère que de 0,1 à 0,9 dB : l'écart ne se ramène pas à un niveau radiométrique propre à chaque orbite.
- **Face à Sentinel-2** (variante Δ ≤ −3 dB, VV ≤ −16 dB, filtre ; comparaisons de la section 3.5 avec une zone valide d'au moins 50 % et 150 ha de crue vus par Sentinel-2 ; peu de comparaisons par case, de 4 à 6) : écart de surface médian au **déversoir du Lay** (eau libre, la vérité la plus fiable) : **81 : 0 %** (F1 0,81, 5 comparaisons), 8 : −18 % (F1 0,84, 5), 30 : −36 % (F1 0,73, 4). Marais breton : 81 : −18 % (5), 103 : −34 % (5), 30 : −69 % (4). Reste du Marais poitevin : 81 : −46 % (6), 30 : −65 % (5), 8 : +28 % (1). **L'orbite 30 est la plus basse, la 81 la plus proche de Sentinel-2.**
- **Cadence des passages** (nombre de dates par an, par orbite, sur le Marais poitevin) : environ 58 de 2017 à 2021 (Sentinel-1A et 1B, 6 jours), **environ 29 de 2022 à 2024** (1A seul, 12 jours), environ 50 en 2025 (arrivée de Sentinel-1C). La médiane mensuelle repose donc sur deux fois moins de passages en 2022-2024 qu'avant et après : à contrôler sur la tendance, quelle que soit l'orbite choisie.

**Décision (Q18, 2026-11-11 : l'utilisateur retient l'orbite 81)** : publier la surface de crue d'**une seule orbite couvrant 100 % des deux marais à chaque passage, la 81**, pour une série homogène en hectares ; les orbites 8, 30 et, dans le Marais breton, 103 servent de contrôle (alerte si l'une diverge fortement de la 81). Exclues : 132 (aveugle), 154 (46 %), 103 dans le Marais poitevin (9 %). Variante plus lourde, à construire en V2.1 : plusieurs orbites avec un **facteur d'échelle par orbite et par marais**, estimé sur des passages à moins de trois jours d'écart de 2015 à 2025.

**Limites** : deux hivers seulement ; les passages d'orbites différentes ne tombent pas les mêmes jours, ce qui ajoute du bruit à la comparaison (mais le même classement se retrouve les deux hivers) ; Sentinel-2 est lui-même une borne basse pour les prairies inondées (section 3.6), le choix de la 81 repose surtout sur l'eau libre du déversoir ; la 81 est choisie sur son niveau de détection face à Sentinel-2, pas sur une mesure de la surface réellement inondée, qu'aucune source ne donne ici.

### 3.9 Masque d'eau permanente (2026-11-11)

Mesure par `docs/spikes/v2_0/n5_masque_eau_permanente.py`, `n5b_masque_et_bdtopo.py` et `n5c_carte_controle_breton.py`, **orbite 81** (Q18), pixels de 10 m, domaine net. Un pixel est « sombre » à un passage si son VV, filtré (médiane 3 × 3), est ≤ −16 dB. **Masque fixe : sombre dans plus de la moitié des passages de juillet à septembre de 2015 à 2025** (124 passages par pixel en médiane, 11 étés).

| | Marais poitevin | Marais breton |
|---|---|---|
| **Masque fixe (> 50 % des passages)** | **305 ha** (0,7 % du domaine) | **770 ha** (2,4 %) |
| Part > 30 % / 40 % / 60 % / 70 % | 1 810 / 725 / 195 / 143 ha | 3 824 / 1 850 / 394 / 245 ha |
| Surfaces d'eau **permanentes** de la BD TOPO | 1 111 ha | 412 ha |
| Dont vues par le masque | 165 ha (15 %) | 59 ha (14 %) |
| Masque hors surfaces permanentes de la BD TOPO | 140 ha | 711 ha (dont 357 ha dans des surfaces « intermittentes ») |

- **Le masque est sensible au seuil de part de passages** : de 1 810 ha à 143 ha dans le Marais poitevin entre 30 % et 70 % ; la moitié est un compromis. Il **ne voit que 14 à 15 % de l'eau permanente de la BD TOPO** : les canaux étroits (moins de 30 m) se mélangent à l'herbe et au sol dans un pixel, et l'eau permanente n'est sombre que pour la moitié de ses pixels (section 3.1). Dans le Marais breton, **la plus grande part du masque (711 ha sur 770) n'est pas de l'eau permanente de la BD TOPO** : eau qui reste en été hors des plans d'eau cartographiés (non identifiée).
- **Le « sombre en été » varie beaucoup d'une année à l'autre** : de 232 ha (2015) à 1 959 ha (2019) dans le Marais poitevin et de 217 ha (2015) à 3 335 ha (2016) dans le Marais breton, avec un recouvrement (Jaccard) de 0,15 à 0,51 avec le masque fixe. Je n'en ai pas cherché la cause. **Un masque calculé année par année ne serait pas comparable dans le temps** : le masque fixe de 2015-2025, prévu par l'architecture, est justifié.

**Surfaces d'eau de la BD TOPO : attention à la persistance.** Une première mesure retirait toutes les surfaces d'eau de la BD TOPO et trouvait −22 à −39 % de crue dans le Marais breton : **c'était faux**. Les surfaces **« intermittentes »** (1 431 ha dans le Marais breton, dont 1 263 ha de nature « Marais » en 7 923 polygones de 0,16 ha en moyenne, 194 ha de « Réservoir-bassin ») sont des dépressions, fossés et parcelles mouillés une partie de l'année : **ce sont, pour l'essentiel, les surfaces de crue elles-mêmes**. Elles retiraient 98 ha de crue sur 493 (20 %, médiane des passages de l'hiver 2023-2024), contre 9 ha pour les surfaces permanentes et 4 ha pour le masque de Sentinel-1 seul.

**Contrôle visuel du Marais breton** (passage du 4 janvier 2024, trois fenêtres de 3 × 3 km, `rasters/v2_0/controle_breton_1.png` à `_3.png`, non versionnées ; à gauche Sentinel-2 d'été 2023 avec les contours de la BD TOPO (rouge : permanent, orange : intermittent), à droite le radar d'hiver avec la crue : bleu conservée, rouge retirée par une surface permanente, orange retirée par une surface intermittente, jaune retirée par le masque de Sentinel-1) :
- **Retirer l'eau permanente est justifié** : les détections retirées sont dans des plans d'eau, et surtout, au bord de la baie, dans une bande côtière classée eau permanente par la BD TOPO (fenêtre 3).
- **Les polygones « intermittents » sont de petites parcelles allongées, des fossés et des dépressions**, souvent regroupés en motifs parallèles (fenêtre 2) ; la crue détectée ne les recouvre que partiellement : les grandes taches inondées (en bleu) sont des prairies hors de ces polygones. Les masquer retirerait de la vraie crue. Les « Réservoir-bassin » intermittents (bassins des zones bâties du littoral, fenêtre 3) ne sont pas de la crue de prairie ; leur part dans les 98 ha n'est pas séparée.

**Effet sur la surface de crue** (médiane des passages, orbite 81, Δ ≤ −3 dB, filtre ; la détection par changement écarte déjà les pixels sombres dans la référence d'été de l'année) :

| Hiver | Sans masque | Masque Sentinel-1 | Surfaces permanentes de la BD TOPO (sans marge) | Les deux | Les deux, marge d'un pixel (10 m) |
|---|---|---|---|---|---|
| Poitevin 2023-2024 | 558 ha | 553 ha (−1 %) | 542 ha (−3 %) | 541 ha | 533 ha (−4,5 %) |
| Poitevin 2024-2025 | 606 ha | 603 ha (−0,5 %) | 593 ha (−2 %) | 591 ha | 582 ha (−4 %) |
| Breton 2023-2024 | 493 ha | 461 ha (−6 %) | 484 ha (−2 %) | 451 ha (−8 %) | 444 ha (−10 %) |
| Breton 2024-2025 | 454 ha | 446 ha (−2 %) | 447 ha (−2 %) | 440 ha (−3 %) | 433 ha (−5 %) |

**Proposition** : masque d'eau permanente = **masque fixe de Sentinel-1 (> 50 % des passages de juillet à septembre, orbite 81, 2015-2025) réuni aux surfaces d'eau PERMANENTES de la BD TOPO, sans marge** (retire de 2 à 8 % de la crue), soustrait à chaque passage. **Les surfaces intermittentes de la BD TOPO ne sont pas masquées.** À trancher plus tard, avec la série : les bassins intermittents du littoral (« Réservoir-bassin », 194 ha dans le Marais breton) et la sensibilité du seuil de 50 % ; la sensibilité année par année reste à calculer.

### 3.10 Crue de production : trois références comparées (2026-11-15)

Production (`make crue`, `make crue-mois`), orbite 81, 2015-2026, domaine figé à 10 m. Surface d'hiver = médiane des passages de décembre à mars (ha). Décision : [D16](../methodologie.md) (référence fixe).

| Hiver (début) | Breton fixe | Breton hydro | Breton précédent | Poitevin fixe | Poitevin hydro | Poitevin précédent |
|---|---|---|---|---|---|---|
| 2015 | 640 | 1 620 | 1 994 | 532 | 576 | 1 146 |
| 2016 | 247 | 122 | 242 | 222 | 193 | 208 |
| 2017 | 201 | 211 | 209 | 427 | 408 | 408 |
| 2018 | 297 | 258 | 264 | 346 | 306 | 306 |
| 2019 | 403 | 314 | 314 | 983 | 918 | 918 |
| 2020 | 404 | 405 | 405 | 717 | 749 | 660 |
| 2021 | 237 | 163 | 163 | 165 | 163 | 212 |
| 2022 | 119 | 106 | 91 | 91 | 82 | 88 |
| 2023 | 309 | 429 | 395 | 504 | 534 | 460 |
| 2024 | 369 | 407 | 548 | 541 | 584 | 584 |
| 2025 | 300 | 268 | 268 | 623 | 593 | 620 |

Médiane par mois civil (ha, toutes années, référence fixe) : Marais poitevin 523 / 701 / 320 / 1 103 / 1 116 / 145 / 194 / 176 / 209 / 91 / 129 / 235 (janvier à décembre) ; Marais breton 295 / 405 / 272 / 679 / 1 017 / 376 / 334 / 352 / 286 / 88 / 110 / 184. Avril-mai et l'été montrent autant de « crue » que l'hiver : seule la fenêtre décembre-mars est lue. Octobre-novembre (environ 100 ha) donne le plancher de bruit.

Tendance Theil-Sen 2015-2025 (11 hivers) : Breton fixe −4,8 ha/an [−44 ; +24] p = 0,88 ; Poitevin fixe +12,8 ha/an [−63 ; +82] p = 0,76 ; mêmes conclusions avec les autres références (de −8 à +25 ha/an, p de 0,22 à 1,0).

## 4. Sentinel-2

### 4.1 Dérive radiométrique (cibles stables, juillet-août 2018-2025)

164 scènes (nuages de scène < 40 %) ; pin maritime pur (83 240 px) et chênes décidus purs. Baselines rencontrées : 02.12, 03.00, 04.00, 05.09, 05.10, 05.11 ; satellites 2A (76 scènes), 2B (75), 2C (13).

| | Pin maritime | Chênes décidus |
|---|---|---|
| NDVI ≤ 2021 (corrigé) → ≥ 2022 | 0,682 → 0,703 (+0,021) | 0,887 → 0,884 (−0,003) |
| **Sans la correction d'offset** | 0,682 → **0,412 (−0,270)** | 0,887 → **0,600 (−0,287)** |
| Écart entre années (médiane annuelle, 2018-2025) | de 0,67 à 0,73 | de 0,87 à 0,91 |
| 2A / 2B / 2C, toutes années | 0,694 / 0,695 / 0,717 | 0,884 / 0,892 / 0,880 |
| 2A / 2B / 2C, 2025 seulement | 0,709 / 0,717 / 0,717 | 0,905 / 0,900 / 0,880 |

- **L'offset BOA est le seul effet massif** : sans lui, le NDVI chute de 0,27 à 0,29 à partir de 2022. Avec lui, le saut au changement de baseline est de +0,02 (pin) et −0,003 (chênes), **au niveau de la variabilité naturelle** (écart d'une année à l'autre jusqu'à 0,06 pour le pin).
- **Pas de différence systématique entre 2A et 2B** (moins de 0,01). Sentinel-2C du pin est à +0,02 (9 scènes, 2025), mais l'année 2025 est aussi plus verte pour 2A et 2B : à surveiller quand les scènes seront plus nombreuses.
- **Limite** : avec 8 ans et cette variabilité, on ne détecte pas un décalage inférieur à environ 0,03. Le contrôle de dérive retenu pour la V2 alerte à partir de ce seuil, qui se précisera avec les 105 mois.

### 4.2 Médiane ou moyenne (juillet 2025, fenêtre de 15 × 15 km, 8 dates)

Observations valides par pixel : médiane de 5 (1 pour 0,1 % des pixels, 3 pour 0,8 %, 4 pour 22,6 %, 5 pour 41,8 %, 6 et plus pour 34,7 %) : **le mois est nettement plus riche que la décade du spike** (1 à 4, 11 % des pixels à une seule observation).

| | Moyenne − médiane |
|---|---|
| NDVI, 5ᵉ / 50ᵉ / 95ᵉ percentile | −0,054 / −0,002 / +0,021 |
| Pixels avec |écart| > 0,02 / 0,05 / 0,1 | 21,4 % / 6,3 % / 1,1 % |
| Pixels avec une observation < médiane − 0,3 (ombre ou nuage probable) | 4,8 % |

| Classe | NDVI médiane | NDVI moyenne | Dispersion des pixels (médiane) | Dispersion (moyenne) |
|---|---|---|---|---|
| Feuillus (BD Forêt) | 0,898 | 0,868 | 0,020 | **0,057** |
| Chênes purs | 0,900 | 0,873 | 0,020 | 0,042 |
| Blé tendre | 0,175 | 0,183 | 0,019 | 0,036 |
| Maïs | 0,701 | 0,682 | 0,182 | 0,150 |
| Prairies permanentes | 0,479 | 0,495 | 0,153 | 0,137 |

**La médiane est retenue** : sur les forêts et les céréales, la moyenne baisse le NDVI de 0,03 (ombres et nuages résiduels sur 5 % des pixels) et **double ou triple la dispersion**. Sur prairies et maïs, les deux diffèrent peu, et l'écart reflète de vraies variations dans le mois (fauches, irrigation).

### 4.3 NDMI contre NDVI (juillet 2022, sec, contre juillet 2023)

5 dates dans la fenêtre pour chacun des deux mois ; classes par année (RPG de l'année pour les cultures, RPG 2025 pour les prairies permanentes, BD Forêt). Écart 2022 − 2023 en unités de dispersion des pixels (σ) :

| Classe | ΔNDVI | Δ/σ NDVI | ΔNDMI | Δ/σ NDMI |
|---|---|---|---|---|
| Prairies permanentes | −0,064 | −0,47 | −0,114 | **−0,97** |
| Maïs | +0,008 | +0,06 | −0,048 | **−0,32** |
| Tournesol | +0,015 | +0,13 | −0,023 | −0,19 |
| Blé tendre (juillet : récolte) | −0,041 | −1,15 | −0,047 | −1,16 |
| Feuillus (BD Forêt) | +0,052 | +1,75 | +0,039 | +0,66 |
| Chênes purs | +0,047 | +1,74 | +0,039 | +0,70 |

- **Le NDMI voit mieux la sécheresse de 2022 que le NDVI sur les prairies** (deux fois plus marqué) **et sur le maïs** (le NDVI ne bouge pas). Sur le blé, les deux se valent (phénologie : la moisson domine). Il apporte une information que le NDVI ne donne pas : il est **retenu**.
- Les forêts sont plus vertes en juillet 2022 qu'en juillet 2023 : la sécheresse de 2022 n'a atteint le houppier qu'en août. Un seul mois ne résume pas une saison.
- **Limite** : une seule fenêtre de 15 km, 5 dates par mois.

### 4.4 Fenêtre de référence de Sentinel-2 et scènes en double (2026-11-11)

Scènes du catalogue STAC sur le département (`n6_fenetre_reference_s2.py`, aucun pixel lu) et test des scènes en double (`n6b_doublons_baseline.py`).

**Densité des scènes** (dates d'acquisition distinctes par an, tous satellites ; nuages de scène < 50 % pour la ligne « mois ») :

| Année | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Dates | 24 | 78 | 98 | 143 | 145 | 145 | 136 | 145 | 145 | 143 | 174 |
| Satellites | 2A | 2A | 2A et 2B (juillet) | 2A, 2B | 2A, 2B | 2A, 2B | 2A, 2B | 2A, 2B | 2A, 2B | 2A, 2B | 2B, 2C et 2A |

- **2018 est la première année complète** : de 143 à 145 dates, les deux satellites toute l'année. **2017** n'a que 98 dates (2B n'arrive qu'en juillet) et, pour la tuile 30TWS, **5 mois sur 12 sous 3 dates utilisables** ; 2015 et 2016 n'ont que 24 et 78 dates, un seul satellite. La référence ne remonte donc pas avant 2018.
- **Mois et semaines, 2018-2025** : avec les nuages de scène < 50 %, **93 % des mois ont au moins 3 dates utilisables pour une tuile (99 % avec les quatre tuiles du département)**, médiane de 5,5 dates par mois (7 avec les quatre tuiles). Mois sous 3 dates pour la tuile 30TWS : décembre 2018 (1), janvier 2021 (1), décembre 2022 (2), novembre 2024 (2), décembre 2024 (1), janvier 2025 (2), février 2025 (1). **Pour la semaine ISO : 24 % des semaines n'ont aucune date utilisable (13 % avec les quatre tuiles) et seulement 12 % en ont au moins 3 (22 %)** : la semaine ne convient pas, le mois oui.
- **Sentinel-1, orbite 81** (passages par an sur le Marais poitevin) : environ 58 de 2017 à 2021, **environ 29 de 2022 à 2024** (Sentinel-1A seul), environ 50 en 2025 : de 4,8 à 2,4 passages par mois selon l'année (section 3.8).

**Scènes en double.** À partir de 2021, le catalogue contient, pour une même tuile et un même jour, **deux versions de la scène avec deux baselines** : 4 % des couples tuile-jour en 2021 (baselines 3.0 et 4.0), **50 % en 2022** (4.0 et 5.1), **65 % en 2023** (5.09 et 5.1), 4 % en 2024, 21 % en 2025 et 19 % en 2026 (5.1 et 5.11, 5.11 et 5.12). Une chaîne qui regroupe par jour sans y prendre garde en mélangerait deux. Test sur les mêmes pixels de forêt (conifères, feuillus et mélange, fenêtre de 15 km à 20 m, de mars à octobre, nuages de scène < 25 %, 12 000 à 26 000 pixels par date), NDVI et NDMI (B08 et B11, **même offset de chaque scène sur les trois bandes**), médiane des écarts « version récente − version ancienne » sur les mêmes pixels :

| Couple de baselines | Dates | Écart de NDVI (corrigé) | NDVI sans correction d'offset | Écart de NDMI (corrigé) | NDMI sans correction d'offset | Écart-type pixel à pixel du NDMI |
|---|---|---|---|---|---|---|
| 04.00 → 05.10 (2022) | 43 | **+0,004** | +0,002 | **−0,0005** | −0,0003 | 0,026 |
| 05.09 → 05.10 (2023) | 41 | **0,000** | +0,0003 | **+0,0005** | +0,0003 | 0,007 |

- **Le changement de baseline, à offset corrigé, déplace le NDVI de 0,000 à 0,004 et le NDMI de moins de 0,001** : bien en dessous du seuil de dérive de 0,03 (section 4.1). Quelques dates sortent de la médiane (de −0,08 à −0,10 de NDVI pour la tuile 30TWS) : à surveiller, sans en connaître la cause (masque de nuages ou géométrie différents d'une version à l'autre).
- **Limite du test** : les deux versions d'un couple ont toutes les deux l'offset (à partir de la baseline 04.00) : il ne teste pas le saut d'offset lui-même. Aucun couple 3.0 et 4.0 (offset 0 contre −1000) n'existe de mars à octobre. Le saut d'offset est mesuré sur les cibles stables : sans correction, **le NDVI chute de 0,27 à 0,29** à partir de 2022 (section 4.1) ; avec elle, **le NDMI des cibles stables, de juillet-août, passe de 0,377 (≤ 2021) à 0,368 (≥ 2022) pour les chênes et de 0,228 à 0,261 pour le pin** (écart d'une année à l'autre de 0,20 à 0,28 pour le pin) : pas de saut net sur la bande B11 à la date du changement.
- **Entre satellites** (NDMI des cibles stables, juillet-août, corrigé) : 2A et 2B identiques pour les chênes (0,377 et 0,377) et à 0,005 près pour le pin (0,243 et 0,238) ; 2C à +0,01 (chênes, 4 scènes) et +0,04 (pin, 9 scènes de 2025), comme pour le NDVI : à surveiller avec plus de scènes.
- **À surveiller : le NDMI des pins monte de 0,200 (2018) à 0,284 (2025)**, sans saut à un changement de baseline (de 0,200 à 0,229 de 2018 à 2020, une seule baseline), alors que celui des chênes est plat (de 0,34 à 0,39). Je ne l'ai pas attribué (sécheresses, état des pinèdes, ou dérive de B11 propre à une cible) ; le contrôle de dérive de la V2 doit suivre le NDMI des cibles stables comme le NDVI.
- **Règle proposée** : garder **une seule scène par tuile et par jour, la baseline la plus récente**, pour que toutes les années aient le même traitement que les scènes d'aujourd'hui. Les couples 3.0 et 4.0 de 2021 (4 % des couples tuile-jour) existent hors de mars à octobre : la règle « la plus récente » les ramène à la baseline avec offset.

**Choix de la fenêtre de référence** (plus bas écart standardisé accessible, rang de Gringorten de la valeur parmi les années de la référence et elle-même ; classe 1 sous −1,28) :

| Fenêtre | Années | Plus bas atteignable | Remarque |
|---|---|---|---|
| **2018-2025** | 8 | **−1,54** | première année complète ; 2025 est la dernière année entière ; 93 % des mois avec au moins 3 dates (une tuile) |
| 2017-2025 | 9 | −1,59 | 2017 incomplète (98 dates, 5 mois sur 12 sous 3 dates) : gain négligeable pour une année de moindre qualité |
| 2020-2025 | 6 | −1,41 | classe 1 accessible, de justesse |
| 2022-2025 | 4 | −1,23 | pas de classe 1 (étape intermédiaire de l'architecture) |
| 2018-2026 | 9 | | **exclue** : 2026 est une année très sèche, qui n'entre jamais dans une référence figée (D10) |

**Fenêtre retenue : 2018-2025**, figée à 2025 (D10), l'analyse allant de 2018 à l'année en cours. Pour Sentinel-1 : 2015-2026 pour la tendance (valeurs brutes en hectares), la référence figée de 2015-2025 ne servant qu'à situer une année par son rang.

### 4.5 Composites mensuels 2018-2026 : contrôles et seuils laissés ouverts (V2.2d, 2026-11-16)

**Production.** 107 mois (2018-01 à 2026-11, le dernier incomplet), 3 855 scènes trouvées, 3 266 retenues (589 doublons de baseline écartés, **0 scène sans baseline**), aucune relecture corrompue. Part moyenne de pixels jamais valides : 3,1 % par mois (pire : 29 % en février 2024). Observations moyennes par pixel : 1,3 au plus bas (février 2025).

**Dérive radiométrique, contrôlée sur le pin maritime et les chênes décidus.** Comparer des plans de dates différentes mélange dérive et phénologie (première version : 144 mois « anormaux » sur 192, à tort). Chaque plan est donc comparé à la médiane des autres plans de ± 7 jours, plans voyant moins de la moitié de la classe écartés (`pipeline/indices/derive.py`).

| Contrôle | Écart maximal de NDVI | de NDMI | Seuil 0,03 |
|---|---|---|---|
| Offset BOA (−1000 / 0), toute la période | 0,005 (pin) | 0,002 | respecté : l'offset est bien corrigé |
| Plateforme (2A, 2B, 2C), par classe et année | 0,052 (pin 2018) ; 0,029 (chênes 2026) ; autres ≤ 0,029 | 0,028 | une alerte sur 16 |

Sentinel-2C (depuis 2025) : + 0,01 à + 0,02 de NDVI par rapport aux voisins, sous le seuil. **Alerte : en 2018 (baseline 02.12), Sentinel-2B est 0,05 sous Sentinel-2A sur le pin**, de janvier à septembre, puis l'écart disparaît (≤ 0,02 les années suivantes). 2018 est l'une des 8 années de la référence.

**Règle 2 (NDVI d'été sous un seuil = plus un arbre)**, part des pixels de forêt retirés (classes de 2025, moyenne de juillet et août, médiane des années 2018-2025) :

| Seuil | pin maritime | autres conifères | chênes | feuillus mélangés | mélange feuillus-conifères | pin en 2022 (sèche) |
|---|---|---|---|---|---|---|
| 0,30 | 0,1 % | 0,0 % | 0,0 % | 0,1 % | 0,0 % | 0,12 % |
| 0,40 | 0,5 % | 0,1 % | 0,0 % | 0,2 % | 0,1 % | 0,55 % |
| 0,50 | 1,7 % | 0,5 % | 0,0 % | 0,4 % | 0,4 % | 2,0 % |

Le NDVI d'été des classes de forêt est de 0,75 à 0,89 (médiane) : la sécheresse de 2022 ne les fait pas passer sous 0,4 (5e centile du pin : 0,57), donc le seuil ne retire pas les arbres secs. Les landes et la peupleraie sont exemptées (`controle_foret: false`) ; les landes seraient amputées de 20 % à 0,4.

**Règle 3 (écart de NDVI été − hiver, janvier-février, médiane des années)** : médiane des écarts : chênes 0,30, feuillus mélangés 0,24, peupleraie 0,23, autres conifères 0,00, pin − 0,04 ; mélange feuillus-conifères 0,12 (très étalé). Un pixel de classe « persistant » est suspect si son écart dépasse un seuil haut, un pixel « caduc » si son écart est sous un seuil bas.

| Option | Seuils | Persistant pris pour caduc | Caduc pris pour persistant |
|---|---|---|---|
| 1. Seuil unique | 0,125 | 8,8 % | 8,2 % |
| 2. Bande morte | bas 0,075, haut 0,175 | 5,1 % | 4,4 % |
| 3. Bande large | bas 0,05, haut 0,20 | 3,9 % | 3,3 % |

Au seuil de 0,125, 48 % du mélange feuillus-conifères est vu comme caduc : le mélange n'est pas contrôlé.

**Observations valides par pixel et par mois** (part des pixels sous k dates, toutes zones, 2018-2025) :

| Mois | sous 1 date | sous 2 | sous 3 |
|---|---|---|---|
| juillet | 0,3 % | 2,3 % | 5,4 % |
| juin, août | 0,3-0,5 % | 3-4 % | 13-14 % |
| avril, mai, septembre | 3 % | 8-9 % | 18-19 % |
| octobre, novembre | 3-6 % | 12-14 % | 32 % |
| janvier, février | 2-8 % | 16-25 % | 39-40 % |
| décembre | 8 % | 32 % | 63 % |

Sur 1 152 couples zone × mois (12 zones, 2018-2025) : 9,6 % ont plus de 10 % de pixels sans aucune date, 3,6 % plus de 25 %, 0,9 % (10 cas) plus de 50 % ; 22 des 42 cas de plus de 25 % sont de 2024 (hiver très nuageux). Le Bocage vendéen est le plus pauvre (8,6 % de pixels sans date en moyenne, jusqu'à 99,8 % en février 2025).

**Cohérence avec 4.2** : médianes de juillet 2025 sur tout le département (maïs 0,74, prairies permanentes 0,41, tournesol 0,64, blé 0,19) ; les chiffres de 4.2 portaient sur une fenêtre de 15 × 15 km (maïs 0,70, prairies 0,48), donc de même ordre sans être comparables.

### 4.6 Agrégats zone × classe × mois et hypothèse « hiver sans crue, été sec » (V2.3, 2026-11-20)

**Production** (`make satellite`, 18 minutes) : `data/satellite/satellite_mois.parquet`, 38 068 lignes : 18 987 de NDVI, 18 987 de NDMI (12 zones × 16 classes, les groupes sans pixel retirés : 180 groupes) et 94 surfaces de crue de décembre à mars (2 marais). 2,9 millions de pixels de forêt passent par les règles 2 et 3.

**Cohérence des rangs avec le temps qu'il a fait** (valeur centrée réduite moyenne de juillet-août, toutes zones et classes) : 2021 la plus humide (NDVI + 0,83, NDMI + 0,97), 2024 humide (+ 0,58 et + 0,68), 2022 sèche (− 0,62 et − 0,79), 2026 la plus sèche (− 0,80 et − 0,78) ; part des lignes en classes 1-2 : 53-58 % en 2022, 61-62 % en 2026, 2 % en 2021. Le blé tendre de 2022 est à − 1,15 de NDVI, les prairies permanentes à − 1,11 (NDVI) et − 1,24 (NDMI).

**Ce que D17 donne vraiment (point à décider)** : avec **au moins 2 dates par pixel** et **75 % de pixels valides**, **16 % des lignes zone × classe × mois ne sont pas publiées** (49 % en décembre, 36 % en février, 30 % en janvier, 2 % en juillet ; 41 % en 2024), et 19,5 % des séries n'ont pas les 6 années de référence nécessaires. Le chiffre de 3,6 % donné pour le seuil de 75 % valait pour **au moins 1 date** : je n'avais pas croisé les deux règles.

| Dates minimum par pixel | non publiées à 90 % | à 75 % | à 50 % | séries avec 6 années de référence |
|---|---|---|---|---|
| 1 date | 8,3 % | 3,6 % | 1,1 % | 96,5 % |
| 2 dates (D17) | 24,2 % | 16,0 % | 9,2 % | 80,5 % |

Avec 1 date, le mois le plus touché est février (10 % non publié à 75 %).

**Rangs sur 8 années de référence** : les classes sont grossières par construction (le plus bas des 8 ans a un rang de 6,9 %, valeur centrée réduite − 1,48, classe 1 ; le deuxième − 0,87, classe 2 ; les suivants − 0,49, − 0,15…). La classe 1 couvre 16 % des lignes publiées, la classe 7 13 %.

**Taille des groupes** : 10 groupes sur 180 ont moins de 1 000 pixels (10 ha) : l'île d'Yeu (prairies temporaires : 3 pixels), le Marais poitevin (autres conifères : 44), l'île de Noirmoutier (maïs : 126, orge : 179). Aucun seuil de taille n'est décidé.

**Hypothèse « hiver sans crue, été sec »** (surface de crue de décembre à mars, médiane des mois, contre l'état de l'été suivant, 9 étés de 2018 à 2026 ; script `v2_0/p2_hypothese_crue_ete.py`) :

| Marais | NDVI des prairies | NDMI des prairies | NDMI de toutes les classes | composite de la zone | nappes (IPS) | semaines sous restriction |
|---|---|---|---|---|---|---|
| Poitevin | ρ = 0,43 (p = 0,25) | 0,64 (0,07) | 0,77 (0,016) | 0,57 (0,11) | 0,57 (0,11) | − 0,42 (0,26) |
| Breton | − 0,20 (0,60) | − 0,07 (0,86) | 0,28 (0,46) | − 0,15 (0,70) | − 0,03 (0,93) | 0,48 (0,19) |

Marais poitevin : une relation positive (peu de crue, été plus sec), mais avec 9 étés et 14 comparaisons (seuil corrigé de 0,004), **aucun résultat n'est significatif** ; la crue d'hiver ne dit pas mieux l'été que le composite hydrologique (ρ du même ordre), qui suit le temps général. Marais breton : rien. Les semaines sous restriction saturent (13 semaines presque chaque été) : elles ne séparent pas les années. **L'hypothèse n'est ni confirmée ni infirmée : la série est trop courte.**

### 4.7 Indice de stress de la végétation par zone : fusion des classes (V2.5, 2026-11-26)

Script jetable : `docs/spikes/v2_0/p3_indice_zone.py`. Entrée : les valeurs centrées réduites publiées de chaque zone × classe (`satellite_mois.parquet`, D18). Fusion : moyenne pondérée des valeurs des classes de la zone, puis **restandardisation sur la référence 2018-2025 de la zone** (rang de Gringorten, comme D10 pour le composite), au moins 6 années. Une zone-mois est publiée si les classes présentes pèsent au moins 50 % du poids de la zone. Confrontation, de mai à octobre : corrélation de rang avec le composite hebdomadaire moyenné par mois, AUC face au niveau d'arrêté du mois (probabilité qu'un mois sous restriction soit plus sec qu'un mois sans), 10 zones à arrêtés.

| Option | publié (mai-oct) | ρ composite | AUC ≥ vigilance | AUC ≥ alerte | été 2021 | été 2022 | été 2026 |
|---|---|---|---|---|---|---|---|
| NDVI / surface | 88,7 % | 0,64 | 0,699 | 0,682 | +0,94 | −1,10 | −0,99 |
| NDMI / surface | 88,7 % | 0,65 | 0,690 | 0,655 | +1,07 | −1,23 | −0,95 |
| **moyenne NDVI-NDMI / surface** | 88,7 % | **0,67** | **0,702** | 0,670 | +1,01 | −1,20 | −1,04 |
| moyenne / poids égaux | 89,4 % | 0,62 | 0,696 | 0,680 | +1,19 | −1,03 | −1,10 |
| moyenne / forêt 50 %, cultures 50 % | 90,9 % | 0,58 | 0,673 | 0,672 | +1,15 | −0,96 | −1,09 |
| moyenne / forêts seules | 89,0 % | 0,35 | 0,580 | 0,586 | +1,06 | −0,43 | −0,83 |
| moyenne / cultures et prairies seules | 89,8 % | 0,67 | 0,688 | 0,659 | +0,90 | −1,19 | −0,95 |
| *repère : composite hebdomadaire mensualisé* | | | 0,800 | 0,753 | | | |

- **Les années ressortent bien** : 2021 humide (+0,9 à +1,2), 2022 et 2026 secs (−1,0 à −1,2), 2025 proche de la normale.
- **Accord avec les arrêtés plus faible que le composite** (AUC 0,70 contre 0,80) : attendu, la végétation réagit au sol et à la pluie avec un décalage, et un arrêté suit des débits et des nappes. L'indice apporte une information différente, il ne remplace pas le composite.
- **Les différences entre options de pondération et d'indice sont petites** (≤ 0,03 d'AUC, ≤ 0,05 de ρ) devant le bruit de huit années de référence ; la surface est la plus proche du composite (ρ 0,67 contre 0,62 et 0,58).
- **L'indice global est porté par les cultures et les prairies** : en Vendée continentale, elles pèsent de 79 à 96 % de la surface classée (forêts : 4 à 21 %, 8 % sur le département, hors Noirmoutier et Yeu : 64 % et 89 %). Les forêts seules s'accordent mal avec les arrêtés (ρ 0,35, AUC 0,58) : leur signal est plus lent, il ne se lit pas sur le mois.
- **Couverture minimale** : 30, 50 ou 75 % du poids donnent la même AUC (0,702 à 0,707) ; publié de 78 % à 70 % des zone-mois.
- **Décision (2026-11-26, D20)** : l'utilisateur retient le **NDMI seul**, pondéré par la surface, trois indices (global, forêts, cultures et prairies), de avril à octobre, hors composite. Avec le NDMI : forêts seules ρ 0,37 et AUC 0,599 (vigilance) ; cultures seules ρ 0,65 et AUC 0,681.
- **Publication selon le mois** (moyenne / surface, 50 %) : juin à août 96 à 99 %, mai 88 %, septembre 90 %, mars et avril 81 à 83 %, octobre 62 %, novembre 67 %, décembre 26 %, janvier 53 %, février 32 %. Par zone de mai à octobre : de 98 % (Noirmoutier, Côtiers vendéens, Maines) à 69 % (Bocage vendéen), 78 à 80 % (Sud-Vendée, Marais poitevin, Sèvre nantaise).

## 5. Conséquences pour l'architecture

1. **Q9 est reprise** : pas de seuil fixe sur VV. Méthode retenue pour la suite : **détection par changement** (VV d'hiver inférieur de 3 dB à la médiane d'été du même pixel et de la même orbite, **et** VV ≤ −16 dB ; pixels déjà sombres en été écartés), **filtre spatial** (médiane 3 × 3, taches de moins de 10 pixels supprimées). Mesures : eau libre du déversoir à F1 de 0,81 et précision de 0,92 ; bruit d'été de 15 à 204 ha (section 3.7). Sentinel-2 valide l'eau libre, **pas les prairies inondées** (section 3.6) : il faut une autre vérité de terrain pour le marais mouillé. **Sur les trois fenêtres de contrôle, l'utilisateur confirme que le radar détecte bien de l'eau** (section 3.6) : la méthode est retenue pour les prairies inondées, avec les mesures face à Sentinel-2 lues comme des bornes basses.
2. **Orbites** : exclure la 132 (l'eau n'y est pas visible) ; **les orbites s'écartent d'un facteur de 1,7 à 2,9 sur la même surface, marais par marais, et ne s'alignent pas par un simple décalage de seuil** (section 3.8, Q18) ; une seule orbite couvrant 100 % des deux marais est proposée pour la série publiée (la 81).
3. **Valider** (fait pour l'eau libre : 7 dates claires de 2020 à 2025, dont une crue nette du Lay) ; **à faire pour les prairies inondées** : une vérité de terrain (niveaux d'eau des échelles limnimétriques de l'EPMP, repérage de l'utilisateur sur les vues).
3 bis. **Domaine par régime de marais** : le Marais poitevin se découpe en marais mouillé, intermédiaire et desséché avec les « grandes entités » de l'EPMP (section 2.1) ; slikke et schorre (147 ha dans le domaine) sont à exclure. Le Marais breton n'a pas d'équivalent trouvé.
4. **Offset BOA** : confirmé indispensable ; **scènes à baseline inconnue écartées** ; seuil d'alerte de dérive proposé à 0,03 de NDVI.
5. **Médiane** (4.2) et **NDMI en plus du NDVI** (4.3) : confirmés.
6. **Classes** : 7 classes de forêt et 9 de culture (section 1), toutes assez grandes.

## 6. Ce qui reste à faire

- **Réseau maritime et contrôle de marée** : faits (section 2.3). Marge de 250 m validée, variante D retenue, forêt retirée du domaine de la crue (2026-10-29). Masque des pixels corrélés validé (Q19 décidée le 2026-10-29). Reste à refaire le test avec les crues d'hiver quand la série sera calculée.
- **Masque d'eau permanente** : **fait** (section 3.9) : masque fixe de Sentinel-1 (orbite 81, 2015-2025, 305 ha et 770 ha) réuni aux surfaces d'eau **permanentes** de la BD TOPO ; contrôle visuel du Marais breton fait (les surfaces intermittentes ne sont pas masquées).
- **Millésime de la BD Forêt V2** pour la Vendée : **fait** (section 1.1) : prises de vues de 2006, carte diffusée en 2009 ; les forêts fermées sont encore vertes à cœur, les peupleraies sont fragiles (30 % dans le RPG 2025).
- **Vérité de terrain pour les prairies inondées** (marais mouillé, Marais breton) : l'utilisateur a confirmé l'eau sur les trois fenêtres de `rasters/v2_0/` (2026-10-28). Reste à trancher les pixels éparpillés du Marais breton (2021) et, si l'on veut un chiffre de précision, des niveaux d'eau des échelles limnimétriques de l'EPMP (à demander, séries absentes du fichier).
- **Licence des couches de l'EPMP** : à demander avant tout usage publié.
- **Contour du marais mouillé et desséché pour le Marais breton** : aucun trouvé (ADBVBB, DREAL, syndicats de marais à interroger).
