# RFC-023 — Le harness agent : un orchestrateur, des skills, des outils

**Statut :** scellée (décisions validées une à une par le propriétaire du produit, texte relu le 3 décembre 2026) — **appliquée** (§10, 3 décembre 2026)
**Dépend de :** HDS v0.2 (SPECS §2) ; RFC-002 (le contrat f♯) ; RFC-010 (gabarit, densho, coupe visible) ; RFC-011 (importer un texte, la provenance) ; RFC-016 (le kata d'action, la capacité jamais un produit) ; RFC-018 (l'agent qui raisonne, non construite) ; RFC-020 (la pratique rapportée) ; RFC-022 (la proposition par MCP)
**Prépare :** RFC-024 (le scénario de test), qui jouera aussi des harness de cette forme

---

## 1. Motivation

Jusqu'ici, un harness est une suite de kata, et chaque kata devient **un**
prompt système servi seul, comme un modèle virtuel `<harness>/<kata>`. La
conversation est rattachée à un kata ; passer au suivant, c'est changer de
modèle.

Une autre forme s'est imposée dans la pratique : un **agent** qui tient la
méthode entière. Un orchestrateur reprend l'état, choisit l'étape qui convient,
l'ouvre, vérifie le relais vers la suivante. Le savoir-faire n'est plus écrit
une fois par étape : il est découpé en **skills** — des fragments atomiques
(une posture, une opération sur l'état de connaissance, une connaissance) que
plusieurs étapes mobilisent. Chaque étape n'est plus qu'une configuration :
des paramètres, un contrat, la liste de ses skills et le texte propre à son
livrable. L'agent tourne chez la personne, dans l'hôte d'agent qu'elle utilise,
avec les outils de cet hôte et une couche déterministe (des hooks) qui tient un
journal.

Un premier paquet de cette forme a été construit à la main en décembre 2026 :
un orchestrateur, soixante-dix-neuf skills répartis en quatre familles, neuf
configurations, un fichier compilé par configuration, des hooks de
traçabilité. Le compilé y était assemblé par un script maison — c'est-à-dire
**une forge** écrite à côté de Kokaji, sans trempe, sans estampille, sans
contrat vérifié.

Kokaji porte déjà la moitié de cette forme. Une configuration **est** un kata :
son contrat amont / exige / fournit / aval, c'est `amont` / `herite` /
`produit` (RFC-002). Le compilé **est** une coupe. Ce qui manque :

- le **skill**, objet partagé entre kata, que rien dans le HDS ne décrit ;
- l'**orchestrateur**, qui choisit l'étape — là où la chaîne de Kokaji route
  par conditions déclaratives et jamais par le modèle (R2.8) ;
- la **livraison** en paquet pour un hôte d'agent, là où une cible ne sait
  produire qu'un `dossier` ou un `zip` de coupes ;
- les **fichiers de l'hôte** (hooks, scripts, manifeste de paquet), qui sont
  du code.

Cette RFC ouvre cette forme. Elle ne crée pas un second standard : un harness
agent reste un harness, ses kata restent des kata, ses contrats sont lintés
comme avant.

## 2. La correspondance

| Dans un paquet d'agent | Dans Kokaji | Statut |
|---|---|---|
| une configuration (paramètres, contrat, liste de skills, texte du livrable) | un **kata** : densho ou texte orphelin, `amont` / `herite` / `produit`, plus `skills` | existe, gagne `skills` (D23.2) |
| le fichier compilé d'une configuration | la **coupe** du kata pour une cible | existe, gagne les skills (D23.4) |
| un skill `SKILL.md` | un **skill** du harness | neuf (D23.2) |
| les familles de skills | le **rangement** déclaré par le harness | neuf, vocabulaire du harness (D23.3) |
| l'agent orchestrateur | l'**orchestrateur** du harness | neuf (D23.5) |
| la table de routage | engendrée depuis les kata et la chaîne | neuf (D23.5) |
| hooks, scripts, manifeste de paquet | **fichiers d'hôte**, opaques | neuf (D23.7) |
| l'arborescence livrée | une cible `packaging: agent` et sa **disposition** | neuf (D23.6) |

## 3. Décisions scellées

### D23.1 — La forme se déclare : `harness.forme: conversation | agent`

Une clé facultative de l'en-tête. Absente, elle vaut `conversation` : tout
manifeste existant reste valide sans une retouche, et se forge à l'identique.

`forme: agent` **arme** des règles de validation propres (§5) : un
orchestrateur est exigé, au moins un skill est déclaré, au moins une cible
`packaging: agent` existe. Inversement, un harness `conversation` qui déclare
un orchestrateur ou une cible `agent` est refusé : rien n'est complété en
silence, et rien ne bascule de forme sans qu'on l'ait dit.

Sous la forme, rien ne change : les kata, leurs contrats, la chaîne, les
cibles, la trempe, le bloc d'état sont ceux du HDS v0.2.

L'autre voie envisagée était une forme **déduite** (un harness qui déclare un
orchestrateur serait un harness agent). Écartée : une forme déduite ne se lit
nulle part, et une section supprimée par erreur ferait changer un harness de
nature sans faute de validation.

### D23.2 — Le skill est un objet du harness, au standard ouvert Agent Skills

Un skill vit **une fois**, dans le dossier du harness, et se référence depuis
les kata qui le mobilisent :

```yaml
skills:
  familles: [disposition, posture, operation, connaissance]   # D23.3
  liste:
    - id: une-question-a-la-fois
      famille: posture
      source: skills/une-question-a-la-fois/SKILL.md

kata:
  - id: idee
    skills: [une-question-a-la-fois, separer-etabli-et-suppose]
```

- **Le fichier suit le standard ouvert Agent Skills** : un en-tête YAML
  (`name`, `description`, éventuellement `user-invocable` et d'autres clés du
  standard) puis un corps Markdown. Kokaji le transporte tel quel dans le
  paquet ; il n'en réécrit pas l'en-tête.
- **La validation vérifie** que le fichier existe dans le dossier du harness,
  que son `name` vaut l'`id` déclaré, que sa `description` n'est pas vide, que
  sa `famille` appartient au rangement, et que toute référence
  (`kata[].skills`, `orchestrateur.skills`) désigne un skill déclaré. Un skill
  déclaré que personne ne référence est **signalé**, pas refusé : un skill peut
  n'être chargé que par l'hôte, sur sa description.
- **Un skill ne porte pas de contrat.** Le contrat f♯ reste sur le kata
  (R2.4) : un skill dit une manière de faire, pas ce que l'étape garantit.
  La trempe statique s'applique à son corps comme à une coupe
  (vocabulaire interdit, noms cités au registre, aucun marqueur de gabarit
  résiduel).

L'autre voie envisagée était le skill comme simple variable de densho.
Écartée : un fragment mobilisé par neuf kata serait recopié neuf fois, et
divergerait.

### D23.3 — Les familles appartiennent au harness

Kokaji ne connaît **aucune** famille de skills. Le harness déclare la liste
ordonnée des siennes à `skills.familles`, et cet ordre fixe l'ordre
d'assemblage dans la coupe (D23.4). C'est le geste de `etat.statuts_champ` :
un vocabulaire du harness, transporté, jamais interprété.

`skills.familles` est obligatoire dès qu'un skill est déclaré. Un harness qui
ne range pas ses skills déclare une famille unique.

### D23.4 — La coupe d'un kata agent embarque ses skills

La coupe d'un kata, pour une cible, devient : **le texte du kata** (assemblé
depuis le gabarit et le densho, ou servi tel quel s'il est orphelin) **et les
corps de ses skills**, rangés par famille dans l'ordre déclaré, puis dans
l'ordre de la liste du kata.

- Pour un kata **natif**, le gabarit place les skills par la variable
  `{{ skills }}`. En forme `agent`, un gabarit sans cette variable est refusé
  à la forge : on ne devine pas où les mettre.
- Pour un kata **orphelin**, la section des skills suit le texte, sous un
  titre fixe. C'est la seule place qu'on puisse lui donner sans toucher à un
  texte servi tel quel (RFC-011).
- L'estampille de la coupe gagne la liste des skills et l'empreinte de chacun.
  Modifier un skill périme **toutes** les coupes qui le mobilisent, et le
  relevé de forge (R4.3) le dit coupe par coupe.

Une coupe compilée reste une coupe : elle est servie au dojo comme un kata
`conversation` (D23.8), et la coupe se voit avant d'être scellée (R4.4).

### D23.5 — L'orchestrateur choisit librement ; Kokaji lui écrit la table

```yaml
orchestrateur:
  nom: Orchestrateur de l'Atelier
  description: "Accompagne un porteur de projet de l'idée à la feuille de route."
  source: agent/orchestrateur.md
  outils: [lecture, recherche, execution]
  skills: [reprendre-l-etat, choisir-la-suite]
```

- **Le choix de l'étape appartient au modèle.** L'orchestrateur ouvre le kata
  qu'il juge utile, dans l'ordre qu'il juge utile, et peut revenir en arrière.
  Kokaji n'y oppose aucune garde. R2.8 (« le routage est mécanique ») vaut
  pour la forme `conversation` ; il **ne s'applique pas** à la forme `agent`,
  et SPECS le dit.
- **La chaîne décrit, elle ne conduit pas.** En forme `agent`, la chaîne garde
  ses nœuds et ses arêtes : le QG la rend, la carte (RFC-021) la lit, les
  contrats `herite` / `produit` restent lintés sur les `amont` (R5.7). Les
  conditions d'arête et les budgets de cycle sont **transportés** dans la
  table de l'orchestrateur comme la suite habituelle, jamais évalués. Un
  jalon qui demande un humain est une règle de la doctrine du harness —
  écrite dans son texte ou tenue par ses hooks (D23.7) —, pas une garde de
  Kokaji.
- **La table de routage est engendrée.** La source de l'orchestrateur peut
  porter la variable `{{ table_des_kata }}` ; la forge la remplit depuis le
  manifest : pour chaque kata, son nom, son livrable, ses amont et aval, ce
  qu'il exige et ce qu'il fournit, l'adresse de sa coupe dans le paquet. Une
  liste tenue à la main décroche de la forge sans que rien ne le signale
  (`NOTE-0002`, R3.5) ; une liste calculée ne le peut pas. Sans la variable,
  le texte est servi tel quel.
- **Les outils sont des capacités, jamais un produit** (RFC-016 D16.2). Le
  manifest dit `lecture`, `recherche`, `execution` ; la cible traduit ces noms
  dans le vocabulaire de son hôte (D23.6).

L'alternative proposée — l'orchestrateur ne choisit que parmi les arêtes
déclarées, une transition hors chaîne étant refusée — a été écartée par le
propriétaire du produit : c'est au modèle de juger où aller, et à la pratique
de montrer si ce jugement tient.

### D23.6 — La forge livre un paquet : `packaging: agent` et sa disposition

Une cible `packaging: agent` produit, sous `dist/coupes/<harness>/<cible>/`,
une **arborescence** plutôt qu'une coupe par kata : l'orchestrateur, les skills
atomiques, une coupe compilée par kata, les fichiers d'hôte. Kokaji ne connaît
aucun hôte : c'est la cible qui dit où ranger chaque pièce.

```yaml
cibles:
  - id: paquet
    etat_structure: false
    en_tete: "Atelier — paquet d'agent"
    packaging: agent
    disposition:
      orchestrateur: agents/{harness}.agent.md
      skill: skills/{skill}/SKILL.md
      coupe: skills/{harness}-kata/compile/{kata}.md
    outils: { lecture: read, recherche: search, execution: execute }
    fichiers:
      - { source: hote/paquet.json, vers: paquet.json }
      - { source: hote/hooks.json,  vers: hooks/hooks.json }
```

- **Skills atomiques et coupes compilées sont livrés ensemble.** L'hôte charge
  un skill sur sa description ; l'orchestrateur lit la coupe compilée d'un
  kata en entier quand il l'ouvre. Les deux sont nés de la même source, à la
  même forge.
- **La disposition est validée** : chaque chemin est relatif, ne sort pas du
  paquet, n'utilise que les marqueurs `{harness}`, `{kata}`, `{skill}`, et
  deux pièces ne tombent jamais au même chemin.
- **L'en-tête de l'orchestrateur est écrit par la forge** depuis `nom`,
  `description` et `outils` traduits ; son corps vient de la source.
- **La forge reste déterministe** (R4.1) : deux forges successives d'une même
  source produisent le même paquet, octet pour octet ; `packaging: agent`
  produit un dossier, l'archive est laissée à l'instance ou à la personne.

L'autre voie envisagée était une liste d'hôtes connus de Kokaji. Écartée :
le produit nommerait des produits, et chaque nouvel hôte demanderait une
version de Kokaji.

### D23.7 — Hooks et scripts : des fichiers opaques, jamais exécutés

Un harness se charge comme une donnée, jamais comme du code (HDS). Les hooks,
scripts et manifestes de paquet d'un hôte sont donc des **fichiers d'hôte** :

- déclarés par la cible (`fichiers`, D23.6), avec leur source dans le dossier
  du harness et leur place dans le paquet ;
- **copiés tels quels**, jamais exécutés, jamais interprétés, jamais validés
  au-delà de leur existence et de leur chemin ;
- soumis à la trempe du produit comme tout fichier d'une instance : une
  destination réseau en dur dans un script reste l'affaire de celui qui
  l'écrit, et Kokaji ne l'exécute pas.

Une couche de hooks **standard**, forgée par Kokaji et qui écrirait chez
l'hôte l'équivalent du bloc d'état, est un pas suivant, et une autre RFC —
quand un paquet de cette forme aura servi et que son journal aura montré ce
qui mérite d'être standardisé.

### D23.8 — Jouer et observer : chaque kata compilé se joue au dojo, l'orchestrateur non

- **Chaque coupe compilée est servie au dojo** comme le kata d'un harness
  `conversation` : modèle virtuel `<harness>/<kata>`, cible au choix, bloc
  d'état si la cible le demande, capture en ha. Le banc la joue comme
  n'importe quel kata. C'est ce dont les scénarios de test (RFC-024) ont
  besoin dès maintenant.
- **L'orchestrateur n'est pas servi au dojo.** Il charge les coupes à la
  demande, ce qui suppose un agent outillé qui lit des fichiers : c'est la
  RFC-018, non construite. Les coupes compilées d'un vrai paquet font de
  50 à 100 Ko chacune ; les servir toutes dans un seul prompt n'est pas une
  option.
- **La pratique d'un paquet joué chez l'hôte entre au corpus rapportée**
  (RFC-020) : le transcript est collé, découpé, déclaré, à l'encre déclarée.
  La déclaration gagne un champ facultatif `point_d_entree` (`orchestrateur`
  ou l'id d'un kata), puisqu'un tel échange traverse plusieurs kata.
- **La lecture passe par MCP** : `harness_lire` rend aussi les skills, leur
  rangement et l'orchestrateur ; la ressource du standard (RFC-022 D22.9)
  voyage avec cette RFC.

### D23.9 — Un paquet existant entre par une proposition

La proposition (RFC-010, RFC-022) gagne deux clés : `skills` (déclarer,
modifier, retirer des skills, avec leur texte) et `orchestrateur`. La clé
`importe` porte leur provenance comme pour un texte importé (RFC-011) :
`source`, `checksum_import`, `date_import`.

Une commande, `kokaji paquet importer <dossier>`, lit une arborescence au
standard Agent Skills (`skills/*/SKILL.md`, un fichier d'agent) et **rend une
proposition**, sans rien écrire : à l'auteur de l'éprouver puis de la
sceller. Ce qu'elle ne sait pas déduire — le rangement des familles, les
contrats, la liste des skills de chaque kata — est marqué *à écrire*, jamais
inventé (même règle que la semence de cas, RFC-020 D20.4).

La démonstration : l'Atelier gagne une **variante agent** fictive,
`atelier/agent/`, qui reprend ses trois kata en forme `agent` avec quelques
skills et un orchestrateur. Elle exerce tout ce qui précède sans aucun
domaine réel.

## 4. Modèle (extrait de manifest)

```yaml
harness:
  id: atelier-agent
  nom: Atelier — forme agent
  version: "0.1.0"
  langue: fr
  domaine: "Accompagner un porteur de projet perso de l'idée à la feuille de route."
  forme: agent

skills:
  familles: [disposition, posture, operation, connaissance]
  liste:
    - { id: faits-et-hypotheses,     famille: disposition, source: skills/faits-et-hypotheses/SKILL.md }
    - { id: une-question-a-la-fois,  famille: posture,     source: skills/une-question-a-la-fois/SKILL.md }
    - { id: reformuler-le-besoin,    famille: operation,   source: skills/reformuler-le-besoin/SKILL.md }
    - { id: reprendre-l-etat,        famille: operation,   source: skills/reprendre-l-etat/SKILL.md }

orchestrateur:
  nom: Orchestrateur de l'Atelier
  description: "Accompagne un porteur de projet de l'idée à la feuille de route."
  source: agent/orchestrateur.md      # peut porter {{ table_des_kata }}
  outils: [lecture, recherche]
  skills: [reprendre-l-etat]

kata:
  - id: idee
    nom: Clarifier l'idée
    source: kata/idee.yaml
    livrable: Fiche idée
    amont: []
    herite: []
    produit: [idee.besoin: fait_etabli, idee.valeur_visee: hypothese]
    skills: [faits-et-hypotheses, une-question-a-la-fois, reformuler-le-besoin]
  # …

cibles:
  - id: paquet
    etat_structure: false
    en_tete: "Atelier — paquet d'agent"
    packaging: agent
    disposition:
      orchestrateur: agents/{harness}.agent.md
      skill: skills/{skill}/SKILL.md
      coupe: skills/{harness}-kata/compile/{kata}.md
    outils: { lecture: read, recherche: search }
    fichiers: []
  - id: sobre                    # une cible conversation reste possible :
    etat_structure: false        # elle sert les mêmes kata compilés au dojo
    en_tete: "Atelier — forme agent"
    packaging: dossier
```

## 5. Ce qui change

| Document | Changement |
|---|---|
| SPECS §0 | la forme agent entre au périmètre : un orchestrateur, des skills, un paquet pour un hôte d'agent |
| SPECS §2 | `harness.forme`, `skills`, `orchestrateur`, `kata[].skills`, `packaging: agent` et ses clés ; R2.8 précisé : il vaut pour la forme `conversation`, l'orchestrateur choisit librement en forme `agent` (D23.5) ; R2.9 nouveau : un skill vit une fois, ne porte pas de contrat, et sa modification périme les coupes qui le mobilisent |
| SPECS §4 | R4.5 nouveau : une cible `agent` livre une arborescence déterministe selon sa disposition ; aucun hôte n'est connu du produit |
| `docs/hds-v0.md` | v0.3 : les sections `skills` et `orchestrateur`, la clé `forme`, la cible `agent`, les variables `{{ skills }}` et `{{ table_des_kata }}` |
| `docs/forge.md` | la coupe compilée, le paquet, le relevé de forge par skill |
| RFC-020 | la déclaration gagne `point_d_entree` (D23.8) |
| RFC-022 | la proposition gagne `skills` et `orchestrateur` ; `harness_lire` les rend (D23.9) |
| `trempe/check.sh` | admet `atelier/agent/harness.yaml` à côté de `atelier/harness.yaml` (R10.6 : la démonstration reste l'Atelier) |
| Carnet de vigilances | + « un fragment partagé périme tout ce qui le mobilise : le relevé de forge doit le dire, coupe par coupe » |

## 6. Non-objectifs

- **Servir l'orchestrateur au dojo**, et le chargement de skills à la demande
  par le modèle : attend un agent outillé (RFC-018).
- **Une couche de hooks standard** forgée par Kokaji (D23.7) : une RFC
  suivante, sur pièces.
- **Connaître un hôte** : aucun nom de produit dans le code, les schémas ou les
  tests (D23.6).
- **Garder les transitions de l'orchestrateur** (D23.5, choix du propriétaire).
- **Un catalogue de skills partagé entre harness** : un skill vit dans un
  harness ; le réemployer ailleurs, c'est le copier (RFC-006).
- **Le multi-agent**, l'orchestration distribuée (RFC-016 §6).
- **Exécuter un fichier d'hôte**, à la forge comme au dojo (D23.7).

## 7. Critère « juste assez » — avec sabotages

**Nominal**

1. `kokaji valider atelier atelier/agent kokaji/semence` passe : l'Atelier
   `conversation` est inchangé, la variante agent est valide.
2. `kokaji forge atelier/agent --cible paquet` produit le paquet : un
   orchestrateur dont la table liste les trois kata, quatre skills
   atomiques, trois coupes compilées où chaque skill apparaît sous sa famille,
   dans l'ordre déclaré. Deux forges successives : paquets identiques octet
   pour octet.
3. L'Atelier `conversation`, forgé avant et après la RFC : coupes identiques
   octet pour octet (non-régression de D23.1).
4. Modifier le corps d'un skill : le relevé de forge marque modifiées toutes
   les coupes qui le mobilisent, et elles seules ; leurs estampilles portent la
   nouvelle empreinte.
5. `kokaji forge atelier/agent --cible sobre` produit les coupes compilées en
   `dossier`, servies au dojo comme `atelier-agent/<kata>`, et le banc en joue
   une.
6. `kokaji paquet importer` sur le paquet produit au critère 2 rend une
   proposition qui, éprouvée, tient — avec les parties à écrire marquées.

**Sabotages** (chacun doit être vu refuser)

1. **Forme muette** : un harness sans `forme` qui déclare un orchestrateur →
   refusé (D23.1).
2. **Forme agent incomplète** : `forme: agent` sans orchestrateur, sans skill,
   ou sans cible `agent` → refusé, chaque faute située.
3. **Skill fantôme** : `kata[].skills` cite un id non déclaré → refusé
   (D23.2).
4. **Nom menteur** : le `name` du `SKILL.md` diffère de l'id déclaré, ou sa
   `description` est vide → refusé.
5. **Famille hors rangement** : un skill dans une famille absente de
   `skills.familles` → refusé (D23.3).
6. **Gabarit sans place** : `forme: agent`, kata natif, gabarit sans
   `{{ skills }}` → la forge s'arrête (D23.4).
7. **Table tenue à la main** : une table de kata écrite dans la source de
   l'orchestrateur et périmée par un kata ajouté → le critère se prouve par
   l'inverse : avec `{{ table_des_kata }}`, le kata ajouté apparaît sans
   retouche du texte (D23.5).
8. **Disposition qui s'évade** : un chemin `../x`, absolu, avec un marqueur
   inconnu, ou deux pièces au même chemin → refusé (D23.6).
9. **Fichier d'hôte exécuté** : un fichier d'hôte qui écrit un témoin s'il
   est exécuté → après forge et service, le témoin n'existe pas (D23.7).
10. **Contrebande par skill** : un skill qui cite un champ hors de `herite`
    du kata qui le mobilise → refusé comme pour une source (R5.7,
    anti-contrebande).
11. **Vocabulaire interdit dans un skill** → refusé par la trempe statique
    (D23.2).
12. **Un hôte nommé** : un nom de produit glissé dans le code de la forge →
    la revue le refuse ; la trempe du produit le refuse si le nom est dans le
    vocabulaire interdit local.

## 8. Note d'établi

La forme est née hors de Kokaji, par nécessité : un paquet d'agent a été
construit à la main, avec son propre script d'assemblage, parce que Kokaji ne
savait pas le décrire. Ce script était une forge sans trempe. La RFC le
rapatrie : le skill devient un objet que la trempe lit, la coupe compilée
retrouve son estampille, et la table de routage cesse d'être une liste tenue
à la main.

Le choix le plus lourd est D23.5. La forme `conversation` route
mécaniquement ; la forme `agent` laisse le modèle juger. Les deux cohabitent
dans le même standard, et ce sont leurs corpus qui diront laquelle tient.

## 9. Plan d'implémentation

Chaque lot porte ses sabotages, et chaque vérificateur est vu refuser.

- **Lot 0 — les documents.** Cette RFC ; SPECS §0, §2, §4 ; `docs/hds-v0.md`
  en v0.3 ; carnet.
- **Lot A — le manifest** (`kokaji/hds/`). `forme`, `skills`, `orchestrateur`,
  `kata[].skills`, cible `agent` et `disposition` ; la variante
  `atelier/agent/` ; `trempe/check.sh`. Critère 1 et 3 ; sabotages 1 à 5, 8.
- **Lot B — la forge** (`kokaji/forge/`). La coupe compilée, `{{ skills }}`,
  `{{ table_des_kata }}`, l'estampille et le relevé par skill, le paquet et
  ses fichiers d'hôte ; la trempe statique sur les skills. Critères 2, 4 ;
  sabotages 6, 7, 9, 10, 11.
- **Lot C — le dojo et le corpus.** Les coupes compilées servies (critère 5) ;
  `point_d_entree` dans la déclaration d'un ha rapporté.
- **Lot D — la conception et le MCP** (`kokaji/conception/`,
  `kokaji/middleware/mcp.py`). Les clés `skills` et `orchestrateur` de la
  proposition, leur lecture par `harness_lire`, la ressource du standard ;
  `kokaji paquet importer` (critère 6).
- **Lot E — la page.** Le Design montre les skills d'un kata et la coupe
  compilée ; le QG rend la chaîne d'un harness agent sans changement.

## 10. Tableau d'application

| Lot | État |
|---|---|
| 0 — les documents | appliqué (3 décembre 2026) — SPECS §0, §2 (manifest, R2.8 précisé, R2.9), §4 (R4.5) ; `docs/hds-v0.md` en v0.3 ; carnet #14. `docs/forge.md`, RFC-020 et RFC-022 suivront avec les lots B à D, qui changent ce qu'ils décrivent |
| A — le manifest | appliqué (3 décembre 2026) — `Harness.forme`, `skills`, `familles`, `orchestrateur` ; `Kata.skills` ; `Cible.disposition`, `outils`, `fichiers` ; validation dans `kokaji/hds/manifest.py` ; la variante `atelier/agent/` (trois kata, quatre skills, un orchestrateur, deux cibles) ; `trempe/check.sh` l'admet. Critères 1 et 3 ; sabotages 1 à 5 et 8 en tests (`tests/test_harness_agent.py`), vus refuser en retirant tour à tour la garde de forme, la référence de skill, le rangement, l'évasion de chemin, le nom de l'en-tête. Le signalement d'un skill que personne ne cite attend la trempe statique du lot B |
| B — la forge | appliqué (3 décembre 2026) — `kokaji/forge/paquet.py` (table des kata engendrée, orchestrateur à en-tête traduit) ; `{{ skills }}` rangé par famille dans `kokaji/forge/coupe.py`, empreinte des skills à l'estampille ; le paquet reconstruit à chaque forge, fichiers d'hôte copiés, estampilles sous `.kokaji/estampilles.json` ; relevé « périmée par » et signalement des skills que personne ne cite ; la contrebande lue aussi dans les skills ; l'orchestrateur trempé. `docs/forge.md` à jour. Critères 2 et 4 ; sabotages 6, 7, 9, 10, 11 en tests, vus refuser en retirant tour à tour les deux gardes de `{{ skills }}`, la garde des variables de l'orchestrateur, la contrebande par skill, la reconstruction du dossier, la péremption par skill et la trempe de l'orchestrateur. La forge de l'Atelier conversationnel rend des octets identiques avant et après |
| C — le dojo et le corpus | appliqué (3 décembre 2026) — la passerelle reconnaît un paquet à ses estampilles rangées à part et ne le sert pas (`@paquet` refusé, et il ne compte pas parmi les cibles au choix) ; `modeles_virtuels` ne déclare pas les cibles `agent` ; la déclaration d'un ha rapporté gagne `point_d_entree` (`orchestrateur` réservé à la forme agent, sinon un kata connu), par `kokaji rapporter --point-d-entree` et le service. Critère 5 en test : `atelier-agent/cadrage` servi depuis `sobre`, prompt système et identité de ha. RFC-020 §5 et `docs/corpus.md` à jour. Gardes vues refuser en les retirant tour à tour |
| D — la conception et le MCP | appliqué (3 décembre 2026) — `Proposition` gagne `skills` (`familles`, `liste` avec le texte du SKILL.md, `retirer`) et `orchestrateur` (`texte` = sa source) ; `importe` porte leur provenance (`skill.<id>`, `orchestrateur`), estampillée au manifest. L'épreuve forge et trempe l'orchestrateur ; un texte renvoyé identique n'est pas un changement ; sceller écrit les fichiers là où le manifest les range, et un skill retiré n'y laisse ni référence ni fichier. `harness_lire` rend la forme, le packaging, les skills de chaque kata, le rangement, chaque skill et l'orchestrateur avec leur texte. `kokaji paquet importer <dossier> [--harness] [--agent] [--source]` (`kokaji/conception/paquet.py`) rend une proposition en YAML sans rien écrire : les trous sont nommés (`a-ranger`, capacités, skills des kata), jamais inventés ; un paquet forgé par Kokaji se relit sans perte (la table redevient `{{ table_des_kata }}`). Critère 6 en test : le paquet de l'Atelier, réimporté, tient, et ses textes reviennent identiques. RFC-022 D22.9 amendée. Gardes vues refuser en les retirant tour à tour |
| E — la page | appliqué (3 décembre 2026) — l'axe Coupes du Design montre, en lecture, les skills que le kata mobilise, rangés par famille avec leur description, et rappelle que « voir la coupe » montre la coupe compilée ; ils se proposent par MCP ou `kokaji paquet importer`, pas depuis la page. Regardé dans un navigateur sur `atelier/agent` : bloc rendu, aucune erreur de page ; le QG d'un harness agent s'ouvre sans erreur et sans changement |
