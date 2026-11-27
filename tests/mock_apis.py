"""Faux Notion + faux Claude pour exécuter les workflows n8n en local, sans réseau.

Reproduit les bases Notion (Requêtes, Bugs, Idées, Initiatives, OKR), leurs relations à double sens
et leurs formules (Score, Priorité, Bonus OKR, Score RICE, MoSCoW), pour vérifier les deux classements.
Le faux Claude répond par mots-clés : il sert à tester la tuyauterie, pas la qualité de l'analyse.
"""
import asyncio
import copy
import csv
import itertools
import json
import os
import re
import uuid
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

DB_REQ = "42475cfc944d818397a5df8e36446e70"
DB_BUG = "42475cfc944d81e2a611c9a53772cb02"
DB_IDE = "42475cfc944d816e8f3cc4c65285d200"
DB_INI = "42475cfc944d810b9342c8ca6ed9bc65"
DB_OKR = "42475cfc944d81f49afae1940a0d35cc"
PREFIX = {DB_REQ: "REQ-PO", DB_BUG: "BUG-PO", DB_IDE: "IDEE-PO", DB_INI: "INIT-PO", DB_OKR: "OKR-PO"}
CSV = Path(__file__).parent.parent / "donnees" / "requetes_demo.csv"

# Relations à double sens : (base, propriété) <-> (base, propriété)
DUAL = {(DB_REQ, "Bug"): (DB_BUG, "Requêtes"), (DB_BUG, "Requêtes"): (DB_REQ, "Bug"),
        (DB_REQ, "Idée"): (DB_IDE, "Requêtes"), (DB_IDE, "Requêtes"): (DB_REQ, "Idée"),
        (DB_IDE, "Initiative"): (DB_INI, "Idées"), (DB_INI, "Idées"): (DB_IDE, "Initiative")}

app = FastAPI()
pages: dict[str, dict] = {}
db_of: dict[str, str] = {}
seq = {db: itertools.count(1) for db in PREFIX}
calls: list[str] = []


def norm_db(x):
    return x.replace("-", "")


def normalize(props: dict) -> dict:
    out = {}
    for k, v in props.items():
        v = copy.deepcopy(v)
        if "title" in v:
            v = {"type": "title", "title": [{**t, "plain_text": t["text"]["content"]} for t in v["title"]]}
        elif "rich_text" in v:
            v = {"type": "rich_text", "rich_text": [{**t, "plain_text": t["text"]["content"]} for t in v["rich_text"]]}
        else:
            t = next(iter(v))
            v = {"type": t, **v}
        out[k] = v
    return out


def set_props(pid, props):
    """Écrit des propriétés et répercute les relations à double sens."""
    db = db_of[pid]
    props = normalize(props)
    for name, v in props.items():
        if v["type"] == "relation" and (db, name) in DUAL:
            other_db, other_prop = DUAL[(db, name)]
            old = {r["id"] for r in pages[pid]["properties"].get(name, {}).get("relation", [])}
            new = {r["id"] for r in v["relation"]}
            for oid in old - new:
                rel = pages[oid]["properties"][other_prop]["relation"]
                rel[:] = [r for r in rel if r["id"] != pid]
            for oid in new - old:
                pages[oid]["properties"].setdefault(other_prop, {"type": "relation", "relation": []})["relation"].append({"id": pid})
    pages[pid]["properties"].update(props)


def new_page(db, props):
    pid = str(uuid.uuid4())
    p = {"object": "page", "id": pid, "parent": {"database_id": db},
         "properties": {"Réf": {"type": "unique_id", "unique_id": {"prefix": PREFIX[db], "number": next(seq[db])}}}}
    for (d, name) in DUAL:
        if d == db:
            p["properties"][name] = {"type": "relation", "relation": []}
    pages[pid], db_of[pid] = p, db
    set_props(pid, props)
    return p


T = lambda s: {"title": [{"text": {"content": s}}]}  # noqa: E731
R = lambda s: {"rich_text": [{"text": {"content": s}}]}  # noqa: E731
S = lambda s: {"select": {"name": s}}  # noqa: E731


def seed():
    with CSV.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            new_page(DB_REQ, {"Titre": T(r["Titre"]), "Message": R(r["Message"]), "Demandeur": R(r["Demandeur"]),
                              "Origine": S(r["Origine"]), "Canal": S(r["Canal"]), "Date": {"date": {"start": r["Date"]}},
                              "Statut": {"status": {"name": "Nouveau"}}})
    okr = {}
    for cle, obj, kr, actif in [("terrain", "Conquérir les équipes terrain", "Passer de 12 % à 30 % d'utilisateurs actifs hebdomadaires sur mobile", True),
                                ("churn", "Réduire le churn des comptes entreprise", "Churn mensuel des comptes de plus de 50 sièges sous 1,5 %", True),
                                ("fiabilite", "Fiabiliser la plateforme", "Zéro incident bloquant de plus de 4 h sur le trimestre", True),
                                ("freelances", "Lancer l'offre freelances", "500 comptes freelances payants", False)]:
        okr[cle] = new_page(DB_OKR, {"Objectif": T(obj), "Key result": R(kr), "Actif": {"checkbox": actif}})["id"]
    for nom, nature, couvre, statut, o in [
        ("Gantt nouvelle génération", "Initiative", "Lisibilité du Gantt (icônes distinctes pour jalons et dépendances, couleurs par statut, zoom), chemin critique, planning de référence (baseline).", "Active", "churn"),
        ("Cadence sur le terrain", "Initiative", "Gantt et tâches lisibles sur téléphone et tablette, mode hors connexion, photos de chantier jointes aux tâches.", "Active", "terrain"),
        ("Cadence dans les outils de l'équipe", "Initiative", "Intégrations Slack, Microsoft Teams et Google Agenda.", "Active", "churn"),
        ("Piloter la rentabilité des projets", "Bet", "Saisie du temps passé par tâche, plan de charge par équipe, exports pour la facturation client.", "En réflexion", None)]:
        new_page(DB_INI, {"Nom": T(nom), "Nature": S(nature), "Ce qu'elle couvre": R(couvre), "Statut": S(statut),
                          "OKR": {"relation": [{"id": okr[o]}] if o else []}})


seed()


def val(p, name, kind):
    v = p["properties"].get(name)
    if not v:
        return None
    if kind == "select":
        return (v.get("select") or {}).get("name")
    if kind == "status":
        return (v.get("status") or {}).get("name")
    return v.get(kind)


def fx(t, v):
    return {"type": "formula", "formula": {"type": t, t: v}}


def with_formulas(p):
    """Reproduit les formules et rollups Notion de la base de la page."""
    p = copy.deepcopy(p)
    db, pr = db_of[p["id"]], p["properties"]
    if db == DB_BUG:
        g, po = val(p, "Gravité", "select"), val(p, "Portée", "select")
        score = int(g[0]) * int(po[0]) + (0 if val(p, "Contournement", "checkbox") else 1) if g and po else None
        prio = "À évaluer" if score is None else "P0" if score >= 10 else "P1" if score >= 7 else "P2" if score >= 4 else "P3"
        pr.update({"Score": fx("number", score), "Priorité": fx("string", prio)})
    elif db == DB_IDE:
        okr_ids = [r["id"] for r in (val(p, "OKR", "relation") or [])]
        actifs = sum(1 for i in okr_ids if val(pages[i], "Actif", "checkbox"))
        bonus = 1.5 if val(p, "Lien OKR", "select") == "Fort" and actifs > 0 else 1
        reach, imp, conf, eff = (val(p, k, "number") for k in ("Reach", "Impact", "Confidence", "Effort"))
        score = None if None in (reach, imp, conf, eff) else round(reach * imp * conf / eff * bonus * 10) / 10
        prio = "À évaluer" if score is None else "High" if score >= 300 else "Medium" if score >= 80 else "Low"
        moscow = "" if score is None else {"High": "Must", "Medium": "Should"}.get(prio, "Won’t" if score < 15 else "Could")
        pr.update({"Bonus OKR": fx("number", bonus), "Score RICE": fx("number", score), "Priorité": fx("string", prio),
                   "MoSCoW": fx("string", moscow)})
    if "Requêtes" in pr:
        pr["Nb requêtes"] = {"type": "rollup", "rollup": {"type": "number", "number": len(pr["Requêtes"]["relation"])}}
    return p


@app.post("/notion/v1/databases/{db}/query")
async def query(db: str):
    db = norm_db(db)
    calls.append(f"query {PREFIX[db]}")
    return {"object": "list", "results": [with_formulas(p) for pid, p in pages.items() if db_of[pid] == db],
            "has_more": False, "next_cursor": None}


@app.post("/notion/v1/pages")
async def create(request: Request):
    body = await request.json()
    db = norm_db(body["parent"]["database_id"])
    calls.append(f"create {PREFIX[db]}")
    return with_formulas(new_page(db, body["properties"]))


@app.patch("/notion/v1/pages/{pid}")
async def update(pid: str, request: Request):
    body = await request.json()
    if pid not in pages:
        return JSONResponse({"object": "error", "message": "not found"}, 404)
    calls.append(f"patch {PREFIX[db_of[pid]]}")
    set_props(pid, body.get("properties", {}))
    return with_formulas(pages[pid])


# ============================================================================ Faux Claude

# (titre, type, zone, mots-clés) : le premier qui correspond gagne.
THEMES = [
    ("Gantt : icône losange pour distinguer les jalons", "Feature", "Gantt & planification", ("jalon",)),
    ("Gantt : surligner le chemin critique", "Feature", "Gantt & planification", ("chemin critique",)),
    ("Gantt : comparer planning de référence et planning réel", "Feature", "Gantt & planification", ("référence",)),
    ("Gantt : les tâches dépendantes ne suivent plus le déplacement", "Bug", "Gantt & planification", ("dépendent",)),
    ("Gantt : couleur des barres selon le statut", "Feature", "Gantt & planification", ("couleur",)),
    ("Gantt : zoom bloqué sur la vue mois sous Safari", "Bug", "Gantt & planification", ("safari",)),
    ("Mobile : cocher les tâches hors connexion", "Feature", "Mobile & terrain", ("réseau", "hors connexion")),
    ("Mobile : joindre une photo de chantier à une tâche", "Feature", "Mobile & terrain", ("photo",)),
    ("Mobile : Gantt lisible sur téléphone et tablette", "Feature", "Mobile & terrain", ("smartphone", "tablette", "mobile")),
    ("Google Agenda : échéances synchronisées la veille", "Bug", "Intégrations", ("google agenda",)),
    ("Teams : notifications de statut et de mentions", "Feature", "Intégrations", ("teams",)),
    ("Slack : notifications de changement de statut", "Feature", "Intégrations", ("slack",)),
    ("SSO Microsoft : connexion impossible", "Bug", "Administration & sécurité", ("sso",)),
    ("Export PDF du planning qui ne se termine pas", "Bug", "Imports & exports", ("pdf",)),
    ("Saisie du temps passé par tâche", "Feature", "Temps & ressources", ("temps passé",)),
    ("Plan de charge par équipe", "Feature", "Temps & ressources", ("plan de charge",)),
    ("Notifications e-mail envoyées en double", "Bug", "Collaboration & notifications", ("notification",)),
    ("Tableau de bord lent sur les gros comptes", "Bug", "Reporting & tableaux de bord", ("secondes",)),
    ("Modèles de projets réutilisables", "Feature", "Tâches & kanban", ("modèle",)),
    ("Échéances décalées d'une heure (fuseau horaire)", "Bug", "Tâches & kanban", ("fuseau", "décalage")),
    ("Export Excel des tâches filtrées", "Feature", "Imports & exports", ("excel",)),
    ("Pièces jointes qui disparaissent des tâches", "Bug", "Tâches & kanban", ("pièces jointes", "pièce jointe")),
    ("Mode sombre", "Feature", "Tâches & kanban", ("sombre",)),
]
BUGS = {  # titre: (gravité, portée, contournement)
    "SSO Microsoft : connexion impossible": (4, 3, False),
    "Export PDF du planning qui ne se termine pas": (3, 2, False),
    "Pièces jointes qui disparaissent des tâches": (4, 2, False),
    "Tableau de bord lent sur les gros comptes": (3, 3, True),
    "Notifications e-mail envoyées en double": (2, 2, True),
    "Échéances décalées d'une heure (fuseau horaire)": (2, 1, True),
    "Gantt : les tâches dépendantes ne suivent plus le déplacement": (3, 2, True),
    "Gantt : zoom bloqué sur la vue mois sous Safari": (2, 1, True),
    "Google Agenda : échéances synchronisées la veille": (3, 2, False),
}
IDEES = {  # titre: (reach par demande, impact, confidence, effort, mot-clé OKR, lien, mot-clé initiative)
    "Gantt : icône losange pour distinguer les jalons": (400, 1, 0.8, 1, "churn", "Faible", "Gantt"),
    "Gantt : surligner le chemin critique": (300, 2, 0.8, 4, "churn", "Fort", "Gantt"),
    "Gantt : comparer planning de référence et planning réel": (500, 2, 0.8, 5, "churn", "Fort", "Gantt"),
    "Gantt : couleur des barres selon le statut": (600, 1, 0.8, 1, None, "Aucun", "Gantt"),
    "Mobile : Gantt lisible sur téléphone et tablette": (450, 2, 0.8, 5, "terrain", "Fort", "terrain"),
    "Mobile : cocher les tâches hors connexion": (300, 2, 0.5, 8, "terrain", "Fort", "terrain"),
    "Mobile : joindre une photo de chantier à une tâche": (400, 1, 0.8, 3, "terrain", "Fort", "terrain"),
    "Slack : notifications de changement de statut": (600, 1, 0.8, 3, "churn", "Faible", "outils"),
    "Teams : notifications de statut et de mentions": (500, 1, 0.8, 3, "churn", "Fort", "outils"),
    "Saisie du temps passé par tâche": (500, 2, 0.5, 6, None, "Aucun", "rentabilité"),
    "Plan de charge par équipe": (300, 1, 0.5, 6, None, "Aucun", "rentabilité"),
    "Modèles de projets réutilisables": (900, 1, 0.8, 2, None, "Aucun", None),
    "Export Excel des tâches filtrées": (300, 0.5, 0.8, 1, None, "Aucun", None),
    "Mode sombre": (250, 0.25, 0.8, 2, None, "Aucun", None),
}


def theme_of(text):
    t = text.lower()
    return next(((ti, ty, z) for ti, ty, z, keys in THEMES if any(k in t for k in keys)), (None, None, None))


def fake_tri(prompt):
    req_part, _, known = prompt.partition("## Bugs et idées déjà connus")
    existing = {m.group(2).strip(): m.group(1) for m in re.finditer(r"- ((?:BUG|IDEE)-PO-\d+) \| \w+ \| ([^|]*) \|", known)}
    groups, ignored = {}, []
    for m in re.finditer(r"- (REQ-PO-\d+)[^\n]*\n\s+Titre : ([^\n]*)\n\s+Message : « (.*?) »", req_part, re.S):
        ref, titre, msg = m.groups()
        th, typ, zone = theme_of(f"{titre} {msg}")
        if th is None:
            if "merci" in msg.lower():
                ignored.append({"request_ref": ref, "raison": "Remerciement, aucune demande."})
                continue
            th, typ, zone = titre, "Feature", "Tâches & kanban"
        g = groups.setdefault(th, {"request_refs": [], "sujet_ref": existing.get(th), "type": typ, "zone": zone, "titre": th,
                                   "besoin": f"Besoin lié à : {th.lower()}", "raison": "Mots-clés communs (simulation)"})
        g["request_refs"].append(ref)
    return {"groups": list(groups.values()), "ignored": ignored}


def sujet_titre(prompt):
    m = re.search(r"- (?:BUG|IDEE)-PO-\d+ \| \w+ \| ([^|]*) \|", prompt)
    return m.group(1).strip() if m else ""


def fake_bug(prompt):
    g, p, c = BUGS.get(sujet_titre(prompt), (3, 2, True))
    return {"gravite": g, "portee": p, "contournement": c, "confiance": "Moyenne",
            "justification": "Évaluation simulée à partir de valeurs fixes.", "questions_ouvertes": ["Combien de comptes sont touchés ?"],
            "resume": f"Dysfonctionnement : {sujet_titre(prompt)}", "etapes": ["Se connecter", "Reproduire l'action décrite"],
            "attendu": "La fonctionnalité marche.", "observe": "Elle échoue.",
            "criteres": ["Étant donné le scénario du ticket, quand on le rejoue, alors aucune erreur n'apparaît."],
            "points": 3, "justification_estimation": "Simulation.", "infos_a_collecter": ["Navigateur et heure"],
            "signal_incident": g == 4 and not c, "raison_incident": "Bloquant sans contournement (simulation)." if g == 4 and not c else ""}


def fake_idee(prompt):
    titre = sujet_titre(prompt)
    verb = prompt.split("## Requêtes rattachées")[1].split("## OKR actifs")[0]
    n = max(1, verb.count("- REQ-PO-"))
    reach, imp, conf, eff, okr_kw, lien, ini_kw = IDEES.get(titre, (200, 1, 0.5, 3, None, "Aucun", None))
    okr_part = prompt.split("## OKR actifs")[1].split("## Initiatives et bets")[0]
    ini_part, _, actuel = prompt.split("## Initiatives et bets")[1].partition("## Rattachement actuel")
    m = re.search(r"- (OKR-PO-\d+) \|[^\n]*" + okr_kw, okr_part, re.I) if okr_kw else None
    okr_ref = m.group(1) if m else None
    m = re.search(r"(INIT-PO-\d+)", actuel) or (re.search(r"- (INIT-PO-\d+) \|[^\n]*" + ini_kw, ini_part, re.I) if ini_kw else None)
    ini_ref = m.group(1) if m else None
    return {"reach": reach * n, "impact": imp, "confidence": conf, "effort": eff, "okr_ref": okr_ref,
            "lien_okr": lien if okr_ref else "Aucun", "initiative_ref": ini_ref,
            "raison_initiative": "Périmètre correspondant (simulation)." if ini_ref else "Aucun périmètre ne correspond (simulation).",
            "confiance": "Moyenne", "justification": f"Évaluation simulée : {n} demande(s).", "questions_ouvertes": [],
            "user_story": f"En tant qu'utilisateur, je veux {titre.lower()} afin de gagner du temps.",
            "criteres": ["Étant donné un utilisateur connecté, quand il ouvre la fonctionnalité, alors elle s'affiche.",
                         "Étant donné une erreur réseau, quand il valide, alors un message clair s'affiche."],
            "points": 5, "justification_estimation": "Simulation.",
            "invest": {"independante": True, "negociable": True, "valeur": True, "estimable": True, "petite": True,
                       "testable": True, "remarques": "RAS"}, "decoupage": []}


@app.post("/anthropic/v1/messages")
async def messages(request: Request):
    body = await request.json()
    await asyncio.sleep(float(os.environ.get("MOCK_DELAY", "0")))   # simule la lenteur de Claude (test du verrou)
    choice = body.get("tool_choice") or {}
    if choice.get("type") in ("tool", "any"):  # comme les modèles Claude récents
        return JSONResponse({"type": "error", "error": {"type": "invalid_request_error",
                             "message": 'tool_choice: type "tool" and "any" are not supported for this model.'}}, 400)
    fakes = {"tri": fake_tri, "evaluation_bug": fake_bug, "evaluation_feature": fake_idee}
    noms = [t["name"] for t in body.get("tools", [])]
    tool = noms[0] if len(noms) == 1 and noms[0] in fakes else None
    calls.append(f"claude {tool or 'agent'}")
    prompt = body["messages"][0]["content"]
    if tool in fakes:
        return {"id": "msg", "type": "message", "role": "assistant", "model": body.get("model"), "stop_reason": "tool_use",
                "content": [{"type": "tool_use", "id": "toolu_1", "name": tool, "input": fakes[tool](prompt)}],
                "usage": {"input_tokens": 1, "output_tokens": 1}}
    tools = [t["name"] for t in body.get("tools", [])]
    calls.append("agent-tools:" + ",".join(tools))
    last = body["messages"][-1]
    got_result = isinstance(last.get("content"), list) and any(c.get("type") == "tool_result" for c in last["content"])
    if tools and not got_result:
        return {"id": "msg", "type": "message", "role": "assistant", "model": body.get("model"), "stop_reason": "tool_use",
                "content": [{"type": "tool_use", "id": "toolu_9", "name": tools[0], "input": {}}], "usage": {"input_tokens": 1, "output_tokens": 1}}
    result = json.dumps(last["content"], ensure_ascii=False)[:300] if got_result else ""
    return {"id": "msg", "type": "message", "role": "assistant", "model": body.get("model"), "stop_reason": "end_turn",
            "content": [{"type": "text", "text": "Réponse simulée après outil : " + result}], "usage": {"input_tokens": 1, "output_tokens": 1}}


# ============================================================================ Outils de test

def titre_de(p):
    return "".join(t["plain_text"] for t in p["properties"].get("Titre", p["properties"].get("Nom", {})).get("title", []))


def find(db, titre):
    return next(pid for pid, p in pages.items() if db_of[pid] == db and titre_de(p) == titre)


@app.post("/test/add_request")
async def add_request(request: Request):
    b = await request.json()
    return new_page(DB_REQ, {"Titre": T(b["titre"]), "Message": R(b["message"]), "Demandeur": R("Test"), "Origine": S("Client"),
                             "Canal": S("Email"), "Date": {"date": {"start": date.today().isoformat()}}, "Statut": {"status": {"name": "Nouveau"}}})


@app.patch("/test/page/{db}/{titre}")
async def patch_test(db: str, titre: str, request: Request):
    """Simule une action du PM dans Notion (verrouiller, glisser-déposer vers une initiative...)."""
    db = {"bug": DB_BUG, "idee": DB_IDE}[db]
    b = await request.json()
    if "initiative" in b:
        b = {"Initiative": {"relation": [{"id": find(DB_INI, b.pop("initiative"))}]}, **b}
    set_props(find(db, titre), b)
    return {"ok": True}


@app.get("/test/state")
async def state():
    def rows(db):
        out = []
        for pid, p in pages.items():
            if db_of[pid] != db:
                continue
            q = with_formulas(p)
            pr = q["properties"]
            ini = [titre_de(pages[r["id"]]) for r in pr.get("Initiative", {}).get("relation", [])]
            out.append({"rang": val(q, "Rang", "number"), "titre": titre_de(q), "zone": val(q, "Zone produit", "select"),
                        "prio": pr["Priorité"]["formula"]["string"],
                        "score": pr.get("Score", pr.get("Score RICE"))["formula"]["number"],
                        "evolution": "".join(t["plain_text"] for t in pr.get("Évolution", {}).get("rich_text", [])),
                        "nb_req": len(pr["Requêtes"]["relation"]), "initiative": ini[0] if ini else None,
                        "statut": val(q, "Statut", "status")})
        return sorted(out, key=lambda r: r["rang"] or 999)
    reqs = [{"ref": f"REQ-PO-{p['properties']['Réf']['unique_id']['number']}", "statut": val(p, "Statut", "status"),
             "type": val(p, "Type", "select"), "bug": len(p["properties"]["Bug"]["relation"]), "idee": len(p["properties"]["Idée"]["relation"])}
            for pid, p in pages.items() if db_of[pid] == DB_REQ]
    inis = [{"nom": titre_de(p), "nb_idees": len(p["properties"]["Idées"]["relation"])} for pid, p in pages.items() if db_of[pid] == DB_INI]
    return {"bugs": rows(DB_BUG), "idees": rows(DB_IDE), "initiatives": inis, "requetes": reqs, "calls": calls[-300:]}
