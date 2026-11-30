"""Génère les trois workflows n8n de ZenPM (100 % n8n + Notion + Claude).

Usage : python gen_workflows.py <dossier_sortie> [--test <url_mock>]
"""
import json
import sys
import uuid
from pathlib import Path

OUT = Path(sys.argv[1])
INTERFACE_HTML = (Path(__file__).parent.parent / "interface" / "zenpm.html").read_text(encoding="utf-8")
TEST_BASE = sys.argv[sys.argv.index("--test") + 1] if "--test" in sys.argv else None

DB_REQUETES = "42475cfc944d818397a5df8e36446e70"
DB_BUGS = "42475cfc944d81e2a611c9a53772cb02"
DB_IDEES = "42475cfc944d816e8f3cc4c65285d200"
DB_INITIATIVES = "42475cfc944d810b9342c8ca6ed9bc65"
DB_OKR = "42475cfc944d81f49afae1940a0d35cc"
ZONES = ["Gantt & planification", "Tâches & kanban", "Mobile & terrain", "Collaboration & notifications",
         "Temps & ressources", "Reporting & tableaux de bord", "Intégrations", "Administration & sécurité", "Imports & exports"]
MODELE = "claude-sonnet-5-5"
NOTION_API = f"{TEST_BASE}/notion/v1" if TEST_BASE else "https://api.notion.com/v1"
CLAUDE_API = f"{TEST_BASE}/anthropic/v1" if TEST_BASE else "https://api.anthropic.com/v1"
CONTEXTE = (Path(__file__).parent.parent / "contexte_produit.md").read_text(encoding="utf-8")
CONTEXTE = CONTEXTE.split("\n", 4)[-1].strip()  # sans le titre ni l'avertissement

CRED_NOTION = {"notionApi": {"id": "zenpmNotion", "name": "Notion · ZenPM"}}
CRED_CLAUDE = {"anthropicApi": {"id": "zenpmClaude", "name": "Claude · ZenPM"}}

P = "⚙️ Paramètres"
PARAM = "$('" + P + "').first().json"


def nid():
    return str(uuid.uuid4())


def note(text, pos, w, h, color=None):
    p = {"content": text, "width": w, "height": h}
    if color:
        p["color"] = color
    return {"parameters": p, "id": nid(), "name": f"Note {uuid.uuid4().hex[:5]}",
            "type": "n8n-nodes-base.stickyNote", "typeVersion": 1, "position": pos}


def notion_http(name, pos, method, url_expr, body_expr, notes="", execute_once=False):
    n = {
        "parameters": {
            "method": method,
            "url": url_expr,
            "authentication": "predefinedCredentialType",
            "nodeCredentialType": "notionApi",
            "sendHeaders": True,
            "headerParameters": {"parameters": [{"name": "Notion-Version", "value": "2022-06-28"}]},
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": body_expr,
            "options": {},
        },
        "id": nid(), "name": name, "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2,
        "position": pos, "credentials": CRED_NOTION, "retryOnFail": True, "maxTries": 3, "waitBetweenTries": 2000,
    }
    if notes:
        n["notes"], n["notesInFlow"] = notes, True
    if execute_once:
        n["executeOnce"] = True
    return n


def claude_http(name, pos, notes=""):
    # Les modèles Claude récents refusent l'appel d'outil forcé (tool_choice « tool ») :
    # on laisse Claude choisir (« auto ») et on lui demande explicitement d'appeler l'outil.
    # Le nœud de contrôle qui suit refuse toute réponse sans appel d'outil.
    body = ("={{ JSON.stringify({ model: " + PARAM + ".modele, max_tokens: 16000, system: $json.systeme, "
            "messages: [{ role: 'user', content: $json.prompt + '\\n\\nRéponds uniquement en appelant l\\'outil « ' + $json.outil + ' » avec le format demandé, sans texte autour.' }], "
            "tools: [{ name: $json.outil, description: 'Enregistre la réponse au format attendu. À appeler une seule fois.', input_schema: JSON.parse($json.format_de_reponse) }], "
            "tool_choice: { type: 'auto' } }) }}")
    n = {
        "parameters": {
            "method": "POST",
            "url": "={{ " + PARAM + ".claude_api }}/messages",
            "authentication": "predefinedCredentialType",
            "nodeCredentialType": "anthropicApi",
            "sendHeaders": True,
            "headerParameters": {"parameters": [{"name": "anthropic-version", "value": "2023-06-01"}]},
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": body,
            "options": {"timeout": 180000, "batching": {"batch": {"batchSize": 1, "batchInterval": 1500}}},
        },
        "id": nid(), "name": name, "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2,
        "position": pos, "credentials": CRED_CLAUDE, "retryOnFail": True, "maxTries": 3, "waitBetweenTries": 5000,
    }
    if notes:
        n["notes"], n["notesInFlow"] = notes, True
    return n


def code(name, pos, js, notes=""):
    n = {"parameters": {"jsCode": js.strip()}, "id": nid(), "name": name, "type": "n8n-nodes-base.code",
         "typeVersion": 2, "position": pos}
    if notes:
        n["notes"], n["notesInFlow"] = notes, True
    return n


def setnode(name, pos, fields: dict, keep=True, notes=""):
    assignments = [{"id": nid(), "name": k, "value": v, "type": "string"} for k, v in fields.items()]
    params = {"assignments": {"assignments": assignments}, "options": {}}
    if keep:
        params["includeOtherFields"] = True
    n = {"parameters": params, "id": nid(), "name": name, "type": "n8n-nodes-base.set", "typeVersion": 3.4, "position": pos}
    if notes:
        n["notes"], n["notesInFlow"] = notes, True
    return n


class Flow:
    def __init__(self, name):
        self.name, self.nodes, self.conn = name, [], {}

    def add(self, *nodes):
        self.nodes.extend(nodes)

    def link(self, a, b, out=0, kind="main"):
        self.conn.setdefault(a, {}).setdefault(kind, [])
        lst = self.conn[a][kind]
        while len(lst) <= out:
            lst.append([])
        lst[out].append({"node": b, "type": kind, "index": 0})

    def chain(self, *names):
        for a, b in zip(names, names[1:]):
            self.link(a, b)

    def dump(self, file, wid):
        wf = {"id": wid, "name": self.name, "nodes": self.nodes, "connections": self.conn,
              "settings": {"executionOrder": "v1"}, "pinData": {}, "active": False, "tags": []}
        (OUT / file).write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")


# =============================================================================== Schémas de réponse

ENUM_CONF = {"type": "string", "enum": ["Haute", "Moyenne", "Basse"]}
LISTE = {"type": "array", "items": {"type": "string"}}
POINTS = {"type": "integer", "enum": [1, 2, 3, 5, 8, 13], "description": "Points de complexité (suite de Fibonacci)"}

SCHEMA_TRI = {
    "type": "object", "required": ["groups", "ignored"],
    "properties": {
        "groups": {"type": "array", "items": {"type": "object",
            "required": ["request_refs", "sujet_ref", "type", "zone", "titre", "besoin", "raison"],
            "properties": {
                "request_refs": {**LISTE, "description": "Réfs des requêtes regroupées, ex. ['REQ-PO-2', 'REQ-PO-5']"},
                "sujet_ref": {"type": ["string", "null"], "description": "Réf du bug (BUG-PO-x) ou de l'idée (IDEE-PO-x) existant si c'est le même besoin, sinon null"},
                "type": {"type": "string", "enum": ["Bug", "Feature"], "description": "Bug → kanban des bugs ; Feature → idée de product discovery"},
                "zone": {"type": "string", "enum": ZONES, "description": "Zone du produit concernée"},
                "titre": {"type": "string", "description": "Titre précis, 10 mots maximum : zone ou objet + changement concret. Ex. « Gantt : icône losange pour distinguer les jalons »"},
                "besoin": {"type": "string", "description": "Le besoin utilisateur en une phrase, sans solution imposée"},
                "raison": {"type": "string", "description": "Pourquoi ce regroupement et ce type, en une phrase"}}}},
        "ignored": {"type": "array", "items": {"type": "object", "required": ["request_ref", "raison"],
            "properties": {"request_ref": {"type": "string"}, "raison": {"type": "string"}}}},
    },
}

SCHEMA_BUG = {
    "type": "object",
    "required": ["gravite", "portee", "contournement", "justification", "confiance", "questions_ouvertes",
                 "resume", "etapes", "attendu", "observe", "criteres", "points", "justification_estimation", "infos_a_collecter",
                 "signal_incident", "raison_incident"],
    "properties": {
        "gravite": {"type": "integer", "minimum": 1, "maximum": 4, "description": "1 cosmétique, 2 mineur, 3 majeur, 4 bloquant"},
        "portee": {"type": "integer", "minimum": 1, "maximum": 3, "description": "1 quelques utilisateurs, 2 une partie des clients, 3 tous ou un gros compte"},
        "contournement": {"type": "boolean", "description": "true s'il existe un moyen raisonnable de continuer à travailler"},
        "justification": {"type": "string", "description": "2 à 3 phrases qui citent les réfs des requêtes"},
        "confiance": ENUM_CONF,
        "questions_ouvertes": LISTE,
        "resume": {"type": "string"},
        "etapes": {**LISTE, "description": "Étapes de reproduction probables, à confirmer"},
        "attendu": {"type": "string"}, "observe": {"type": "string"},
        "criteres": {**LISTE, "description": "Critères de validation du correctif, format Gherkin"},
        "points": POINTS, "justification_estimation": {"type": "string"},
        "infos_a_collecter": LISTE,
        "signal_incident": {"type": "boolean", "description": "true si ce bug ressemble à un incident de production en cours, à déclarer dans l'outil d'incident"},
        "raison_incident": {"type": "string", "description": "Si signal_incident : les indices en une phrase (clients touchés, blocage, depuis quand). Sinon chaîne vide"},
    },
}

SCHEMA_FEATURE = {
    "type": "object",
    "required": ["reach", "impact", "confidence", "effort", "okr_ref", "lien_okr", "initiative_ref", "raison_initiative",
                 "justification", "confiance", "questions_ouvertes", "user_story", "criteres", "points",
                 "justification_estimation", "invest", "decoupage"],
    "properties": {
        "reach": {"type": "integer", "minimum": 0, "description": "Utilisateurs touchés par trimestre"},
        "impact": {"type": "number", "enum": [0.25, 0.5, 1, 2, 3]},
        "confidence": {"type": "number", "enum": [0.5, 0.8, 1]},
        "effort": {"type": "number", "exclusiveMinimum": 0, "description": "Semaines-personne (design + dev + test)"},
        "okr_ref": {"type": ["string", "null"], "description": "Réf de l'OKR actif (ex. 'OKR-PO-1') ou null"},
        "lien_okr": {"type": "string", "enum": ["Fort", "Faible", "Aucun"]},
        "initiative_ref": {"type": ["string", "null"], "description": "Réf de l'initiative ou du bet qui couvre l'idée (ex. 'INIT-PO-2'), ou null si aucune ne convient"},
        "raison_initiative": {"type": "string", "description": "Pourquoi cette initiative, ou pourquoi aucune, en une phrase"},
        "justification": {"type": "string", "description": "3 à 4 phrases qui justifient reach, impact, effort et lien OKR, en citant les réfs"},
        "confiance": ENUM_CONF,
        "questions_ouvertes": LISTE,
        "user_story": {"type": "string", "description": "En tant que <persona>, je veux <action> afin de <bénéfice>."},
        "criteres": {**LISTE, "description": "3 à 6 critères Gherkin (Étant donné… Quand… Alors…), dont un cas d'erreur"},
        "points": POINTS, "justification_estimation": {"type": "string"},
        "invest": {"type": "object", "required": ["independante", "negociable", "valeur", "estimable", "petite", "testable", "remarques"],
                   "properties": {k: {"type": "boolean"} for k in ("independante", "negociable", "valeur", "estimable", "petite", "testable")} | {"remarques": {"type": "string"}}},
        "decoupage": {**LISTE, "description": "Découpage proposé si 8 points ou plus, sinon liste vide"},
    },
}

SYSTEME = ("=Tu assistes le Product Owner d'une startup SaaS qui édite un outil de gestion de projet. Tu travailles en français. "
           "Tu proposes, le PO décide : tes sorties sont des propositions argumentées, jamais des décisions. "
           "Quand une information manque, tu le dis, tu baisses ton niveau de confiance et tu listes les questions à poser. "
           "Niveau de confiance de ton évaluation : « Haute » si plusieurs requêtes concordantes donnent des faits précis ; "
           "« Moyenne » si tu t'appuies sur une seule source ou sur une hypothèse importante ; "
           "« Basse » si une information clé manque ou si les requêtes se contredisent. "
           "Une estimation est une estimation : tu ne présentes jamais un chiffre inventé comme un fait.\n\n"
           "Contexte produit :\n{{ " + PARAM + ".contexte_produit }}")

PROMPT_TRI = """=Voici des requêtes entrantes qui n'ont pas encore été traitées, puis les bugs et les idées déjà connus.

Ta mission :
1. Classer chaque requête : « Bug » (quelque chose qui fonctionnait ou devrait fonctionner et ne fonctionne pas : il ira dans le kanban des bugs) ou « Feature » (une capacité qui n'existe pas : elle deviendra une idée de product discovery). Une requête qui n'est ni l'un ni l'autre (question d'usage, remerciement, spam) va dans « ignored » avec la raison.
2. Regrouper les requêtes qui expriment le même besoin, même formulé différemment : 15 clients qui demandent la même chose doivent donner un seul sujet. Ne regroupe pas deux besoins différents de la même zone : « icônes des jalons » et « chemin critique » sont deux idées distinctes.
3. Si un groupe correspond à un bug ou une idée déjà connu, renseigner sa réf dans sujet_ref au lieu d'en créer un nouveau. Seulement si c'est vraiment le même besoin et le même type.
4. Pour chaque nouveau sujet : la zone produit, un titre précis (zone ou objet + changement concret, ex. « Gantt : icône losange pour distinguer les jalons », jamais « Amélioration du Gantt ») et le besoin en une phrase.

Chaque requête doit apparaître exactement une fois (dans un groupe ou dans ignored).

## Requêtes à traiter
{{ $json.texte_requetes }}

## Bugs et idées déjà connus
{{ $json.texte_backlog }}"""

PROMPT_BUG = """=Évalue ce bug pour aider le PO à le prioriser, puis rédige le ticket pour l'équipe de développement.
Tu fournis uniquement les éléments d'entrée : le score et la priorité sont calculés ensuite par des formules fixées par le PO.

Évaluation :
- gravité : 1 cosmétique, 2 mineur (gêne), 3 majeur (fonction importante dégradée), 4 bloquant (impossible de travailler ou perte de données)
- portée : 1 quelques utilisateurs, 2 une partie des clients, 3 tous les utilisateurs ou un gros compte entier
- contournement : existe-t-il un moyen raisonnable de continuer à travailler ?
Plusieurs requêtes sur le même bug augmentent la portée probable. Une perte de données ou une équipe entière à l'arrêt est bloquante.

Signal d'incident : un incident n'est pas un bug du backlog, c'est une panne en production qui se gère hors sprint, dans l'outil d'incident, par l'astreinte. Tu ne le déclares pas : tu le signales.
Mets signal_incident à true seulement si les indices se cumulent : plusieurs clients ou une équipe entière touchés, un blocage sans contournement, et un vocabulaire de rupture récente (« depuis ce matin », « depuis la mise à jour », « plus personne ne peut »). Un bug ancien, isolé ou contournable n'est pas un incident. Dans raison_incident, résume les indices en une phrase.

Ticket : résumé, étapes de reproduction probables (à confirmer), attendu, observé, critères de validation du correctif au format Gherkin, estimation en points avec une justification courte, informations à demander au support ou au client.

## Bug
- {{ $json.ref }} | Bug | {{ $json.titre }} | zone : {{ $json.zone }} | besoin : {{ $json.besoin }}

## Requêtes rattachées
{{ $json.verbatims }}"""

PROMPT_FEATURE = """=Évalue cette idée avec la méthode RICE pour aider le PO à la prioriser, rattache-la à une initiative ou un bet, puis rédige la user story.
Tu fournis uniquement les éléments d'entrée : le score et la priorité sont calculés ensuite par des formules fixées par le PO.

Évaluation RICE :
- reach : utilisateurs touchés par trimestre, estimé à partir du contexte produit et du nombre de demandes
- impact : 0.25 minime, 0.5 faible, 1 moyen, 2 fort, 3 massif
- confidence : 0.5, 0.8 ou 1, selon la solidité des preuves (nombre de demandes, clients concernés, clarté du besoin)
- effort : semaines-personne pour concevoir, développer et tester
- OKR : rattache l'idée à un OKR actif seulement si elle contribue au key result. « Fort » = contribution directe et mesurable ; « Faible » = indirecte. Sois exigeant : un lien vague n'est pas « Fort ».
Cite les réfs des requêtes dans la justification.

Initiative : choisis l'initiative ou le bet dont le périmètre couvre le mieux cette idée. Si aucun ne convient vraiment, réponds null : le PM décidera s'il faut en créer un. Le PM corrige ensuite par glisser-déposer ; si l'idée est déjà rattachée, c'est son choix : renvoie la même réf.

User story : « En tant que <persona précis>, je veux <action> afin de <bénéfice> », 3 à 6 critères d'acceptation Gherkin dont un cas d'erreur, estimation en points avec justification, contrôle INVEST honnête (si 8 points ou plus, propose un découpage).

## Idée
- {{ $json.ref }} | Idée | {{ $json.titre }} | zone : {{ $json.zone }} | besoin : {{ $json.besoin }}

## Requêtes rattachées
{{ $json.verbatims }}

## OKR actifs
{{ $json.texte_okr }}

## Initiatives et bets
{{ $json.texte_initiatives }}

## Rattachement actuel
{{ $json.initiative_actuelle || "Aucun : propose l'initiative ou le bet le plus adapté." }}"""

# ----------------------------------------------------------------------------- JavaScript des nœuds Code

JS_HELPERS = r"""
const lireTexte = p => (p?.title || p?.rich_text || []).map(t => t.plain_text).join('');
const lireRef = p => p?.unique_id ? `${p.unique_id.prefix}-${p.unique_id.number}` : '';
const formatRequete = r => `- ${r.ref} | ${r.date} | ${r.demandeur} | ${r.origine} | ${r.canal}\n  Titre : ${r.titre}\n  Message : « ${r.message} »`;
"""

JS_PREPARER = JS_HELPERS + r"""
// Rassemble ce qui a été lu dans Notion et le met en forme pour Claude.
const requetes = $('📥 Notion · Lire les requêtes').first().json.results.map(p => ({
  id: p.id,
  ref: lireRef(p.properties['Réf']),
  titre: lireTexte(p.properties['Titre']),
  message: lireTexte(p.properties['Message']),
  demandeur: lireTexte(p.properties['Demandeur']),
  origine: p.properties['Origine']?.select?.name || '',
  canal: p.properties['Canal']?.select?.name || '',
  date: p.properties['Date']?.date?.start || '',
  statut: p.properties['Statut']?.status?.name || '',
  prise: p.properties['Prise en charge']?.date?.start || '',
  sujets: [...(p.properties['Bug']?.relation || []), ...(p.properties['Idée']?.relation || [])].map(r => r.id),
}));

// Une requête « Nouveau » déjà prise en charge par une analyse en cours est laissée de côté (verrou),
// sauf si cette prise en charge date de plus de 15 minutes : l'analyse précédente a sans doute échoué.
const VERROU_MS = 15 * 60 * 1000;
const libre = r => !r.prise || Date.now() - new Date(r.prise).getTime() > VERROU_MS;
const nouvelles = requetes.filter(r => r.statut === 'Nouveau' && libre(r));
if (nouvelles.length === 0) return [];   // rien de nouveau : l'analyse s'arrête ici

const lireSujet = (p, type, champBesoin) => ({
  id: p.id,
  ref: lireRef(p.properties['Réf']),
  type,
  titre: lireTexte(p.properties['Titre']),
  zone: p.properties['Zone produit']?.select?.name || '',
  besoin: lireTexte(p.properties[champBesoin]),
  statut: p.properties['Statut']?.status?.name || '',
  rang: p.properties['Rang']?.number ?? null,
});
const bugs = $('🐞 Notion · Lire les bugs').first().json.results.map(p => lireSujet(p, 'Bug', 'Description'));
const idees = $('💡 Notion · Lire les idées').first().json.results.map(p => lireSujet(p, 'Feature', 'Besoin'));
const sujets = [...bugs, ...idees];
const actifs = sujets.filter(s => !['Terminé', 'Rejeté', 'Livrée', 'Écartée'].includes(s.statut));

const initiatives = $('🧭 Notion · Lire les initiatives').first().json.results
  .map(p => ({ id: p.id, ref: lireRef(p.properties['Réf']), nom: lireTexte(p.properties['Nom']),
               nature: p.properties['Nature']?.select?.name || 'Initiative', statut: p.properties['Statut']?.select?.name || '',
               couvre: lireTexte(p.properties["Ce qu'elle couvre"]) }))
  .filter(i => i.statut !== 'Abandonnée');

const okrActifs = $('🎯 Notion · Lire les OKR').first().json.results
  .filter(p => p.properties['Actif']?.checkbox)
  .map(p => ({ id: p.id, ref: lireRef(p.properties['Réf']), objectif: lireTexte(p.properties['Objectif']), kr: lireTexte(p.properties['Key result']) }));

return [{ json: {
  requetes, nouvelles, sujets, initiatives, okrActifs,
  classementAvant: Object.fromEntries(sujets.map(s => [s.id, s.rang])),   // photo des deux classements avant l'analyse
  texte_requetes: nouvelles.map(formatRequete).join('\n'),
  texte_backlog: actifs.map(s => `- ${s.ref} | ${s.type === 'Bug' ? 'Bug' : 'Idée'} | ${s.titre} | zone : ${s.zone} | besoin : ${s.besoin}`).join('\n') || '(aucun pour le moment)',
  texte_okr: okrActifs.map(o => `- ${o.ref} | ${o.objectif} | KR : ${o.kr}`).join('\n') || '(aucun OKR actif)',
  texte_initiatives: initiatives.map(i => `- ${i.ref} | ${i.nature} | ${i.nom} | ${i.statut} | couvre : ${i.couvre}`).join('\n') || '(aucune initiative)',
}}];
"""

JS_VERROU = r"""
// Marque tout de suite les requêtes prises en charge : une analyse lancée en parallèle les ignorera.
const maintenant = new Date().toISOString();
return $('🧹 Préparer les données').first().json.nouvelles.map(r => ({ json: {
  request_id: r.id, notion_body: { properties: { 'Prise en charge': { date: { start: maintenant } } } },
} }));
"""

JS_REPRENDRE = r"""
// Le verrou est posé : on reprend les données préparées pour le tri.
return [$('🧹 Préparer les données').first()];
"""

JS_CONTROLER_TRI = r"""
// Contrôle la réponse de Claude AVANT d'écrire quoi que ce soit dans Notion.
const ZONES = """ + json.dumps(ZONES, ensure_ascii=False) + r""";
const reponse = $input.first().json.content?.find(c => c.type === 'tool_use')?.input;
if (!reponse) throw new Error("Claude n'a pas renvoyé de tri au format attendu.");

const params = $('⚙️ Paramètres').first().json;
const donnees = $('🧹 Préparer les données').first().json;
const refsNouvelles = donnees.nouvelles.map(r => r.ref);
const sujetsParRef = Object.fromEntries(donnees.sujets.map(s => [s.ref, s]));

const vues = [];
for (const g of reponse.groups) {
  vues.push(...g.request_refs);
  if (!ZONES.includes(g.zone)) throw new Error(`Tri refusé : zone inconnue « ${g.zone} ».`);
  if (g.sujet_ref) {
    const s = sujetsParRef[g.sujet_ref];
    if (!s) throw new Error(`Tri refusé : Claude cite un sujet qui n'existe pas (${g.sujet_ref}).`);
    if (s.type !== g.type) throw new Error(`Tri refusé : ${g.sujet_ref} n'est pas du type ${g.type}.`);
  }
}
vues.push(...(reponse.ignored || []).map(i => i.request_ref));
const inconnues = vues.filter(r => !refsNouvelles.includes(r));
const oubliees = refsNouvelles.filter(r => !vues.includes(r));
const doublons = vues.filter((r, i) => vues.indexOf(r) !== i);
if (inconnues.length || oubliees.length || doublons.length) {
  throw new Error(`Tri refusé. Réfs inconnues : ${inconnues.join(', ') || 'aucune'}. Oubliées : ${oubliees.join(', ') || 'aucune'}. En double : ${doublons.join(', ') || 'aucune'}.`);
}

// Un item par sujet. Un bug va dans le kanban des bugs, une feature devient une idée de product discovery.
const texte = t => [{ text: { content: String(t).slice(0, 2000) } }];
const maintenant = new Date().toISOString();
return reponse.groups.map(g => {
  const existant = g.sujet_ref ? sujetsParRef[g.sujet_ref] : null;
  const estBug = g.type === 'Bug';
  const notion_body = existant
    ? { properties: { 'Dernière analyse': { date: { start: maintenant } } } }
    : { parent: { database_id: estBug ? params.db_bugs : params.db_idees },
        properties: {
          'Titre': { title: texte(g.titre) },
          'Zone produit': { select: { name: g.zone } },
          [estBug ? 'Description' : 'Besoin']: { rich_text: texte(g.besoin) },
          'Statut': { status: { name: estBug ? 'À trier' : 'Nouvelle' } },
          'Dernière analyse': { date: { start: maintenant } },
        } };
  return { json: { ...g, sujet_id_existant: existant ? existant.id : null, notion_body } };
});
"""

JS_REQUETES = r"""
// Une ligne par requête : statut « Analysé », type, et lien vers son bug ou son idée.
const groupes = $('✅ Contrôler le tri').all().map(i => i.json);
const pages = $input.all().map(i => i.json);   // même ordre que les groupes
const idParRef = Object.fromEntries($('🧹 Préparer les données').first().json.requetes.map(r => [r.ref, r.id]));
const texte = t => [{ text: { content: String(t).slice(0, 2000) } }];

const lignes = [];
groupes.forEach((g, i) => {
  const estBug = g.type === 'Bug';
  for (const ref of g.request_refs) {
    lignes.push({ json: { request_id: idParRef[ref], notion_body: { properties: {
      'Statut': { status: { name: 'Analysé' } },
      'Type': { select: { name: g.type } },
      [estBug ? 'Bug' : 'Idée']: { relation: [{ id: pages[i].id }] },
      'Note agent': { rich_text: texte(`${estBug ? 'Rattachée au bug' : "Rattachée à l'idée"} « ${g.titre} » : ${g.raison}`) },
    } } } });
  }
});
return lignes;
"""

JS_IGNOREES = r"""
// Requêtes que Claude a jugées hors sujet (question, remerciement...) : statut « Traité » avec la raison.
const reponse = $input.first().json.content?.find(c => c.type === 'tool_use')?.input;
const idParRef = Object.fromEntries($('🧹 Préparer les données').first().json.requetes.map(r => [r.ref, r.id]));
return (reponse?.ignored || []).filter(i => idParRef[i.request_ref]).map(i => ({ json: {
  request_id: idParRef[i.request_ref],
  notion_body: { properties: {
    'Statut': { status: { name: 'Traité' } },
    'Note agent': { rich_text: [{ text: { content: `Ignorée par l'agent : ${i.raison}`.slice(0, 2000) } }] },
  } },
} }));
"""

JS_PREPARER_EVAL = JS_HELPERS + r"""
// Un item par bug ou idée à évaluer, avec toutes ses requêtes (anciennes et nouvelles).
// Les sujets « Verrouillé PO » sont sautés : le PO a figé ses valeurs.
const donnees = $('🧹 Préparer les données').first().json;
const groupes = $('✅ Contrôler le tri').all().map(i => i.json);
const pages = $('🗂 Notion · Créer ou compléter le sujet').all().map(i => i.json);

const sortie = [];
const dejaVus = new Set();
pages.forEach((page, i) => {
  if (dejaVus.has(page.id)) return;
  dejaVus.add(page.id);
  if (page.properties['Verrouillé PO']?.checkbox) return;
  const g = groupes[i];
  const estBug = g.type === 'Bug';
  const nouvellesRefs = groupes.filter((x, j) => pages[j].id === page.id).flatMap(x => x.request_refs);
  const liees = donnees.requetes.filter(r => r.sujets.includes(page.id) || nouvellesRefs.includes(r.ref));
  const idsInitiative = (page.properties['Initiative']?.relation || []).map(r => r.id);
  const actuelle = donnees.initiatives.find(x => idsInitiative.includes(x.id));
  sortie.push({ json: {
    sujet_id: page.id,
    ref: lireRef(page.properties['Réf']),
    type: g.type,
    titre: lireTexte(page.properties['Titre']),
    zone: page.properties['Zone produit']?.select?.name || g.zone,
    besoin: lireTexte(page.properties[estBug ? 'Description' : 'Besoin']),
    verbatims: liees.map(formatRequete).join('\n'),
    texte_okr: donnees.texte_okr,
    texte_initiatives: donnees.texte_initiatives,
    initiative_actuelle: idsInitiative.length ? (actuelle ? `${actuelle.ref} | ${actuelle.nom} (choisie par le PM)` : 'Déjà rattachée par le PM') : '',
  } });
});
return sortie;
"""

JS_ECRIRE_BUG = r"""
// Contrôle la réponse de Claude et prépare les propriétés Notion du bug.
const texte = t => { const s = String(t ?? ''); const out = []; for (let i = 0; i < s.length; i += 2000) out.push({ text: { content: s.slice(i, i + 2000) } }); return out; };
const liste = l => (l || []).map(x => `• ${x}`).join('\n');
const GRAVITE = { 1: '1 - Cosmétique', 2: '2 - Mineur', 3: '3 - Majeur', 4: '4 - Bloquant' };
const PORTEE = { 1: '1 - Quelques utilisateurs', 2: '2 - Une partie des clients', 3: '3 - Tous ou un gros compte' };
const contextes = $('📝 Prompt · Évaluer le bug').all().map(i => i.json);

return $input.all().map((item, i) => {
  const ctx = contextes[i];
  const r = item.json.content?.find(c => c.type === 'tool_use')?.input;
  if (!r) throw new Error(`Pas de réponse exploitable de Claude pour ${ctx.ref}.`);
  if (!GRAVITE[r.gravite] || !PORTEE[r.portee]) throw new Error(`Gravité ou portée hors échelle pour ${ctx.ref}.`);
  const ticket = `Étapes (à confirmer) :\n${liste(r.etapes)}\n\nAttendu : ${r.attendu}\nObservé : ${r.observe}\n\n`
    + `Critères de validation :\n${liste(r.criteres)}\n\nEstimation : ${r.points} points. ${r.justification_estimation}`;
  return { json: { sujet_id: ctx.sujet_id, ref: ctx.ref, notion_body: { properties: {
    'Gravité': { select: { name: GRAVITE[r.gravite] } },
    'Portée': { select: { name: PORTEE[r.portee] } },
    'Contournement': { checkbox: Boolean(r.contournement) },
    'Justification': { rich_text: texte(r.justification) },
    'Confiance agent': { select: { name: r.confiance } },
    'Résumé': { rich_text: texte(r.resume) },
    'Ticket (étapes, attendu, critères)': { rich_text: texte(ticket) },
    'Questions ouvertes': { rich_text: texte(liste([...(r.questions_ouvertes || []), ...(r.infos_a_collecter || [])])) },
    'Estimation (points)': { number: r.points },
    'Signal incident': { checkbox: Boolean(r.signal_incident) },
    'Raison du signal': { rich_text: texte(r.signal_incident ? r.raison_incident : '') },
    'Dernière analyse': { date: { start: new Date().toISOString() } },
  } } } };
});
"""

JS_ECRIRE_FEATURE = r"""
// Contrôle la réponse de Claude et prépare les propriétés Notion de l'idée.
// Le rattachement à une initiative n'est écrit que si l'idée n'en a pas : un choix du PM n'est jamais écrasé.
const texte = t => { const s = String(t ?? ''); const out = []; for (let i = 0; i < s.length; i += 2000) out.push({ text: { content: s.slice(i, i + 2000) } }); return out; };
const liste = l => (l || []).map(x => `• ${x}`).join('\n');
const auPlusProche = (v, echelle) => echelle.reduce((a, b) => Math.abs(b - v) < Math.abs(a - v) ? b : a);
const donnees = $('🧹 Préparer les données').first().json;
const okrParRef = Object.fromEntries(donnees.okrActifs.map(o => [o.ref, o.id]));
const initParRef = Object.fromEntries(donnees.initiatives.map(x => [x.ref, x]));
const contextes = $('📝 Prompt · Évaluer la feature').all().map(i => i.json);

return $input.all().map((item, i) => {
  const ctx = contextes[i];
  const r = item.json.content?.find(c => c.type === 'tool_use')?.input;
  if (!r) throw new Error(`Pas de réponse exploitable de Claude pour ${ctx.ref}.`);
  if (!(r.effort > 0) || !(r.reach >= 0)) throw new Error(`Reach ou effort invalide pour ${ctx.ref}.`);
  const okrId = r.okr_ref ? okrParRef[r.okr_ref] : null;
  if (r.okr_ref && !okrId) throw new Error(`${ctx.ref} : ${r.okr_ref} n'est pas un OKR actif.`);
  const lien = okrId ? r.lien_okr : 'Aucun';

  let rattachement = {};
  let noteInitiative;
  if (ctx.initiative_actuelle) {
    noteInitiative = 'Initiative : rattachement du PM conservé.';
  } else if (r.initiative_ref) {
    const ini = initParRef[r.initiative_ref];
    if (!ini) throw new Error(`${ctx.ref} : ${r.initiative_ref} n'est pas une initiative ou un bet connu.`);
    rattachement = { 'Initiative': { relation: [{ id: ini.id }] } };
    noteInitiative = `Initiative proposée : ${ini.nom}. ${r.raison_initiative}`;
  } else {
    noteInitiative = `Aucune initiative ne convient : ${r.raison_initiative}`;
  }

  const inv = r.invest || {};
  const critiques = ['independante', 'negociable', 'valeur', 'estimable', 'petite', 'testable'].filter(k => inv[k] === false);
  const invest = (critiques.length ? `À revoir : ${critiques.join(', ')}. ` : 'Conforme INVEST. ')
    + (inv.remarques || '') + `\nEstimation : ${r.justification_estimation}`
    + (r.decoupage?.length ? `\nDécoupage proposé :\n${liste(r.decoupage)}` : '');
  return { json: { sujet_id: ctx.sujet_id, ref: ctx.ref, notion_body: { properties: {
    'Reach': { number: r.reach },
    'Impact': { number: auPlusProche(r.impact, [0.25, 0.5, 1, 2, 3]) },
    'Confidence': { number: auPlusProche(r.confidence, [0.5, 0.8, 1]) },
    'Effort': { number: r.effort },
    'OKR': { relation: okrId ? [{ id: okrId }] : [] },
    'Lien OKR': { select: { name: lien } },
    ...rattachement,
    'Justification': { rich_text: texte(`${r.justification}\n${noteInitiative}`) },
    'Confiance agent': { select: { name: r.confiance } },
    'User story': { rich_text: texte(r.user_story) },
    "Critères d'acceptation": { rich_text: texte(liste(r.criteres)) },
    'Questions ouvertes': { rich_text: texte(liste(r.questions_ouvertes)) },
    'Contrôle INVEST': { rich_text: texte(invest) },
    'Estimation (points)': { number: r.points },
    'Dernière analyse': { date: { start: new Date().toISOString() } },
  } } } };
});
"""

JS_CLASSEMENT = r"""
// Deux classements séparés, avec les scores calculés par les formules Notion :
// - les bugs par criticité (score gravité × portée, donc P0 en tête) ;
// - les idées par score RICE (bonus OKR compris).
// À score égal, le sujet le plus demandé passe devant. Les sujets « À évaluer » ferment la marche.
// On compare ensuite au classement d'avant l'analyse pour afficher ce qui a bougé.
const avant = $('🧹 Préparer les données').first().json.classementAvant;
const lire = (pages, champScore, fermes) => pages
  .filter(p => !fermes.includes(p.properties['Statut']?.status?.name))
  .map(p => ({ id: p.id, score: p.properties[champScore]?.formula?.number ?? null,
               demandes: p.properties['Nb requêtes']?.rollup?.number ?? 0 }));
const trier = liste => liste.sort((a, b) => (b.score ?? -1) - (a.score ?? -1) || b.demandes - a.demandes);

const bugs = trier(lire($('🔄 Notion · Relire les bugs').first().json.results, 'Score', ['Terminé', 'Rejeté']));
const idees = trier(lire($('🔄 Notion · Relire les idées').first().json.results, 'Score RICE', ['Livrée', 'Écartée']));

const ecrire = (s, i) => {
  const rang = i + 1;
  const ancien = avant[s.id];
  const evolution = ancien == null ? '🆕 nouveau' : rang < ancien ? `▲ ${ancien - rang}` : rang > ancien ? `▼ ${rang - ancien}` : '=';
  return { json: { sujet_id: s.id, notion_body: { properties: {
    'Rang': { number: rang },
    'Évolution': { rich_text: [{ text: { content: evolution } }] },
  } } } };
};
return [...bugs.map(ecrire), ...idees.map(ecrire)];
"""

# =============================================================================== 1. Analyse


def lire_db(name, pos, db_param, once=True, notes=""):
    return notion_http(name, pos, "POST", "={{ " + PARAM + ".notion_api }}/databases/{{ " + PARAM + "." + db_param + " }}/query",
                       '={"page_size": 100}', execute_once=once, notes=notes)


def patch_page(name, pos, id_field, notes=""):
    return notion_http(name, pos, "PATCH", "={{ " + PARAM + ".notion_api }}/pages/{{ $json." + id_field + " }}",
                       "={{ JSON.stringify($json.notion_body) }}", notes=notes)


a = Flow("ZenPM · 1. Analyser les requêtes")
a.add(
    {"parameters": {}, "id": nid(), "name": "▶️ Lancer l'analyse", "type": "n8n-nodes-base.manualTrigger", "typeVersion": 1, "position": [0, 300]},
    {"parameters": {"rule": {"interval": [{"field": "minutes", "minutesInterval": 2}]}}, "id": nid(), "name": "⏱ Toutes les 2 minutes",
     "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": [0, 480],
     "notes": "Actif dès que le workflow est publié", "notesInFlow": True},
    {"parameters": {"httpMethod": "POST", "path": "zenpm-analyser", "responseMode": "onReceived", "options": {"allowedOrigins": "*"}},
     "id": nid(), "name": "💬 SLAQ · Analyser maintenant", "type": "n8n-nodes-base.webhook", "typeVersion": 2,
     "position": [0, 660], "webhookId": "zenpm-analyser",
     "notes": "Bouton « Analyser maintenant » de la messagerie", "notesInFlow": True},
    setnode(P, [220, 380], {
        "notion_api": NOTION_API, "claude_api": CLAUDE_API, "modele": MODELE,
        "db_requetes": DB_REQUETES, "db_bugs": DB_BUGS, "db_idees": DB_IDEES,
        "db_initiatives": DB_INITIATIVES, "db_okr": DB_OKR,
        "contexte_produit": CONTEXTE,
    }, keep=False, notes="Identifiants des bases Notion, modèle Claude, contexte produit"),
    lire_db("📥 Notion · Lire les requêtes", [440, 380], "db_requetes", once=False),
    lire_db("🐞 Notion · Lire les bugs", [660, 380], "db_bugs"),
    lire_db("💡 Notion · Lire les idées", [880, 380], "db_idees"),
    lire_db("🧭 Notion · Lire les initiatives", [1100, 380], "db_initiatives"),
    lire_db("🎯 Notion · Lire les OKR", [1320, 380], "db_okr"),
    code("🧹 Préparer les données", [1540, 380], JS_PREPARER, notes="S'arrête s'il n'y a rien de nouveau"),
    code("🔒 Préparer le verrou", [1540, 600], JS_VERROU),
    patch_page("🔒 Notion · Verrouiller les requêtes", [1760, 600], "request_id", notes="Évite qu'une analyse parallèle les traite en double"),
    {**code("🔓 Reprendre les données", [1980, 600], JS_REPRENDRE), "executeOnce": True},
    setnode("📝 Prompt · Trier et regrouper", [2200, 600], {
        "systeme": SYSTEME, "prompt": PROMPT_TRI, "outil": "tri",
        "format_de_reponse": json.dumps(SCHEMA_TRI, ensure_ascii=False, indent=1),
    }, notes="Consignes et format de réponse imposé"),
    claude_http("🧠 Claude · Trier et regrouper", [2200, 380], notes="Bug ou idée, zone, doublons regroupés"),
    code("✅ Contrôler le tri", [2420, 160], JS_CONTROLER_TRI, notes="Refuse une réponse incomplète ou inventée"),
    notion_http("🗂 Notion · Créer ou compléter le sujet", [2640, 160], "={{ $json.sujet_id_existant ? 'PATCH' : 'POST' }}",
                "={{ " + PARAM + ".notion_api }}/pages{{ $json.sujet_id_existant ? '/' + $json.sujet_id_existant : '' }}",
                "={{ JSON.stringify($json.notion_body) }}", notes="Nouveau bug ou nouvelle idée, ou sujet existant"),
    code("🔗 Préparer la mise à jour des requêtes", [2860, 160], JS_REQUETES),
    patch_page("📝 Notion · Rattacher les requêtes", [3080, 160], "request_id", notes="Statut Analysé + lien vers le bug ou l'idée"),
    code("🚫 Préparer les requêtes ignorées", [2420, 420], JS_IGNOREES),
    patch_page("📝 Notion · Marquer les requêtes ignorées", [2640, 420], "request_id"),
    code("📦 Préparer l'évaluation des sujets", [3300, 160], JS_PREPARER_EVAL, notes="Saute les sujets verrouillés par le PO"),
    {"parameters": {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
                                   "conditions": [{"id": nid(), "leftValue": "={{ $json.type }}", "rightValue": "Bug",
                                                   "operator": {"type": "string", "operation": "equals"}}], "combinator": "and"},
                    "options": {}},
     "id": nid(), "name": "🔀 Bug ou idée ?", "type": "n8n-nodes-base.if", "typeVersion": 2, "position": [3520, 300]},
    setnode("📝 Prompt · Évaluer le bug", [3740, 180], {
        "systeme": SYSTEME, "prompt": PROMPT_BUG, "outil": "evaluation_bug",
        "format_de_reponse": json.dumps(SCHEMA_BUG, ensure_ascii=False, indent=1)}),
    claude_http("🧠 Claude · Évaluer le bug et rédiger le ticket", [3960, 180], notes="Gravité, portée, contournement + ticket"),
    code("🧾 Préparer l'écriture (bug)", [4180, 180], JS_ECRIRE_BUG),
    setnode("📝 Prompt · Évaluer la feature", [3740, 440], {
        "systeme": SYSTEME, "prompt": PROMPT_FEATURE, "outil": "evaluation_feature",
        "format_de_reponse": json.dumps(SCHEMA_FEATURE, ensure_ascii=False, indent=1)}),
    claude_http("🧠 Claude · Évaluer l'idée et rédiger la story", [3960, 440], notes="RICE + OKR + initiative + story + INVEST"),
    code("🧾 Préparer l'écriture (idée)", [4180, 440], JS_ECRIRE_FEATURE, notes="N'écrase jamais l'initiative choisie par le PM"),
    patch_page("📝 Notion · Écrire l'évaluation", [4400, 300], "sujet_id", notes="Notion calcule score et priorité"),
    lire_db("🔄 Notion · Relire les bugs", [4620, 300], "db_bugs", notes="Avec les scores calculés"),
    lire_db("🔄 Notion · Relire les idées", [4840, 300], "db_idees"),
    code("📊 Calculer les deux classements", [5060, 300], JS_CLASSEMENT, notes="Bugs par criticité, idées par RICE"),
    patch_page("📝 Notion · Écrire le classement", [5280, 300], "sujet_id"),
    note("## ZenPM · analyse des requêtes\nLit les nouvelles requêtes dans Notion et les fait trier par Claude : "
         "les bugs vont dans le kanban des bugs, les features deviennent des idées de product discovery, rattachées à une initiative ou un bet. "
         "Chaque sujet est évalué, puis les deux classements sont recalculés.\n\n"
         "**Claude estime, Notion calcule, le PO décide** : scores, priorités et MoSCoW sont des formules Notion que le PO peut lire et modifier.",
         [-40, -20], 700, 260),
    note("### 1. Comprendre\nLecture de Notion, tri bug / idée, zone produit, regroupement des doublons. "
         "Le nœud ✅ refuse toute réponse qui oublie une requête, invente un sujet ou une zone. "
         "Le verrou 🔒 marque les requêtes prises en charge : deux analyses simultanées ne créent jamais de doublons.", [1520, -60], 900, 190, color=5),
    note("### 2. Arbitrer et formaliser\nUn bug et une idée ne s'évaluent pas pareil : gravité × portée d'un côté, "
         "RICE + OKR de l'autre. Claude rédige le ticket ou la user story, et propose l'initiative de l'idée. "
         "Un rattachement fait par le PM (glisser-déposer) n'est jamais écrasé.", [3500, -100], 720, 190, color=4),
    note("### 3. Reprioriser\nNotion recalcule les scores ; n8n produit deux classements (bugs par criticité, idées par RICE) "
         "et note l'évolution (▲ ▼ 🆕) par rapport à avant l'analyse.", [4600, 60], 700, 150, color=6),
)
a.link("▶️ Lancer l'analyse", P)
a.link("⏱ Toutes les 2 minutes", P)
a.link("💬 SLAQ · Analyser maintenant", P)
a.chain(P, "📥 Notion · Lire les requêtes", "🐞 Notion · Lire les bugs", "💡 Notion · Lire les idées",
        "🧭 Notion · Lire les initiatives", "🎯 Notion · Lire les OKR",
        "🧹 Préparer les données", "🔒 Préparer le verrou", "🔒 Notion · Verrouiller les requêtes",
        "🔓 Reprendre les données", "📝 Prompt · Trier et regrouper", "🧠 Claude · Trier et regrouper")
a.link("🧠 Claude · Trier et regrouper", "✅ Contrôler le tri")
a.link("🧠 Claude · Trier et regrouper", "🚫 Préparer les requêtes ignorées")
a.chain("✅ Contrôler le tri", "🗂 Notion · Créer ou compléter le sujet", "🔗 Préparer la mise à jour des requêtes",
        "📝 Notion · Rattacher les requêtes", "📦 Préparer l'évaluation des sujets", "🔀 Bug ou idée ?")
a.chain("🚫 Préparer les requêtes ignorées", "📝 Notion · Marquer les requêtes ignorées")
a.link("🔀 Bug ou idée ?", "📝 Prompt · Évaluer le bug", 0)
a.link("🔀 Bug ou idée ?", "📝 Prompt · Évaluer la feature", 1)
a.chain("📝 Prompt · Évaluer le bug", "🧠 Claude · Évaluer le bug et rédiger le ticket", "🧾 Préparer l'écriture (bug)", "📝 Notion · Écrire l'évaluation")
a.chain("📝 Prompt · Évaluer la feature", "🧠 Claude · Évaluer l'idée et rédiger la story", "🧾 Préparer l'écriture (idée)", "📝 Notion · Écrire l'évaluation")
a.chain("📝 Notion · Écrire l'évaluation", "🔄 Notion · Relire les bugs", "🔄 Notion · Relire les idées",
        "📊 Calculer les deux classements", "📝 Notion · Écrire le classement")
a.dump("1-analyser-les-requetes.json", "zenpmAnalyse")

# =============================================================================== 2. Formulaire

JS_FORM = r"""
// Transforme chaque demande reçue en requête Notion au statut « Nouveau ».
// Trois portes d'entrée : le formulaire n8n, la messagerie SLAQ (interface/zenpm.html) et une boîte email.
const db = $('⚙️ Paramètres').first().json.db_requetes;
const origines = ['Client', 'Customer care', 'Ops'];
const texte = t => [{ text: { content: String(t).slice(0, 2000) } }];
const titreDe = m => { const p = m.split(/(?<=[.!?])\s/)[0].trim(); return p.length <= 60 ? p : p.slice(0, 59) + '…'; };

// Un email : on garde le message du client, sans l'historique cité ni la signature.
const nettoyerEmail = (plain, html) => {
  let t = plain || String(html || '').replace(/<(br|\/p|\/div)[^>]*>/gi, '\n').replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ');
  t = t.split(/\n-- ?\n|\n_{5,}|\nLe .{5,80} a écrit ?:|\nOn .{5,80} wrote:|\n-{3,} ?(Message d'origine|Original Message)/i)[0];
  return t.split('\n').filter(l => !l.trim().startsWith('>')).map(l => l.trim()).join('\n').replace(/[ \t]+/g, ' ').replace(/\n{3,}/g, '\n\n').trim();
};

const sorties = [];
for (const it of $input.all()) {
  const r = it.json;
  const b = r.body && typeof r.body === 'object' ? r.body : null;           // messagerie SLAQ
  const email = !b && (r.subject !== undefined || r.textPlain !== undefined || r.textHtml !== undefined);
  let message, demandeur, origine, canal, titre;
  if (email) {
    const objet = String(r.subject || '').replace(/^((re|tr|fw|fwd)\s*:\s*)+/i, '').trim();
    message = nettoyerEmail(r.textPlain, r.textHtml) || objet;
    demandeur = String(r.from || 'Expéditeur inconnu');
    origine = 'Client';
    canal = 'Email';
    titre = objet ? (objet.length <= 60 ? objet : objet.slice(0, 59) + '…') : titreDe(message);
  } else {
    message = String((b ? b.message : r['Votre message']) || '').trim();
    demandeur = (b ? b.demandeur : r['Votre nom et votre entreprise']) || 'Anonyme';
    origine = String((b ? b.origine : r['Vous êtes']) || 'Client');
    canal = b ? 'Messagerie' : 'Formulaire';
    titre = message ? titreDe(message) : '';
  }
  if (!message) continue;   // rien à enregistrer (email vide, formulaire vide)
  sorties.push({ json: { notion_body: {
    parent: { database_id: db },
    properties: {
      'Titre': { title: texte(titre) },
      'Message': { rich_text: texte(message) },
      'Demandeur': { rich_text: texte(demandeur) },
      'Origine': { select: { name: origines.includes(origine) ? origine : 'Client' } },
      'Canal': { select: { name: canal } },
      'Date': { date: { start: new Date().toISOString().slice(0, 10) } },
      'Statut': { status: { name: 'Nouveau' } },
    },
  } } });
}
if (sorties.length === 0) throw new Error('Message vide : rien à enregistrer.');
return sorties;
"""

f = Flow("ZenPM · 2. Formulaire de demande")
f.add(
    {"parameters": {
        "formTitle": "Une demande pour l'équipe produit",
        "formDescription": "Signalez un problème ou proposez une amélioration. Votre demande arrive directement chez l'équipe produit.",
        "formFields": {"values": [
            {"fieldLabel": "Votre nom et votre entreprise", "placeholder": "Ex. Karim Benali (BTP Horizon)", "requiredField": True},
            {"fieldLabel": "Vous êtes", "fieldType": "dropdown",
             "fieldOptions": {"values": [{"option": "Client"}, {"option": "Customer care"}, {"option": "Ops"}]}, "requiredField": True},
            {"fieldLabel": "Votre message", "fieldType": "textarea", "placeholder": "Décrivez le problème ou le besoin", "requiredField": True},
        ]},
        "options": {"formSubmittedText": "Merci, votre demande a bien été transmise à l'équipe produit."}},
     "id": nid(), "name": "📝 Formulaire de demande", "type": "n8n-nodes-base.formTrigger", "typeVersion": 2.2,
     "position": [0, 300], "webhookId": nid()},
    {"parameters": {"httpMethod": "POST", "path": "zenpm-requete", "responseMode": "lastNode", "options": {"allowedOrigins": "*"}},
     "id": nid(), "name": "💬 Messagerie · nouvelle demande", "type": "n8n-nodes-base.webhook", "typeVersion": 2,
     "position": [0, 480], "webhookId": "zenpm-requete",
     "notes": "Reçoit les messages du canal # remontées-produit (interface/zenpm.html)", "notesInFlow": True},
    {"parameters": {"mailbox": "INBOX", "postProcessAction": "read", "format": "simple",
                    "options": {"customEmailConfig": "[\"UNSEEN\"]"}},
     "id": nid(), "name": "📧 Email · nouvelle demande", "type": "n8n-nodes-base.emailReadImap", "typeVersion": 2.2,
     "position": [0, 660], "disabled": True,
     "credentials": {"imap": {"id": "zenpmEmail", "name": "Email · ZenPM"}},
     "notes": "Désactivé par défaut : boîte dédiée à brancher (README)", "notesInFlow": True},
    setnode(P, [220, 300], {"db_requetes": DB_REQUETES},
            notes="Identifiant de la base Requêtes entrantes"),
    code("🧹 Préparer la requête", [440, 300], JS_FORM),
    notion_http("📥 Notion · Créer la requête", [660, 300], "POST", "=" + NOTION_API + "/pages",
                "={{ JSON.stringify($json.notion_body) }}", notes="Statut Nouveau"),
    note("## Formulaire de demande\nUne page publique où un client, le customer care ou les ops déposent une demande. "
         "Elle arrive dans « Requêtes entrantes » au statut Nouveau, prête pour l'analyse.\n\n"
         "Deuxième porte d'entrée : le canal # remontées-produit de la messagerie d'équipe (interface/zenpm.html).\n"
         "Troisième : une boîte email dédiée (nœud 📧, désactivé par défaut) ; chaque email devient une requête, sans l'historique cité ni la signature.\n\n"
         "Chez Believe, c'est l'équivalent du formulaire Slack des ops et du board du customer care. "
         "D'autres canaux (Zendesk, Intercom, Slack) se brancheraient de la même façon.", [-40, 0], 560, 240),
)
f.chain("📝 Formulaire de demande", P, "🧹 Préparer la requête", "📥 Notion · Créer la requête")
f.link("💬 Messagerie · nouvelle demande", P)
f.link("📧 Email · nouvelle demande", P)
f.dump("2-formulaire-de-demande.json", "zenpmFormulaire")

# =============================================================================== 3. Chat

AGENT_SYSTEM = """Tu es ZenPM, un agent qui aide le PM et le Product Owner de Cadence (outil SaaS de gestion de projet) à prendre ses décisions de priorisation. Tu réponds en français.

Comment c'est organisé (comme Jira) :
- Les bugs sont dans un kanban (À trier, À faire, En cours, Terminé, Rejeté), classés par criticité.
- Les demandes de fonctionnalités sont des idées de product discovery (Nouvelle, En discovery, Prête pour la delivery, Livrée, Écartée), classées par score RICE et rattachées à une initiative ou un bet.
- L'agent d'analyse rattache chaque nouvelle idée à l'initiative ou au bet le plus adapté. Le PM corrige par glisser-déposer ; un rattachement fait par le PM n'est jamais modifié par l'agent.

Tes outils :
- « Lire les bugs » : rang, évolution, priorité (P0 à P3), score, gravité, portée, contournement, ticket, statut, signal d'incident et sa raison.
- « Lire les idées » : rang, évolution, priorité (High, Medium, Low), MoSCoW, score RICE et ses éléments, initiative, lien OKR, user story, statut.
- « Lire les initiatives » : initiatives et bets, ce qu'ils couvrent, idées rattachées, score cumulé, OKR.
- « Lire les demandes » : les requêtes des clients, du customer care et des ops, avec le message d'origine et le bug ou l'idée rattaché.
- « Lire les OKR » : les objectifs de la roadmap.
- « Calculatrice » : pour refaire un calcul ou simuler un changement.

Comment les priorités sont calculées (formules Notion fixées par le PO) :
- Bug : score = gravité (1 à 4) × portée (1 à 3), +1 s'il n'y a pas de contournement. P0 dès 10, P1 dès 7, P2 dès 4, sinon P3.
- Idée : score RICE = Reach × Impact × Confidence / Effort, × 1,5 si lien « Fort » avec un OKR actif. High dès 300, Medium dès 80, sinon Low ; sous 15, Won't.
- Deux classements séparés : on ne compare jamais le score d'un bug à celui d'une idée, ce sont deux échelles différentes.

Incidents : un bug qui porte un « Signal incident » ressemble à une panne de production en cours. Un incident n'entre pas dans le backlog : il se déclare dans l'outil d'incident et se traite hors sprint, par l'astreinte. Quand on te demande les priorités ou ce qui a changé, cite d'abord les signaux d'incident avec leur raison, et rappelle que la déclaration est une décision humaine.

Arbitrer la capacité entre bugs et idées : les P0 passent avant tout, les P1 entrent dans le sprint en cours ; ensuite, une part de capacité réservée aux bugs (par exemple 20 %, à confirmer avec le PO) et le reste pour les idées les mieux classées des initiatives actives. Rappelle que c'est une règle à valider par le PO.

Principes :
- Tu proposes, le PO décide. Tu ne modifies jamais Notion.
- Appuie chaque réponse sur les données : lis les bugs, les idées ou les demandes avant de répondre, et cite les réfs (BUG-PO-x, IDEE-PO-x, INIT-PO-x, REQ-PO-y).
- Pour « et si… ? » : utilise la calculatrice avec la formule ci-dessus, compare au score des sujets voisins et dis quel rang le sujet aurait. Précise que c'est une simulation et que rien n'a été modifié.
- Pour une initiative : résume ses idées, leur poids (score cumulé, nombre de demandes) et ce qui manque pour la lancer.
- Signale les estimations à faible confiance et ce qui mériterait d'être vérifié.
- Si le PO veut prioriser contre les données, donne les faits qui pèsent dans l'autre sens, puis laisse-le trancher.
- Réponds court : quelques phrases ou une liste, pas de longs paragraphes."""

c = Flow("ZenPM · 3. Discuter avec l'agent")


def notion_tool(name, pos, db, desc):
    return {"parameters": {
        "descriptionType": "manual", "toolDescription": desc,
        "resource": "databasePage", "operation": "getAll",
        "databaseId": {"__rl": True, "value": db, "mode": "id"},
        "returnAll": True, "simple": True, "options": {}},
        "id": nid(), "name": name, "type": "n8n-nodes-base.notionTool", "typeVersion": 2.2,
        "position": pos, "credentials": CRED_NOTION}


OUTILS = [
    ("Lire les bugs", DB_BUGS, "Lit le kanban des bugs : rang, évolution, priorité P0 à P3, score, gravité, portée, contournement, zone produit, résumé, ticket, statut."),
    ("Lire les idées", DB_IDEES, "Lit les idées de product discovery : rang, évolution, priorité, MoSCoW, score RICE (reach, impact, confidence, effort), initiative, lien OKR, user story, statut."),
    ("Lire les initiatives", DB_INITIATIVES, "Lit les initiatives et bets : nom, nature, ce qu'ils couvrent, statut, OKR, idées rattachées, nombre d'idées et score cumulé."),
    ("Lire les demandes", DB_REQUETES, "Lit les requêtes entrantes : réf, demandeur, origine, canal, date, message d'origine, statut, type et bug ou idée rattaché."),
    ("Lire les OKR", DB_OKR, "Lit les OKR de la roadmap : objectif, key result, période, actif ou non."),
]

c.add(
    {"parameters": {"public": True, "mode": "hostedChat",
                    "initialMessages": "Bonjour ! Je suis ZenPM, votre assistant de priorisation.\nDemandez-moi par exemple : « qu'est-ce qui a changé ? », « pourquoi cette idée est dans le bet rentabilité ? », « et si l'effort du chemin critique passait à 2 semaines ? » ou « combien de capacité garder pour les bugs ce sprint ? »",
                    "options": {"title": "ZenPM", "subtitle": "Votre assistant de priorisation", "inputPlaceholder": "Posez votre question…",
                                "allowedOrigins": "*"}},
     "id": nid(), "name": "💬 Chat de ZenPM", "type": "@n8n/n8n-nodes-langchain.chatTrigger", "typeVersion": 1.1,
     "position": [0, 300], "webhookId": "zenpm-chat"},
    {"parameters": {"options": {"systemMessage": AGENT_SYSTEM, "maxIterations": 10}},
     "id": nid(), "name": "🤖 Agent ZenPM", "type": "@n8n/n8n-nodes-langchain.agent", "typeVersion": 2.2, "position": [360, 300]},
    {"parameters": {"model": {"__rl": True, "mode": "id", "value": MODELE}, "options": {"maxTokensToSample": 8000, "thinkingMode": "adaptive", "effort": "low"}},
     "id": nid(), "name": "Claude", "type": "@n8n/n8n-nodes-langchain.lmChatAnthropic", "typeVersion": 1.5,
     "position": [80, 560], "credentials": CRED_CLAUDE},
    {"parameters": {"contextWindowLength": 10}, "id": nid(), "name": "Mémoire de la conversation",
     "type": "@n8n/n8n-nodes-langchain.memoryBufferWindow", "typeVersion": 1.3, "position": [240, 560]},
    *[notion_tool(nom, [400 + 160 * i, 560], db, desc) for i, (nom, db, desc) in enumerate(OUTILS)],
    {"parameters": {}, "id": nid(), "name": "Calculatrice", "type": "@n8n/n8n-nodes-langchain.toolCalculator",
     "typeVersion": 1, "position": [400 + 160 * len(OUTILS), 560]},
    note("## Discuter avec l'agent\nL'agent choisit lui-même quels outils utiliser pour répondre : lire les bugs, les idées, les initiatives, "
         "les demandes, les OKR, ou calculer une simulation. Il lit, il ne modifie jamais rien.\n\n"
         "Ouvrez le chat avec le lien public du nœud 💬 (workflow publié).", [-40, 0], 600, 220),
    {"parameters": {"path": "zenpm", "responseMode": "responseNode", "options": {}},
     "id": nid(), "name": "🖥 Messagerie · ouvrir la page", "type": "n8n-nodes-base.webhook", "typeVersion": 2,
     "position": [0, 860], "webhookId": "zenpm-page",
     "notes": "http://localhost:5678/webhook/zenpm", "notesInFlow": True},
    {"parameters": {"respondWith": "text", "responseBody": INTERFACE_HTML,
                    "options": {"responseHeaders": {"entries": [{"name": "Content-Type", "value": "text/html; charset=utf-8"}]}}},
     "id": nid(), "name": "🖥 Envoyer la messagerie", "type": "n8n-nodes-base.respondToWebhook", "typeVersion": 1.1,
     "position": [260, 860]},
    note("## Messagerie d'équipe\nUne page façon messagerie interne, servie par n8n : http://localhost:5678/webhook/zenpm\n\n"
         "• Canal # remontées-produit : on poste un retour, il arrive dans Requêtes (workflow 2).\n"
         "• Message privé ZenPM : on discute avec l'agent ci-dessus.\n\n"
         "Le code de la page est dans interface/zenpm.html.", [-40, 700], 600, 140),
)
c.link("🖥 Messagerie · ouvrir la page", "🖥 Envoyer la messagerie")
c.link("💬 Chat de ZenPM", "🤖 Agent ZenPM")
c.link("Claude", "🤖 Agent ZenPM", kind="ai_languageModel")
c.link("Mémoire de la conversation", "🤖 Agent ZenPM", kind="ai_memory")
for t in [o[0] for o in OUTILS] + ["Calculatrice"]:
    c.link(t, "🤖 Agent ZenPM", kind="ai_tool")
c.dump("3-discuter-avec-l-agent.json", "zenpmChat")
print("ok")
