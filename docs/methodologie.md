# Méthodologie — décisions

Ce document consigne les choix de méthode qui précisent ou modifient la spécification (§6 de [`SPEC.md`](SPEC.md)). Chaque décision porte un identifiant cité dans le code et la configuration. Une décision ne change qu'avec une nouvelle entrée datée ; le champ `version_methodo` des tables d'indices relie chaque résultat à l'état de ce document.

## D1 — Fraîcheur des données piézométriques

*2026-09-30 · issu du [spike n°2](spikes/02-03_hubeau_historique.md)*

**Constat.** Aucune station de Vendée n'est diffusée en temps réel. Les chroniques sont journalières mais publiées par lots : selon la station, la dernière mesure date de 11 jours à 7 mois.

**Décision.** L'IPS d'une station est calculé sur le dernier mois disponible, et la date de sa dernière mesure est conservée avec l'indice. Une station n'entre dans le composite de la semaine que si cette mesure a moins de `indices.ips.fraicheur_max_jours` jours (`config/projet.yaml`, 45 jours). Au-delà, elle reste affichée avec son ancienneté, et les poids de la zone sont renormalisés comme prévu au §6.4.

**Conséquence attendue.** Dans le marais breton, où presque toutes les stations sont mises à jour deux fois par an, l'IPS sera souvent absent du composite.

## D2 — IPS dans le bocage

*2026-09-30 · issu du spike n°3*

**Constat.** Le socle compte 5 piézomètres ayant au moins 15 ans sur la référence, dont 2 à 3 à jour. La spec le disait quasiment non couvert et donnait à l'IPS un poids nul.

**Décision.** Poids de 0,15 pour l'IPS dans le bocage. Les nappes de socle, peu profondes, réagissent vite et sont en partie redondantes avec les débits, d'où un poids faible.

## D3 — ONDE hors du composite en V1

*2026-09-30 · issu du spike n°2*

**Constat.** ONDE n'existe que depuis 2012 (moins de 15 saisons). Chaque zone compte environ 7 stations, donc la part d'assecs avance par paliers d'environ 14 %. Au printemps, cette part est nulle presque tous les ans. Une standardisation statistique n'est pas fiable. Des seuils fixes marqueraient le bocage comme « sec » tous les étés, car ses petits cours d'eau s'y assèchent normalement.

**Décision.** En V1, ONDE est une couche affichée à part (carte et dashboard), par zone et par campagne, mais n'entre pas dans l'indice composite. Son poids initial (§6.4) est redistribué au prorata sur les autres composantes, puis arrondi (`config/zones.yaml`). Hors campagne, la couche est « hors période de suivi », jamais zéro.

**À réexaminer** quand l'historique permettra une standardisation par rapport aux saisons passées.

Pondérations qui en résultent (avec D2) :

| Zone | SPI 3 mois | IPS | Débits |
|---|---|---|---|
| Sud-Vendée sédimentaire | 0,25 | 0,50 | 0,25 |
| Marais breton, marais poitevin | 0,30 | 0,40 | 0,30 |
| Bocage | 0,40 | 0,15 | 0,45 |

## D4 — Raccordement de stations hydrométriques

*2026-09-30 · issu du spike n°2*

**Constat.** Sur un même site, une station ancienne peut être remplacée par une nouvelle, ce qui coupe la série en deux.

**Décision.** Les séries des stations d'un même site sont fusionnées quand elles concordent sur leur période commune. La liste est explicite, dans `config/stations.yaml` : pas de raccordement automatique. Pour chaque date, on retient la valeur de la première station de la liste qui en a une. L'indice est rattaché au site raccordé.

| Site | Stations (par priorité) | Vérification | Retenu |
|---|---|---|---|
| Sèvre nantaise à Tiffauges | `M711241020` > `M711241010` | 5 128 jours communs, corrélation 0,994, rapport médian 0,99 | oui |
| Boulogne | `M811261020`, `M811261010` | aucun recouvrement, stations sur deux communes | non |
| Yon à Nesmy / Chaillé | `N342301021`, `N342301020` | 5 jours communs seulement | non, à revoir (rapport des surfaces de bassin) |

## D5 — Découpage du territoire en zones

*2026-09-30*

**Constat.** Les zones de la spec n'avaient ni contour ni règle de construction. Or il faut un contour pour rattacher les stations à une zone, agréger les mailles météo et cartographier les résultats. Deux référentiels étaient candidats : les masses d'eau souterraine, qui suivent une logique hydrogéologique, et les zones d'alerte sécheresse, qui suivent une logique administrative et contiennent souvent trop peu de stations.

**Décision.** La géométrie d'une zone est l'**union de masses d'eau souterraine affleurantes** (SANDRE, EDL 2019, horizon 1). Elle peut être **croisée avec l'union de zones d'alerte** (SANDRE `ZAS`, statut « Validé », code `CdZAS`). La construction est décrite dans `config/zones.yaml` et appliquée par `pipeline/zonage.py`.

- Les zones sont rendues disjointes dans l'ordre du fichier. Un chevauchement de plus de `fragment_max_km2` (20 km²) est une erreur.
- Les fragments et les lacunes de moins de 20 km², dus aux limites qui ne coïncident pas entre référentiels et aux contours du littoral, sont rattachés à la zone voisine qui partage la plus longue frontière commune. Au-delà, c'est une erreur de configuration. Le territoire doit être couvert à 99,99 %.
- Une station est rattachée à la zone qui la contient, sinon à la plus proche à moins de `emprise.tampon_m` (stations du littoral).

Vendée : 12 zones.

| Zone | Construction | Surface | SPI 3 mois | IPS | Débits |
|---|---|---|---|---|---|
| Sud-Vendée sédimentaire | FRGG034, FRGG041, FRGG042 | 971 km² | 0,25 | 0,50 | 0,25 |
| Marais poitevin | FRGG126, FRGG127 | 705 km² | 0,30 | 0,40 | 0,30 |
| Marais breton | FRGG017, FRGG025, FRGG031 | 576 km² | 0,30 | 0,40 | 0,30 |
| Île de Noirmoutier | FRGG036 | 50 km² | 0,40 | 0,60 | 0 |
| Île d'Yeu | FRGG035 | 24 km² | 0,40 | 0,60 | 0 |
| Bocage – 7 sous-zones | masses d'eau de socle × zones d'alerte superficielles (Lay et Lay réalimenté, Vie et Jaunay, Maines, Côtiers vendéens, Sèvre nantaise, Logne-Boulogne-Ognon, Vendée et Autize superficiels) | 297 à 1 465 km² | 0,40 | 0,15 | 0,45 |

- Les îles forment des zones à part entière. Faute de cours d'eau jaugé, leur indice composite repose sur le SPI et l'IPS.
- Le bocage (4 429 km²) est découpé par les zones d'alerte superficielles VigiEau, pour une lecture par bassin versant proche de celle des arrêtés de restriction.
- Le découpage est figé dans `data/referentiels/zones.parquet`, versionné par DVC. Il ne change que par une reconstruction volontaire des référentiels, par exemple après la révision d'un arrêté-cadre ou de l'état des lieux DCE.

## D6 — Remplissage des retenues d'eau potable

*2026-09-30 · issu du [spike n°6](spikes/06_retenues.md)*

**Constat.** En Vendée, 94 % de l'eau potable vient de retenues de surface. Leur remplissage est l'indicateur le plus suivi localement, mais il mêle apports naturels, prélèvements et gestion (réalimentation, transferts). Son historique est court : 13 retenues suivies chaque semaine depuis 2019.

**Décision.**

- Nouvelle source `retenues` : un relevé hebdomadaire par retenue (volume, capacité), stocké dans `data/raw/retenues/retenues_<annee>.parquet` (table `obs.retenue_semaine`). Les retenues entrent dans le référentiel des stations (source `retenue`), rattachées à leur zone.
- Source du territoire : la table ArcGIS publique du Département (`config/stations.yaml`), en l'absence d'accord formel de réutilisation. Le relevé archivé dans `data/` fait foi, même si le service disparaît. En repli, ou comme source principale pour un territoire qui n'en a pas, on utilise la couche nationale de la DREAL Bretagne, qui ne donne que la dernière semaine et que le pipeline archive chaque semaine. Les noms nationaux sont ramenés aux codes locaux par `alias_repli`.
- La semaine ISO se déduit de la **date** du relevé. Les numéros de semaine de la source ne suivent pas la norme ISO (écart dans 26 % des cas).
- La table du **volume total depuis 2012** n'est pas ingérée : elle est décalée d'une semaine par rapport à la somme des retenues sur une partie des années (jusqu'à 6,8 Mm³ d'écart), et sans date, on ne peut pas la réaligner. Le total est calculé par somme des retenues, à partir de 2019.
- **Affichage hors indice composite en V1**, comme ONDE : courbe de l'année comparée à l'enveloppe minimum, médiane et maximum de 2019–2025, par retenue et pour le total. L'indicateur relève de l'axe « tension » de la V3 (principe n°3 de la spec).

## D7 — Normales de référence

*2026-09-30*

**Décision.** Une période compte dans la référence selon un critère **par période**, et non par année entière. Le SPI d'une zone se calcule sur la **pluie moyenne de la zone** (option A). Paramètres dans `config/projet.yaml` (`indices`), calcul par `make reference`, résultats dans `data/normales/` (versionné par DVC).

| Indice | Échelle | Échantillon de référence | Normale stockée |
|---|---|---|---|
| SPI 1, 3 et 6 mois | zone | cumuls de pluie de 30, 91 et 182 jours terminés le dimanche de chaque semaine ISO, une valeur par année | par zone, fenêtre et semaine : paramètres d'une loi gamma (forme, échelle) et part de cumuls nuls `q0` |
| IPS | piézomètre | niveau moyen mensuel, un mois comptant s'il a au moins 10 jours de mesures | par station et mois : les moyennes mensuelles de référence |
| Indice de débit | station hydrométrique (séries raccordées, D4) | débit moyen sur 7 jours (au moins 5 jours renseignés), aux dates situées à ±15 jours du dimanche de la semaine ; une année compte si la moitié au moins de sa fenêtre est renseignée | par station et semaine : les valeurs de référence |

- **Pluie d'une zone** : moyenne des mailles SIM pondérée par la surface de chaque maille dans la zone. Standardiser après agrégation garde le SPI de zone sur l'échelle des 7 classes. La moyenne de SPI de mailles aurait une variance inférieure à 1, et les zones atteindraient rarement les classes extrêmes.
- **Période** : 1991–2020 si au moins 15 années y sont valides pour la période considérée. À défaut, toutes les années disponibles si elles sont au moins 15, avec `hors_reference = vrai` et la période effective dans `periode_ref` (SPEC §6.1). Sinon, pas de normale.
- La semaine ISO 53 utilise la normale de la semaine 52.
- La conversion en indice standardisé intervient au calcul hebdomadaire (étape 5). SPI : $\Phi^{-1}(q_0 + (1-q_0)\,F_\gamma(x))$. IPS et débit : rang de la valeur dans l'échantillon de référence, converti en valeur centrée réduite (approche non paramétrique).

Résultats (Vendée, 2026-09-30, après D8) : 1 872 normales de SPI (12 zones × 3 fenêtres × 52 semaines, toutes sur 1991–2020) ; IPS pour 37 piézomètres ; indice de débit pour 29 stations, dont 25 sur 1991–2020. Contrôle : les SPI-3 de la période de référence ont une moyenne de 0,000 et un écart-type de 1,000.

## D8 — Stations au fonctionnement modifié (ruptures)

*2026-09-30*

**Constat.** L'IPS suppose que la normale 1991–2020 décrit encore le comportement actuel d'une nappe. Plusieurs piézomètres montrent un changement durable de régime, sans lien avec le climat : travaux, modification des prélèvements ou du repère de mesure (non établi à ce jour). Au piézomètre de L'Épine (05068X0028/SP010), le niveau remonte de 2 m entre 2016 et 2021 et l'amplitude saisonnière diminue. Avec la normale 1991–2020, la station serait classée « très haute » en permanence, même en pleine sécheresse (100 % des mois de 2021–2025). Test de Pettitt sur les moyennes annuelles : 9 piézomètres sur 38 présentent une rupture significative (p < 0,01), tous sauf un à Noirmoutier ou dans le marais breton, avec des ruptures en 2011 et entre 2016 et 2021. Aucune rupture significative n'apparaît sur les 25 stations hydrométriques testées.

**Décision.**

- **Détection** à chaque `make reference` : test de Pettitt sur les moyennes annuelles des années complètes (niveau moyen ; logarithme du débit moyen), résultat dans `data/normales/ruptures.parquet`. Les ruptures significatives non traitées sont signalées dans le journal. Le test ne décide rien : il peut confondre une longue séquence sèche ou humide avec une rupture.
- **Traitement explicite** des ruptures confirmées, dans `config/stations.yaml` (`ruptures` : station, première année du nouveau régime, motif). La référence ne porte alors que sur les années à partir de la rupture. Elle est admise dès `annees_min_apres_rupture` ans (8, contre 15 en règle générale), toujours avec avertissement (`hors_reference`, colonne `rupture`). En deçà, la station n'a pas d'IPS, et sa courbe brute reste affichée.
- **Écartés** : retirer la tendance de toutes les séries (on effacerait aussi l'effet du changement climatique) ; remplacer 1991–2020 par une période glissante pour toutes les stations (la rupture resterait dans la période, et les stations saines perdraient la normale officielle) ; décaler les valeurs d'avant la rupture (l'amplitude change aussi, pas seulement le niveau).

Liste au 2026-09-30 :

| Station | Secteur | Nouveau régime depuis | Effet |
|---|---|---|---|
| 05341X0104/SF7, 05342X0034/F4, 05076X0001/S | marais breton, nappe captive | 2011 (saut simultané de +0,3 à +0,7 m) | IPS sur 2011–2025 |
| 05342X0078/FORAGE | marais breton | 2016 (+0,3 m) | IPS sur 2016–2025 |
| 05068X0028/SP010, 05068X0054/F, 05334X0011/SF7 | Noirmoutier | 2021 (remontée progressive depuis 2016) | pas d'IPS avant 2028 : le composite de l'île repose sur le SPI |

Ruptures signalées et non retenues : 05342X0073/F (creux en 2017–2022 sans changement de régime ; la baisse se prolonge en fait jusqu'en 2025, conservée en D13), 05863X0203/F (hausse modérée de +0,3 m en 2010, sans dérive marquée des classes récentes ; traitée depuis par D12). L'origine des ruptures de Noirmoutier et du marais breton reste à documenter auprès du BRGM ou des gestionnaires locaux.

## D9 — Indices de la semaine

*2026-10-01*

**Décision.** Les indices d'une semaine ISO sont calculés au dimanche qui la termine, avec les seules mesures datées de ce dimanche ou d'avant. Calcul par `make indices` (tout l'historique depuis `indices.historique_debut`, 1991) ou pour une plage de semaines ; résultats dans `data/indices/` (un fichier par table et par année ISO, versionné par DVC), chargés dans `idx.*`.

| Indice | Échelle | Valeur de la semaine |
|---|---|---|
| SPI 1, 3 et 6 mois | zone | cumul de pluie de la zone terminé le dimanche ; $\Phi^{-1}(q_0 + (1-q_0)F_\gamma(x))$ avec la normale de la semaine (D7), bornée à ±3 : un cumul nul sans précédent dans la référence donnerait −∞, et au-delà de 3 la loi gamma ajustée sur 30 ans n'est plus informative. La borne touche 0,2 % des valeurs de 1991–2026 (142 sur 67 140), dont 101 en 2026, année très sèche ; la classe n'en dépend pas |
| IPS | piézomètre | moyenne du **mois en cours** s'il compte au moins `jours_min_mois` (10) jours de mesures jusqu'au dimanche, sinon du dernier mois qui les atteint (méthode du BRGM, cohérente avec les normales mensuelles ; l'IPS ne bouge pas pendant les 9 premiers jours du mois) |
| Débit | station (séries raccordées, D4) | Q7 terminé le dimanche ; sans Q7 ce jour-là, pas d'indice |
| ONDE | zone | part des stations observées en écoulement non visible (modalité 2) ou en assec (3), par campagne, rattachée à la semaine de la campagne ; la plus récente l'emporte si deux campagnes tombent la même semaine. Sans classe, hors composite (D3) |

- **Rang → valeur standardisée** (IPS, débit) : la valeur de la semaine est ajoutée à l'échantillon de référence ; probabilité au non-dépassement de Gringorten, $(i - 0{,}44)/(n + 0{,}12)$ sur les $n+1$ valeurs, les ex aequo prenant le rang moyen ; puis $\Phi^{-1}$. Les valeurs restent finies au-delà des extrêmes de la référence, et les classes 1 et 7 restent accessibles avec un échantillon court (à 9 ans : ±1,60).
- **Fraîcheur (D1)** : `date_mesure` est la date de la dernière mesure du mois retenu ; `dans_composite` est vrai si elle a moins de `fraicheur_max_jours` (45) jours au dimanche. Au-delà de `ingestion.piezo_inactif_apres_jours` (365) jours, station hors service : pas d'indice.
- **Ruptures (D8)** : la normale ne décrit que le nouveau régime ; les semaines antérieures à l'année de rupture n'ont pas d'indice.
- **Indice de zone** (IPS, débit) : moyenne des indices des stations de la zone qui entrent au composite ; liste des stations dans `detail`.
- **Composite** : moyenne pondérée des composantes de poids non nul disponibles (`spi_3`, `ips`, `debit`), poids renormalisés ; `detail` donne chaque composante (valeur, poids, poids appliqué), les composantes manquantes, leur nombre et l'indicateur `partiel`.
- **`version_methodo`** : identifiant de la dernière décision en vigueur (`indices.version_methodo`, ici « D9 »), à changer à chaque nouvelle décision. Le numéro de commit n'est pas utilisé : il changerait à chaque commit et deux exécutions sur la même semaine ne donneraient plus le même résultat (SPEC §12, n°10).
- **Historique** : les semaines passées sont calculées avec les données publiées depuis. Elles sont plus complètes que ce qui était disponible en temps réel, notamment en piézométrie publiée par lots (D1) : 97 % des IPS de 1991–2020 entrent au composite, contre la moitié en 2026-W39.

Contrôles (Vendée, 1991–2020, 1 566 semaines) :

| | Écart-type | Classe 1 | Classe 7 |
|---|---|---|---|
| attendu pour un indice standardisé | 1 | 10 % | 10 % |
| SPI 3 mois par zone | 1,00 | 11,3 % | 10,0 % |
| IPS par station / par zone | 0,92 / 0,85 | 8,6 % / 5,9 % | 9,6 % / 7,8 % |
| Débit par station / par zone | 0,97 / 0,93 | 9,1 % / 8,2 % | 9,6 % / 9,2 % |
| Composite | 0,79 (marais breton) à 1,00 (Noirmoutier) | 5,4 % à 11,8 % | 5,6 % à 10,3 % |

**Tranché par D10** (restandardisation). Une moyenne d'indices varie moins que chacun d'eux : plus une zone compte de stations ou de composantes, plus les classes extrêmes y sont rares (Sud-Vendée : 14 piézomètres en moyenne, IPS de zone en classe 1 4 % du temps ; composite en classe 1 5,7 % du temps). Pistes : restandardiser l'indice de zone et le composite sur leur propre historique 1991–2020, ou l'accepter et le documenter. À trancher avec la validation sur les sécheresses passées (2011, 2017, 2019, 2022).

## D10 — Échelle fixe dans le temps : références figées et restandardisation des zones

*2026-10-10*

**Principe.** L'observatoire doit montrer l'évolution des sécheresses avec le changement climatique. L'échelle des classes reste donc **fixe** : classe 1 veut toujours dire « aussi sec que les 10 % des semaines les plus sèches de la référence ». Si les sécheresses se multiplient, la part des semaines en classe 1 dépasse 10 % : c'est cet indicateur qui est suivi, plutôt que l'intensité des records. La référence de suivi reste **1991–2020**, même après le passage des normales officielles à 2001–2030 ; aucune référence glissante.

**1. Références hors période figées.** Une station sans assez d'années dans 1991–2020 (D7) ou en rupture (D8) prenait toutes ses années disponibles, recalculées à chaque `make reference` : sa référence s'allongeait, absorbait 2026 et aurait absorbé les sécheresses futures. Désormais, elle ne prend que les années valides jusqu'à `annee_gel` (2025, `periode_reference.hydro_meteo` dans `projet.yaml`, définitif) ; une station qui n'en a pas assez à cette date prend ses premières années (15, ou 8 après une rupture) dès qu'elle les a. Les références 1991–2020 et celles des stations fermées ne changent pas.

| Stations concernées | Avant | Après |
|---|---|---|
| Marais breton : 05341X0104/SF7, 05342X0034/F4, 05348X0255/P3 ; 05342X0078/FORAGE | 2011–2026 ; 2016–2026 | 2011–2025 ; 2016–2025 |
| Île d'Yeu 05596X0058/SF2 ; Vie-Jaunay 05604X0162/SF1, 05612X0007/F | 2011–2026, 2010–2026 | 2011–2025, 2010–2025 |
| Logne-Boulogne M811261020, M812401010 | 2009–2026, 1995–2026 | 2009–2025, 1995–2025 |
| Noirmoutier (rupture en 2021) | — | 2021–2028 : IPS à partir de 2028, mois par mois (chaque mois a alors ses 8 années) |

**2. Restandardisation des indices de zone et du composite.** Une moyenne d'indices varie moins que chacun d'eux (D9, contrôles) : le composite n'était en classe 1 que 5,4 % à 11,8 % du temps selon la zone, l'IPS de zone du Sud-Vendée 4,4 %. L'IPS et le débit de zone, puis le composite (calculé avec les indices de zone restandardisés), sont reclassés parmi leurs propres valeurs hebdomadaires de référence de la zone, par le rang de Gringorten comme les stations (D9). Référence d'une zone : même règle que les stations (1991–2020, sinon figée par le point 1), une année comptant si la zone a une valeur au moins `rang_zone.semaines_min_annee` (26) semaines. Les échantillons sont calculés par `make reference` (`data/normales/rang_zone.parquet`) ; `detail` garde la valeur brute (`valeur_brute`), la période de référence (`reference`) et l'avertissement (`hors_reference`). Toutes les zones ont 1991–2020, sauf l'IPS de zone de Vie-Jaunay (2009–2025) et de l'île d'Yeu (2011–2025). Les valeurs restent bornées par le rang, vers ±3,2 (1 566 semaines de référence).

| Effet (Vendée) | Avant (D9) | Après (D10) |
|---|---|---|
| Composite en classe 1 / 7 sur 1991–2020 | 5,4 à 11,8 % / 5,6 à 10,3 % | 10,0 % / 10,0 % dans chaque zone |
| IPS et débit de zone en classe 1 (période de référence) | IPS du Sud-Vendée : 4,4 % | 9,6 à 10,6 % |
| Composite en classe 1 : 1991–2000 / 2001–2010 / 2011–2020 / 2021–2025 / 2026 | 7,1 / 7,5 / 8,6 / 5,4 / 33,5 % | 8,8 / 10,5 / 10,8 / 8,5 / 38,1 % |
| Arrêtés 2012–2026 (semaines 18 à 44) : AUC | 0,755 | 0,755 (inchangé : l'ordre des semaines d'une zone ne change pas) |
| Semaines en crise classées 1-2 / sans restriction classées 1-2 | 34 % / 8 % | 39 % / 9 % |
| Zones en classe 1-2 le 15 août 2022 (W33) | 6 sur 12 | 8 sur 12 |

**Indicateur de récurrence (2026-10-15).** Part des semaines de l'année ISO en classe 1 du composite, par zone et pour le département (moyenne des zones) : 10 % attendus sur la référence, davantage si les sécheresses se multiplient. Point d'accès `/recurrence`, graphique départemental et tableau zones × années dans la synthèse du dashboard, barres annuelles dans le panneau de zone. Les années où le composite d'une zone est partiel la plupart des semaines (Sud-Vendée et marais poitevin avant 2011, D12) sont signalées comme peu comparables. Valeurs D13 : 9 % (années 1990), 10 % (2000), 12 % (2010), 12 % (2020-2025) ; plus de 30 % en 2005, 2011, 2017, 2022 et 2026.

**Écartés** : diviser le composite par son écart-type (non borné, 9,3 à 11,8 % de classe 1 selon la zone) ; restandardiser par saison (classe 1 à 10 % en été comme en hiver, mais AUC 0,745) ; prolonger l'échelle au-delà du record par une loi ajustée (l'intérêt est la fréquence des classes sèches, pas l'intensité du record) ; référence glissante (une sécheresse récurrente deviendrait « normale »).

## D11 — Pondérations du composite vérifiées par les arrêtés

*2026-10-12*

**Question.** Les pondérations des marais (0,30 / 0,40 / 0,30 pour SPI 3 mois / IPS / débit) et du Sud-Vendée (0,25 / 0,50 / 0,25) venaient de la spécification d'origine, sans justification chiffrée. Le composite (D10) a été recalculé pour toutes les combinaisons de poids au pas de 0,05, et comparé aux arrêtés sécheresse (AUC, 2012–2026, semaines 18 à 44, deux sous-périodes). Ces arrêtés se déclenchent eux-mêmes sur des seuils de débit ou de nappe : ils servent à **vérifier** des poids, pas à les choisir (l'optimum ferait du composite une copie de leur critère).

**Marais poitevin : poids ramenés à 0,40 / 0,60 / 0.** Ses deux stations hydrométriques (Lay en estuaire, soumis à la marée ; Sèvre niortaise à Maillé) n'ont aucun débit journalier dans Hub'Eau : le poids du débit ne s'appliquait jamais et le composite valait toujours 0,43 × SPI + 0,57 × IPS, signalé « partiel » chaque semaine. Les poids réels sont écrits, comme pour les îles. AUC 0,783 → 0,785 ; 3,7 % des classes changent sur 1991–2026. Écarté : 0,20 / 0,80 (meilleur accord, 0,798, mais 23 % des classes changent, et les arrêtés de marais dépendent en partie des nappes).

**Marais breton : poids conservés.** L'accord varie à peine avec les poids (AUC de 0,72 à 0,78 ; 130 combinaisons sur 231 à moins de 0,01 du maximum) ; les poids actuels (0,776) sont à 0,002 du meilleur.

**Sud-Vendée : poids conservés (choix de l'utilisateur)**, pour garder le rôle central des nappes sédimentaires, ressource clé de la zone. *Revu par D12 : l'IPS était faussé par sa référence ; poids portés à 0,20 / 0,60 / 0,20 et marais poitevin à 0,30 / 0,70 une fois la référence corrigée.*

| Sud-Vendée | AUC (2012–18 / 2019–26) | Classes changées | Été en classe 1-2 : 2019 / 2022 / 2026 |
|---|---|---|---|
| **retenu : 0,25 / 0,50 / 0,25** | 0,805 (0,859 / 0,775) | — | 8 / 85 / 62 % |
| équilibré : 0,35 / 0,35 / 0,30 | 0,811 (0,872 / 0,777) | 15 % | 15 / 100 / 100 % |
| débit dominant : 0,05 / 0,05 / 0,90 | 0,828 (0,890 / 0,781) | 52 % | 31 / 100 / 92 % |
| IPS seul | 0,734 | 46 % | — |

Effet connu, à garder en tête à la lecture : l'IPS de zone (moyenne mensuelle de 14 piézomètres) reste proche de la normale en été 2022 et 2026 (−0,15 et −0,23) alors que pluie et débits sont très bas et que les arrêtés de nappe atteignent l'alerte (2026 : année la plus restreinte de ces nappes). Avec un poids de 0,50, il tire le composite vers la normale : 62 % seulement de l'été 2026 en classe 1-2. À réexaminer si les arrêtés de nappe continuent de diverger de l'IPS.

## D12 — Nappes du Sud-Vendée et du marais poitevin : référence du régime actuel, nappes prioritaires

*2026-10-12*

**Constat (signalé par l'utilisateur sur les forages).** La baisse des nappes en été 2026 est nette, alors que l'IPS de zone du Sud-Vendée restait proche de la normale (−0,23 en moyenne sur les semaines 27 à 39). Le minimum d'été des piézomètres du Sud-Vendée **monte régulièrement depuis 1990** : tendance à la hausse significative (Kendall, p < 0,05) sur 12 forages sur 17 ; rang médian du minimum d'été de 0,21 en 1990–1994, 0,39 en 2010–2014, 0,79 en 2020–2024. Le climat ne l'explique pas : baisse probable des prélèvements d'irrigation d'été (gestion volumétrique, réserves de substitution), à confirmer auprès de l'établissement public du Marais poitevin. La référence 1991–2020 compte donc des étés fortement pompés : comparé à elle, l'été 2026 paraît normal, alors que son minimum est plus bas que la plupart des étés 2011–2025 et que la baisse du printemps à l'été compte parmi les plus fortes depuis 1991 (05863X0203/F, 05857X0145/PZ, 05865X0068/S, 05858X0203/S). Tendance plus faible dans le marais poitevin (2 forages sur 5), même système de nappes et même gestion. Le test de Pettitt sur les moyennes annuelles (D8) ne le voyait pas : seul 05863X0203/F était signalé.

**Décision.**

- **Référence du régime actuel** : tous les piézomètres du Sud-Vendée et du marais poitevin sont traités comme des ruptures (D8) en 2011 (`regime_nappes` dans `zones.yaml`, une rupture propre à une station dans `stations.yaml` l'emportant). Référence 2011–2025 figée (D10) ; **pas d'IPS avant 2011** dans ces zones, pour ne pas mêler deux régimes de gestion (les années 1990 paraîtraient très sèches à cause des pompages, et on lirait une fausse amélioration du climat). 2011 : premières années de la gestion actuelle des volumes, et 15 ans de référence jusqu'à l'année de gel.
- **Référence du composite de ces zones** : semaines où toutes les composantes sont présentes (2011–2025), pour ne pas classer les composites complets parmi ceux d'avant 2011, faits de la pluie et des débits seuls. Les autres zones gardent toutes leurs semaines (D10) : leurs lacunes sont ponctuelles, et la règle aurait déplacé la référence de Vie-Jaunay à 2009–2025.
- **Nappes prioritaires** : Sud-Vendée 0,20 / 0,60 / 0,20 (SPI 3 mois / IPS / débit), marais poitevin 0,30 / 0,70 / 0. Avant la correction de la référence, renforcer l'IPS aurait tiré le composite vers la normale (Sud-Vendée à 0,15 / 0,70 / 0,15 : 0 % de l'été 2022 en classe 1-2).

| | Sud-Vendée avant (D11) | Sud-Vendée D12 | Marais poitevin avant (D11) | Marais poitevin D12 |
|---|---|---|---|---|
| IPS de zone, été 2026 | −0,23 | −0,94 | +0,01 | −0,51 |
| AUC de l'IPS / du composite (arrêtés 2012–2026) | 0,734 / 0,805 | 0,798 / 0,826 | 0,794 / 0,785 | 0,823 / 0,815 |
| Été en classe 1-2 : 2019 / 2022 / 2026 | 8 / 85 / 62 % | 15 / 92 / 100 % | 15 / 31 / 62 % | 38 / 92 / 92 % |

Ensemble du département : semaines en crise classées 1-2 de 39 à 41 % ; semaines en crise avec un composite normal ou plus humide de 33 à 30 % ; zones en classe 1-2 le 15 août 2022 (W33) : 9 sur 12. Composite en classe 1 : 8,4 % (1991–2000), 10,4 % (2001–2010), 11,0 % (2011–2020), 8,4 % (2021–2025), 37,9 % (2026).

**Cause probable (2026-10-14).** Sur les 22 piézomètres des deux zones, le minimum d'été monte (14 hausses significatives), le maximum d'hiver ne bouge pas (1 seule hausse, 05863X0203/F, aucune baisse) et l'écart hiver-été diminue (11 baisses significatives) ; les ruptures du minimum d'été tombent entre 2007 et 2014. C'est la signature d'une baisse des pompages d'été dans la nappe : réserves de substitution construites dans les années 2010 (eau stockée l'hiver, utilisée l'été) ou baisse des volumes autorisés (gestion de l'établissement public du Marais poitevin, créé en 2011). Les données ne permettent pas de départager : il faudrait les dates de mise en service et la position des réserves.

**Limite.** Avant 2011, le composite de ces deux zones ne repose que sur la pluie et les débits (Sud-Vendée) ou la pluie seule (marais poitevin) : la fréquence des classes sèches n'y est pas comparable entre avant et après 2011. **Écartés** : retirer la tendance des niveaux (effacerait aussi l'effet du climat, D8) ; garder l'IPS avant 2011 comparé à 2011–2025 (régimes mêlés) ; ne rien changer.

## D13 — Tendances des minima d'été hors Sud-Vendée et marais poitevin

*2026-10-14*

**Recherche.** Après D12, tendance du minimum d'été (juillet à septembre) de chaque station, 1991–2025 (Kendall, pente de Theil-Sen, rupture de Pettitt) : 21 piézomètres et 27 stations de débit hors des deux zones déjà traitées. La pluie d'avril à septembre a légèrement baissé dans toutes les zones (−10 % environ entre 1991–2005 et 2011–2025, non significatif) : une hausse du niveau d'été va donc à contre-sens du climat.

**Règle retenue.** Une **hausse** du minimum d'été est traitée comme une rupture (D8) : elle masquerait les sécheresses, comme au Sud-Vendée. Une **baisse** est conservée : climat ou prélèvements accrus, l'eau manque réellement, ce que l'observatoire doit montrer (D10) ; la part des prélèvements relève de l'axe pression (V3).

| Station | Zone | Constat | Traitement |
|---|---|---|---|
| 05634X0013/SF3 | Sèvre nantaise | minimum d'été d'environ 160 m jusqu'en 2019, 163 m depuis 2020 (tendance p = 0,004) ; IPS de zone de +1,75 en été 2022 | **rupture 2020, gardé avec une référence incomplète** (choix de l'utilisateur, seul piézomètre de la zone) : 2020–2025, 6 ans au lieu de 8 (`annees_min` dans `stations.yaml`), signalée hors référence ; IPS à partir de 2020 seulement |
| 05625X0036/F | Lay | saut de +1,1 m vers 2005, stable depuis (p = 0,048) | **rupture 2005** : référence 2005–2025 |
| 05366X0035/PIEZO | Maines | baisse lente, −1,5 m depuis 1990 | conservé |
| 05342X0073/F | marais breton | 0,6 m puis 0,35 m depuis 2015 | conservé |
| Falleron (N011301010) | marais breton | jours d'été à débit nul : 1 à 7 % avant 2015, 25 % depuis, 58 % en 2025 (données récentes pré-validées) | conservé |

| Effet | Avant | Après |
|---|---|---|
| Sèvre nantaise : IPS de zone, été 2022 | +1,75 | +0,86 |
| Sèvre nantaise : composite, été 2022 en classe 1-2 | 85 % | 100 % |
| Lay : IPS de zone, été 2022 / 2026 | −1,00 / +0,14 | −1,24 / −0,32 |
| Lay : composite, été 2022 en classe 1-2 | 77 % | 85 % |
| AUC (Sèvre nantaise / Lay) | 0,758 / 0,796 | 0,758 / 0,799 |

**Référence incomplète de SF3.** Avec 6 ans, l'IPS de SF3 reste borné à environ ±1,4 (classes 1 et 7 accessibles de justesse) et ne décrit que 2020–2025 ; il reste haut en été 2022 (+0,86) et suit mal les arrêtés (AUC de l'IPS de zone 0,53). Son poids est faible (0,15) : le composite de la zone n'en dépend presque pas. La zone n'ayant que 6 ans d'IPS, l'IPS de zone ne peut pas être reclassé (D10, 15 ans requis) : il garde la valeur de la station, signalée hors référence (`reference` vide dans `detail`). Règle générale : sans référence de zone, l'indice de zone garde la moyenne brute des stations ; avec une seule station, c'est son indice même.


## D14 — Relevé des retenues décalé d'une semaine : ramené à la semaine vide

*2026-10-23*

**Principe.** La semaine reste la semaine ISO (lundi à dimanche), déduite de la **date** du relevé. Les relevés des retenues sont datés du dimanche ; une date écrite à la main peut tomber dans la mauvaise semaine. Cette décision ne corrige que ces cas, détectés par leur effet, et ne change rien d'autre.

**Constat** (analyse « Qualité des relevés des retenues », plus bas). 26 relevés sur 5 265 sont datés hors dimanche, pour les 13 retenues : le vendredi 2024-06-21, et le mardi 2025-02-25, que la source note « Semaine 08 (au 25/02/2025) ». Le vendredi tombe dans la bonne semaine (25). Le mardi tombe en semaine ISO 09, avec le relevé du dimanche 2025-03-02 : la semaine 2025-W08 restait vide et la W09 comptait deux relevés (son total en faisait la moyenne, `n_retenues` y valait 26).

**Décision (choix de l'utilisateur).** Un relevé daté hors dimanche est ramené au dimanche précédent **seulement si** sa semaine ISO contient déjà un autre relevé de la même retenue **et** que la semaine précédente n'en a aucun (`_semaines_decalees` dans `pipeline/sources/retenues.py`). Il prend alors la date de ce dimanche. Tout autre relevé reste tel quel, hors dimanche compris. Une semaine qui garde plusieurs relevés est signalée dans le journal (« à examiner »). La règle s'applique à chaque ingestion, aux deux sources : si la source corrige un jour sa date, la clé reste la même. Les fichiers de `data/raw/retenues/` ont été corrigés une fois : 2025, 13 relevés du 2025-02-25 passés au 2025-02-23. Le fichier 2024 est inchangé (le relevé du vendredi 2024-06-21 reste daté du vendredi).

| | Avant | Après |
|---|---|---|
| Relevés déplacés | 0 | 13 (mardi 2025-02-25, dimanche 2025-02-23) |
| Semaine ISO 2025-W08 (13 retenues) | vide | 1 relevé par retenue |
| Semaine ISO 2025-W09 | 2 relevés par retenue | 1 relevé par retenue |
| Semaine 2024-W25 | relevé du vendredi 2024-06-21 | inchangé |

Les retenues restent hors du composite (D3, D6) : aucun indice ne change de valeur. `version_methodo` passe à « D14 » comme la règle du projet l'exige, les indices sont recalculés à l'identique (seule la colonne de version change). **Écarté** : ramener tout relevé hors dimanche au dimanche le plus proche (la notion de semaine ne doit pas dépendre d'une convention de jour) ; écarter les valeurs isolées aberrantes de l'enveloppe et du total (17 valeurs, liées aux épisodes pluvieux ; cause à confirmer par le producteur) ; ne rien changer.

## D15 — Brique satellite (V2) : unité de temps, classes, périodes, domaines et radiométrie

*2026-11-11*

**Principe.** La brique satellite est **à part du composite** et se compose de deux indices distincts : le **stress de la végétation** (NDVI et NDMI de Sentinel-2, par classe de forêt et de culture) et la **surface de crue des marais** (Sentinel-1, en hectares, valeur brute jamais ramenée à un taux). Aucun indice existant ne change de valeur : `version_methodo` reste « D14 » pour les indices du composite ; les indices satellitaires auront leur propre version à la mise en œuvre. Les mesures sont dans le [spike n°7](spikes/07_v2_chiffrage.md) (sections 1 à 4) ; le choix des points a été fait par l'utilisateur.

**1. Unité de temps : le mois civil** (exception à la semaine ISO, qui reste l'unité des indices existants).

| Mesure (2018-2025) | Mois | Semaine ISO |
|---|---|---|
| Sentinel-2 : part des périodes avec au moins 3 dates utilisables (une tuile) | **93 %** | 12 % |
| Idem avec les quatre tuiles du département | 99 % | 22 % |
| Part des périodes sans aucune date utilisable (une tuile) | 0 % (4 mois sur 96 avec une seule date) | **24 %** |
| Sentinel-1, orbite 81 : passages | de 2,4 à 4,8 par mois selon l'année | 0 à 1 par semaine |

Chaque mois : médiane des NDVI et des NDMI par date ; surface de crue = médiane des surfaces des passages de l'orbite 81. **Écartés** : la semaine ISO (un quart des semaines sans image optique) ; le mois glissant de 30 jours.

**2. Classes** (`config/nomenclature_ocs.yaml`). Chaque pixel de 10 m reçoit une classe selon la **BD Forêt V2** (prises de vues de 2006 en Vendée, carte diffusée en 2009) et le **RPG** de l'année, avec trois règles :
1. le **RPG prime** sur la BD Forêt quand une parcelle est déclarée ;
2. un pixel de forêt ne reste dans sa classe que s'il est **encore un arbre** sur la carte d'Impact Observatory (annuelle, 2023 en l'état ; WorldCover à défaut) **et** si son **NDVI d'été n'est pas sous 0,4** ; **la classe peupleraie en est exemptée** (la carte d'arbres n'en reconnaît que 38 %) ; **complément du 2026-11-14 (V2.1b)** : la carte d'arbres est complétée par les polygones du poste **FF1-00** de la BD Forêt (« feuillus purs en îlots », 8 413 polygones de 1 ha en moyenne) : la carte d'Impact Observatory n'en voit que 22 % des pixels, rate bosquets et haies que ces îlots rattrapent, avec quelques faux positifs (examen visuel de l'utilisateur) ; sans ce complément, la règle retirait un quart des feuillus mélangés (18 486 → 13 341 ha dans le territoire, RPG 2025 compris), avec lui 15 615 ha ; poste fixé par `regles.arbres_complement_tfv` ; une carte d'arbres plus exhaustive et plus précise sera cherchée plus tard (D16) ;
3. l'**écart de NDVI entre l'été et l'hiver** contrôle le type de feuillage (conifères près de 0, feuillus et peupleraie nettement positifs, seuils fixés sur les données).

Forêt, **7 classes** (surfaces du département) : feuillus mélangés et autres (26 725 ha), chênes décidus purs (5 353), pin maritime pur (5 029), mélange feuillus-conifères (3 676), landes et formations herbacées (3 321), autres conifères (2 925), peupleraie (2 371) ; en réserve : châtaignier pur, forêt ouverte ; **exclue** : forêt sans couvert (coupes, 969 ha). Cultures, **9 classes** du RPG : prairies permanentes, maïs, blé tendre, prairies temporaires, fourrages, autres céréales, tournesol, orge, colza (toutes au-dessus de 8 400 ha purs). **Les forêts et les prairies permanentes sont des classes de confiance** (BD Forêt ancienne, RPG déclaratif).

| Mesure sur le département (cœur des polygones de forêt fermée) | Feuillus | Conifères | Mélange | Peupleraie |
|---|---|---|---|---|
| Cœur | 12 624 ha | 4 459 ha | 1 341 ha | 455 ha |
| NDVI d'été 2025 sous 0,4 | 0,4 % | 0,7 % | 0,8 % | 2,1 % |
| Encore un arbre sur la carte de 2023 | 90 % | 97 % | 91 % | **38 %** |
| Dans le RPG 2025 | 0,8 % | 0,1 % | 0,6 % | **14,7 %** |

**Écartés** : une autre carte d'occupation du sol à la place de la BD Forêt (aucune ne donne les essences et les peupleraies ; OSO et FORMSpoT demandent un compte Dinamis-Theia et restent possibles) ; une classe unique « forêt » (le NDVI d'été varie d'une année à l'autre de 0,67 à 0,73 pour le pin et de 0,87 à 0,91 pour les chênes : une anomalie ne se lit pas pareil).

**3. Périodes.**

| Série | Période | Référence figée (D10) |
|---|---|---|
| NDVI et NDMI | 2018 à l'année en cours | **2018-2025** (8 ans), jamais glissante ; 2026 n'y entre pas |
| Surface de crue | 2015 à l'année en cours | 2015-2025 (11 ans), seulement pour situer une année par son rang ; la tendance utilise toute la série, en hectares |

| Fenêtre de référence de Sentinel-2 | Années | Plus bas écart standardisé accessible (seuil de la classe 1 : −1,28) |
|---|---|---|
| **2018-2025** | 8 | **−1,54** |
| 2017-2025 | 9 | −1,59 |
| 2020-2025 | 6 | −1,41 |
| 2022-2025 | 4 | −1,23 : pas de classe 1 |

2018 est la première année complète (143 à 145 dates, les deux satellites) ; 2017 n'a que 98 dates et, pour une tuile, 5 mois sur 12 sous 3 dates ; la référence de 8 ans atteint la classe 1 avec le niveau d'incertitude d'une référence courte (D7 exige 15 ans), signalé « hors référence ». **Écartés** : 2017-2025 (gain de 0,05 pour une année incomplète), 2020-2025 (classe 1 de justesse), 2022-2025 (pas de classe 1), 2018-2026 (2026, très sèche, ne doit jamais entrer dans une référence figée).

**4. Domaines.**

| Indice | Domaine |
|---|---|
| NDVI et NDMI | **tout le département**, par zone du projet (12 zones) et par classe |
| Crue | les deux marais (périmètres Natura 2000), **le Marais breton en un seul bloc** (aucune couche de régimes n'existe pour lui), le Marais poitevin **par régime** (marais mouillé, intermédiaire, desséché, d'après l'EPMP), **orbite 81**, moins : le réseau maritime (tronçons salés ou d'estuaire de la BD TOPO, 250 m de marge), les pixels corrélés à la marée du SHOM, la forêt, les cordons dunaires de l'EPMP, les marais salants, l'estran, et le **masque d'eau permanente** (masque fixe de Sentinel-1, sombre dans plus de la moitié des passages de juillet à septembre 2015-2025, réuni aux surfaces d'eau **permanentes** de la BD TOPO ; les surfaces « intermittentes », qui sont en grande partie les prairies inondées, ne sont pas masquées) |

| Domaine de crue | Domaine net | Domaine final (hors marée) | Domaine de crue (sans forêt ni cordons) |
|---|---|---|---|
| Marais poitevin | 41 322 ha | 40 647 ha | **37 107 ha** |
| Marais breton | 32 653 ha | 31 656 ha | **29 270 ha** |

**Orbite 81** : seule orbite couvrant 100 % des deux marais à chaque passage et la plus proche de Sentinel-2 sur l'eau libre du déversoir du Lay ; les orbites diffèrent d'un facteur de 1,7 à 2,9 sur la même surface et un décalage de seuil ne les aligne pas ; 8, 30 et, dans le Marais breton, 103 servent de contrôle ; 132, 154 (46 % du Marais breton) et 103 dans le Marais poitevin (9 %) sont exclues. **Détection** : VV inférieur de 3 dB à la médiane d'été du même pixel et de la même orbite, **et** VV ≤ −16 dB, filtre spatial (médiane 3 × 3, taches de moins de 10 pixels supprimées) ; surface retirée par le masque d'eau permanente : de 2 à 8 % de la crue.

**5. Radiométrie (condition primordiale pour comparer les valeurs).** Sentinel-2 **L2A uniquement**, **offset BOA lu par scène** selon sa baseline (−1000 sur B04, B08 et B11 depuis la baseline 04.00 du 2022-01-25) ; scène à baseline inconnue écartée et comptée au rapport ; **une seule scène par tuile et par jour, la baseline la plus récente** (le catalogue contient deux versions pour 50 % des couples tuile-jour en 2022 et 65 % en 2023).

| Contrôle (cibles stables et scènes en double) | Résultat |
|---|---|
| NDVI sans correction d'offset, à partir de 2022 | −0,27 à −0,29 |
| NDVI et NDMI avec correction (chênes, pin) | sauts de +0,02 à −0,01 (NDVI) et −0,009 à +0,033 (NDMI), au niveau de la variabilité naturelle |
| Même acquisition, deux baselines (04.00 → 05.10 ; 05.09 → 05.10) | NDVI +0,004 et 0,000 ; NDMI −0,0005 et +0,0005 |
| Sentinel-2A contre 2B | moins de 0,01 |
| Seuil d'alerte de dérive | 0,03 |

À surveiller : Sentinel-2C (+0,02 de NDVI et +0,04 de NDMI pour le pin, 9 scènes de 2025) et le NDMI des pins, qui monte de 0,20 à 0,28 de 2018 à 2025 sans saut à un changement de baseline (celui des chênes est plat) ; le contrôle de dérive suit le NDMI comme le NDVI.

**Reste ouvert, hors D15** (D19) : (seuils des règles de classes, dates minimales, publication : décidés par D17) ; test de l'hypothèse « hiver sans crue, été sec » avec les nappes et les arrêtés ; sensibilité du masque d'eau permanente (seuil de 50 %, année par année) ; contrôle de marée avec les crues d'hiver. **Conditions** : licence des couches de l'EPMP à confirmer avant toute communication externe et avant de publier la crue par régime (Q17, considérée comme utilisable pour le prototype) ; `LICENCE-DONNEES.md` à jour à la mise en œuvre.

## D16 — Crue Sentinel-1 : référence sèche fixe, hiver complet de décembre à mars

*Décision du 2026-11-15. Chiffrée sur les passages de l'orbite 81, 2015 à 2026 (11 hivers complets), Marais poitevin et Marais breton ; tables dans `data/satellite/` (`crue_passages`, `crue_mois`, `crue_tendance`).*

**Question.** La crue d'un passage est comparée à la médiane d'été du même pixel (D15, point 4). Quel été prendre ? Trois façons ont été calculées ensemble : **précédent** (l'été de l'année civile d'avant ; impossible en 2015, le catalogue RTC débute en octobre 2014), **hydro** (le dernier été complet avant le passage, celui du spike) et **fixe** (médiane des onze étés 2015-2025).

**Résultats.**

- *Accord avec le spike* : en « hydro », Marais poitevin 534 et 593 ha (spike 541 et 591) ; Marais breton 429 et 407 ha (spike 451 et 440, de −5 à −7 %, cause non cherchée).
- *Même classement des hivers* : corrélation de rang de 0,91 à 0,99 entre les trois variantes par passage, de 0,84 à 1,00 par hiver. Le Marais poitevin y est quasi insensible.
- *Un cas où elles divergent* : hiver 2015-2016 du Marais breton, **1 620 ha (hydro) et 1 994 ha (précédent) contre 640 ha (fixe)** ; le 5 décembre 2015, 2 500 ha en hydro contre 548 en fixe. L'été de référence 2015, première année du catalogue, est en cause. La médiane de onze étés n'est pas sensible à un été isolé.
- *Tendance* (Theil-Sen, Kendall) : aucune tendance détectable sur 2015-2025, quelle que soit la variante (pentes de −8 à +13 ha par an, p de 0,76 à 1,0, intervalles de ±60 à 80 ha par an). La variabilité entre hivers est trop forte (coefficient de variation de 0,43 et 0,55 ; de 91 à 983 ha dans le Marais poitevin) pour onze hivers.
- *Bruit hors hiver* : le détecteur trouve de 200 à 450 ha en juillet-septembre et jusqu'à 1 000 ha en mai, autant que l'hiver (végétation et sols, pas de l'eau). Le plancher le plus proche est celui d'octobre-novembre : environ 100 ha en fixe, soit 20 à 35 % d'un hiver médian.
- *Orbite 81, 100 % de pixels valides à tous les passages* : aucun seuil de part de pixels valides n'est nécessaire (`pct_valides_min` reste à 0).

**Décision (option A).**

1. **La référence est la médiane des étés de la période de référence Sentinel-1** (`periode_reference.sentinel1`, 2015-2025, gelée à 2025, comme D10) : `satellite.crue.reference.variante: fixe`. La variante « précédent » est supprimée. « hydro » reste calculée comme **contrôle** (`reference.controles`), dans `crue_passages.parquet` mais jamais publiée dans `crue_mois` ni `crue_tendance`.
2. **Seule la fenêtre décembre-mars se lit comme de la crue.** Le bruit d'été est du même ordre : les surfaces d'avril à novembre ne sont pas interprétées.
3. **Un hiver compte dans la tendance s'il a au moins trois passages et un passage chaque mois de décembre à mars.** L'hiver 2014-2015 (série commencée le 3 janvier 2015) en est exclu : 11 hivers, 2015 à 2025.
4. **Aucune tendance n'est affirmée** tant que la série ne la distingue pas de la variabilité entre hivers : on publie la pente avec son intervalle à 95 % et le test de Kendall.

**Application.** `satellite.version_methodo` passe à « D16 » (le composite reste en D14). Les passages sont fusionnés sans la variante abandonnée, `crue_mois` (286 lignes) et `crue_tendance` (2 lignes) sont recalculés. Tendances recalculées : Marais breton −4,8 ha par an [−44 ; +24], p = 0,88 ; Marais poitevin +12,8 ha par an [−63 ; +82], p = 0,76.

**Limites connues.** Passages en Sentinel-1A seul de 2022 à 2024 (12 jours au lieu de 6, environ 30 passages par an au lieu de 58) : leur effet sur les médianes d'hiver n'est pas chiffré. L'écart au spike du Marais breton (−5 à −7 %) vient peut-être du domaine figé à 10 m.

## D17 — Brique satellite : seuils des règles de classes, dates minimales et publication

*Décision du 2026-11-20, validée par l'utilisateur sur les recommandations, « dans un premier temps » : à revoir après un premier usage en production. Chiffrée sur les 107 composites mensuels de 2018-01 à 2026-11 ([spike n°7, section 4.5](spikes/07_v2_chiffrage.md)) ; paramètres dans `config/nomenclature_ocs.yaml` (bloc `regles`) et `config/projet.yaml` (bloc `satellite.statistiques`).*

| Point | Décision | Mesure qui la fonde |
|---|---|---|
| Règle 2 : NDVI d'été (moyenne de juillet et août) sous lequel un pixel de forêt n'est plus un arbre | **0,40**, appliqué aux classes `controle_foret: true` | retire 0,5 % des pins, 0,0 % des chênes (médiane des années) et 0,55 % des pins en 2022 : la sécheresse ne descend pas les forêts sous 0,4 (5e centile du pin : 0,57) |
| Règle 3 : écart de NDVI été − hiver (janvier et février), médiane des années | **bande morte 0,075 à 0,175** : un pixel « persistant » dont l'écart atteint 0,175, ou « caduc » dont l'écart est sous 0,075, est écarté de sa classe ; entre les deux, il reste ; classes « mixte » non contrôlées | 5,1 % des pixels « persistant » et 4,4 % des pixels « caduc » écartés (seuil unique à 0,125 : 8,8 % et 8,2 %) ; le mélange feuillus-conifères est trop étalé (48 % vu caduc) |
| Dates valides minimum d'un pixel dans le mois | **2** | pixels perdus : 2,3 % en juillet, 32 % en décembre (3 dates : 5 % et 63 %) |
| Publication d'une zone un mois donné | **au moins 75 % de pixels ayant une valeur** ; zone non publiée sinon | 3,6 % des 1 152 couples zone × mois non publiés (90 % : 9,6 % ; 50 % : 0,9 %), dont 22 de 2024 |
| Mois en cours | **publié, marqué « provisoire »** | le composite du mois en cours est recalculé à chaque passage |
| Sentinel-2B de 2018 sur le pin (0,05 sous Sentinel-2A, baseline 02.12) | **données conservées, alerte documentée** ; non corrigée | la référence 2018-2025 est une médiane de 8 ans ; effet non mesuré. Autres écarts (offset BOA ≤ 0,005, Sentinel-2C + 0,01 à + 0,02) sous le seuil de 0,03 |

**Versions.** `satellite.version_methodo` passe à `D17`. Les composites ne dépendent pas de D17 : leur version (`satellite.composites.version`, qui commande la reprise des mois déjà écrits) reste `D16`, pour ne pas relancer 5 heures de calcul. Une décision qui changerait leur calcul (radiométrie, médiane, domaine) devra la modifier.

**Ce que D17 n'applique pas encore.** Les règles 2 et 3 et les seuils de dates et de publication sont **paramétrés** mais appliqués à la V2.3 (agrégats zone × classe, `idx.satellite_mois`), qui est la première étape à réunir classes et composites. Les classes de `rasters/classes/` restent celles de la V2.1b (règle 1 et carte d'arbres).

**À surveiller.** Le NDMI d'été du pin maritime passe de 0,30 (2018) à 0,365 (2025) sans saut à un changement de baseline, alors que celui des chênes reste plat (0,33 à 0,38) : il suit surtout les années humides (2020-2021, 2024-2025) et sèches (2019, 2022), ce qui laisse penser à un signal réel. Le contrôle de dérive (plateforme, offset) ne le voit pas, par construction.

## D18 — Agrégats satellite zone × classe : anomalie, rang et classe (VALIDÉE le 2026-11-21)

*Proposée le 2026-11-20, validée le 2026-11-21 avec ses compléments (taille minimale d'un groupe, table PostGIS) ; D17 conservée telle quelle (2 dates, 75 %) : une information d'été fiable passe avant l'information de crue d'hiver. Implémentation de la V2.3 (`pipeline/indices/satellite.py`, `make satellite`) ; tables dans `data/satellite/satellite_mois.parquet`. Détail des mesures : [spike n°7, section 4.6](spikes/07_v2_chiffrage.md). Elle précise le choix Q3 (« écart à la médiane de la classe, puis rang »).*

1. **Valeur** d'une zone, d'une classe d'occupation du sol et d'un mois : médiane de l'indice (NDVI, NDMI) sur les pixels du domaine ayant au moins `dates_min_pixel` dates valides (D17) ; publiée si la part de ces pixels atteint `pixels_min_zone_pct` (D17).
2. **Pixels du domaine** : classe de l'année (celle de 2025 au-delà) moins les pixels écartés par la règle 2 (NDVI d'été de l'année sous 0,40 ; à défaut d'été de l'année, le dernier connu) et la règle 3 (écart été − hiver contraire au feuillage, une fois pour toutes sur 2018-2025). La règle 3 ne touche que les classes `persistant` et `caduc` dont `controle_foret` est vrai (la peupleraie en est exemptée comme pour la règle 2).
3. **Référence** : les valeurs publiées du même mois civil, dans la même zone et la même classe, sur 2018-2025 (figée, D10), au moins `annees_ref_min` = 6 années ; sinon pas de rang.
4. **Anomalie** : valeur − médiane de la référence.
5. **Rang** : pour une année de la référence, rang de sa valeur parmi les valeurs de la référence (Gringorten, (i − 0,44) / (n + 0,12)), sans double compte ; hors référence (2026), la valeur est ajoutée à l'échantillon, comme les indices hebdomadaires (D9).
6. **Valeur centrée réduite et classe** : Φ⁻¹ du rang, bornée à ± 3, classée par `config/classes.yaml` (classe 1 = très sec).
7. **Crue** : surface en hectares, de décembre à mars seulement (D16), avec son rang parmi les mêmes mois de 2015-2025 (au moins 5 années) ; ni valeur centrée réduite ni classe ; **pas de découpage par régime** tant que la licence de l'EPMP n'est pas obtenue (Q17).
8. **Mois en cours** : ligne marquée `provisoire` dans `detail` (D17).
9. **Taille minimale d'un groupe** : un groupe zone × classe de moins de `pixels_min_groupe` = 500 pixels (5 ha), en médiane des années, n'est jamais publié : la ligne existe, sans valeur, rang ni classe, avec le motif « groupe trop petit » dans `detail`. Il ne sert pas non plus à la référence.
10. **PostGIS** : table `idx.satellite_mois` (migration 0006), chargée par `make db-rebuild` depuis `data/satellite/satellite_mois.parquet`.
11. **Niveau géographique** : par zone de `zones.yaml`, comme le composite. Un niveau départemental seul a été examiné le 2026-11-21 puis écarté par l'utilisateur : corrélation du z entre zones de 0,5 à 0,85 selon la classe (forêts 0,5 à 0,6, cultures d'été jusqu'à 0,85), écart médian de 1,36 entre la zone la plus sèche et la plus humide, désaccord de classes (1-2 contre 6-7) dans 15 % des cas ; la part du bruit et celle des vraies différences locales ne se séparent pas. À rouvrir après usage en production.

**Limites mesurées** : avec 8 années de référence, les classes sont grossières (le plus bas des 8 ans est en classe 1, le suivant en classe 2) ; avec D17 (2 dates, 75 %), 16 % des lignes ne sont pas publiées, 49 % en décembre.

## D20 — Indice de stress de la végétation par zone : fusion des classes (VALIDÉE le 2026-11-26)

*Proposée et validée le 2026-11-26 (V2.5). Mesures : [spike n°7, section 4.7](spikes/07_v2_chiffrage.md). L'objectif de la brique satellite (D15) est aussi un indice synthétique par zone, que D18 (zone × classe) ne donne pas. Hors composite, comme le reste de la brique (D15). Écart avec la proposition : **le NDMI seul**, choisi par l'utilisateur (la proposition retenait la moyenne du NDVI et du NDMI).*

1. **Indice** : le **NDMI** seul (teneur en eau de la végétation), paramètre `satellite.indice_zone.indice`. Mesures du NDMI pondéré par la surface : corrélation de rang avec le composite 0,65, AUC face aux arrêtés 0,690 (vigilance) et 0,655 (alerte) ; la moyenne NDVI-NDMI donnait 0,67, 0,702 et 0,670, écarts dans le bruit.
2. **Fusion** : moyenne pondérée des valeurs centrées réduites (D18) des classes publiées de la zone, par la surface de la classe (taille médiane du groupe sur les années, les groupes sous `pixels_min_groupe` n'entrent pas). Jamais de valeurs brutes entre classes : on ne fusionne que des valeurs déjà standardisées par classe (§6 de la spec).
3. **Restandardisation** sur la référence de la zone, 2018-2025 figée (D10) : rang de Gringorten du mois parmi les mêmes mois de la référence, au moins `annees_ref_min` années, puis valeur centrée réduite (bornée à ± 3) et classe de `config/classes.yaml` ; 2026 hors référence, ajoutée à l'échantillon (D9).
4. **Publication** : une zone-mois est publiée si les classes présentes pèsent au moins `couverture_min_pct` = 50 % du poids de la zone (de 30 à 75 %, l'AUC ne change pas) ; sinon la ligne existe sans valeur, avec le motif « couverture insuffisante » ; le mois en cours est « provisoire » (D17).
5. **Trois indices** : `global` (toutes les classes), `foret`, `culture` (cultures et prairies). Le global est porté par les cultures (79 à 96 % de la surface classée en Vendée continentale) ; les forêts, dont le signal est lent (forêts seules : ρ 0,37, AUC 0,60 avec le NDMI), se lisent à part.
6. **Saison** : avril à octobre (`satellite.indice_zone.mois`), les autres mois n'ont pas de ligne (juin à août : 96 à 99 % des zones publiées ; décembre : 26 %, février : 32 %).
7. **Hors composite** : l'ajouter au composite demanderait un test de pondération comme D11 ; non fait.
8. **Stockage** : `data/satellite/satellite_zone.parquet` (DVC), table `idx.satellite_zone` (migration 0008) ; `satellite.version_methodo` passe à D20.

Limites mesurées : accord avec les arrêtés plus faible que le composite (AUC 0,69 contre 0,80), attendu pour une végétation qui réagit avec retard ; huit années de référence donnent des classes grossières ; Bocage vendéen publié 69 % des mois de mai à octobre (D17).

## Validation par les arrêtés sécheresse

*2026-10-10. Protocole en cours, pas encore une décision.*

**Référence.** Les arrêtés de restriction publiés par VigiEau (data.gouv.fr, Licence Ouverte 2.0), seule source qui donne, zone par zone et semaine par semaine, le jugement des services de l'État sur la ressource. En Vendée, 198 arrêtés depuis 2011, dont 173 avec le niveau de chaque zone d'alerte (depuis 2012). Source de validation seulement : elle n'entre ni dans les indices ni dans PostGIS. Calcul par `make validation`, rapport dans [`validation.md`](validation.md).

- **Rattachement** : chaque zone du projet liste ses zones d'alerte par leur nom (`zones_alerte_arretes` dans `zones.yaml`) ; les noms ont changé en 2015 et en 2023, tous sont listés. Bocage et marais breton : zones d'alerte superficielles de même nom ; marais poitevin : zones « Marais » ; Sud-Vendée : zones souterraines des nappes du Lay, de la Vendée et des Autises. Les îles n'ont pas de zone d'alerte propre.
- **Niveau d'une semaine** : celui en vigueur le dimanche (comme les indices, D9), l'arrêté le plus récent l'emportant ; une zone prend le niveau le plus sévère de ses zones d'alerte (0 aucun, 1 vigilance, 2 alerte, 3 alerte renforcée, 4 crise).
- **Mesures**, sur les semaines 18 à 44 : classement des années ; par zone, AUC (probabilité qu'une semaine sous alerte ou plus ait une valeur plus sèche qu'une semaine sans) du composite et de chaque composante ; classes du composite par niveau.
- **Limite** : un arrêté se déclenche sous un seuil fixe de débit ou de niveau, l'indice compare à la normale de la saison. Les petits bassins côtiers passent sous leur seuil presque chaque fin d'été : un désaccord y est attendu.

**Premiers résultats (indices D9, 2012-2026).** Classement des années très cohérent (corrélation de rang −0,92 entre part des semaines sous alerte et composite moyen). Accord semaine par semaine modéré : AUC 0,75 pour le composite (0,71 à 0,81 selon la zone), meilleur que chaque composante (débit 0,73, SPI 3 mois 0,72, IPS 0,69). Un tiers des semaines en crise ont pourtant un composite normal ou plus humide, surtout d'août à octobre en Logne-Boulogne, Vie-Jaunay et Côtiers vendéens. Avec D10, l'AUC est inchangée ; les semaines en crise classées 1-2 passent de 34 à 39 %.

**Stations examinées (2026-10-10), toutes conservées telles quelles.** Chaque correction a été testée en recalculant le composite : aucune ne change l'accord avec les arrêtés (AUC d'ensemble de 0,752 à 0,756). Les désaccords viennent de la nature des arrêtés (seuils fixes, levée tardive), pas de stations défectueuses.

- *Orages d'été* : le 15 août 2022 (semaine W33), 6 zones sur 12 seulement sont en classe 1 ou 2, contre 9 la semaine précédente. Les orages des 17 et 18 août font remonter le Q7 des petits cours d'eau pendant une semaine (Maine à Saint-Fulgent : 1 puis 233 l/s ; Pont Abert : 0 puis 26 l/s), alors que les arrêtés restent en crise. Comportement attendu d'un débit sur 7 jours.
- *Ex aequo au minimum* : en été (semaines 27 à 39), la référence de 3 stations compte 27 à 44 % de Q7 nuls (Ciboule, Marillet à Saint-Florent-des-Bois, Boulogne à Rocheservière), 16 à 17 % pour 2 autres (Marillet à Château-Guibert, Doulaye) ; celle du Pont Abert à Challans compte 30 % d'ex aequo sur une valeur minimale non nulle. Une valeur égale au minimum prend le rang moyen des ex aequo et ne descend pas sous −0,6 à −1,15 (552 semaines-stations, 1,3 %, toutes en été sec). **Conservé** : ce plancher reste une information, l'exclure dégrade l'accord dans les Côtiers vendéens (AUC 0,736 → 0,720).
- *Débits soutenus par des barrages* : le Lay à Mareuil (aval des barrages du Lay) et le Marillet à Mareuil (aval du barrage de Château-Guibert) sont déclarés influencés par Hub'Eau. Médiane d'août du Lay à Mareuil : 4 l/s en 1991–2000, 233 à 384 l/s depuis 2001 ; en été 2022, −0,1 à −1,1 au Lay à Mareuil et +1,0 à +1,8 au Marillet, contre −2 à −3 pour le Lay amont. **Conservés** (choix de l'utilisateur) : ils tirent l'indice de débit du Bocage-Lay vers la normale en été sec (classe 2 au lieu de 1 de W28 à W32 en 2022 ; AUC 0,796, contre 0,805 sans eux). Les 5 autres stations déclarées influencées (Autise, Vendée à Pissotte, Sèvre nantaise à Tiffauges, Auzance, Yon à Nesmy) suivent la sécheresse.
- *Piézomètre 05634X0013/SF3* (seul de la zone Sèvre nantaise) : +1,45 mi-août 2022. **Conservé** : aucun défaut visible, poids faible (IPS à 0,15) et accord inchangé sans lui (0,759 → 0,756). Origine à demander au BRGM.

### Bulletin de situation hydrologique (étape 4 du protocole)

*2026-10-14.* Bulletins mensuels régionaux de la DREAL Pays de la Loire, juin à octobre 2011, 2017, 2019 et 2022 (20 bulletins). Comparaison ponctuelle, non intégrée à `make validation` (le format des PDF change selon les années) ; valeurs extraites dans `data/validation/bsh_hydraulicites.csv` et `bsh_nappes_lectures.csv`.

**Débits (2011, 2017, 2019 ; 2022 n'a qu'une carte sans nom de station).** Le bulletin donne l'**hydraulicité** : débit moyen du mois rapporté à la moyenne de ce mois depuis l'ouverture de la station. 175 couples station-mois, 13 stations.

- *Mêmes données* : l'hydraulicité recalculée depuis Hub'Eau retrouve celle du bulletin à 0,02 près (écart médian) ; les 15 écarts nets viennent de données provisoires à la date du bulletin (septembre 2017) et du raccordement de Tiffauges (D4).
- *L'hydraulicité exagère les déficits de fin d'été* : la moyenne d'un mois d'été est tirée vers le haut par quelques années très humides. Hydraulicité médiane sur tout l'historique : 0,68 en juin, 0,61 en août, 0,42 en septembre, 0,28 en octobre ; un « déficit de plus de 50 % » touche 58 % des septembres et 64 % des octobres. Les 27 cas « déficit > 50 % » du bulletin que notre indice classe normaux sont des mois de rang médian 0,44 parmi les années de la station : des mois ordinaires.
- *À méthode comparable, accord bon* : corrélation de rang entre hydraulicité et notre indice de débit du mois 0,58 ; entre le rang de l'hydraulicité parmi les années de la station et notre indice, **0,83**. Le reste de l'écart vient du calcul (moyenne du mois contre Q7 hebdomadaire, période depuis l'ouverture contre 1991–2020).

**Nappes (2011, 2017, 2019, 2022).** Le bulletin reprend les courbes du réseau du Département (vendee.fr) : niveau de l'année, moyenne et enveloppe depuis 1985–1994 jusqu'à l'année précédente. Lecture à l'œil du niveau de fin septembre (sous la moyenne, proche, au-dessus) pour 10 forages présents dans Hub'Eau, 32 lectures.

- *Lecture fiable* : elle concorde avec le rang du niveau de septembre parmi toutes les années antérieures (corrélation de rang 0,77).
- *Même ordre que notre IPS* : corrélation de rang 0,73 entre la lecture et l'IPS D13 de septembre. Les 9 lectures « sous la moyenne » sont toutes en classe 1-2 chez nous (IPS moyen −1,32). En 2011, le texte du bulletin (« niveaux dans l'ensemble inférieurs aux valeurs moyennes ») rejoint nos IPS (Luçon −1,22, Le Langon −1,38).
- *Décalage voulu au Sud-Vendée et dans le marais poitevin* : quand le bulletin lit un niveau « proche de la moyenne », notre IPS y vaut en moyenne −0,55 (13 cas), contre +0,24 ailleurs. C'est l'effet de D12 : les courbes du Département comparent à toutes les années depuis 1985, étés pompés des années 1990 compris ; notre IPS compare au régime actuel (2011–2025). Le bulletin et notre ancien IPS (D11) se rejoignent ; l'écart est à expliquer aux acteurs.

**Bilan.** Le bulletin confirme nos données et l'ordre de nos classes, pour les débits comme pour les nappes. Ses deux différences de lecture sont expliquées : l'hydraulicité, rapport à la moyenne, alarme à tort en fin d'été ; les courbes de nappes du Sud-Vendée comparent à une période qui inclut les pompages d'avant 2011.

## Qualité des relevés des retenues (analyse du 2026-10-23)

*Analyse seule, sans décision : aucun traitement n'est appliqué. Source : 13 retenues, 5 265 relevés hebdomadaires du 2019-01-06 au 2026-10-11 (`data/raw/retenues/`), pluie SIM (`data/raw/meteo/`).*

- **Complétude.** Moulin-Papon commence le 2019-03-31 (12 semaines de moins), Mervent n'a pas de relevé le 2020-10-11. Les 13 retenues n'ont aucun relevé le dimanche 2024-06-23 ni le dimanche 2025-02-23 : leurs relevés sont datés du vendredi 2024-06-21 (semaine 25, sans conséquence) et du mardi 2025-02-25. Ce mardi tombe en semaine ISO 09, avec le relevé du dimanche 2025-03-02 : **la semaine 2025-W08 est vide et la W09 compte deux relevés** par retenue (le total de la W09 en fait la moyenne, `n_retenues` y vaut 26).
- **Valeurs.** Volumes arrondis aux 10 000 m³ (99,9 %), soit 0,2 à 0,7 point de capacité. 211 relevés dépassent la capacité déclarée : Vouraie (195, jusqu'à 102,7 %, plein à 5 470 000 m³ pour 5 400 000 déclarés) et Jaunay (16, 100,8 %). À l'inverse, Albert et Pierre-Brune ne dépassent jamais 93 %. 10,7 % des relevés répètent la semaine précédente : ce sont des plateaux de retenue pleine (Vouraie 44 %, jusqu'à 36 semaines de suite ; Angle-Guignard 19 %), pas des relevés bloqués.
- **Variations.** Variation hebdomadaire médiane de 2,0 points de capacité ; 376 semaines sur 5 239 (7,2 %) varient de plus de 10 points, dont 87 sont annulées la semaine suivante ; 42 variations atteignent 30 points. Au moins 3 sauts sur 4 tombent de novembre à avril, pour chaque retenue. Albert et Pierre-Brune en comptent le plus (67 chacune).
- **Valeurs isolées aberrantes.** 17 relevés s'écartent de plus de 20 points de leurs deux voisins, qui s'accordent à 10 points près : Albert 7, Pierre-Brune 4, Mervent 3, Moulin-Papon, Rochereau et Jaunay 1. Plusieurs tombent à la même date sur plusieurs retenues (2019-11-03, 2020-02-02, 2023-01-15, 2025-01-12) et **13 sur 17 (76 %) tombent une semaine de pluie supérieure au 90ᵉ centile (41 mm, moyenne du département) contre 10 % attendus** : les anomalies suivent les épisodes pluvieux d'hiver. La cause (lecture pendant une crue, manœuvre d'ouvrage, transfert) reste à confirmer par le producteur. Le cas le plus net est Jaunay le vendredi 2024-06-21 : 3 690 000 m³, puis 690 000 (-81 points), puis 3 640 000 : une erreur de saisie.
- **Effet sur le total.** Remplacer ces 17 valeurs par la moyenne de leurs voisines change 9 semaines du total hebdomadaire, de 10,3 points au plus, en novembre-mars sauf la semaine 2024-W25. Cela touche l'enveloppe (minimum et maximum des mêmes semaines des années précédentes) de ces semaines-là, pas la médiane. **Le constat de sécheresse de 2026 est robuste** : semaine 41, 32,9 % brut et 33,6 % avec une médiane glissante sur 3 semaines, contre un minimum des 7 années précédentes de 35,6 % et 35,4 % (2022). 2026 est la plus basse des 8 années aux semaines 38 à 41.
- **Pistes** (l'utilisateur a retenu la 2 sous une forme restreinte, voir D14) : (1) ne rien changer et documenter ; (2) corriger les relevés dont la date tombe dans la mauvaise semaine (le mardi 2025-02-25 repasse à la W08 ; seuls les cas détectés, pas tout relevé hors dimanche) ; (3) écarter les valeurs isolées aberrantes de l'enveloppe et du total, par une règle automatique, en gardant les valeurs brutes.

## Règles issues des données

- **Piézométrie : seul `niveau_nappe_eau` est ingéré comme mesure.** Dans Hub'Eau, `profondeur_nappe` est une copie du niveau NGF pour 50 stations sur 53. La colonne `obs.piezo_jour.profondeur` est calculée par `altitude_station − niveau_nappe_eau` quand l'altitude est connue (différente de `-999`), sinon laissée vide.

### Ingestion des observations (`data/raw/`)

| Table | Source | Contenu des colonnes |
|---|---|---|
| `obs.piezo_jour` | Hub'Eau `chroniques` | `niveau_ngf` = `niveau_nappe_eau` ; `profondeur` = altitude du repère − niveau ; `qualification` = `statut` (donnée brute, contrôlée niveau 1 ou 2, interprétée) |
| `obs.debit_jour` | Hub'Eau `obs_elab`, grandeur `QmnJ` | `qmj_ls` en l/s ; `qualification` = `libelle_statut` (donnée validée, pré-validée, brute) ; les stations successives d'un même site restent distinctes, leur raccordement (D4) intervient au calcul des indices |
| `obs.onde` | Hub'Eau `observations` et `campagnes` | `modalite` = `code_ecoulement` (1 visible, 1a acceptable, 1f faible, 2 non visible, 3 assec) ; `type_campagne` = usuelle ou complémentaire |
| `obs.meteo_jour` | SIM quotidienne, un fichier par année plus les 60 derniers jours | `precip_mm` = `PRELIQ` + `PRENEI` ; `etp_mm` = `ETP` ; `swi` = `SWI` en fraction ; historique à partir de l'année précédant la période de référence (1990) |
| `obs.retenue_semaine` | voir D6 | volume et capacité en m³ |

- Historique complet pour Hub'Eau ; en suivi hebdomadaire, réingestion des `fenetre_reingestion_jours` derniers jours. Exception pour les piézomètres, publiés par lots (D1) : une station dont la dernière mesure en stock est plus ancienne est relue depuis cette mesure (au 2026-10-01, 8 piézomètres suivis sur 39 n'avaient aucune mesure depuis plus de 90 jours). Une valeur corrigée à la source remplace l'ancienne, une valeur inchangée garde sa date d'ingestion.
- Une station ou une source en échec est consignée dans le rapport d'exécution sans bloquer les autres (SPEC §7.2).

## Points ouverts

- Lay à Mareuil et Marillet à Mareuil, débits soutenus par des barrages, conservés dans le composite (section « Validation par les arrêtés sécheresse »). Origine du saut de 05634X0013/SF3 en 2020 à établir (D13).
