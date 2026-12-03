"""Le harness agent : la forme, les skills, l'orchestrateur, le paquet (RFC-023).

Lot A — le manifest. Les harness de test sont structurels, sans domaine
(SPECS §0) ; le seul harness nommé est la variante agent de l'Atelier, qui vit
hors des tests. Chaque sabotage de la RFC qui touche le manifest a ici son test,
et chacun a été vu refuser en retirant la garde qu'il attaque.
"""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kokaji.forge import ForgeImpossible, TrempeEchouee, forger_harness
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


REGISTRE = "kata: { k1: K1, k2: K2 }\nlivrables: [L1, L2]\nchamps:\n  c1: un\n  c2: deux"


def _skill(nom: str, description: str = "une description") -> str:
    return f"---\nname: {nom}\ndescription: {description}\n---\n\n# {nom}\n\nCorps.\n"


def _ecrire(racine: Path, manifest: str = AGENT, skills: dict | None = None) -> Path:
    for d in ("kata", "personas", "corpus", "agent", "hote"):
        (racine / d).mkdir(parents=True, exist_ok=True)
    (racine / "template.md").write_text("{{ role }}\n\n{{ skills }}", encoding="utf-8")
    (racine / "registre.yaml").write_text(REGISTRE, encoding="utf-8")
    (racine / "kata" / "k1.yaml").write_text("version: 0.1.0\nrole: r", encoding="utf-8")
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



# --- Lot B — la forge ----------------------------------------------------------


class ForgeDuPaquet(Bac):
    def forger(self, **kw):
        h = charger(self.racine)
        return forger_harness(h, sortie=self.racine / "dist", **kw)

    def paquet(self) -> Path:
        return self.racine / "dist" / "h" / "paquet"

    def test_critere_2_le_paquet_et_ses_pieces(self):
        _ecrire(self.racine)
        self.forger()
        p = self.paquet()
        orchestrateur = (p / "agents" / "h.md").read_text(encoding="utf-8")
        self.assertIn('name: "O"', orchestrateur)
        self.assertIn('  - "lire"', orchestrateur)
        self.assertEqual((p / "skills" / "s1" / "SKILL.md").read_text(encoding="utf-8"), _skill("s1"))
        coupe = (p / "compile" / "k1.md").read_text(encoding="utf-8")
        # Rangés par famille, dans l'ordre déclaré du rangement.
        self.assertLess(coupe.index("### f1"), coupe.index("### f2"))
        self.assertNotIn("name: s1", coupe, "l'en-tête d'un skill ne passe pas dans la coupe")
        self.assertEqual((p / "x.json").read_text(encoding="utf-8"), "{}")

    def test_critere_2_deux_forges_rendent_le_meme_paquet(self):
        _ecrire(self.racine)
        self.forger()
        premier = {f.relative_to(self.paquet()): f.read_bytes() for f in self.paquet().rglob("*") if f.is_file()}
        self.forger()
        second = {f.relative_to(self.paquet()): f.read_bytes() for f in self.paquet().rglob("*") if f.is_file()}
        self.assertEqual(premier, second)

    def test_une_piece_retiree_ne_survit_pas(self):
        _ecrire(self.racine)
        self.forger()
        (self.paquet() / "reste.txt").write_text("vieux", encoding="utf-8")
        self.forger()
        self.assertFalse((self.paquet() / "reste.txt").exists())

    def test_critere_4_un_skill_modifie_perime_les_coupes_qui_le_mobilisent(self):
        manifest = AGENT.replace(
            "chaine:",
            "  - id: k2\n    nom: K2\n    source: kata/k2.yaml\n    livrable: L2\n    amont: []\n"
            "    herite: []\n    produit:\n      - k2.c2: fait_etabli\n    skills: [s2]\nchaine:",
            1,
        ).replace("    - { id: k1, type: kata, nom: K1 }", "    - { id: k1, type: kata, nom: K1 }\n    - { id: k2, type: kata, nom: K2 }")
        _ecrire(self.racine, manifest)
        (self.racine / "kata" / "k2.yaml").write_text("role: r", encoding="utf-8")
        self.forger()
        (self.racine / "skills" / "s1" / "SKILL.md").write_text(_skill("s1") + "\nUne phrase de plus.\n", encoding="utf-8")
        resultat = self.forger()
        par_coupe = {(c.cible, c.kata): c for c in resultat.changements}
        self.assertEqual(par_coupe[("paquet", "k1")].etat, "modifie")
        self.assertEqual(par_coupe[("paquet", "k1")].skills, ("s1",))
        self.assertEqual(par_coupe[("paquet", "k2")].etat, "inchange", "k2 ne mobilise pas s1")
        self.assertEqual(par_coupe[("paquet", "k2")].skills, ())
        releve = (self.racine / "dist" / "h" / "CHANGEMENTS.md").read_text(encoding="utf-8")
        self.assertIn("Skill(s) qui l'ont périmée : s1.", releve)

    def test_l_estampille_porte_l_empreinte_des_skills(self):
        _ecrire(self.racine)
        resultat = self.forger()
        estampille = resultat.coupes[0].estampille.as_dict()
        self.assertEqual(sorted(estampille["skills"]), ["s1", "s2"])

    def test_un_skill_que_personne_ne_cite_est_signale_pas_refuse(self):
        manifest = AGENT.replace("skills: [s1, s2]", "skills: [s1]").replace("skills: [s2]", "skills: []")
        _ecrire(self.racine, manifest)
        resultat = self.forger()
        self.assertEqual(len(resultat.signalements), 1)
        self.assertIn("'s2'", resultat.signalements[0])

    def test_sabotage_6_gabarit_sans_place_pour_les_skills(self):
        _ecrire(self.racine)
        (self.racine / "template.md").write_text("{{ role }}", encoding="utf-8")
        with self.assertRaises(ForgeImpossible) as err:
            self.forger()
        self.assertIn("{{ skills }}", str(err.exception))

    def test_sabotage_6_forme_agent_sans_skills_au_kata(self):
        # Même sans skill au kata, la forme agent exige la place des skills.
        _ecrire(self.racine, AGENT.replace("    skills: [s1, s2]\n", ""))
        (self.racine / "template.md").write_text("{{ role }}", encoding="utf-8")
        with self.assertRaises(ForgeImpossible) as err:
            self.forger()
        self.assertIn("forme agent, et le gabarit ne place pas les skills", str(err.exception))

    def test_sabotage_6_kata_a_skills_en_forme_conversation(self):
        debut = AGENT.index("orchestrateur:\n")
        fin = AGENT.index("kata:\n")
        manifest = (
            (AGENT[:debut] + AGENT[fin:])
            .replace("  forme: agent\n", "  forme: conversation\n")
            .replace("    packaging: agent\n", "    packaging: dossier\n")
        )
        manifest = re.sub(r"    disposition:\n(.*\n)*?    fichiers:\n.*\n", "", manifest)
        _ecrire(self.racine, manifest)
        (self.racine / "template.md").write_text("{{ role }}", encoding="utf-8")
        with self.assertRaises(ForgeImpossible) as err:
            self.forger()
        self.assertIn("le kata mobilise des skills", str(err.exception))

    def test_sabotage_7_la_table_suit_le_manifest_sans_retouche(self):
        _ecrire(self.racine)
        (self.racine / "agent" / "o.md").write_text("Tu orchestres.\n\n{{ table_des_kata }}", encoding="utf-8")
        self.forger()
        table = (self.paquet() / "agents" / "h.md").read_text(encoding="utf-8")
        self.assertIn("| k1 | K1 | L1 |", table)
        self.assertIn("`compile/k1.md`", table)
        manifest = AGENT.replace(
            "chaine:",
            "  - id: k2\n    nom: K2\n    source: kata/k2.yaml\n    livrable: L2\n    amont: [k1]\n"
            "    herite: [k1.c1]\n    produit:\n      - k2.c2: fait_etabli\n    skills: [s1]\nchaine:",
            1,
        ).replace(
            "    - { id: k1, type: kata, nom: K1 }\n  aretes: []",
            "    - { id: k1, type: kata, nom: K1 }\n    - { id: k2, type: kata, nom: K2 }\n"
            "  aretes:\n    - { de: k1, vers: k2, label: suite }",
        )
        (self.racine / "harness.yaml").write_text(manifest, encoding="utf-8")
        (self.racine / "kata" / "k2.yaml").write_text("role: r", encoding="utf-8")
        self.forger()
        table = (self.paquet() / "agents" / "h.md").read_text(encoding="utf-8")
        self.assertIn("| k2 | K2 | L2 | k1 |", table)
        self.assertIn("| k1 | K1 | L1 | — | k2 |", table)

    def test_l_orchestrateur_refuse_une_autre_variable(self):
        _ecrire(self.racine)
        (self.racine / "agent" / "o.md").write_text("{{ role }}", encoding="utf-8")
        with self.assertRaises(ForgeImpossible) as err:
            self.forger()
        self.assertIn("orchestrateur : variable(s) sans valeur — role", str(err.exception))

    def test_l_orchestrateur_est_trempe_comme_une_coupe(self):
        _ecrire(self.racine, AGENT.replace("vocabulaire_interdit: []", "vocabulaire_interdit: [banni]"))
        (self.racine / "agent" / "o.md").write_text("Tu orchestres, banni.", encoding="utf-8")
        with self.assertRaises(TrempeEchouee) as err:
            self.forger()
        self.assertIn("paquet/orchestrateur", str(err.exception))

    def test_sabotage_9_un_fichier_d_hote_n_est_jamais_execute(self):
        _ecrire(self.racine)
        temoin = self.racine / "temoin"
        script = f"#!/bin/sh\ntouch {temoin}\n"
        (self.racine / "hote" / "x.json").write_text(script, encoding="utf-8")
        (self.racine / "hote" / "x.json").chmod(0o755)
        self.forger()
        self.assertFalse(temoin.exists())
        self.assertEqual((self.paquet() / "x.json").read_text(encoding="utf-8"), script)

    def test_sabotage_10_contrebande_par_skill(self):
        _ecrire(self.racine)
        (self.racine / "registre.yaml").write_text(REGISTRE + "\n  c9: hors contrat\n", encoding="utf-8")
        (self.racine / "skills" / "s1" / "SKILL.md").write_text(_skill("s1") + "\nTu remplis c9.\n", encoding="utf-8")
        with self.assertRaises(TrempeEchouee) as err:
            self.forger()
        self.assertIn("le skill s1 cite 'c9', hors de son contrat", str(err.exception))

    def test_sabotage_11_vocabulaire_interdit_dans_un_skill(self):
        _ecrire(self.racine, AGENT.replace("vocabulaire_interdit: []", "vocabulaire_interdit: [banni]"))
        (self.racine / "skills" / "s2" / "SKILL.md").write_text(_skill("s2") + "\nUn mot banni.\n", encoding="utf-8")
        with self.assertRaises(TrempeEchouee) as err:
            self.forger()
        self.assertIn("banni", str(err.exception))

    def test_l_atelier_agent_se_forge(self):
        h = charger(RACINE_PRODUIT / "atelier" / "agent")
        with tempfile.TemporaryDirectory() as sortie:
            resultat = forger_harness(h, sortie=sortie)
            paquet = Path(sortie) / "atelier-agent" / "paquet"
            self.assertTrue((paquet / "agents" / "atelier-agent.agent.md").is_file())
            for k in ("idee", "cadrage", "decoupage"):
                self.assertTrue((paquet / "skills" / "atelier-agent-kata" / "compile" / f"{k}.md").is_file())
                self.assertTrue((Path(sortie) / "atelier-agent" / "sobre" / f"{k}.md").is_file())
            self.assertEqual(resultat.signalements, ())


def _charger_l_injecteur(coupes: Path):
    """Le hook de la passerelle, sans litellm : seule sa classe mère est simulée."""
    import importlib.util
    import types
    from unittest import mock

    simules = {nom: types.ModuleType(nom) for nom in ("litellm", "litellm.integrations", "litellm.integrations.custom_logger")}
    simules["litellm.integrations.custom_logger"].CustomLogger = object
    chemin = RACINE_PRODUIT / "dojo" / "litellm" / "hooks" / "coupe_injector.py"
    spec = importlib.util.spec_from_file_location("coupe_injector_essai", chemin)
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(sys.modules, simules):  # rien ne fuit vers les autres tests
        spec.loader.exec_module(module)
    module.COUPES_DIR = coupes
    return module


class ServiDuDojo(unittest.TestCase):
    """Lot C — chaque kata compilé se joue au dojo, le paquet jamais (D23.8)."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.coupes = Path(cls._tmp.name)
        cls.harness = charger(RACINE_PRODUIT / "atelier" / "agent")
        forger_harness(cls.harness, sortie=cls.coupes)
        cls.injecteur = _charger_l_injecteur(cls.coupes)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_critere_5_le_kata_compile_est_servi_depuis_la_cible_a_plat(self):
        import asyncio

        hook = self.injecteur.CoupeInjector()
        data = {"model": "atelier-agent/cadrage", "messages": [{"role": "user", "content": "bonjour"}]}
        asyncio.run(hook.async_pre_call_hook(None, None, data, "acompletion"))
        attendue = (self.coupes / "atelier-agent" / "sobre" / "cadrage.md").read_text(encoding="utf-8")
        self.assertEqual(data["messages"][0], {"role": "system", "content": attendue})
        self.assertIn("## Tes manières de faire", attendue)
        identite = data["metadata"]["spend_logs_metadata"]
        self.assertEqual((identite["harness"], identite["kata"], identite["cible"]), ("atelier-agent", "cadrage", "sobre"))
        self.assertTrue(identite["version_coupe"])

    def test_le_paquet_ne_se_sert_pas_au_dojo(self):
        hook = self.injecteur.CoupeInjector()
        with self.assertRaises(self.injecteur.CoupeIntrouvable) as err:
            hook._resoudre("atelier-agent/cadrage@paquet", "base")
        self.assertIn("paquet pour un hôte d'agent", str(err.exception))

    def test_le_paquet_ne_compte_pas_parmi_les_cibles_au_choix(self):
        # Deux cibles forgées, dont un paquet : la cible à plat est sans ambiguïté.
        hook = self.injecteur.CoupeInjector()
        self.assertEqual(hook._resoudre("atelier-agent/idee", "base")[2], "sobre")

    def test_la_passerelle_ne_declare_pas_le_paquet(self):
        from kokaji.passerelle import modeles_virtuels

        noms = modeles_virtuels(self.harness)
        self.assertIn("atelier-agent/idee@sobre", noms)
        self.assertNotIn("atelier-agent/idee@paquet", noms)


class RapporteDUnPaquet(unittest.TestCase):
    """Lot C — la pratique d'un paquet joué chez l'hôte entre rapportée (D23.8)."""

    TOURS = ({"role": "humain", "texte": "Une idée."}, {"role": "kata", "texte": "Laquelle ?"})

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.corpus = Path(self._tmp.name)
        self.harness = charger(RACINE_PRODUIT / "atelier" / "agent")

    def tearDown(self):
        self._tmp.cleanup()

    def rapporter(self, harness=None, **declaration):
        from kokaji.corpus.rapporte import Declaration, rapporter

        return rapporter(
            harness or self.harness, list(self.TOURS), Declaration(kata="idee", **declaration),
            corpus=self.corpus, praticien="p", quand="2026-12-03T10:00:00+00:00",
        )

    def entete(self, ha) -> dict:
        import yaml

        fiche = ha.dossier / "fiche.md"  # nommée : l'ordre d'un glob dépend du disque
        return yaml.safe_load(fiche.read_text(encoding="utf-8").split("---")[1])

    def test_le_point_d_entree_orchestrateur_est_declare(self):
        ha = self.rapporter(point_d_entree="orchestrateur")
        self.assertEqual(self.entete(ha)["declaration"]["point_d_entree"], "orchestrateur")

    def test_un_kata_peut_etre_le_point_d_entree(self):
        ha = self.rapporter(point_d_entree="cadrage")
        self.assertEqual(self.entete(ha)["declaration"]["point_d_entree"], "cadrage")

    def test_sans_point_d_entree_la_declaration_ne_change_pas(self):
        self.assertNotIn("point_d_entree", self.entete(self.rapporter())["declaration"])

    def test_un_point_d_entree_inconnu_est_refuse(self):
        with self.assertRaises(ValueError) as err:
            self.rapporter(point_d_entree="ailleurs")
        self.assertIn("point d'entrée inconnu : 'ailleurs'", str(err.exception))

    def test_l_orchestrateur_n_entre_pas_dans_un_harness_conversation(self):
        conversation = charger(RACINE_PRODUIT / "atelier")
        with self.assertRaises(ValueError) as err:
            self.rapporter(conversation, point_d_entree="orchestrateur")
        self.assertIn("réservé à un harness `forme: agent`", str(err.exception))


class PropositionAgent(unittest.TestCase):
    """Lot D — les skills et l'orchestrateur se proposent, s'éprouvent, se scellent (D23.9)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.racine = _ecrire(Path(self._tmp.name) / "h")

    def tearDown(self):
        self._tmp.cleanup()

    def juger(self, donnees: dict):
        from kokaji.conception import Proposition, juger

        return juger(self.racine, Proposition.depuis(donnees))

    def sceller(self, donnees: dict):
        from kokaji.conception import Proposition, sceller

        return sceller(self.racine, Proposition.depuis(donnees), auteur="a", motif="m")

    def test_un_skill_neuf_s_ajoute_avec_son_texte(self):
        donnees = {
            "skills": {"liste": [{"id": "s3", "famille": "f1", "texte": _skill("s3")}]},
            "kata": [{"id": "k1", "skills": ["s1", "s2", "s3"]}],
        }
        verdict = self.juger(donnees)
        self.assertTrue(verdict.tient, (verdict.fautes, verdict.anomalies))
        self.assertIn("skills.s3 : absent → déclaré", [str(c) for c in verdict.changements])
        self.sceller(donnees)
        self.assertEqual((self.racine / "skills" / "s3" / "SKILL.md").read_text(encoding="utf-8"), _skill("s3"))
        h = charger(self.racine)
        self.assertEqual(h.kata_par_id("k1").skills, ("s1", "s2", "s3"))

    def test_un_skill_retire_ne_laisse_ni_reference_ni_fichier(self):
        donnees = {"skills": {"retirer": ["s2"]}}
        self.assertTrue(self.juger(donnees).tient)
        self.sceller(donnees)
        h = charger(self.racine)
        self.assertEqual([s.id for s in h.skills], ["s1"])
        self.assertEqual(h.kata_par_id("k1").skills, ("s1",))
        self.assertEqual(h.orchestrateur.skills, ())
        self.assertFalse((self.racine / "skills" / "s2").exists())

    def test_l_orchestrateur_se_reecrit(self):
        donnees = {"orchestrateur": {"description": "neuve", "texte": "Tu choisis.\n\n{{ table_des_kata }}\n"}}
        self.assertTrue(self.juger(donnees).tient)
        self.sceller(donnees)
        h = charger(self.racine)
        self.assertEqual(h.orchestrateur.description, "neuve")
        self.assertIn("{{ table_des_kata }}", h.orchestrateur.source.read_text(encoding="utf-8"))

    def test_un_texte_renvoye_identique_n_est_pas_un_changement(self):
        verdict = self.juger({"skills": {"liste": [{"id": "s1", "texte": _skill("s1")}]}})
        self.assertEqual(verdict.changements, ())

    def test_l_epreuve_forge_l_orchestrateur(self):
        verdict = self.juger({"orchestrateur": {"texte": "{{ role }}"}})
        self.assertFalse(verdict.tient)
        self.assertIn("seule {{ table_des_kata }} se résout ici", " ".join(verdict.fautes))

    def test_l_epreuve_trempe_l_orchestrateur(self):
        verdict = self.juger({
            "trempe": {"vocabulaire_interdit": ["banni"]},
            "orchestrateur": {"texte": "Un mot banni."},
        })
        self.assertIn("paquet/orchestrateur", " ".join(verdict.anomalies))

    def test_une_provenance_d_import_est_estampillee(self):
        self.sceller({
            "skills": {"liste": [{"id": "s1", "texte": _skill("s1", "autre")}]},
            "importe": {"skill.s1": {"source": "un paquet"}},
        })
        import yaml

        manifest = yaml.safe_load((self.racine / "harness.yaml").read_text(encoding="utf-8"))
        prov = manifest["skills"]["liste"][0]["provenance"]
        self.assertEqual(prov["source"], "un paquet")
        self.assertEqual(len(prov["checksum_import"]), 64)

    def test_le_vocabulaire_de_skills_est_ferme(self):
        from kokaji.conception import Proposition

        with self.assertRaises(ValueError):
            Proposition.depuis({"skills": {"ajouter": []}})
        with self.assertRaises(ValueError):
            Proposition.depuis({"skills": {"liste": [{"famille": "f1"}]}})
        with self.assertRaises(TypeError):
            Proposition.depuis({"orchestrateur": {"texte": ["non"]}})

    def test_harness_lire_rend_la_forme_agent(self):
        from fastapi.testclient import TestClient

        from kokaji.middleware.service import creer

        d = TestClient(creer(charger(self.racine), Path(self._tmp.name))).get("/conception").json()
        self.assertEqual(d["harness"]["forme"], "agent")
        self.assertEqual(d["skills"]["familles"], ["f1", "f2"])
        self.assertEqual([s["id"] for s in d["skills"]["liste"]], ["s1", "s2"])
        self.assertEqual(d["skills"]["liste"][0]["texte"], _skill("s1"))
        self.assertEqual(d["orchestrateur"]["texte"], "Tu orchestres.")
        self.assertEqual(d["kata"][0]["skills"], ["s1", "s2"])
        self.assertEqual(d["cibles"][0]["packaging"], "agent")


class ImporterUnPaquet(unittest.TestCase):
    """Lot D — `kokaji paquet importer` rend une proposition, n'écrit rien (D23.9)."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.atelier = RACINE_PRODUIT / "atelier" / "agent"
        forger_harness(charger(cls.atelier), sortie=cls._tmp.name)
        cls.paquet = Path(cls._tmp.name) / "atelier-agent" / "paquet"

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_critere_6_le_paquet_forge_revient_et_tient(self):
        from kokaji.conception import Proposition, juger
        from kokaji.conception.paquet import importer_paquet

        fait = importer_paquet(self.paquet, harness=charger(self.atelier), source="essai")
        verdict = juger(self.atelier, Proposition.depuis(fait.proposition))
        self.assertTrue(verdict.tient, (verdict.fautes, verdict.anomalies))
        # Les textes reviennent identiques : seule la provenance s'ajoute.
        self.assertFalse([c for c in verdict.changements if c.ou.endswith(".texte")])
        self.assertIn("{{ table_des_kata }}", fait.proposition["orchestrateur"]["texte"])
        self.assertEqual(fait.proposition["orchestrateur"]["outils"], ["lecture", "recherche"])

    def test_sans_harness_les_trous_sont_marques_jamais_inventes(self):
        from kokaji.conception import Proposition
        from kokaji.conception.paquet import A_RANGER, importer_paquet

        fait = importer_paquet(self.paquet)
        Proposition.depuis(fait.proposition)
        self.assertEqual(fait.proposition["skills"]["familles"], [A_RANGER])
        self.assertEqual({s["famille"] for s in fait.proposition["skills"]["liste"]}, {A_RANGER})
        self.assertEqual(fait.proposition["orchestrateur"]["outils"], [])
        dits = " ".join(fait.a_ecrire)
        for trou in ("skills.familles", "kata[].skills", "(read, search)", "orchestrateur.skills"):
            self.assertIn(trou, dits)
        self.assertNotIn("kata", fait.proposition)

    def test_la_table_tenue_a_la_main_est_signalee(self):
        from kokaji.conception.paquet import importer_paquet

        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "agents").mkdir()
            (Path(tmp) / "agents" / "o.md").write_text("---\nname: o\ndescription: d\n---\n\nCorps.\n", encoding="utf-8")
            fait = importer_paquet(Path(tmp))
        self.assertIn("orchestrateur.texte : placer `{{ table_des_kata }}`", " ".join(fait.a_ecrire))

    def test_rien_n_est_ecrit(self):
        import subprocess

        avant = sorted(p.relative_to(self.paquet) for p in self.paquet.rglob("*"))
        sortie = subprocess.run(
            [sys.executable, "-m", "kokaji.cli", "paquet", "importer", str(self.paquet)],
            capture_output=True, text=True, cwd=RACINE_PRODUIT, check=True,
        ).stdout
        self.assertTrue(sortie.startswith("# Proposition rendue"))
        self.assertEqual(sorted(p.relative_to(self.paquet) for p in self.paquet.rglob("*")), avant)

    def test_un_dossier_vide_est_refuse(self):
        from kokaji.conception.paquet import PaquetIllisible, importer_paquet

        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(PaquetIllisible):
            importer_paquet(Path(tmp))


if __name__ == "__main__":
    unittest.main()
