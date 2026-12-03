"""Le harness agent : la forme, les skills, l'orchestrateur, le paquet (RFC-023).

Lot A — le manifest. Les harness de test sont structurels, sans domaine
(SPECS §0) ; le seul harness nommé est la variante agent de l'Atelier, qui vit
hors des tests. Chaque sabotage de la RFC qui touche le manifest a ici son test,
et chacun a été vu refuser en retirant la garde qu'il attaque.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kokaji.hds import ManifestInvalide, charger

RACINE_PRODUIT = Path(__file__).resolve().parents[1]

AGENT = """
harness:
  id: h
  nom: H
  version: 0.1.0
  langue: fr
  domaine: un domaine quelconque
  forme: agent
skills:
  familles: [f1, f2]
  liste:
    - { id: s1, famille: f1, source: skills/s1/SKILL.md }
    - { id: s2, famille: f2, source: skills/s2/SKILL.md }
orchestrateur:
  nom: O
  description: un orchestrateur
  source: agent/o.md
  outils: [lecture]
  skills: [s2]
kata:
  - id: k1
    nom: K1
    source: kata/k1.yaml
    livrable: L1
    amont: []
    herite: []
    produit:
      - k1.c1: fait_etabli
    skills: [s1, s2]
chaine:
  noeuds:
    - { id: k1, type: kata, nom: K1 }
  aretes: []
template: template.md
cibles:
  - id: paquet
    etat_structure: false
    en_tete: H
    packaging: agent
    disposition:
      orchestrateur: agents/{harness}.md
      skill: skills/{skill}/SKILL.md
      coupe: compile/{kata}.md
    outils: { lecture: lire }
    fichiers:
      - { source: hote/x.json, vers: x.json }
trempe:
  vocabulaire_interdit: []
  registre: registre.yaml
  checks_session: []
personas: personas/
corpus: corpus/
"""


def _skill(nom: str, description: str = "une description") -> str:
    return f"---\nname: {nom}\ndescription: {description}\n---\n\n# {nom}\n\nCorps.\n"


def _ecrire(racine: Path, manifest: str = AGENT, skills: dict | None = None) -> Path:
    for d in ("kata", "personas", "corpus", "agent", "hote"):
        (racine / d).mkdir(parents=True, exist_ok=True)
    (racine / "template.md").write_text("{{ role }}\n\n{{ skills }}", encoding="utf-8")
    (racine / "registre.yaml").write_text("kata: {}", encoding="utf-8")
    (racine / "kata" / "k1.yaml").write_text("role: r", encoding="utf-8")
    (racine / "agent" / "o.md").write_text("Tu orchestres.", encoding="utf-8")
    (racine / "hote" / "x.json").write_text("{}", encoding="utf-8")
    for nom, texte in (skills if skills is not None else {"s1": _skill("s1"), "s2": _skill("s2")}).items():
        (racine / "skills" / nom).mkdir(parents=True, exist_ok=True)
        (racine / "skills" / nom / "SKILL.md").write_text(texte, encoding="utf-8")
    (racine / "harness.yaml").write_text(manifest, encoding="utf-8")
    return racine


class Bac(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.racine = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def fautes(self, manifest: str = AGENT, **kw) -> str:
        _ecrire(self.racine, manifest, **kw)
        with self.assertRaises(ManifestInvalide) as capture:
            charger(self.racine)
        return "\n".join(str(f) for f in capture.exception.fautes)


class FormeAgentValide(Bac):
    def test_un_harness_agent_se_charge(self):
        h = charger(_ecrire(self.racine))
        self.assertEqual(h.forme, "agent")
        self.assertEqual(h.familles, ("f1", "f2"))
        self.assertEqual([s.id for s in h.skills], ["s1", "s2"])
        self.assertEqual(h.skill_par_id("s1").description, "une description")
        self.assertEqual(h.kata_par_id("k1").skills, ("s1", "s2"))
        self.assertEqual(h.orchestrateur.outils, ("lecture",))
        paquet = h.cible_par_id("paquet")
        self.assertEqual(paquet.chemin_de("coupe"), "compile/{kata}.md")
        self.assertEqual(paquet.outil_de("lecture"), "lire")
        self.assertEqual(paquet.fichiers[0].vers, "x.json")

    def test_sans_forme_un_harness_reste_une_conversation(self):
        """D23.1 — critère 3 : un manifeste d'avant la RFC vaut `conversation`."""
        h = charger(RACINE_PRODUIT / "atelier")
        self.assertEqual(h.forme, "conversation")
        self.assertEqual(h.skills, ())
        self.assertIsNone(h.orchestrateur)

    def test_la_variante_agent_de_l_atelier_est_valide(self):
        """Critère 1 — la démonstration fictive, sans aucun domaine réel."""
        h = charger(RACINE_PRODUIT / "atelier" / "agent")
        self.assertEqual(h.forme, "agent")
        self.assertTrue(h.orchestrateur)
        self.assertTrue(any(c.packaging == "agent" for c in h.cibles))
        for k in h.kata:
            self.assertTrue(k.skills, f"{k.id} ne mobilise aucun skill")


class FormeSabotee(Bac):
    def test_sabotage_1_forme_muette(self):
        """Un orchestrateur sans `forme: agent` : la forme ne se déduit pas."""
        f = self.fautes(AGENT.replace("  forme: agent\n", ""))
        self.assertIn("orchestrateur : réservé à un harness `forme: agent`", f)
        self.assertIn("cibles[0].packaging : `agent` est réservé", f)

    def test_forme_inconnue(self):
        self.assertIn("harness.forme : attendu : conversation | agent", self.fautes(AGENT.replace("forme: agent", "forme: robot")))

    def test_sabotage_2_forme_agent_sans_orchestrateur(self):
        debut = AGENT.index("orchestrateur:")
        fin = AGENT.index("kata:")
        f = self.fautes(AGENT[:debut] + AGENT[fin:])
        self.assertIn("orchestrateur : section absente", f)

    def test_sabotage_2_forme_agent_sans_skill(self):
        debut = AGENT.index("skills:\n  familles")
        fin = AGENT.index("orchestrateur:")
        manifest = (AGENT[:debut] + AGENT[fin:]).replace("  skills: [s2]\n", "").replace("    skills: [s1, s2]\n", "")
        self.assertIn("skills : un harness `agent` déclare au moins un skill", self.fautes(manifest))

    def test_sabotage_2_forme_agent_sans_cible_agent(self):
        debut = AGENT.index("    packaging: agent")
        fin = AGENT.index("trempe:")
        f = self.fautes(AGENT[:debut] + "    packaging: dossier\n" + AGENT[fin:])
        self.assertIn("cibles : un harness `agent` déclare au moins une cible `packaging: agent`", f)


class SkillsSabotes(Bac):
    def test_sabotage_3_skill_fantome(self):
        f = self.fautes(AGENT.replace("skills: [s1, s2]", "skills: [s1, s9]"))
        self.assertIn("kata[0].skills : skill non déclaré : 's9'", f)

    def test_sabotage_3_skill_fantome_de_l_orchestrateur(self):
        self.assertIn("orchestrateur.skills : skill non déclaré : 's7'", self.fautes(AGENT.replace("skills: [s2]", "skills: [s7]")))

    def test_sabotage_4_nom_menteur(self):
        f = self.fautes(skills={"s1": _skill("autre"), "s2": _skill("s2")})
        self.assertIn("le `name` de l'en-tête doit valoir l'id déclaré", f)

    def test_sabotage_4_description_vide(self):
        f = self.fautes(skills={"s1": _skill("s1", '""'), "s2": _skill("s2")})
        self.assertIn("la `description` de l'en-tête est vide", f)

    def test_sabotage_4_sans_en_tete(self):
        f = self.fautes(skills={"s1": "# s1\n\nPas d'en-tête.\n", "s2": _skill("s2")})
        self.assertIn("attendu : un en-tête YAML", f)

    def test_sabotage_5_famille_hors_rangement(self):
        f = self.fautes(AGENT.replace("{ id: s2, famille: f2", "{ id: s2, famille: f9"))
        self.assertIn("skills.liste[1].famille : hors du rangement", f)

    def test_des_skills_sans_rangement(self):
        self.assertIn("skills.familles : attendu : le rangement", self.fautes(AGENT.replace("familles: [f1, f2]", "familles: []")))

    def test_skill_absent_du_dossier(self):
        f = self.fautes(skills={"s1": _skill("s1")})
        self.assertIn("skills.liste[1].source : fichier absent", f)


class PaquetSabote(Bac):
    def test_sabotage_8_chemin_qui_s_evade(self):
        f = self.fautes(AGENT.replace("coupe: compile/{kata}.md", "coupe: ../{kata}.md"))
        self.assertIn("disposition.coupe : le chemin sort du paquet", f)

    def test_sabotage_8_chemin_absolu(self):
        f = self.fautes(AGENT.replace("orchestrateur: agents/{harness}.md", "orchestrateur: /etc/{harness}.md"))
        self.assertIn("chemin absolu refusé", f)

    def test_sabotage_8_marqueur_inconnu(self):
        f = self.fautes(AGENT.replace("skill: skills/{skill}/SKILL.md", "skill: skills/{skill}/{hote}.md"))
        self.assertIn("marqueur inconnu ici : {hote}", f)

    def test_sabotage_8_deux_pieces_au_meme_chemin(self):
        f = self.fautes(AGENT.replace("vers: x.json", 'vers: "agents/{harness}.md"'))
        self.assertIn("marqueur inconnu ici : {harness}", f)
        f = self.fautes(AGENT.replace("orchestrateur: agents/{harness}.md", "orchestrateur: x.json"))
        self.assertIn("même chemin que disposition.orchestrateur", f)

    def test_une_coupe_sans_kata_dans_son_chemin(self):
        f = self.fautes(AGENT.replace("coupe: compile/{kata}.md", "coupe: compile/tout.md"))
        self.assertIn("disposition.coupe : le chemin doit porter {kata}", f)

    def test_une_piece_absente(self):
        f = self.fautes(AGENT.replace("      skill: skills/{skill}/SKILL.md\n", ""))
        self.assertIn("disposition.skill : pièce absente", f)

    def test_un_outil_sans_nom_chez_l_hote(self):
        f = self.fautes(AGENT.replace("outils: [lecture]", "outils: [lecture, execution]"))
        self.assertIn("l'outil 'execution' de l'orchestrateur n'a pas de nom chez cet hôte", f)

    def test_un_fichier_d_hote_absent(self):
        self.assertIn("fichiers[0].source : fichier absent", self.fautes(AGENT.replace("hote/x.json", "hote/y.json")))

    def test_la_disposition_est_reservee_aux_cibles_agent(self):
        manifest = AGENT.replace(
            "trempe:",
            "  - id: sobre\n    etat_structure: false\n    en_tete: H\n    packaging: dossier\n"
            "    outils: { lecture: lire }\ntrempe:",
            1,
        )
        self.assertIn("cibles[1].outils : réservé à une cible `packaging: agent`", self.fautes(manifest))


if __name__ == "__main__":
    unittest.main()
