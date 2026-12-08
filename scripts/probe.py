"""Wikidata erisim ve kapsam testi (NBA verisi icin)."""
import json, requests, time
UA = {"User-Agent": "PotacoDataBot/0.1 (https://github.com/ksenturk093-lab/potaco-data; basketball trivia game data)", "Accept": "application/sparql-results+json"}
EP = "https://query.wikidata.org/sparql"
def q(name, sparql):
    t = time.time()
    try:
        r = requests.get(EP, params={"query": sparql, "format": "json"}, headers=UA, timeout=120)
        print(f"### {name}: HTTP {r.status_code} {time.time()-t:.1f}s")
        if r.ok:
            rows = r.json()["results"]["bindings"]
            print(len(rows), "rows")
            for b in rows[:60]:
                print({k: v["value"].replace("http://www.wikidata.org/entity/", "") for k, v in b.items()})
        else:
            print(r.text[:500])
    except Exception as e:
        print(f"### {name}: ERROR {e}")
    print(); time.sleep(3)

q("NBA league teams", """SELECT ?t ?tLabel WHERE { ?t wdt:P118 wd:Q155223 . SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""")
q("count NBA players", """SELECT (COUNT(DISTINCT ?p) AS ?n) WHERE { ?t wdt:P118 wd:Q155223 . ?p wdt:P54 ?t . ?p wdt:P106 wd:Q3665646 . }""")
q("count EuroLeague-team players", """SELECT (COUNT(DISTINCT ?p) AS ?n) WHERE { ?t wdt:P118 wd:Q207413 . ?p wdt:P54 ?t . }""")
for who in ["LeBron James", "Hedo Türkoğlu", "Mehmet Okur", "Jordan Nwora"]:
    q("teams "+who, f"""SELECT ?p ?team ?teamLabel ?start ?end ?league WHERE {{ ?p rdfs:label "{who}"@en ; wdt:P106 wd:Q3665646 ; p:P54 ?st . ?st ps:P54 ?team . OPTIONAL {{?st pq:P580 ?start}} OPTIONAL {{?st pq:P582 ?end}} OPTIONAL {{?team wdt:P118 ?league}} SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}""")
q("awards LeBron", """SELECT ?a ?aLabel ?time WHERE { wd:Q36159 p:P166 ?s . ?s ps:P166 ?a . OPTIONAL {?s pq:P585 ?time} SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""")
q("misc LeBron", """SELECT ?prop ?v ?vLabel WHERE { VALUES ?prop { wdt:P27 wdt:P1532 wdt:P413 } wd:Q36159 ?prop ?v . SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } }""")
q("most common basketball awards", """SELECT ?a ?aLabel (COUNT(?p) AS ?n) WHERE { ?t wdt:P118 wd:Q155223 . ?p wdt:P54 ?t ; wdt:P166 ?a . SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } } GROUP BY ?a ?aLabel ORDER BY DESC(?n) LIMIT 40""")
