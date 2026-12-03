"""La forge — build multi-cibles (SPECS §4).

`dist/` est un produit : rien ne s'y édite à la main, tout s'y régénère (R4.1).
La forge y écrit les coupes de chaque cible, leur estampille, et le relevé de ce
qui a changé depuis la forge précédente.
"""

from __future__ import annotations

import difflib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from ..hds import Harness
from ..trempe.statique import TrempeEchouee, verifier
from .coupe import Coupe, Estampille, ForgeImpossible, charger_registre, forger
from .paquet import ESTAMPILLES, chemin_de, forger_orchestrateur

__all__ = [
    "Coupe",
    "Estampille",
    "ForgeImpossible",
    "Resultat",
    "TrempeEchouee",
    "forger_harness",
]

SORTIE_DEFAUT = Path("dist/coupes")


@dataclass(frozen=True)
class Changement:
    cible: str
    kata: str
    etat: str  # nouveau | modifie | inchange
    diff: str = ""
    # RFC-023 D23.4 — les skills dont l'empreinte a changé depuis la forge
    # précédente : ce qui a périmé cette coupe, quand son densho n'a pas bougé.
    skills: tuple[str, ...] = ()


@dataclass(frozen=True)
class Resultat:
    racine: Path
    coupes: tuple[Coupe, ...]
    changements: tuple[Changement, ...]
    # Ce que la forge signale sans refuser — un skill que personne ne cite
    # (RFC-023 D23.2) : l'hôte peut le charger seul, sur sa description.
    signalements: tuple[str, ...] = ()

    @property
    def modifiees(self) -> tuple[Changement, ...]:
        return tuple(c for c in self.changements if c.etat != "inchange")


def forger_harness(
    harness: Harness,
    sortie: Path | str = SORTIE_DEFAUT,
    cibles: tuple[str, ...] = (),
    trempe: bool = True,
) -> Resultat:
    """Forge toutes les coupes d'un harness, ou seulement celles des cibles données.

    Les coupes sont assemblées en mémoire, trempées, puis écrites. Une anomalie
    bloque la forge (SPECS §5) : `dist/` ne reçoit jamais une coupe fautive.
    """
    retenues = harness.cibles
    if cibles:
        inconnues = sorted(set(cibles) - {c.id for c in harness.cibles})
        if inconnues:
            raise ForgeImpossible(f"cible(s) inconnue(s) : {', '.join(inconnues)}")
        retenues = tuple(c for c in harness.cibles if c.id in cibles)

    template = harness.template.read_text(encoding="utf-8")
    registre = charger_registre(harness.trempe.registre)

    # L'id du harness préfixe la sortie : deux harness forgés côte à côte ne se
    # recouvrent jamais (R2.2).
    racine = Path(sortie) / harness.id
    produites: list[Coupe] = []

    for cible in retenues:
        for kata in harness.kata:
            produites.append(forger(harness, kata, cible, template, registre))

    # La trempe statique ne s'applique qu'à ce que la forge a assemblé : un
    # texte importé tel quel n'a rien promis qu'elle sache vérifier, et la
    # refuser ferait de l'import un citoyen de seconde zone au lieu d'un
    # arrivant honnête. Elle s'allumera à N4, quand la forge régénérera
    # (RFC-008 §3).
    # RFC-023 D23.5 — l'orchestrateur de chaque paquet, assemblé en mémoire et
    # trempé comme une coupe : son texte est servi, il obéit aux mêmes interdits.
    orchestrateurs = {
        cible.id: forger_orchestrateur(harness, cible)
        for cible in retenues
        if cible.packaging == "agent"
    }

    if trempe and not harness.exogene:
        a_tremper = list(produites) + [
            Coupe(kata="orchestrateur", cible=c, texte=t, estampille=None)
            for c, t in orchestrateurs.items()
        ]
        anomalies = verifier(harness, a_tremper, registre)
        if anomalies:
            raise TrempeEchouee(anomalies)

    changements: list[Changement] = []
    for cible in retenues:
        coupes = [c for c in produites if c.cible == cible.id]
        dossier = racine / cible.id
        if cible.packaging == "agent":
            changements += _ecrire_paquet(harness, cible, dossier, coupes, orchestrateurs[cible.id])
            continue
        dossier.mkdir(parents=True, exist_ok=True)
        for coupe in coupes:
            changements.append(_ecrire(dossier, coupe))

    _ecrire_changements(racine, changements)
    return Resultat(
        racine=racine,
        coupes=tuple(produites),
        changements=tuple(changements),
        signalements=_signalements(harness),
    )


def _signalements(harness: Harness) -> tuple[str, ...]:
    cites = {s for k in harness.kata for s in k.skills}
    if harness.orchestrateur:
        cites |= set(harness.orchestrateur.skills)
    return tuple(
        f"skill {s.id!r} : aucun kata ni l'orchestrateur ne le cite — "
        "seul l'hôte le chargera, sur sa description"
        for s in harness.skills
        if s.id not in cites
    )


def _skills_perimes(ancienne: dict | None, coupe: Coupe) -> tuple[str, ...]:
    """Les skills dont l'empreinte diffère entre l'ancienne estampille et la neuve."""
    avant = dict((ancienne or {}).get("skills") or {})
    apres = dict(coupe.estampille.skills) if coupe.estampille else {}
    return tuple(sorted(i for i in set(avant) | set(apres) if avant.get(i) != apres.get(i)))


def _ecrire_paquet(
    harness: Harness, cible, dossier: Path, coupes: list[Coupe], orchestrateur: str
) -> list[Changement]:
    """Reconstruit le paquet d'une cible `agent` (RFC-023 D23.6).

    Le dossier est vidé puis réécrit : une pièce retirée de la source ne doit
    pas survivre dans le paquet. Les anciennes coupes et estampilles sont lues
    d'abord, pour que le relevé dise ce qui a changé et quel skill l'a périmé.
    """
    anciens: dict[str, str] = {}
    anciennes_estampilles: dict = {}
    for coupe in coupes:
        fichier = dossier / chemin_de(cible, "coupe", harness=harness.id, kata=coupe.kata)
        if fichier.is_file():
            anciens[coupe.kata] = fichier.read_text(encoding="utf-8")
    if (dossier / ESTAMPILLES).is_file():
        anciennes_estampilles = json.loads((dossier / ESTAMPILLES).read_text(encoding="utf-8"))
    if dossier.exists():
        shutil.rmtree(dossier)
    dossier.mkdir(parents=True)

    def poser(chemin: str, texte: str) -> None:
        cible_fichier = dossier / chemin
        cible_fichier.parent.mkdir(parents=True, exist_ok=True)
        cible_fichier.write_text(texte, encoding="utf-8")

    poser(chemin_de(cible, "orchestrateur", harness=harness.id), orchestrateur)
    for skill in harness.skills:
        # Le fichier du skill voyage tel quel : Kokaji n'en réécrit pas l'en-tête.
        poser(
            chemin_de(cible, "skill", harness=harness.id, skill=skill.id),
            skill.source.read_text(encoding="utf-8"),
        )
    changements = []
    estampilles = {}
    for coupe in coupes:
        poser(chemin_de(cible, "coupe", harness=harness.id, kata=coupe.kata), coupe.texte)
        estampilles[coupe.kata] = coupe.estampille.as_dict()
        etat, diff = _comparer(anciens.get(coupe.kata), coupe.texte, coupe.kata)
        changements.append(
            Changement(
                cible=coupe.cible,
                kata=coupe.kata,
                etat=etat,
                diff=diff,
                skills=_skills_perimes(anciennes_estampilles.get(coupe.kata), coupe),
            )
        )
    for fichier in cible.fichiers:
        # Copié, jamais exécuté ni interprété (D23.7).
        destination = dossier / fichier.vers
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(fichier.source, destination)
    poser(ESTAMPILLES, json.dumps(estampilles, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return changements


def _comparer(ancien: str | None, nouveau: str, nom: str) -> tuple[str, str]:
    if ancien is None:
        return "nouveau", ""
    if ancien == nouveau:
        return "inchange", ""
    return "modifie", "".join(
        difflib.unified_diff(
            ancien.splitlines(keepends=True),
            nouveau.splitlines(keepends=True),
            fromfile=f"{nom} (forge précédente)",
            tofile=f"{nom} (cette forge)",
            n=2,
        )
    )


def _ecrire(dossier: Path, coupe: Coupe) -> Changement:
    fichier = dossier / f"{coupe.kata}.md"
    ancien = fichier.read_text(encoding="utf-8") if fichier.is_file() else None
    json_ancien = dossier / f"{coupe.kata}.json"
    ancienne_estampille = (
        json.loads(json_ancien.read_text(encoding="utf-8")) if json_ancien.is_file() else None
    )

    if ancien is None:
        etat, diff = "nouveau", ""
    elif ancien == coupe.texte:
        etat, diff = "inchange", ""
    else:
        etat = "modifie"
        diff = "".join(
            difflib.unified_diff(
                ancien.splitlines(keepends=True),
                coupe.texte.splitlines(keepends=True),
                fromfile=f"{fichier.name} (forge précédente)",
                tofile=f"{fichier.name} (cette forge)",
                n=2,
            )
        )

    fichier.write_text(coupe.texte, encoding="utf-8")
    # L'estampille en JSON : c'est elle que la passerelle lit pour identifier
    # les ha (§3 R3.3).
    (dossier / f"{coupe.kata}.json").write_text(
        json.dumps(coupe.estampille.as_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return Changement(
        cible=coupe.cible,
        kata=coupe.kata,
        etat=etat,
        diff=diff,
        skills=_skills_perimes(ancienne_estampille, coupe),
    )


def _ecrire_changements(racine: Path, changements: list[Changement]) -> None:
    """Le relevé de forge — R4.3, changelog par diff de source."""
    modifiees = [c for c in changements if c.etat != "inchange"]
    lignes = ["# Relevé de forge", ""]

    if not modifiees:
        lignes.append("Aucune coupe n'a changé depuis la forge précédente.")
    else:
        for c in modifiees:
            lignes.append(f"## {c.cible}/{c.kata} — {c.etat}")
            lignes.append("")
            if c.skills:
                lignes.append(f"Skill(s) qui l'ont périmée : {', '.join(c.skills)}.")
                lignes.append("")
            if c.diff:
                lignes += ["```diff", c.diff.rstrip("\n"), "```", ""]

    racine.mkdir(parents=True, exist_ok=True)
    (racine / "CHANGEMENTS.md").write_text("\n".join(lignes).rstrip() + "\n", encoding="utf-8")
