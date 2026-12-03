"""Chargement et validation d'un manifest HDS v0 (SPECS §2, R2.1).

La validation ne s'arrête pas à la première faute : elle les rassemble toutes et
les rend d'un coup, chacune située par son chemin dans le manifest. Un harness
incomplet est refusé — jamais complété en silence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from ..routage import ConditionInvalide, parser_condition
from .modele import (
    FORMES,
    PIECES_DU_PAQUET,
    RACCOURCIS,
    Arete,
    Budget,
    Chaine,
    Cible,
    Corpus,
    Cycle,
    Effets,
    Etat,
    FichierHote,
    Harness,
    Kata,
    Noeud,
    Orchestrateur,
    Perception,
    Skill,
    Trempe,
    Verificateur,
)

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# RFC-002 §3 — un champ se nomme toujours par le kata qui l'établit.
CHAMP_QUALIFIE = re.compile(r"^([a-z0-9]+(?:[-_][a-z0-9]+)*)\.([a-z0-9]+(?:[-_][a-z0-9]+)*)$")
TYPES_NOEUD = frozenset({"kata", "jalon", "externe"})
PACKAGINGS = frozenset({"dossier", "zip", "agent"})


@dataclass(frozen=True)
class Faute:
    ou: str
    quoi: str

    def __str__(self) -> str:
        return f"{self.ou} : {self.quoi}"


class ManifestInvalide(Exception):
    """Le manifest ne décrit pas un harness exploitable."""

    def __init__(self, racine: Path, fautes: list[Faute]):
        self.racine = racine
        self.fautes = fautes
        detail = "\n".join(f"  - {f}" for f in fautes)
        super().__init__(f"{racine}/harness.yaml — {len(fautes)} faute(s)\n{detail}")


class _Lecture:
    """Accumule les fautes en parcourant le manifest."""

    def __init__(self, racine: Path, donnees: dict):
        self.racine = racine
        self.d = donnees
        self.fautes: list[Faute] = []

    def faute(self, ou: str, quoi: str) -> None:
        self.fautes.append(Faute(ou, quoi))

    @staticmethod
    def _situer(ou: str, cle: str) -> str:
        """Le chemin d'une clé — sans point en tête à la racine du manifest."""
        return f"{ou}.{cle}" if ou else cle

    def texte(self, bloc: dict, ou: str, cle: str) -> str:
        valeur = bloc.get(cle)
        if not isinstance(valeur, str) or not valeur.strip():
            self.faute(self._situer(ou, cle), "attendu : un texte non vide")
            return ""
        return valeur.strip()

    def liste(self, bloc: dict, ou: str, cle: str, *, obligatoire: bool = False) -> list:
        valeur = bloc.get(cle, [])
        if valeur is None:
            valeur = []
        if not isinstance(valeur, list):
            self.faute(self._situer(ou, cle), "attendu : une liste")
            return []
        if obligatoire and not valeur:
            self.faute(self._situer(ou, cle), "attendu : une liste non vide")
        return valeur

    def booleen(self, bloc: dict, ou: str, cle: str, *, defaut: bool = False) -> bool:
        valeur = bloc.get(cle, defaut)
        if not isinstance(valeur, bool):
            self.faute(self._situer(ou, cle), "attendu : true ou false")
            return defaut
        return valeur

    def bloc(self, ou: str, cle: str, *, obligatoire: bool = True) -> dict:
        valeur = self.d.get(cle)
        if valeur is None:
            if obligatoire:
                self.faute(ou, "section absente")
            return {}
        if not isinstance(valeur, dict):
            self.faute(ou, "attendu : une section")
            return {}
        return valeur

    def chemin(self, ou: str, valeur: str, *, dossier: bool = False) -> Path:
        """Un chemin relatif à la racine du harness, dont l'existence est exigée."""
        p = (self.racine / valeur).resolve()
        try:
            p.relative_to(self.racine.resolve())
        except ValueError:
            self.faute(ou, f"sort du harness : {valeur}")
            return p
        if dossier and not p.is_dir():
            self.faute(ou, f"dossier absent : {valeur}")
        elif not dossier and not p.is_file():
            self.faute(ou, f"fichier absent : {valeur}")
        return p

    def slug(self, ou: str, valeur: str) -> str:
        if valeur and not SLUG.match(valeur):
            self.faute(ou, f"slug attendu (minuscules, tirets) : {valeur!r}")
        return valeur


def charger(racine: str | Path) -> Harness:
    """Charge un harness depuis son dossier. Lève `ManifestInvalide` si besoin."""
    racine = Path(racine)
    fichier = racine / "harness.yaml"
    if not fichier.is_file():
        raise ManifestInvalide(racine, [Faute("harness.yaml", "manifest absent")])

    try:
        donnees = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    except yaml.YAMLError as err:
        raise ManifestInvalide(racine, [Faute("harness.yaml", f"YAML illisible : {err}")])
    if not isinstance(donnees, dict):
        raise ManifestInvalide(racine, [Faute("harness.yaml", "attendu : une section racine")])

    lecture = _Lecture(racine, donnees)
    harness = _composer(lecture)
    if lecture.fautes:
        raise ManifestInvalide(racine, lecture.fautes)
    return harness


def charger_tous(racine: str | Path) -> dict[str, Harness]:
    """Les harness d'un dossier, indexés par leur id — RFC-005 §5.

    Deux formes sont acceptées, et c'est délibéré : un dossier **qui est** un
    harness donne ce seul harness, un dossier **qui en contient** les donne tous.
    Sans cette compatibilité, servir plusieurs harness obligerait à réécrire
    chaque appel existant — le multi-harness deviendrait une migration au lieu
    d'être une extension.

    Deux dossiers qui déclarent le même id sont une faute, pas un choix : le
    second masquerait le premier, et le corpus des deux se mélangerait sous une
    seule clé d'archive.
    """
    charges, refuses = charger_valides(racine)
    # Le nom du dossier fautif tient lieu de lieu : sans lui on saurait qu'un
    # harness ne tient pas, sans savoir lequel ouvrir.
    for nom, motif in refuses:
        raise ManifestInvalide(Path(racine), [Faute(nom, motif)])
    if not charges:
        raise ManifestInvalide(Path(racine), [Faute("harness.yaml", "aucun harness dans ce dossier")])
    return charges


def charger_valides(racine: str | Path) -> tuple[dict[str, Harness], list[tuple[str, str]]]:
    """Les harness qui tiennent, et le motif de ceux qui ne tiennent pas.

    **Un harness cassé n'emporte pas les autres.** Un service qui refuse de
    démarrer parce qu'un seul manifest est fautif met tous les autres à terre
    avec lui — c'est exactement ce qui s'est produit à NOTE-0009, où un
    validateur périmé sur un manifest a coûté deux jours de capture, en silence.

    Le refus est donc **rendu, jamais avalé** : c'est l'appelant qui décide
    d'arrêter (une validation) ou de continuer en le signalant (un service).
    """
    racine = Path(racine)
    if (racine / "harness.yaml").is_file():
        try:
            seul = charger(racine)
        except ManifestInvalide as err:
            return {}, [(racine.name, str(err))]
        return {seul.id: seul}, []

    charges: dict[str, Harness] = {}
    origines: dict[str, str] = {}
    refuses: list[tuple[str, str]] = []
    for dossier in sorted(p for p in racine.iterdir() if p.is_dir()):
        if not (dossier / "harness.yaml").is_file():
            continue
        try:
            harness = charger(dossier)
        except ManifestInvalide as err:
            refuses.append((dossier.name, str(err)))
            continue
        if harness.id in charges:
            # Le second masquerait le premier et leurs corpus se mélangeraient
            # sous une seule clé d'archive : on écarte l'arrivant, pas le tenant.
            refuses.append(
                (dossier.name, f"id déjà porté par {origines[harness.id]} : {harness.id}")
            )
            continue
        charges[harness.id] = harness
        origines[harness.id] = dossier.name
    return charges, refuses


def _composer(l: _Lecture) -> Harness | None:
    entete = l.bloc("harness", "harness")
    id_harness = l.slug("harness.id", l.texte(entete, "harness", "id"))

    # L'état se lit d'abord : c'est lui qui fixe l'ordre de D, dont `produit` a
    # besoin pour valider ses statuts (RFC-002 §2).
    etat = _etat(l)
    # RFC-008 : un harness exogène assouplit deux exigences, nommées là où
    # elles s'exercent — le livrable d'un kata, et la nature de sa source.
    exogene = l.booleen(entete, "harness", "exogene")
    kata = _kata(l, etat.statuts_champ, exogene=exogene)
    cibles = _cibles(l)
    chaine = _chaine(l, kata)
    trempe = _trempe(l)

    template = l.chemin("template", l.texte(l.d, "", "template") or "template.md")
    personas = l.chemin("personas", str(l.d.get("personas") or "personas/"), dossier=True)
    corpus = _corpus(l)

    provenance = _provenance(l, entete, exogene)

    # RFC-008 §4 (amendé) — l'exception des champs exogènes, et sa fermeture.
    # La règle générale (RFC-002 §3) dérive les champs des contrats, seule
    # source de vérité. `etat.champs` n'existe que pour un harness exogène qui
    # n'a encore aucun contrat ; dès qu'un f♯ apparaît, elle redevient une
    # faute — deux déclarations du même savoir finissent toujours par diverger.
    if etat.champs:
        if not exogene:
            l.faute("etat.champs", "réservé aux harness exogènes — "
                    "les champs se dérivent des contrats (RFC-002 §3)")
        elif any(k.produit or k.herite for k in kata):
            l.faute("etat.champs", "un contrat est déclaré : les champs s'en "
                    "dérivent, cette clé se retire (RFC-008 §4)")

    carte = _carte(l, entete)

    # RFC-023 — la forme, les skills, l'orchestrateur, et les règles que la
    # forme `agent` arme. Lus après les kata et les cibles, qu'ils croisent.
    forme = _forme(l, entete)
    familles, skills = _skills(l)
    orchestrateur = _orchestrateur(l)
    _croiser_forme(l, forme, kata, cibles, skills, orchestrateur)

    if l.fautes:
        return None
    return Harness(
        racine=l.racine,
        id=id_harness,
        nom=l.texte(entete, "harness", "nom"),
        version=l.texte(entete, "harness", "version"),
        langue=entete.get("langue", "fr"),
        domaine=l.texte(entete, "harness", "domaine"),
        kata=kata,
        chaine=chaine,
        template=template,
        cibles=cibles,
        trempe=trempe,
        etat=etat,
        personas=personas,
        corpus_nommes=corpus,
        exogene=exogene,
        provenance=provenance,
        carte=carte,
        forme=forme,
        familles=familles,
        skills=skills,
        orchestrateur=orchestrateur,
    )


# Les seuls schémas qu'un lien de la page peut porter : un `javascript:` ou un
# `data:` cliquable exécuterait ce que le manifest y aurait écrit (RFC-021 D21.1).
_SCHEMAS_DE_CARTE = ("http", "https")


def _carte(l: _Lecture, entete: dict) -> str:
    """L'adresse de la carte du harness — facultative, web, et rien d'autre."""
    if "carte" not in entete:
        return ""
    brut = entete.get("carte")
    if not isinstance(brut, str) or not brut.strip():
        l.faute("harness.carte", "attendu : une adresse http(s) non vide")
        return ""
    carte = brut.strip()
    schema, _, adresse = carte.partition(":")
    if schema.lower() not in _SCHEMAS_DE_CARTE or not adresse.startswith("//") or not adresse[2:]:
        l.faute("harness.carte", "attendu : une adresse web, de schéma http ou https")
        return ""
    return carte


def _provenance(l: _Lecture, entete: dict, exogene: bool) -> tuple[tuple[str, str], ...]:
    """D'où le harness est parti — exigée dès qu'il se dit exogène.

    Sans elle, « exogène » ne serait qu'un mot : on saurait qu'il vient
    d'ailleurs sans jamais pouvoir dire d'où, ni si le texte a divergé depuis.
    L'estampille est le prix de l'éditabilité (RFC-008 §5).
    """
    brut = entete.get("provenance")
    if not exogene:
        if brut is not None:
            l.faute("harness.provenance", "réservée aux harness `exogene: true`")
        return ()
    if not isinstance(brut, dict):
        l.faute("harness.provenance", "section absente — un exogène dit d'où il vient")
        return ()
    for cle in ("source", "checksum_import", "date_import"):
        if not str(brut.get(cle) or "").strip():
            l.faute(f"harness.provenance.{cle}", "attendu : un texte non vide")
    return tuple((str(c), str(v)) for c, v in brut.items())


def _provenance_de_kata(
    l: _Lecture, item: dict, ou: str, *, orphelin: bool, exogene: bool
) -> tuple[tuple[str, str], ...]:
    """D'où vient un texte — exigée d'un orphelin dans un harness natif.

    Dans un harness exogène, la provenance est celle du harness (RFC-008) ;
    un kata natif n'en a pas, et la déclarer serait un mensonge par avance.
    """
    brut = item.get("provenance")
    if not orphelin or exogene:
        if brut is not None:
            l.faute(f"{ou}.provenance", "réservée à un kata orphelin d'un harness natif")
        return ()
    if not isinstance(brut, dict):
        l.faute(f"{ou}.provenance", "section absente — un texte importé dit d'où il vient")
        return ()
    if not str(brut.get("source") or "").strip():
        l.faute(f"{ou}.provenance.source", "attendu : un texte non vide")
    for cle in ("checksum_import", "date_import"):
        if not str(brut.get(cle) or "").strip():
            l.faute(f"{ou}.provenance.{cle}", "attendu : un texte non vide")
    return tuple((str(c), str(v)) for c, v in brut.items())


def _capacites(l: _Lecture, item: dict, ou: str) -> tuple[str, ...]:
    """Les capacités qu'un kata requiert du moteur (RFC-016 D16.2).

    Des noms de capacité, jamais un produit : l'instance les mappe sur son agent
    CLI. On valide qu'ils sont des slugs non vides, et sans doublon.
    """
    trouves: list[str] = []
    for rang, c in enumerate(l.liste(item, ou, "capacites")):
        situe = f"{ou}.capacites[{rang}]"
        nom = str(c or "").strip()
        if not nom:
            l.faute(situe, "attendu : un nom de capacité non vide")
            continue
        if not re.match(r"^[a-z0-9]+(?:[_-][a-z0-9]+)*$", nom):
            l.faute(situe, f"attendu : un nom en minuscules (a-z, 0-9, _ ou -) — {nom!r}")
        if nom in trouves:
            l.faute(situe, f"capacité déjà requise : {nom!r}")
        trouves.append(nom)
    return tuple(trouves)


def _verificateurs(l: _Lecture, item: dict, ou: str) -> tuple[Verificateur, ...]:
    """Les vérificateurs d'un kata (RFC-016 D16.6), sous sa clé `trempe`.

    Chacun juge le résultat d'une action. `type` connu (v1 : `executable`),
    `check` non vide, et `source` non vide — interdit n°2, le vérificateur
    échantillonne le monde de son côté ; sans source, il n'a rien à lire que le
    dire du pratiquant, et ce n'est pas une preuve.
    """
    from .modele import TYPES_VERIFICATEUR

    bloc = item.get("trempe") or {}
    if not isinstance(bloc, dict):
        l.faute(f"{ou}.trempe", "attendu : une section (verificateurs)")
        return ()
    trouves: list[Verificateur] = []
    for rang, v in enumerate(l.liste(bloc, f"{ou}.trempe", "verificateurs")):
        situe = f"{ou}.trempe.verificateurs[{rang}]"
        if not isinstance(v, dict):
            l.faute(situe, "attendu : une section (type, check, source)")
            continue
        type_v = str(v.get("type") or "").strip()
        if type_v not in TYPES_VERIFICATEUR:
            l.faute(f"{situe}.type", f"type inconnu : {type_v!r} (attendu : {', '.join(TYPES_VERIFICATEUR)})")
        check = str(v.get("check") or "").strip()
        if not check:
            l.faute(f"{situe}.check", "attendu : ce que le vérificateur exige, non vide")
        source = str(v.get("source") or "").strip()
        if not source:
            l.faute(f"{situe}.source", "attendu : l'artefact échantillonné — interdit n°2, pas de monde auto-rapporté")
        trouves.append(Verificateur(type=type_v, check=check, source=source))
    return tuple(trouves)


def _triplet(
    l: _Lecture, item: dict, ou: str
) -> tuple[str, str, Perception, Effets]:
    """Le triplet d'un kata (RFC-016 §2) : raccourci, intention, perception, effets.

    Migration mécanique : tout absent → l'échange, un kata qui ne touche que le
    modèle. Un manifeste d'avant la RFC-016 le vaut sans une retouche. Trois
    règles tiennent :

    - le raccourci, s'il est nommé, doit être connu, et n'ouvre que ses canaux :
      un `sonde` n'écrit pas le monde, un `echange` n'y touche pas du tout ;
    - **interdit n°1, pas d'action aveugle** : tout effet sur le monde doit avoir
      son retour de perception — agir sans pouvoir constater n'est pas un kata ;
    - `intention` est l'objet décisionnel de l'étape, libre et optionnel.
    """
    perc = item.get("perception") or {}
    if not isinstance(perc, dict):
        l.faute(f"{ou}.perception", "attendu : une section (entrees, retours)")
        perc = {}
    perception = Perception(
        entrees=tuple(l.liste(perc, f"{ou}.perception", "entrees")),
        retours=tuple(l.liste(perc, f"{ou}.perception", "retours")),
    )

    eff = item.get("effets") or {}
    if not isinstance(eff, dict):
        l.faute(f"{ou}.effets", "attendu : une section (monde_lecture, monde_ecriture)")
        eff = {}
    for cle in eff:
        if cle not in ("modele", "monde_lecture", "monde_ecriture"):
            l.faute(f"{ou}.effets.{cle}", "canal inconnu (modele, monde_lecture, monde_ecriture)")
    effets = Effets(
        monde_lecture=tuple(l.liste(eff, f"{ou}.effets", "monde_lecture")),
        monde_ecriture=tuple(l.liste(eff, f"{ou}.effets", "monde_ecriture")),
    )

    declare = str(item.get("raccourci") or "").strip()
    if declare and declare not in RACCOURCIS:
        l.faute(f"{ou}.raccourci", f"raccourci inconnu : {declare!r} (attendu : {', '.join(RACCOURCIS)})")
        declare = ""
    # Le raccourci nommé borne les canaux du monde ; à défaut on le déduit des
    # effets déclarés, pour que la page et le rapport aient un nom à montrer.
    if declare:
        permis = RACCOURCIS[declare]
        if effets.monde_lecture and "monde_lecture" not in permis:
            l.faute(f"{ou}.effets.monde_lecture", f"le raccourci {declare!r} n'ouvre pas la lecture du monde")
        if effets.monde_ecriture and "monde_ecriture" not in permis:
            l.faute(f"{ou}.effets.monde_ecriture", f"le raccourci {declare!r} n'ouvre pas l'écriture du monde")
        raccourci = declare
    elif effets.monde_ecriture:
        raccourci = "production"
    elif effets.monde_lecture:
        raccourci = "sonde"
    else:
        raccourci = "echange"

    # Interdit n°1 — pas d'action aveugle : un effet sur le monde sans retour de
    # perception rend le manifeste invalide (RFC-016 §2, sabotage 4).
    for effet in effets.sur_le_monde:
        if effet not in perception.retours:
            l.faute(
                f"{ou}.effets",
                f"effet {effet!r} sans retour de perception : une action se constate "
                "(interdit n°1 — pas d'action aveugle)",
            )

    return raccourci, str(item.get("intention") or "").strip(), perception, effets


def _herite(
    l: _Lecture, item: dict, ou: str, statuts_champ: tuple[str, ...]
) -> tuple[tuple[str, ...], dict[str, str]]:
    """Le domaine de f♯ — des champs qualifiés `<kata>.<champ>` (RFC-002 §3).

    Deux écritures, et la seconde est un ajout à l'application du RFC :

    - `idee.besoin` — ce champ doit être présent, quel que soit son statut ;
    - `idee.besoin: fait_etabli` — et au moins à ce niveau-là.

    Le RFC-002 §6.2 promet que « le `produit` de l'amont couvre le `herite` de
    l'aval **au sens de l'ordre des statuts** ». Sans seuil déclaré quelque part,
    cette clause n'a rien à comparer : elle se réduit à une présence. Le seuil
    est donc facultatif — l'écriture nue reste valide et garde exactement le sens
    qu'elle avait.
    """
    if "heritage" in item:
        l.faute(f"{ou}.heritage", "renommé `herite` en HDS v0.1 (RFC-002 §3)")

    references: list[str] = []
    exigences: dict[str, str] = {}
    for rang, valeur in enumerate(l.liste(item, ou, "herite")):
        if isinstance(valeur, str):
            if not CHAMP_QUALIFIE.match(valeur):
                l.faute(f"{ou}.herite[{rang}]", f"attendu : <kata>.<champ> — {valeur!r}")
                continue
            references.append(valeur)
            continue

        if not isinstance(valeur, dict) or len(valeur) != 1:
            l.faute(
                f"{ou}.herite[{rang}]",
                f"attendu : <kata>.<champ> ou <kata>.<champ>: <statut> — {valeur!r}",
            )
            continue

        (reference, minimum), = valeur.items()
        if not isinstance(reference, str) or not CHAMP_QUALIFIE.match(reference):
            l.faute(f"{ou}.herite[{rang}]", f"attendu : <kata>.<champ> — {reference!r}")
            continue
        if minimum not in statuts_champ:
            l.faute(
                f"{ou}.herite[{rang}]",
                f"statut hors `etat.statuts_champ` — {minimum!r} "
                f"(admis : {', '.join(statuts_champ)})",
            )
            continue
        references.append(reference)
        exigences[reference] = str(minimum)
    return tuple(references), exigences


def _produit(
    l: _Lecture, item: dict, ou: str, statuts_champ: tuple[str, ...]
) -> tuple[tuple[str, str], ...]:
    """Le codomaine de f♯ — chaque champ avec son statut minimal garanti."""
    engagements: list[tuple[str, str]] = []

    for rang, valeur in enumerate(l.liste(item, ou, "produit")):
        situe = f"{ou}.produit[{rang}]"
        if not isinstance(valeur, dict) or len(valeur) != 1:
            l.faute(situe, f"attendu : <kata>.<champ>: <statut> — {valeur!r}")
            continue
        (reference, statut), = valeur.items()
        if not isinstance(reference, str) or not CHAMP_QUALIFIE.match(reference):
            l.faute(situe, f"attendu : <kata>.<champ> — {reference!r}")
            continue
        if statut not in statuts_champ:
            l.faute(situe, f"statut hors `etat.statuts_champ` — {statut!r}")
            continue
        engagements.append((reference, str(statut)))
    return tuple(engagements)


def _corpus(l: _Lecture) -> tuple[Corpus, ...]:
    """Un chemin, ou plusieurs corpus nommés (HDS v0.2).

    La forme simple reste valide : `corpus: corpus/` vaut un unique corpus
    nommé `reel`. La forme nommée sépare ce qui doit l'être — les cas réels des
    essais — sans que Kokaji sache ce que ces noms veulent dire.
    """
    valeur = l.d.get("corpus") or "corpus/"
    if isinstance(valeur, str):
        return (Corpus("reel", l.chemin("corpus", valeur, dossier=True)),)
    if not isinstance(valeur, dict) or not valeur:
        l.faute("corpus", "attendu : un chemin, ou des corpus nommés")
        return (Corpus("reel", l.racine / "corpus"),)

    nommes = []
    for nom, detail in valeur.items():
        ou = f"corpus.{nom}"
        l.slug(ou, str(nom))
        if isinstance(detail, str):
            nommes.append(Corpus(str(nom), l.chemin(ou, detail, dossier=True)))
            continue
        if not isinstance(detail, dict) or not detail.get("chemin"):
            l.faute(ou, "attendu : un chemin, ou une section avec `chemin`")
            continue
        nommes.append(
            Corpus(
                nom=str(nom),
                chemin=l.chemin(f"{ou}.chemin", str(detail["chemin"]), dossier=True),
                cles=tuple(str(c) for c in l.liste(detail, ou, "cles")),
            )
        )
    return tuple(nommes)


def _kata(
    l: _Lecture, statuts_champ: tuple[str, ...], exogene: bool = False
) -> tuple[Kata, ...]:
    brut = l.liste(l.d, "", "kata", obligatoire=True)
    vus: set[str] = set()
    kata: list[Kata] = []

    for rang, item in enumerate(brut):
        ou = f"kata[{rang}]"
        if not isinstance(item, dict):
            l.faute(ou, "attendu : une section")
            continue
        id_kata = l.slug(f"{ou}.id", l.texte(item, ou, "id"))
        if id_kata in vus:
            l.faute(f"{ou}.id", f"id déjà utilisé : {id_kata!r}")
        vus.add(id_kata)
        references, exigences = _herite(l, item, ou, statuts_champ)
        source_brute = l.texte(item, ou, "source") or "."
        # RFC-011 D11.2 — une source `.md` est un texte servi tel quel : le
        # kata est orphelin dans un harness qui, par ailleurs, forge. Dans un
        # harness exogène, tous le sont.
        orphelin = exogene or source_brute.endswith(".md")
        kata.append(
            Kata(
                id=id_kata,
                nom=(nom_kata := l.texte(item, ou, "nom")),
                source=l.chemin(f"{ou}.source", source_brute),
                # Une coupe orpheline n'a pas de livrable déclaré : le texte
                # importé dit ce qu'il dit, et on ne lui invente rien. Le nom
                # tient lieu d'étiquette (RFC-008 §4).
                livrable=(
                    str(item.get("livrable") or "").strip() or nom_kata
                    if orphelin
                    else l.texte(item, ou, "livrable")
                ),
                amont=tuple(l.liste(item, ou, "amont")),
                herite=references,
                exigences=exigences,
                produit=_produit(l, item, ou, statuts_champ),
                emet_options=l.booleen(item, ou, "emet_options"),
                orphelin=orphelin,
                provenance=_provenance_de_kata(l, item, ou, orphelin=orphelin, exogene=exogene),
                raccourci=(triplet := _triplet(l, item, ou))[0],
                intention=triplet[1],
                perception=triplet[2],
                effets=triplet[3],
                verificateurs=(verifs := _verificateurs(l, item, ou)),
                capacites=(capacites := _capacites(l, item, ou)),
                skills=_ids(l, item, ou, "skills"),
            )
        )
        # Interdit n°1, seconde moitié (RFC-016 D16.6) : un effet du monde exige
        # un vérificateur, pas seulement un retour. Sabotage 4 : « sans retour…
        # ni vérificateur ». La première moitié (le retour) est dans `_triplet`.
        if triplet[3].touche_le_monde and not verifs:
            l.faute(
                f"{ou}.trempe.verificateurs",
                "un kata qui agit sur le monde doit déclarer un vérificateur — "
                "on juge le résultat, pas le rapport (interdit n°1, RFC-016 D16.6)",
            )
        # RFC-016 D16.2 — agir sur le monde demande une capacité : sans elle,
        # l'instance n'a rien à mapper sur son agent, et la coupe n'est pas un
        # outil prêt à l'usage.
        if triplet[3].touche_le_monde and not capacites:
            l.faute(
                f"{ou}.capacites",
                "un kata qui agit sur le monde doit requérir au moins une capacité "
                "(ex. `execution_shell`) — RFC-016 D16.2",
            )
        # Un texte ne tient pas de contrat (RFC-011 sabotage 4) : dans un
        # harness natif, un orphelin n'hérite ni ne produit — ce sont les
        # gestes de la réécriture en densho, pas de l'import.
        if orphelin and not exogene and (references or item.get("produit")):
            l.faute(f"{ou}", "un kata orphelin ne tient pas de contrat : un texte servi tel quel n'hérite ni ne produit")

    for rang, k in enumerate(kata):
        for amont in k.amont:
            if amont not in vus:
                l.faute(f"kata[{rang}].amont", f"kata inconnu : {amont!r}")
        if k.herite and not k.amont:
            l.faute(f"kata[{rang}].herite", "hérite sans amont déclaré")
        for reference in k.herite:
            proprietaire = reference.split(".", 1)[0]
            if proprietaire not in k.amont:
                l.faute(
                    f"kata[{rang}].herite",
                    f"{reference!r} : {proprietaire!r} n'est pas un amont de ce kata",
                )
        for reference, _ in k.produit:
            proprietaire = reference.split(".", 1)[0]
            if proprietaire != k.id:
                l.faute(
                    f"kata[{rang}].produit",
                    f"{reference!r} : un kata ne produit que ses propres champs",
                )
    _detecter_cycle(l, kata)
    return tuple(kata)


def _detecter_cycle(l: _Lecture, kata: list[Kata]) -> None:
    amonts = {k.id: [a for a in k.amont if a] for k in kata}
    etat: dict[str, int] = {}

    def descendre(id_kata: str, chemin: list[str]) -> None:
        if etat.get(id_kata) == 2:
            return
        if etat.get(id_kata) == 1:
            boucle = " → ".join(chemin[chemin.index(id_kata) :] + [id_kata])
            l.faute("kata.amont", f"héritage circulaire : {boucle}")
            return
        etat[id_kata] = 1
        for suivant in amonts.get(id_kata, []):
            if suivant in amonts:
                descendre(suivant, chemin + [id_kata])
        etat[id_kata] = 2

    for k in kata:
        descendre(k.id, [])


def _cibles(l: _Lecture) -> tuple[Cible, ...]:
    brut = l.liste(l.d, "", "cibles", obligatoire=True)
    vues: set[str] = set()
    cibles: list[Cible] = []

    for rang, item in enumerate(brut):
        ou = f"cibles[{rang}]"
        if not isinstance(item, dict):
            l.faute(ou, "attendu : une section")
            continue
        id_cible = l.slug(f"{ou}.id", l.texte(item, ou, "id"))
        if id_cible in vues:
            l.faute(f"{ou}.id", f"id déjà utilisé : {id_cible!r}")
        vues.add(id_cible)

        etat_structure = item.get("etat_structure", False)
        if not isinstance(etat_structure, bool):
            l.faute(f"{ou}.etat_structure", "attendu : true ou false")
            etat_structure = False

        packaging = item.get("packaging", "dossier")
        if packaging not in PACKAGINGS:
            l.faute(f"{ou}.packaging", f"attendu : {' | '.join(sorted(PACKAGINGS))}")
            packaging = "dossier"

        disposition, outils, fichiers = _paquet(l, item, ou, packaging)
        cibles.append(
            Cible(
                id=id_cible,
                etat_structure=etat_structure,
                en_tete=str(item.get("en_tete") or ""),
                packaging=packaging,
                disposition=disposition,
                outils=outils,
                fichiers=fichiers,
            )
        )
    return tuple(cibles)


def _chaine(l: _Lecture, kata: tuple[Kata, ...]) -> Chaine:
    bloc = l.bloc("chaine", "chaine")
    noeuds: list[Noeud] = []
    vus: set[str] = set()

    for rang, item in enumerate(l.liste(bloc, "chaine", "noeuds", obligatoire=True)):
        ou = f"chaine.noeuds[{rang}]"
        if not isinstance(item, dict):
            l.faute(ou, "attendu : une section")
            continue
        id_noeud = l.slug(f"{ou}.id", l.texte(item, ou, "id"))
        if id_noeud in vus:
            l.faute(f"{ou}.id", f"id déjà utilisé : {id_noeud!r}")
        vus.add(id_noeud)
        type_noeud = item.get("type")
        if type_noeud not in TYPES_NOEUD:
            l.faute(f"{ou}.type", f"attendu : {' | '.join(sorted(TYPES_NOEUD))}")
        if type_noeud == "kata" and id_noeud not in {k.id for k in kata}:
            l.faute(f"{ou}.id", f"nœud de type kata sans kata déclaré : {id_noeud!r}")
        noeuds.append(Noeud(id=id_noeud, type=str(type_noeud), nom=l.texte(item, ou, "nom")))

    aretes: list[Arete] = []
    for rang, item in enumerate(l.liste(bloc, "chaine", "aretes")):
        ou = f"chaine.aretes[{rang}]"
        if not isinstance(item, dict):
            l.faute(ou, "attendu : une section")
            continue
        de, vers = l.texte(item, ou, "de"), l.texte(item, ou, "vers")
        for extremite, valeur in (("de", de), ("vers", vers)):
            if valeur and valeur not in vus:
                l.faute(f"{ou}.{extremite}", f"nœud inconnu : {valeur!r}")
        # RFC-016 D16.3 — la condition, si elle est là, doit se lire : le dojo
        # l'évaluera mécaniquement, une expression illisible n'a pas sa place.
        condition = str(item.get("condition") or "").strip()
        if condition:
            try:
                parser_condition(condition)
            except ConditionInvalide as err:
                l.faute(f"{ou}.condition", str(err))
        aretes.append(Arete(de=de, vers=vers, label=str(item.get("label") or ""), condition=condition))

    for k in kata:
        if k.id not in vus:
            l.faute("chaine.noeuds", f"kata absent de la chaîne : {k.id!r}")

    cycles = _cycles(l, bloc, tuple(aretes), vus)
    return Chaine(noeuds=tuple(noeuds), aretes=tuple(aretes), cycles=cycles)


def _noeuds_en_cycle(aretes: tuple[Arete, ...]) -> tuple[set[str], dict[str, set[str]]]:
    """Les nœuds pris dans une boucle, et qui atteint qui (RFC-016 D16.4).

    Un nœud est « en cycle » s'il se rejoint lui-même en suivant les arêtes —
    un pas au moins. Deux nœuds sont d'une même boucle s'ils s'atteignent l'un
    l'autre. Les graphes sont minuscules : une fermeture par accessibilité suffit.
    """
    suivants: dict[str, set[str]] = {}
    for a in aretes:
        if a.de and a.vers:
            suivants.setdefault(a.de, set()).add(a.vers)

    def atteints(depart: str) -> set[str]:
        vus_, pile = set(), list(suivants.get(depart, ()))
        while pile:
            n = pile.pop()
            if n in vus_:
                continue
            vus_.add(n)
            pile.extend(suivants.get(n, ()))
        return vus_

    portee = {n: atteints(n) for n in suivants}
    en_cycle = {n for n, accessibles in portee.items() if n in accessibles}
    return en_cycle, portee


def _cycles(
    l: _Lecture, bloc: dict, aretes: tuple[Arete, ...], noeuds: set[str]
) -> tuple[Cycle, ...]:
    """Les boucles déclarées, et la garde du RFC-016 D16.4 : aucune boucle sans
    budget ne passe. Une boucle non déclarée est refusée ; un cycle déclaré qui
    ne boucle pas, ou sans budget, aussi."""
    en_cycle, portee = _noeuds_en_cycle(aretes)
    declares: list[Cycle] = []
    couverts: set[str] = set()

    for rang, item in enumerate(l.liste(bloc, "chaine", "cycles")):
        ou = f"chaine.cycles[{rang}]"
        if not isinstance(item, dict):
            l.faute(ou, "attendu : une section")
            continue
        ids = tuple(str(n) for n in l.liste(item, ou, "noeuds"))
        for n in ids:
            if n not in noeuds:
                l.faute(f"{ou}.noeuds", f"nœud inconnu : {n!r}")
        # Les nœuds déclarés doivent former une vraie boucle : chacun rejoint
        # les autres. Déclarer un cycle qui n'en est pas endort la garde.
        vrais = [n for n in ids if n in noeuds]
        for n in vrais:
            if not all(m == n or m in portee.get(n, set()) for m in vrais):
                l.faute(f"{ou}.noeuds", f"ces nœuds ne forment pas une boucle — {n!r} n'y revient pas")
                break
        budget = _budget(l, item.get("budget"), f"{ou}.budget")
        declares.append(Cycle(noeuds=ids, budget=budget))
        couverts.update(vrais)

    # Interdit n°3 (D16.4) : toute boucle réelle doit être déclarée avec un budget.
    for n in sorted(en_cycle - couverts):
        l.faute(
            "chaine.cycles",
            f"boucle non déclarée passant par {n!r} : un cycle se déclare avec un budget "
            "(RFC-016 D16.4 — aucun cycle sans sortie garantie)",
        )
    return tuple(declares)


def _budget(l: _Lecture, brut, ou: str) -> Budget:
    if brut is None:
        l.faute(ou, "budget absent : un cycle sans budget n'a pas de sortie garantie (D16.4)")
        return Budget()
    if not isinstance(brut, dict):
        l.faute(ou, "attendu : une section (passages, cout)")
        return Budget()
    passages = brut.get("passages")
    if passages is not None and (not isinstance(passages, int) or isinstance(passages, bool) or passages < 1):
        l.faute(f"{ou}.passages", f"attendu : un entier positif — {passages!r}")
        passages = None
    cout = brut.get("cout")
    if cout is not None and (not isinstance(cout, (int, float)) or isinstance(cout, bool) or cout <= 0):
        l.faute(f"{ou}.cout", f"attendu : un nombre positif — {cout!r}")
        cout = None
    budget = Budget(passages=passages, cout=cout)
    if not budget.borne:
        l.faute(ou, "un budget vide ne borne rien : déclare `passages` et/ou `cout`")
    return budget


def _trempe(l: _Lecture) -> Trempe:
    bloc = l.bloc("trempe", "trempe")
    checks = []
    for rang, item in enumerate(l.liste(bloc, "trempe", "checks_session")):
        ou = f"trempe.checks_session[{rang}]"
        if not isinstance(item, dict):
            l.faute(ou, "attendu : une section")
            continue
        for cle in ("id", "type"):
            l.texte(item, ou, cle)
        checks.append(dict(item))

    interdits = l.liste(bloc, "trempe", "vocabulaire_interdit")
    for rang, mot in enumerate(interdits):
        if not isinstance(mot, str) or not mot.strip():
            l.faute(f"trempe.vocabulaire_interdit[{rang}]", "attendu : un texte non vide")

    defaut, par_kata = _justesse(l, bloc)
    return Trempe(
        grille_judge=_grille_judge(l, bloc),
        vocabulaire_interdit=tuple(str(m) for m in interdits),
        registre=l.chemin("trempe.registre", str(bloc.get("registre") or "registre.yaml")),
        checks_session=tuple(checks),
        justesse_defaut=defaut,
        justesse_par_kata=par_kata,
    )


ECHELLE = re.compile(r"^(\d+)-(\d+)$")


def _grille_judge(l: _Lecture, bloc: dict) -> tuple:
    """`trempe.grille_judge` — les critères du judge (RFC-008 §7).

    L'échelle se valide ici, pas au moment de juger : une grille fausse doit
    refuser le harness au chargement, quand on peut encore la corriger — pas
    au milieu d'une campagne de jugement.
    """
    from .modele import Critere

    criteres = []
    vus: set[str] = set()
    for rang, item in enumerate(l.liste(bloc, "trempe", "grille_judge")):
        ou = f"trempe.grille_judge[{rang}]"
        if not isinstance(item, dict):
            l.faute(ou, "attendu : une section")
            continue
        id_critere = l.slug(f"{ou}.id", l.texte(item, ou, "id"))
        if id_critere in vus:
            l.faute(f"{ou}.id", f"id déjà utilisé : {id_critere!r}")
        vus.add(id_critere)
        echelle = str(item.get("echelle") or "")
        trouve = ECHELLE.match(echelle)
        if not trouve or int(trouve.group(1)) >= int(trouve.group(2)):
            l.faute(f"{ou}.echelle", f"attendu : « bas-haut », bornes croissantes — {echelle!r}")
            continue
        criteres.append(
            Critere(id=id_critere, question=l.texte(item, ou, "question"), echelle=echelle)
        )
    return tuple(criteres)


def _taux(l: _Lecture, ou: str, valeur) -> float | None:
    """Un seuil est une proportion : entre 0 et 1, bornes comprises."""
    if not isinstance(valeur, int | float) or isinstance(valeur, bool):
        l.faute(ou, f"attendu : un nombre entre 0 et 1 — {valeur!r}")
        return None
    if not 0 <= valeur <= 1:
        l.faute(ou, f"un seuil est une proportion, entre 0 et 1 — {valeur!r}")
        return None
    return float(valeur)


def _justesse(l: _Lecture, bloc: dict) -> tuple[float, dict[str, float]]:
    """`trempe.justesse` — le seuil du diagnostic de nature (RFC-003 §5.4).

    Absent, le seuil vaut zéro : aucun seuil n'a été posé, et le rapport le dit
    plutôt que d'en supposer un. Kokaji ne se donne pas d'exigence à la place du
    harness (carnet #9).
    """
    donnees = bloc.get("justesse")
    if donnees is None:
        return 0.0, {}
    if not isinstance(donnees, dict):
        l.faute("trempe.justesse", "attendu : une section")
        return 0.0, {}

    defaut = 0.0
    if "defaut" in donnees:
        defaut = _taux(l, "trempe.justesse.defaut", donnees["defaut"]) or 0.0

    par_kata: dict[str, float] = {}
    brut = donnees.get("par_kata") or {}
    if not isinstance(brut, dict):
        l.faute("trempe.justesse.par_kata", "attendu : une section <kata>: <seuil>")
        return defaut, {}
    for kata, valeur in brut.items():
        seuil = _taux(l, f"trempe.justesse.par_kata.{kata}", valeur)
        if seuil is not None:
            par_kata[str(kata)] = seuil
    return defaut, par_kata


def _etat(l: _Lecture) -> Etat:
    bloc = l.bloc("etat", "etat", obligatoire=False)
    defauts = Etat()
    statuts = {}
    for cle, defaut in (
        ("statuts_champ", defauts.statuts_champ),
        ("statuts_hypothese", defauts.statuts_hypothese),
    ):
        valeurs = l.liste(bloc, "etat", cle) if bloc else []
        if not valeurs:
            statuts[cle] = defaut
            continue
        if any(not isinstance(v, str) or not v.strip() for v in valeurs):
            l.faute(f"etat.{cle}", "attendu : des textes non vides")
        statuts[cle] = tuple(str(v) for v in valeurs)

    champs = l.liste(bloc, "etat", "champs") if bloc else []
    if any(not isinstance(v, str) or not v.strip() for v in champs):
        l.faute("etat.champs", "attendu : des textes non vides")
        champs = []
    return Etat(**statuts, champs=tuple(str(v) for v in champs))


# --- RFC-023 — le harness agent ------------------------------------------------

_MARQUEUR = re.compile(r"\{([^{}]*)\}")


def _ids(l: _Lecture, item: dict, ou: str, cle: str) -> tuple[str, ...]:
    """Une liste d'identifiants (slugs), sans doublon."""
    trouves: list[str] = []
    for rang, valeur in enumerate(l.liste(item, ou, cle)):
        situe = f"{ou}.{cle}[{rang}]"
        if not isinstance(valeur, str) or not valeur.strip():
            l.faute(situe, "attendu : un identifiant non vide")
            continue
        valeur = l.slug(situe, valeur.strip())
        if valeur in trouves:
            l.faute(situe, f"déjà cité : {valeur!r}")
            continue
        trouves.append(valeur)
    return tuple(trouves)


def _forme(l: _Lecture, entete: dict) -> str:
    """`harness.forme` — déclarée, jamais déduite (RFC-023 D23.1)."""
    if "forme" not in entete:
        return FORMES[0]
    forme = entete.get("forme")
    if forme not in FORMES:
        l.faute("harness.forme", f"attendu : {' | '.join(FORMES)} — {forme!r}")
        return FORMES[0]
    return forme


def lire_entete_de_skill(texte: str) -> dict | None:
    """L'en-tête YAML d'un fichier au standard Agent Skills, ou None.

    L'en-tête est le bloc encadré par deux lignes `---` en tête de fichier. On
    le lit sans le réécrire : Kokaji transporte le fichier tel quel (D23.2).
    """
    if not texte.startswith("---"):
        return None
    lignes = texte.split("\n")
    if lignes[0].strip() != "---":
        return None
    for rang in range(1, len(lignes)):
        if lignes[rang].strip() == "---":
            try:
                entete = yaml.safe_load("\n".join(lignes[1:rang]))
            except yaml.YAMLError:
                return None
            return entete if isinstance(entete, dict) else None
    return None


def _skills(l: _Lecture) -> tuple[tuple[str, ...], tuple[Skill, ...]]:
    """La section `skills` : le rangement, puis chaque skill (RFC-023 D23.2-3)."""
    bloc = l.bloc("skills", "skills", obligatoire=False)
    if not bloc:
        return (), ()
    for cle in bloc:
        if cle not in ("familles", "liste"):
            l.faute(f"skills.{cle}", "clé inconnue (familles, liste)")

    familles = _ids(l, bloc, "skills", "familles")
    brut = l.liste(bloc, "skills", "liste")
    if brut and not familles:
        l.faute("skills.familles", "attendu : le rangement des skills, une famille au moins (D23.3)")

    vus: set[str] = set()
    skills: list[Skill] = []
    for rang, item in enumerate(brut):
        ou = f"skills.liste[{rang}]"
        if not isinstance(item, dict):
            l.faute(ou, "attendu : une section (id, famille, source)")
            continue
        id_skill = l.slug(f"{ou}.id", l.texte(item, ou, "id"))
        if id_skill in vus:
            l.faute(f"{ou}.id", f"id déjà utilisé : {id_skill!r}")
        vus.add(id_skill)
        famille = l.texte(item, ou, "famille")
        if famille and familles and famille not in familles:
            l.faute(f"{ou}.famille", f"hors du rangement `skills.familles` : {famille!r}")
        source_brute = l.texte(item, ou, "source")
        source = l.chemin(f"{ou}.source", source_brute or ".")
        description = ""
        if source_brute and source.is_file():
            entete = lire_entete_de_skill(source.read_text(encoding="utf-8"))
            if entete is None:
                l.faute(f"{ou}.source", "attendu : un en-tête YAML entre deux lignes `---` (standard Agent Skills)")
            else:
                if str(entete.get("name") or "").strip() != id_skill:
                    l.faute(f"{ou}.source", f"le `name` de l'en-tête doit valoir l'id déclaré : {entete.get('name')!r} ≠ {id_skill!r}")
                description = str(entete.get("description") or "").strip()
                if not description:
                    l.faute(f"{ou}.source", "la `description` de l'en-tête est vide — c'est par elle que l'hôte charge le skill")
        skills.append(Skill(id=id_skill, famille=famille, source=source, description=description))
    return familles, tuple(skills)


def _orchestrateur(l: _Lecture) -> Orchestrateur | None:
    """La section `orchestrateur` (RFC-023 D23.5)."""
    bloc = l.bloc("orchestrateur", "orchestrateur", obligatoire=False)
    if not bloc:
        return None
    return Orchestrateur(
        nom=l.texte(bloc, "orchestrateur", "nom"),
        description=l.texte(bloc, "orchestrateur", "description"),
        source=l.chemin("orchestrateur.source", l.texte(bloc, "orchestrateur", "source") or "."),
        outils=_ids(l, bloc, "orchestrateur", "outils"),
        skills=_ids(l, bloc, "orchestrateur", "skills"),
    )


def _chemin_de_paquet(l: _Lecture, ou: str, valeur, marqueurs: tuple[str, ...]) -> str:
    """Un chemin dans le paquet : relatif, sans évasion, aux seuls marqueurs admis."""
    if not isinstance(valeur, str) or not valeur.strip():
        l.faute(ou, "attendu : un chemin relatif non vide")
        return ""
    chemin = valeur.strip()
    if chemin.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", chemin):
        l.faute(ou, f"chemin absolu refusé : {chemin!r}")
        return ""
    if any(partie in ("..", "") for partie in chemin.replace("\\", "/").split("/")):
        l.faute(ou, f"le chemin sort du paquet ou contient un segment vide : {chemin!r}")
        return ""
    for marqueur in _MARQUEUR.findall(chemin):
        if marqueur not in marqueurs:
            l.faute(ou, f"marqueur inconnu ici : {{{marqueur}}} (admis : {', '.join('{' + m + '}' for m in marqueurs) or 'aucun'})")
            return ""
    return chemin


def _paquet(
    l: _Lecture, item: dict, ou: str, packaging: str
) -> tuple[tuple[tuple[str, str], ...], tuple[tuple[str, str], ...], tuple[FichierHote, ...]]:
    """La disposition, les outils et les fichiers d'une cible `agent` (D23.6-7)."""
    cles = ("disposition", "outils", "fichiers")
    if packaging != "agent":
        for cle in cles:
            if cle in item:
                l.faute(f"{ou}.{cle}", "réservé à une cible `packaging: agent`")
        return (), (), ()

    brut = item.get("disposition")
    disposition: list[tuple[str, str]] = []
    if not isinstance(brut, dict):
        l.faute(f"{ou}.disposition", f"attendu : une section ({', '.join(PIECES_DU_PAQUET)})")
        brut = {}
    for cle in brut:
        if cle not in PIECES_DU_PAQUET:
            l.faute(f"{ou}.disposition.{cle}", f"pièce inconnue (attendu : {', '.join(PIECES_DU_PAQUET)})")
    exiges = {"orchestrateur": (), "skill": ("skill",), "coupe": ("kata",)}
    for piece in PIECES_DU_PAQUET:
        situe = f"{ou}.disposition.{piece}"
        if piece not in brut:
            l.faute(situe, "pièce absente")
            continue
        admis = ("harness",) + exiges[piece]
        chemin = _chemin_de_paquet(l, situe, brut[piece], admis)
        for requis in exiges[piece]:
            if chemin and f"{{{requis}}}" not in chemin:
                l.faute(situe, f"le chemin doit porter {{{requis}}} — sinon toutes ces pièces tomberaient au même endroit")
                chemin = ""
        if chemin:
            disposition.append((piece, chemin))

    outils: list[tuple[str, str]] = []
    brut_outils = item.get("outils") or {}
    if not isinstance(brut_outils, dict):
        l.faute(f"{ou}.outils", "attendu : une section <capacité>: <nom chez l'hôte>")
        brut_outils = {}
    for capacite, nom in brut_outils.items():
        if not isinstance(nom, str) or not nom.strip():
            l.faute(f"{ou}.outils.{capacite}", "attendu : le nom de l'outil chez l'hôte")
            continue
        outils.append((str(capacite), nom.strip()))

    fichiers: list[FichierHote] = []
    for rang, f in enumerate(l.liste(item, ou, "fichiers")):
        situe = f"{ou}.fichiers[{rang}]"
        if not isinstance(f, dict):
            l.faute(situe, "attendu : une section (source, vers)")
            continue
        source = l.chemin(f"{situe}.source", l.texte(f, situe, "source") or ".")
        vers = _chemin_de_paquet(l, f"{situe}.vers", f.get("vers"), ())
        if vers:
            fichiers.append(FichierHote(source=source, vers=vers))

    # Deux pièces au même chemin s'écraseraient sans bruit : on le refuse ici,
    # sur ce qui se compare sans forger (les fichiers d'hôte et l'orchestrateur
    # sont des chemins fixes ; les motifs se comparent tels quels).
    vus: dict[str, str] = {}
    for nom, chemin in [(f"disposition.{p}", c) for p, c in disposition] + [
        (f"fichiers[{r}]", f.vers) for r, f in enumerate(fichiers)
    ]:
        if chemin in vus:
            l.faute(f"{ou}.{nom}", f"même chemin que {vus[chemin]} : {chemin!r}")
        vus.setdefault(chemin, nom)

    return tuple(disposition), tuple(outils), tuple(fichiers)


def _croiser_forme(
    l: _Lecture,
    forme: str,
    kata: tuple[Kata, ...],
    cibles: tuple[Cible, ...],
    skills: tuple[Skill, ...],
    orchestrateur: Orchestrateur | None,
) -> None:
    """Les règles que la forme arme, et les références aux skills (D23.1-2, D23.5-6)."""
    connus = {s.id for s in skills}
    for rang, k in enumerate(kata):
        for id_skill in k.skills:
            if id_skill not in connus:
                l.faute(f"kata[{rang}].skills", f"skill non déclaré : {id_skill!r}")
    if orchestrateur:
        for id_skill in orchestrateur.skills:
            if id_skill not in connus:
                l.faute("orchestrateur.skills", f"skill non déclaré : {id_skill!r}")

    paquets = [(r, c) for r, c in enumerate(cibles) if c.packaging == "agent"]
    if forme != "agent":
        # Rien ne bascule de forme sans qu'on l'ait dit (D23.1).
        if orchestrateur:
            l.faute("orchestrateur", "réservé à un harness `forme: agent` — la forme se déclare")
        for rang, _ in paquets:
            l.faute(f"cibles[{rang}].packaging", "`agent` est réservé à un harness `forme: agent`")
        return

    if orchestrateur is None:
        l.faute("orchestrateur", "section absente — un harness `agent` a un orchestrateur")
    if not skills:
        l.faute("skills", "un harness `agent` déclare au moins un skill")
    if not paquets:
        l.faute("cibles", "un harness `agent` déclare au moins une cible `packaging: agent`")
    if orchestrateur:
        for rang, cible in paquets:
            for outil in orchestrateur.outils:
                if not cible.outil_de(outil):
                    l.faute(f"cibles[{rang}].outils", f"l'outil {outil!r} de l'orchestrateur n'a pas de nom chez cet hôte")
