"""Wikipedia + Wikidata ek kapsam testi."""
import json, re, requests, time
UA = {"User-Agent": "PotacoDataBot/0.1 (https://github.com/ksenturk093-lab/potaco-data; basketball trivia game data)"}
WP = "https://en.wikipedia.org/w/api.php"
def wp(params):
    r = requests.get(WP, params=dict(params, format="json", formatversion=2), headers=UA, timeout=60); r.raise_for_status(); return r.json()
def catmembers(cat):
    out, cont = [], {}
    while True:
        j = wp(dict(action="query", list="categorymembers", cmtitle=cat, cmlimit=500, **cont))
        out += [m["title"] for m in j["query"]["categorymembers"]]
        if "continue" not in j: return out
        cont = j["continue"]
for cat in ["Category:NBA championship-winning roster templates", "Category:National Basketball Association championship navigational boxes",
            "Category:EuroLeague champions navigational boxes", "Category:Basketball at the Summer Olympics navigational boxes",
            "Category:United States men's national basketball team navigational boxes", "Category:NBA All-Star Game navigational boxes"]:
    try:
        m = catmembers(cat); print("###", cat, len(m)); print(m[:12], m[-5:])
    except Exception as e: print("###", cat, "ERR", e)
    time.sleep(1)
def links(title):
    j = wp(dict(action="query", prop="links", titles=title, plnamespace=0, pllimit=500))
    return [l["title"] for p in j["query"]["pages"] for l in p.get("links", [])]
for t in ["Template:Cleveland Cavaliers 2015–16 NBA champions", "List of NBA All-Stars", "Template:Fenerbahçe 2016–17 EuroLeague champions", "Template:United States squad 2008 Summer Olympics"]:
    try:
        L = links(t); print("###", t, len(L)); print(L[:40])
    except Exception as e: print("###", t, "ERR", e)
WD = "https://query.wikidata.org/sparql"
def q(name, s):
    r = requests.get(WD, params={"query": s, "format": "json"}, headers=dict(UA, Accept="application/sparql-results+json"), timeout=120)
    print("###", name, r.status_code)
    if r.ok:
        for b in r.json()["results"]["bindings"][:25]: print({k: v["value"].replace("http://www.wikidata.org/entity/", "") for k, v in b.items()})
    time.sleep(2)
q("olympic gold among NBA players", """SELECT (COUNT(DISTINCT ?p) AS ?n) WHERE { ?t wdt:P118 wd:Q155223 ; wdt:P31 wd:Q13393265 . ?p wdt:P54 ?t ; wdt:P166 wd:Q15243387 . }""")
q("nba franchises", """SELECT ?t ?tLabel WHERE { ?t wdt:P118 wd:Q155223 ; wdt:P31 wd:Q13393265 . SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""")
q("sample player row", """SELECT ?p ?pLabel ?birth ?ioc ?art ?links WHERE { VALUES ?p { wd:Q36159 wd:Q317045 wd:Q314482 } OPTIONAL {?p wdt:P569 ?birth} OPTIONAL {?p wdt:P1532 ?c . ?c wdt:P984 ?ioc} OPTIONAL {?art schema:about ?p ; schema:isPartOf <https://en.wikipedia.org/>} OPTIONAL {?p wikibase:sitelinks ?links} SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""")
q("hedo search", """SELECT ?p ?pLabel WHERE { ?p wdt:P106 wd:Q3665646 ; rdfs:label ?l . FILTER(LANG(?l)="en" && CONTAINS(?l, "Türkoğlu")) SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } } LIMIT 5""")
