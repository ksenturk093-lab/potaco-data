import json, re, requests, time
UA = {"User-Agent": "PotacoDataBot/0.1 (https://github.com/ksenturk093-lab/potaco-data; basketball trivia game data)"}
WP = "https://en.wikipedia.org/w/api.php"
def wp(params):
    r = requests.get(WP, params=dict(params, format="json", formatversion=2), headers=UA, timeout=60); r.raise_for_status(); return r.json()
def cats(t):
    j = wp(dict(action="query", prop="categories", titles=t, cllimit=50)); return [c["title"] for p in j["query"]["pages"] for c in p.get("categories", [])]
def text(t):
    j = wp(dict(action="query", prop="revisions", rvprop="content", rvslots="main", titles=t)); p = j["query"]["pages"][0]
    return p["revisions"][0]["slots"]["main"]["content"] if "revisions" in p else None
def members(cat, ns=None):
    out, cont = [], {}
    while True:
        j = wp(dict(action="query", list="categorymembers", cmtitle=cat, cmlimit=500, **({"cmnamespace": ns} if ns is not None else {}), **cont))
        out += [m["title"] for m in j["query"]["categorymembers"]]
        if "continue" not in j: return out
        cont = j["continue"]
print("### cats of cavs", cats("Template:Cleveland Cavaliers 2015–16 NBA champions"))
print("### cavs text"); print(text("Template:Cleveland Cavaliers 2015–16 NBA champions"))
el = members("Category:EuroLeague champions navigational boxes")
print("### EL", [t for t in el if any(y in t for y in ["2016–17","2000","1995–96","1998–99"])])
t = [x for x in el if "2016–17" in x]
if t: print("### EL text"); print(text(t[0]))
for c in ["Category:Basketball Olympic squad navigational boxes", "Category:United States Olympic men's national basketball team templates"]:
    m = members(c); print("###", c, len(m)); print(m[:80])
