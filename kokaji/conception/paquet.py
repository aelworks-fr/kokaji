"""Importer un paquet existant — RFC-023 D23.9.

`kokaji paquet importer <dossier>` lit une arborescence au standard Agent
Skills (des `SKILL.md`, un fichier d'agent) et **rend une proposition**, sans
rien écrire : à l'auteur de l'éprouver, puis de la sceller.

Ce qui ne se déduit pas n'est jamais inventé (même règle que la semence de cas,
RFC-020 D20.4) : la famille d'un skill inconnu est `a-ranger`, les capacités
derrière les outils de l'hôte restent vides, la liste des skills de chaque kata
n'est pas devinée. Chaque trou est nommé dans `a_ecrire`.

Un paquet que Kokaji a lui-même forgé se relit sans perte : la table des kata
engendrée redevient `{{ table_des_kata }}`, et, le harness donné, les familles
et les capacités connues sont reprises telles quelles.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from ..hds import Harness
from ..hds.manifest import lire_entete_de_skill

__all__ = ["A_RANGER", "Import", "PaquetIllisible", "en_yaml", "importer_paquet"]

A_RANGER = "a-ranger"
# L'en-tête de la table que la forge engendre (kokaji/forge/paquet.py).
ENTETE_DE_TABLE = "| Étape | Nom | Livrable | Amont |"


class PaquetIllisible(ValueError):
    """Un dossier qui ne se lit pas comme un paquet."""


@dataclass(frozen=True)
class Import:
    proposition: dict
    a_ecrire: tuple[str, ...] = field(default_factory=tuple)


def _corps(texte: str) -> str:
    """Le texte sous l'en-tête `---` … `---`, sans les lignes vides de tête."""
    lignes = texte.split("\n")
    for rang in range(1, len(lignes)):
        if lignes[rang].strip() == "---":
            return "\n".join(lignes[rang + 1 :]).lstrip("\n")
    return texte


def _rendre_la_variable(corps: str) -> tuple[str, bool]:
    """Remplace la table engendrée par sa variable — un paquet forgé se relit."""
    lignes = corps.split("\n")
    debut = next((i for i, ligne in enumerate(lignes) if ligne.startswith(ENTETE_DE_TABLE)), None)
    if debut is None:
        return corps, False
    fin = debut
    while fin < len(lignes) and lignes[fin].startswith("|"):
        fin += 1
    # La ligne des boucles déclarées suit la table, après une ligne vide.
    if fin + 1 < len(lignes) and lignes[fin] == "" and lignes[fin + 1].startswith("Boucles déclarées"):
        fin += 2
    return "\n".join([*lignes[:debut], "{{ table_des_kata }}", *lignes[fin:]]), True


def _trouver_l_agent(dossier: Path, agent: Path | None) -> Path | None:
    if agent is not None:
        chemin = agent if agent.is_absolute() else dossier / agent
        if not chemin.is_file():
            raise PaquetIllisible(f"fichier d'agent absent : {chemin}")
        return chemin
    candidats = sorted(
        {
            *dossier.rglob("*.agent.md"),
            *(p for p in (dossier / "agents").glob("*.md") if p.is_file()),
        }
    )
    if len(candidats) > 1:
        noms = ", ".join(str(c.relative_to(dossier)) for c in candidats)
        raise PaquetIllisible(f"plusieurs fichiers d'agent ({noms}) — désigne le bon avec --agent")
    return candidats[0] if candidats else None


def importer_paquet(
    dossier: Path, harness: Harness | None = None, agent: Path | None = None, source: str = ""
) -> Import:
    """La proposition qu'un paquet appelle, et ce qui reste à écrire."""
    dossier = Path(dossier)
    if not dossier.is_dir():
        raise PaquetIllisible(f"pas un dossier : {dossier}")
    provenance = {"source": source.strip() or dossier.name}
    a_ecrire: list[str] = []
    connus = {s.id: s for s in harness.skills} if harness else {}

    liste: list[dict] = []
    importe: dict[str, dict] = {}
    for fichier in sorted(dossier.rglob("SKILL.md")):
        if ".kokaji" in fichier.relative_to(dossier).parts:
            continue
        texte = fichier.read_text(encoding="utf-8")
        entete = lire_entete_de_skill(texte) or {}
        id_skill = str(entete.get("name") or "").strip() or fichier.parent.name
        if not entete.get("name"):
            a_ecrire.append(f"skills.{id_skill} : l'en-tête n'a pas de `name` — l'id vient du dossier")
        famille = connus[id_skill].famille if id_skill in connus else A_RANGER
        liste.append({"id": id_skill, "famille": famille, "texte": texte})
        importe[f"skill.{id_skill}"] = dict(provenance)

    familles = list(harness.familles) if harness else []
    if any(s["famille"] == A_RANGER for s in liste):
        familles.append(A_RANGER)
        a_ecrire.append(
            f"skills.familles : le rangement — les skills en `{A_RANGER}` attendent leur famille (D23.3)"
        )
    proposition: dict = {}
    if liste:
        proposition["skills"] = {"familles": familles, "liste": liste}
        a_ecrire.append("kata[].skills : quels skills chaque kata mobilise — rien ne le dit dans un paquet")

    chemin = _trouver_l_agent(dossier, agent)
    if chemin is not None:
        texte = chemin.read_text(encoding="utf-8")
        entete = lire_entete_de_skill(texte) or {}
        corps, rendue = _rendre_la_variable(_corps(texte))
        if not rendue:
            a_ecrire.append(
                "orchestrateur.texte : placer `{{ table_des_kata }}` — la table des kata est engendrée, "
                "jamais tenue à la main (D23.5)"
            )
        outils_hote = entete.get("tools") or []
        outils_hote = [outils_hote] if isinstance(outils_hote, str) else list(outils_hote)
        inverse = {}
        for cible in harness.cibles if harness else ():
            if cible.packaging == "agent":
                inverse.update({nom: capacite for capacite, nom in cible.outils})
        outils = [inverse[o] for o in outils_hote if o in inverse]
        inconnus = [str(o) for o in outils_hote if o not in inverse]
        if inconnus:
            a_ecrire.append(
                f"orchestrateur.outils : la capacité derrière chaque outil de l'hôte ({', '.join(inconnus)}), "
                "et son nom dans `cibles[].outils`"
            )
        orchestrateur = {
            "nom": str(entete.get("name") or "").strip() or chemin.stem,
            "description": str(entete.get("description") or "").strip() or "à écrire",
            "outils": outils,
            "texte": corps if corps.endswith("\n") else corps + "\n",
        }
        if harness and harness.orchestrateur:
            orchestrateur["skills"] = list(harness.orchestrateur.skills)
        else:
            a_ecrire.append("orchestrateur.skills : les skills que l'orchestrateur mobilise lui-même")
        proposition["orchestrateur"] = orchestrateur
        importe["orchestrateur"] = dict(provenance)
    else:
        a_ecrire.append("orchestrateur : aucun fichier d'agent trouvé — à écrire, ou à désigner avec --agent")

    if not liste and chemin is None:
        raise PaquetIllisible(f"ni SKILL.md ni fichier d'agent sous {dossier}")
    if importe:
        proposition["importe"] = importe
    return Import(proposition=proposition, a_ecrire=tuple(a_ecrire))


class _Lisible(yaml.SafeDumper):
    """Les textes de plusieurs lignes en bloc littéral : un SKILL.md se relit tel quel."""


def _texte(dumper: yaml.SafeDumper, valeur: str):
    style = "|" if "\n" in valeur else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", valeur, style=style)


_Lisible.add_representer(str, _texte)


def en_yaml(proposition: dict) -> str:
    return yaml.dump(proposition, Dumper=_Lisible, allow_unicode=True, sort_keys=False, width=100)
