"""Le paquet d'un harness agent — RFC-023 D23.5 à D23.7.

Une cible `packaging: agent` ne livre pas une coupe par kata dans un dossier
plat : elle livre une **arborescence** pour un hôte d'agent. L'orchestrateur,
les skills atomiques, une coupe compilée par kata et les fichiers d'hôte, rangés
là où la `disposition` de la cible le dit. Kokaji ne connaît aucun hôte.

Trois règles tiennent le paquet :

- **déterministe** (R4.1) : rien d'horodaté, rien d'aléatoire, et le dossier de
  la cible est reconstruit à chaque forge — une pièce retirée de la source ne
  survit pas dans le paquet ;
- **la table de l'orchestrateur est engendrée** depuis le manifest, jamais
  tenue à la main (`{{ table_des_kata }}`, D23.5) ;
- **un fichier d'hôte est copié, jamais exécuté** (D23.7) : un harness se charge
  comme une donnée.
"""

from __future__ import annotations

import json
import re

from ..hds import Cible, Harness
from .coupe import ForgeImpossible

VARIABLE_TABLE = re.compile(r"\{\{\s*table_des_kata\s*\}\}")
VARIABLE = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")

# Les estampilles des coupes compilées : rangées à part, sous un nom qui ne
# collisionne avec aucune disposition raisonnable, pour que la capture d'un
# passage rapporté sache ce qui a servi.
ESTAMPILLES = ".kokaji/estampilles.json"


def chemin_de(cible: Cible, piece: str, **marqueurs: str) -> str:
    """Le chemin d'une pièce dans le paquet, marqueurs résolus."""
    motif = cible.chemin_de(piece)
    return re.sub(r"\{([a-z]+)\}", lambda m: marqueurs[m.group(1)], motif)


def _cellule(valeurs) -> str:
    texte = ", ".join(str(v) for v in valeurs if str(v))
    return texte.replace("|", "\\|") or "—"


def table_des_kata(harness: Harness, cible: Cible) -> str:
    """La table que l'orchestrateur lit pour choisir l'étape (D23.5).

    Chaque kata : son nom, son livrable, ses amont, la suite habituelle que la
    chaîne déclare (conditions comprises, transportées et jamais évaluées), ce
    qu'il exige, ce qu'il fournit, et l'adresse de sa forme dans le paquet.
    """
    lignes = [
        "| Étape | Nom | Livrable | Amont | Suite habituelle | Exige | Fournit | Forme à lire |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for kata in harness.kata:
        suites = []
        for arete in harness.chaine.aretes:
            if arete.de != kata.id:
                continue
            suite = arete.vers
            if arete.condition:
                suite += f" (si {arete.condition})"
            suites.append(suite)
        exige = [
            f"{r} (au moins {kata.exigences[r]})" if r in kata.exigences else r
            for r in kata.herite
        ]
        fournit = [f"{r} ({statut})" for r, statut in kata.produit]
        forme = chemin_de(cible, "coupe", harness=harness.id, kata=kata.id)
        lignes.append(
            "| "
            + " | ".join(
                [
                    kata.id,
                    _cellule([kata.nom]),
                    _cellule([kata.livrable]),
                    _cellule(kata.amont),
                    _cellule(suites),
                    _cellule(exige),
                    _cellule(fournit),
                    f"`{forme}`",
                ]
            )
            + " |"
        )
    cycles = [
        " → ".join(c.noeuds)
        + " ("
        + ", ".join(
            x
            for x in (
                f"au plus {c.budget.passages} passages" if c.budget.passages is not None else "",
                f"coût au plus {c.budget.cout}" if c.budget.cout is not None else "",
            )
            if x
        )
        + ")"
        for c in harness.chaine.cycles
    ]
    texte = "\n".join(lignes)
    if cycles:
        texte += "\n\nBoucles déclarées : " + " ; ".join(cycles) + "."
    return texte


def _yaml_texte(valeur: str) -> str:
    """Un texte YAML sur une ligne, toujours entre guillemets — sans surprise."""
    return json.dumps(" ".join(valeur.split()), ensure_ascii=False)


def forger_orchestrateur(harness: Harness, cible: Cible) -> str:
    """Le fichier de l'orchestrateur : un en-tête écrit par la forge, puis sa source.

    L'en-tête porte `name`, `description` et `tools` — les outils traduits dans
    le vocabulaire de l'hôte par la cible (D23.6). Le corps est la source, où
    seule `{{ table_des_kata }}` se résout ; toute autre variable arrête la forge.
    """
    orchestrateur = harness.orchestrateur
    if orchestrateur is None:  # la validation l'exige en forme agent
        raise ForgeImpossible("forme agent sans orchestrateur")
    corps = orchestrateur.source.read_text(encoding="utf-8").strip()
    corps = VARIABLE_TABLE.sub(lambda _m: table_des_kata(harness, cible), corps)
    restantes = sorted(set(VARIABLE.findall(corps)))
    if restantes:
        raise ForgeImpossible(
            f"orchestrateur : variable(s) sans valeur — {', '.join(restantes)} "
            "(seule {{ table_des_kata }} se résout ici)"
        )
    # Une liste en blocs plutôt qu'en crochets : la trempe lit tout crochet
    # comme un marqueur de gabarit oublié, et elle a raison de le faire.
    outils = [f"  - {_yaml_texte(cible.outil_de(o))}" for o in orchestrateur.outils]
    entete = "\n".join(
        [
            "---",
            f"name: {_yaml_texte(orchestrateur.nom)}",
            f"description: {_yaml_texte(orchestrateur.description)}",
            "tools:" if outils else "tools: []",
            *outils,
            "---",
        ]
    )
    return f"{entete}\n\n{corps}\n"
