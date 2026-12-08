import requests, re
UA = {"User-Agent": "PotacoDataBot/1.0 (https://github.com/ksenturk093-lab/potaco-data)"}
WP = "https://en.wikipedia.org/w/api.php"
def wp(p): return requests.get(WP, params=dict(p, format="json", formatversion=2), headers=UA, timeout=60).json()
j = wp(dict(action="query", list="categorymembers", cmtitle="Category:Basketball Olympic champions navigational boxes", cmlimit=500))
T = [m["title"] for m in j["query"]["categorymembers"]]; print("### OG members", T)
for t in [x for x in T if "2008" in x or "1992" in x or "2004" in x][:3] + ["Template:NBA Most Valuable Player Award", "Template:NBA Rookie of the Year Award"]:
    j = wp(dict(action="query", prop="revisions", rvprop="content", rvslots="main", titles=t)); p = j["query"]["pages"][0]
    print("###", t); print(p["revisions"][0]["slots"]["main"]["content"][:1800] if "revisions" in p else "YOK")
