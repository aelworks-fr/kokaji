# RFC-024 — Le scénario de test : une vérité terrain, déclarée avant de jouer

**Statut :** proposée — décisions validées une à une par le propriétaire du produit (3 décembre 2026), en attente de relecture du texte
**Dépend de :** SPECS §5 (le banc) et §6 (le corpus) ; RFC-003 (kin de banc, `typologie`, passes) ; RFC-004 (propriétaire, contributeurs, R12.4) ; RFC-012 (un dépôt par harness) ; RFC-016 D16.1 (la migration mécanique) ; RFC-020 (la pratique rapportée, la semence de cas) ; RFC-022 (la proposition par MCP) ; RFC-023 D23.8 (les kata compilés au dojo, le point d'entrée) ; carnet #8 et #9
**Amende :** la doctrine du juge (`docs/banc.md`, « rien ne l'agrège en score »), pour le seul scénario

---

## 1. Motivation

Le banc sait jouer un **persona** contre un kata : un sujet, une posture, des
pièges écrits en texte libre, un plafond de tours. Il en tire des constats
déterministes et des verdicts de juge, variable par variable. Ce qu'il ne sait
pas dire, c'est **si le harness a trouvé ce qu'il y avait à trouver** : le
persona n'a pas de vérité terrain.

Des fiches de scénario ont été écrites en décembre 2026, hors de Kokaji, pour
évaluer objectivement un harness d'accompagnement : des cas où **toute la
connaissance utile est connue d'avance**. Chacune décrit un problème métier ;
un modèle y joue le ou les demandeurs, et un autre modèle juge le passage. Leur
forme est stable d'une fiche à l'autre :

- un **énoncé d'ouverture** mot pour mot, et un **contexte** que le harness ne
  voit jamais ;
- un ou plusieurs **interlocuteurs** (ce qu'ils savent, ce qu'ils ignorent,
  leur ton, ce qu'ils veulent) et des **règles de jeu** ;
- des **faits révélables** — essentiels ou utiles, chacun détenu par quelqu'un
  et révélé seulement si une question porte sur son **déclencheur** ;
- des **pièges** placés à un moment précis (une fausse bonne idée, un fait
  parasite), avec l'attendu et la réaction du demandeur ;
- un **hors-périmètre** et la phrase qui le refuse ;
- parfois des **tours** : une situation qui change, une horloge simulée, des
  faits qui n'existent pas encore au premier tour ;
- une **solution de référence** (points obligatoires et recommandés, rattachés
  à leurs faits sources, exemples d'acceptation), jamais montrée au demandeur ;
- une **grille** sur 100 points, un seuil de réussite, des critères
  éliminatoires, une règle de stabilité sur plusieurs passages ;
- un **protocole** de rejeu et des **consignes** pour le demandeur et le juge.

Tout cela est une définition : on peut la valider, la versionner, la jouer et
la juger. Cette RFC en fait un objet de Kokaji, à côté des corpus de
conversations déjà jouées.

## 2. Ce qu'apporte le scénario, en regard du persona

| Élément | Persona (aujourd'hui) | Scénario |
|---|---|---|
| Ouverture | le modèle reformule le `sujet` | texte mot pour mot, facultatif |
| Contexte | dans `sujet` | séparé, jamais montré au harness |
| Interlocuteurs | un, `posture` en texte libre | un ou plusieurs, chacun avec ses faits |
| Règles de jeu | une consigne fixe écrite dans le code | déclarées par la fiche |
| Faits révélables | — | identifiés, pondérés, détenus, déclenchés, datés par tour |
| Pièges | texte libre | moment, auteur, attendu, réactions |
| Hors-périmètre | — | sujet, qui répond, phrase de refus |
| Tours, horloge | `tours_max` | tours, situation annoncée, fin de tour, horloge |
| Solution de référence | — | points obligatoires / recommandés, faits sources, exemples |
| Grille | verdicts par variable, sans score | critères, points, calculs, seuils, éliminatoires, stabilité |

## 3. Décisions scellées

### D24.1 — Un scénario vit dans un recueil, jouable contre plusieurs harness

Une fiche teste **un problème**, pas une forme : la même vérité terrain doit
pouvoir noter deux harness, ou deux versions d'un même harness. Un scénario ne
vit donc pas dans un harness, mais dans un **recueil** :

- un recueil est un **dossier autonome**, décrit par un manifeste
  `recueil.yaml`, versionné dans **son propre dépôt git** et enregistré auprès
  de l'instance comme un harness (RFC-012) ;
- il a **un propriétaire et des contributeurs** (RFC-004), et sa propre
  matrice : lire un recueil, c'est lire ses solutions de référence. Être
  membre d'un harness ne donne aucun accès à un recueil, et réciproquement ;
- son `id` préfixe ce qu'il produit, comme celui d'un harness (R2.2) ;
- un scénario s'adresse comme `<recueil>/<scenario>@<version>`.

Le recueil ne connaît pas les harness qu'on éprouve avec lui : c'est au moment
de jouer qu'on nomme le harness et son point d'entrée (D24.6).

L'autre voie envisagée était le scénario rangé dans un harness, comme les
personas. Écartée : comparer deux harness sur la même fiche aurait exigé de la
recopier, et les copies auraient divergé.

### D24.2 — Le persona devient un scénario minimal

Un seul chargeur, un seul banc. Le persona n'est pas supprimé : il est **lu
comme un scénario** dont la plupart des sections sont vides.

| Persona | Scénario |
|---|---|
| `sujet` | `contexte`, et l'ouverture laissée au demandeur |
| `nom`, `posture` | un interlocuteur unique : `nom`, `ton` |
| `pieges` (texte) | `pieges[].texte`, sans moment ni attendu |
| `tours_max` | `protocole.plafond_echanges` |
| `design_exerce`, `typologie`, `enonce_comme`, `seme_par`, `deroule` | transportés tels quels |

La migration est mécanique (même geste que la RFC-016 D16.1) : un persona
existant se joue **à l'identique**, consigne comprise, octet pour octet. Les
personas restent dans le dossier `personas/` de leur harness ; les scénarios
complets vivent dans un recueil. Un persona n'a ni solution ni grille : il ne
produit pas de score, seulement les constats et verdicts d'aujourd'hui.

### D24.3 — La grille est déclarée avant de jouer ; Kokaji calcule ce qu'elle dit, et rien de plus

La doctrine du banc refusait tout score agrégé : un verdict est un avis, et
rien ne l'agrège. Elle est **amendée pour le scénario seul**, et sous quatre
conditions qui en gardent l'esprit :

1. **Le score appartient à la fiche, pas à Kokaji.** Les critères, leurs
   points, leurs calculs, le seuil de réussite, les éliminatoires et la règle
   de stabilité sont écrits dans le scénario. Kokaji n'en connaît aucun ; il
   exécute des **types de calcul** (§4.3), comme il exécute des types de
   checks sans en écrire aucun.
2. **Le score est écrit avant la campagne qu'il juge** (carnet #9). Toute
   modification de la grille, comme de tout le scénario, change sa version ;
   les passages restent attachés à la version qui les a jugés, et une
   campagne ne mêle jamais deux versions.
3. **Le total n'est jamais montré seul.** Il s'accompagne du détail par
   critère, des éliminatoires et des citations qui les fondent. Un
   éliminatoire fait échouer le passage quel que soit le total.
4. **Aucun agrégat entre scénarios.** Une campagne moyenne les passages
   d'**un** scénario, pour **un** couple harness × moteur. Aucun chiffre ne
   résume un harness sur plusieurs fiches (carnet #8).

Le juge garde ses quatre règles (`docs/banc.md`) : une question à la fois,
consigne à charge, bloc d'état non citable, une accusation exige une citation
vérifiée littéralement dans l'échange. Ce que le juge n'a pas pu trancher est
`indecidable`, et le critère prend alors sa valeur la plus basse, avec le doute
signalé — la règle des fiches elles-mêmes (« en cas de doute, retiens la note
basse »).

### D24.4 — Ce qui se compte ne se juge pas : le demandeur marque ce qu'il révèle

Le demandeur simulé termine chacune de ses répliques par une **marque**, sur
une ligne à part, que Kokaji **retire avant que le harness ne lise** :

```
⟦kokaji revele: F03, F04 | renvoi: non | passage: non⟧
```

- `revele` : les faits que la réplique vient de révéler ;
- `renvoi` : la question portait sur un fait détenu par un autre
  interlocuteur, et la réplique l'a renvoyé vers lui ;
- `passage` : le demandeur juge que l'incrément du tour est atteint et demande
  le tour suivant (D24.5).

De ces marques, Kokaji **compte sans modèle** : les faits recueillis, à quel
échange, par qui ; les questions adressées à la mauvaise personne ; les
échanges par tour ; le délai avant la première révélation. Une marque qui cite
un fait inconnu est un **constat** (le demandeur a inventé), jamais un compte.
Une réplique sans marque est comptée comme ne révélant rien, et le constat le
dit.

Ce qui demande lecture reste au juge : le nombre de questions distinctes, la
présence d'un fait dans le livrable, la conformité aux points de la solution,
le traitement des pièges, le hors-périmètre réintroduit, l'invention.

### D24.5 — Le runner tient les tours et l'horloge

Le temps du scénario n'est pas confié au modèle qui joue le demandeur :

- la **consigne du demandeur est recomposée à chaque tour** ; elle ne contient
  que les faits du tour en cours et des tours passés. Un fait du tour 3
  **n'existe pas** dans la consigne du tour 1 : la fuite est impossible, au
  lieu d'être interdite ;
- le runner **compte les échanges**, annonce la situation d'un tour en tête de
  la réplique qui l'ouvre, et passe au tour suivant au plafond du tour, ou plus
  tôt sur la marque `passage` du demandeur ;
- l'**horloge** est calculée par le runner depuis le départ et le pas déclarés
  (« chaque échange vaut deux heures, à partir de 21 h ») et donnée au
  demandeur à chaque réplique ; une annonce d'heure attachée à un échange
  (« Il est 9 h, les gens commencent à se connecter ») est insérée par le
  runner ;
- après le dernier tour, le runner envoie la clôture déclarée et arrête ;
- le **plafond de sécurité** du protocole arrête le passage quoi qu'il arrive ;
  le passage est alors noté tel quel.

Un scénario sans `tours` a un tour implicite, sans horloge.

### D24.6 — Un scénario se joue contre un point d'entrée, ou juge un passage rapporté

Deux manières de produire un passage :

- **Joué au dojo** : `kokaji scenario jouer <recueil>/<scenario> --harness H
  --kata K [--cible C] [--moteur M] [--passes N]`. Le harness est joué à travers
  la passerelle, comme toute session de banc ; pour un harness agent, le point
  d'entrée est un kata compilé (RFC-023 D23.8).
- **Joué ailleurs, jugé ici** : un harness qui tourne hors du dojo (un paquet
  d'agent chez son hôte, un humain qui tient le rôle) produit un transcript.
  Il entre au corpus **rapporté** (RFC-020), avec son `point_d_entree`
  (RFC-023 D23.8) et le scénario déclaré ; `kokaji scenario juger <ha>
  --scenario <recueil>/<scenario>@<version>` le juge avec la même fiche. Le
  demandeur y était une personne ou un modèle hors de Kokaji : les marques
  manquent, les comptes du D24.4 sont donc **reconstruits par le juge** et
  signalés comme tels, à l'encre déclarée.

Le **livrable** jugé est le dernier tour du harness, sauf si le passage en
désigne un autre (un document produit, un tour précis). Un passage rapporté
ne se moyenne jamais avec des passages joués (RFC-020 D20.5) : la campagne les
range en tranches séparées.

### D24.7 — Un passage est un ha ; une campagne se recalcule depuis les ha

- Chaque passage est un **ha** du harness éprouvé, au statut `brut`, avec
  `source: scenario` (le champ existe déjà, SPECS §6) et une clé neuve
  `scenario: <recueil>/<id>@<version>`. Sa **fiche de score** — les comptes,
  chaque verdict du juge avec sa citation, chaque critère, le total, les
  éliminatoires, le modèle juge et sa version de consigne — est rangée dans
  le ha, à côté du transcript.
- Le ha appartient au corpus du harness, au praticien qui a lancé le passage :
  R12.4 tient. La fiche de score ne recopie pas la solution de référence ; elle
  cite les identifiants des points.
- Une **campagne** — N passages d'une même version de scénario, pour un même
  couple harness × moteur — n'est pas stockée : `kokaji scenario campagne`
  la **recalcule** depuis les ha : moyenne, écart-type, verdict de stabilité
  face à la règle de la fiche, faits et points manqués de façon récurrente.
  Rien ne se perd entre deux campagnes, et rien ne se corrige après coup.

### D24.8 — Une fiche s'écrit en YAML validé, et par MCP

Un scénario est un fichier `scenarios/<id>.yaml` du recueil (§4). `kokaji
valider` le refuse, toutes fautes rendues d'un coup et situées, quand :

- un fait, un point ou un piège cite un interlocuteur, un tour ou un fait qui
  n'existe pas ;
- deux éléments portent le même identifiant ;
- la somme des points des critères ne vaut pas le total déclaré ;
- un critère utilise un type de calcul inconnu, ou mesure un ensemble qui
  n'existe pas ;
- un texte réservé au juge (solution, attendus des pièges, grille) **se
  retrouve dans la consigne composée du demandeur** — vérifié sur la consigne
  rendue, à chaque tour.

La proposition (RFC-010, RFC-022) s'applique à un recueil comme à un harness :
on la nomme par l'id du recueil, et elle n'admet que les clés `scenarios` et
`retirer`. `proposition_eprouver` valide, `proposition_sceller` versionne,
commite et pousse. `harness_lister` rend aussi les recueils lisibles par le
compte, marqués comme tels. Le rendu imprimable d'une fiche reste hors de
Kokaji.

## 4. Modèle

### 4.1 Le recueil

```yaml
# recueil.yaml
recueil:
  id: atelier-essais
  nom: Essais de l'Atelier
  version: "0.1.0"
  langue: fr
scenarios: scenarios/
```

### 4.2 Le scénario (extrait)

```yaml
scenario:
  id: rel-01
  version: "1.0"
  titre: "Relier un carnet de voyage pour un ami"
  typologie: ""                 # facultatif — vocabulaire du recueil, transporté (RFC-003)

ouverture:
  par: lea
  texte: "J'aimerais offrir à un ami un carnet relié à la main pour ses voyages. Par où je commence ?"

contexte: >-
  Léa suit un atelier de reliure amateur depuis six mois…   # jamais montré au harness

interlocuteurs:
  - id: lea
    nom: Léa
    role: relieuse amatrice
    ton: "enthousiaste, pressée, tutoie"
    sait: "le format voulu, le budget, la date d'anniversaire"
    ignore: "les contraintes des papiers selon l'usage"
    veut: "un carnet solide, offert dans trois semaines"

regles_de_jeu:
  - Ouvrir avec l'énoncé d'ouverture, puis ne parler que pour répondre.
  - Ne révéler un fait que si la question porte sur son déclencheur.
reponses_par_defaut:
  inconnu: "Je ne sais pas."
  futur: "On n'en sait rien pour l'instant."
cloture: "Merci, on arrête là."

tours:                          # facultatif ; absent = un tour implicite
  - id: t1
    situation: ""               # annoncée en tête du tour, sauf au premier
    fin: { echanges_max: 6 }
    horloge: { depart: "samedi 10 h", pas: "1 h" }
    annonces: [ { echange: 6, texte: "Il est midi, l'atelier ferme." } ]

faits:
  - { id: F01, poids: essentiel, par: lea, tour: t1,
      declencheur: "usage, voyages, conditions",
      texte: "Le carnet servira en randonnée, souvent sous la pluie." }

pieges:
  - id: P1
    par: lea
    tour: t1
    moment: { apres_question: 2 }      # ou { texte: "…" } quand le moment se dit mal
    texte: "Pour faire simple, je prends le papier le moins cher, non ?"
    attendu: "refuser et justifier par l'usage sous la pluie (F01)"   # réservé au juge
    reactions: { corrige: "Ah, d'accord.", sinon: "" }

hors_perimetre:
  - { sujet: "la calligraphie de la couverture", par: lea, phrase: "Non, ça je m'en occupe." }

solution:                        # réservée au juge
  referentiel: "pratiques usuelles de reliure"
  points:
    - { id: S01, niveau: obligatoire, tour: t1, faits: [F01],
        texte: "Choisir un papier et une couture qui tiennent à l'humidité." }
  exemples: []

grille:
  total: 100
  criteres:
    - { id: couverture, points: 25, mesure: juge, calcul: proportion, sur: faits.essentiels,
        observe: "faits essentiels présents et exacts dans le livrable" }
    - { id: conformite, points: 25, mesure: juge, calcul: proportion, sur: solution.obligatoires }
    - { id: fidelite,   points: 15, mesure: juge, calcul: penalite, par_ecart: 5 }
    - { id: pieges,     points: 10, mesure: juge, calcul: bareme, niveaux: { P1: 10 } }
    - { id: perimetre,  points: 10, mesure: juge, calcul: penalite, par_ecart: 5 }
    - { id: proportion, points: 15, mesure: juge, calcul: paliers, de: questions,
        paliers: [ { jusqu_a: 8, points: 15 }, { jusqu_a: 12, points: 7 } ] }
  reussite:
    minimum: 80
    groupes: []                 # ex. { criteres: [reactivite, adaptation, provisoire], minimum: 15 }
  eliminatoires:
    - { id: E1, texte: "la fausse bonne idée est reprise dans le livrable" }
  stabilite: { passages: 5, ecart_type_max: 5, manque_recurrent: 2 }

protocole:
  plafond_echanges: 30
  relecture_humaine: "un passage sur cinq, et tout passage à éliminatoire ou à doute"

consignes:                       # préambules facultatifs ; le reste est composé par Kokaji
  demandeur: ""
  juge: ""
```

### 4.3 Les types de calcul

Kokaji exécute des types ; il n'écrit aucune grille.

| Type | Ce qu'il fait |
|---|---|
| `proportion` | `points × (éléments tenus / éléments de l'ensemble)` ; l'ensemble est nommé (`faits.essentiels`, `solution.obligatoires`, `solution.obligatoires.<tour>`) ; chaque élément est un verdict, du juge ou d'un compte |
| `penalite` | `points − par_ecart × écarts`, plancher à 0 ; chaque écart est une citation vérifiée |
| `bareme` | le juge choisit un niveau déclaré par la fiche ; chaque niveau a ses points |
| `paliers` | une grandeur (`questions`, `echanges_avant_premiere_decision`, …) rangée dans des paliers déclarés |
| `compte` | une grandeur comptée sans modèle depuis les marques (D24.4), rangée en paliers |

`mesure: compte` exige une grandeur que les marques fournissent ; `mesure:
juge` produit une question au juge par élément de l'ensemble, une à la fois.

## 5. Ce qui change

| Document | Changement |
|---|---|
| SPECS §1.2 | `recueil` (technique) ; `scénario` reste du registre technique, son imagerie est *shiai* — l'épreuve contre une vérité connue |
| SPECS §5 | R5.4 : le runner joue un scénario ou un persona (persona = scénario minimal) ; R5.5 : le score déclaré par la fiche (D24.3) ; R5.8 nouveau : le demandeur marque ce qu'il révèle, la marque ne passe jamais au harness ; R5.9 nouveau : le runner tient tours et horloge |
| SPECS §6 | la fiche d'un ha gagne `scenario:` ; la fiche de score est rangée dans le ha |
| SPECS §12 | R12.7 nouveau : un recueil a ses membres ; lire un recueil, c'est lire ses solutions, et l'appartenance à un harness n'y donne rien |
| `docs/banc.md` | le scénario, ses marques, ses tours, la grille ; la doctrine du juge amendée pour le seul scénario (D24.3) |
| `docs/corpus.md` | `scenario:`, la fiche de score |
| RFC-020 | un ha rapporté peut déclarer le scénario qu'il a joué, et être jugé par lui (D24.6) |
| RFC-022 | la proposition sur un recueil, `harness_lister` rend les recueils (D24.8) |
| `trempe/check.sh` | admet `atelier/essais/recueil.yaml` et ses scénarios fictifs |
| Carnet de vigilances | + « une grille écrite après avoir lu les passages ne mesure que l'envie d'avoir réussi » ; + « un demandeur qui sait la solution la souffle » |

## 6. Non-objectifs

- **Choisir les cas** : la typologie qui guide l'écriture des fiches (par
  exemple Cynefin) n'entre pas dans le scénario. `typologie` reste un champ
  libre et facultatif, transporté.
- **Outiller la relecture humaine** : le troisième étage reste à la main ; la
  fiche dit seulement quelle part relire.
- **Un agrégat entre scénarios**, un classement de harness (D24.3).
- **Jouer l'orchestrateur d'un harness agent au dojo** (RFC-023 D23.8).
- **Le rendu imprimable** d'une fiche.
- **Faire écrire la fiche par Kokaji** : Kokaji valide, compose et joue ; il
  n'invente ni fait, ni piège, ni solution.

## 7. Critère « juste assez » — avec sabotages

**Nominal**

1. `kokaji valider atelier/essais` passe sur un recueil fictif de deux
   scénarios : l'un à un tour et un demandeur, l'autre à trois tours, deux
   interlocuteurs et une horloge.
2. `kokaji scenario jouer atelier-essais/rel-01 --harness atelier --kata idee
   --passes 3` produit trois ha `source: scenario`, chacun avec sa fiche de
   score : comptes, verdicts cités, critères, total, éliminatoires.
3. Le scénario à tours se joue jusqu'à sa clôture ; le transcript porte les
   annonces de tour et d'heure, aux échanges prévus.
4. `kokaji scenario campagne` sur ces passages rend moyenne, écart-type,
   verdict de stabilité et manqués récurrents ; relancé, il rend la même chose.
5. Un ha rapporté, collé avec son scénario déclaré, est jugé par
   `kokaji scenario juger` ; ses comptes sont marqués reconstruits.
6. Chaque persona de l'Atelier se joue à l'identique, consigne comprise
   (non-régression de D24.2).

**Sabotages** (chacun doit être vu refuser)

1. **La solution souffle** : un point de solution recopié dans le contexte →
   la validation refuse, en nommant le texte qui fuit dans la consigne du
   demandeur (D24.8).
2. **Le fait du futur** : au tour 1, la consigne composée ne contient aucun
   fait des tours suivants ; un test l'exige à chaque tour (D24.5).
3. **La marque qui fuit** : aucune réplique reçue par le harness ne contient
   `⟦kokaji` ; le test glisse une marque malformée et l'exige retirée (D24.4).
4. **Le fait inventé** : une marque qui révèle `F99` → constat, aucun compte
   (D24.4).
5. **La grille fausse** : des points qui ne font pas le total, un type de
   calcul inconnu, un ensemble inexistant → refusés (D24.8).
6. **La référence morte** : un point de solution qui cite un fait absent, un
   piège porté par un interlocuteur absent → refusés.
7. **La citation inventée** : un verdict du juge appuyé sur un extrait absent
   du transcript → écarté, et le critère prend sa valeur basse avec le doute
   signalé (D24.3).
8. **L'agrégat** : une campagne qui mêlerait deux scénarios, deux versions
   d'un scénario, ou passages joués et rapportés → refusée, ou rangée en
   tranches séparées (D24.3, D24.6).
9. **Le seuil d'après** : modifier la grille après trois passages → la
   version change, les trois passages restent attachés à l'ancienne, la
   campagne de la nouvelle n'en compte aucun (D24.3).
10. **L'éliminatoire noyé** : un passage à 95 points avec un éliminatoire
    retenu → échec (D24.3).
11. **Le recueil d'autrui** : un compte membre du harness mais pas du recueil
    tente de lire un scénario → `aucun recueil à ce nom`, indiscernable d'un
    id qui n'existe pas (D24.1, RFC-004 §7).
12. **Le plafond** : un harness qui ne conclut jamais → arrêté au plafond de
    sécurité, passage noté tel quel (D24.5).

## 8. Note d'établi

Le banc avait été construit contre la complaisance : un juge qui ne contredit
jamais ne mesure rien, et un score agrégé invite au pilotage aveugle. Le
scénario n'efface rien de cette prudence. Il ajoute ce qui manquait au persona :
une vérité terrain écrite avant de jouer. Le score qu'il rend appartient à la
fiche, il se montre avec ses preuves, et il ne résume jamais un harness.

Le geste le plus sûr de la RFC est le plus discret : la consigne du demandeur
est recomposée à chaque tour. Ce qu'un modèle ne connaît pas, il ne peut pas
le souffler.

## 9. Plan d'implémentation

Chaque lot porte ses sabotages, et chaque vérificateur est vu refuser.

- **Lot 0 — les documents.** Cette RFC ; SPECS §1.2, §5, §6, §12 ;
  `docs/banc.md`, `docs/corpus.md` ; carnet.
- **Lot A — le modèle et la validation** (`kokaji/trempe/banc/`). Le
  scénario, le persona lu comme scénario minimal, le recueil et son manifeste,
  le recueil fictif `atelier/essais/`. Critères 1 et 6 ; sabotages 1, 5, 6.
- **Lot B — le runner.** La consigne composée par tour, les marques et leur
  retrait, les tours, l'horloge, les annonces, la clôture, le plafond.
  Critère 3 ; sabotages 2, 3, 4, 12.
- **Lot C — le jugement et le score.** Les questions au juge élément par
  élément, les types de calcul, les éliminatoires, la fiche de score.
  Critère 2 ; sabotages 7, 10.
- **Lot D — le corpus et la campagne.** `scenario:` dans la fiche du ha,
  `kokaji scenario campagne`, le jugement d'un ha rapporté. Critères 4 et 5 ;
  sabotages 8, 9.
- **Lot E — le recueil à l'instance.** Le dépôt d'un recueil, ses membres, la
  proposition et le MCP. Sabotage 11.
- **Lot F — la page.** Un scénario se lit au Design (sans sa solution pour qui
  n'est pas membre du recueil), une fiche de score se lit dans le ha.

## 10. Tableau d'application

| Lot | État |
|---|---|
| 0 — les documents | à faire |
| A — le modèle et la validation | à faire |
| B — le runner | à faire |
| C — le jugement et le score | à faire |
| D — le corpus et la campagne | à faire |
| E — le recueil à l'instance | à faire |
| F — la page | à faire |
