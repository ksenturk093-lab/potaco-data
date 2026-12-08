"""Potaco oyuncu verisi uretici.

Kaynaklar:
  - EuroLeague resmi API (2000-01'den bugune sezon kadrolari)
  - Wikidata (NBA oyunculari, takimlar, milliyet, pozisyon, MVP / Yilin Caylagi)
  - Wikipedia (NBA ve EuroLeague sampiyon kadrolari, olimpiyat altinlari, All-Star listesi)

Cikti:
  data/players.txt  -> satir basina: isim|ulke|pozisyon|takimlar|basarilar|takma adlar|onemli(1/0)
  data/meta.json    -> takim ve ulke adlari, uretim tarihi, sayilar
"""
import json, os, re, sys, time, unicodedata, datetime
from collections import defaultdict
import requests

UA = {"User-Agent": "PotacoDataBot/1.0 (https://github.com/ksenturk093-lab/potaco-data; basketball trivia game data)"}
WD = "https://query.wikidata.org/sparql"
WP = "https://en.wikipedia.org/w/api.php"
EL = "https://api-live.euroleague.net/v2/competitions/E/seasons"
OUT = os.path.join(os.path.dirname(__file__), "..", "data")
S = requests.Session(); S.headers.update(UA)

def log(*a):
    print(*a, flush=True)

def get(url, params=None, headers=None, tries=4, timeout=120, post=False):
    for i in range(tries):
        try:
            r = S.post(url, data=params, headers=headers, timeout=timeout) if post else S.get(url, params=params, headers=headers, timeout=timeout)
            if r.status_code == 429 or r.status_code >= 500:
                wait = min(int(r.headers.get("Retry-After", "0") or 0) or 15 * (i + 1), 320)
                log(f"  {r.status_code}, {wait}s bekleniyor"); time.sleep(wait); continue
            return r
        except requests.RequestException as e:
            log("  hata:", e); time.sleep(5 * (i + 1))
    return None

def sparql(q, tries=5):
    for i in range(tries):
        r = get(WD, {"query": q, "format": "json"}, {"Accept": "application/sparql-results+json"}, timeout=180, post=len(q) > 1500)
        time.sleep(2)
        if r is None or not r.ok:
            log(f"  Wikidata {r.status_code if r else '-'}: {r.text[:200] if r else ''}"); time.sleep(20); continue
        try:
            return [{k: v["value"] for k, v in b.items()} for b in r.json()["results"]["bindings"]]
        except ValueError:
            log("  Wikidata cevabi yarim kaldi, tekrar deneniyor"); time.sleep(30)
    raise RuntimeError("Wikidata sorgusu basarisiz: " + q[:120])

qid = lambda u: u.rsplit("/", 1)[-1]

def norm(s):
    s = unicodedata.normalize("NFD", s.lower().replace("ı", "i"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]", "", s.replace("-", " ")).strip()

# ---------------------------------------------------------------- onbellek
CACHE = os.path.join(OUT, "cache")

def _enc(o):
    if isinstance(o, set): return {"__set__": sorted(o)}
    if isinstance(o, dict): return {k: _enc(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [_enc(v) for v in o]
    return o

def _dec(o):
    if isinstance(o, dict):
        if set(o) == {"__set__"}: return set(o["__set__"])
        return {k: _dec(v) for k, v in o.items()}
    if isinstance(o, list): return [_dec(v) for v in o]
    return o

def load(name):
    """Onbellekteki kayit ve yasi (gun). Tarih dosyanin icinde tutulur, cunku git dosya tarihlerini korumaz."""
    path = os.path.join(CACHE, name + ".json")
    if not os.path.exists(path): return None, 1e9
    with open(path, encoding="utf-8") as f: raw = json.load(f)
    if isinstance(raw, dict) and "_saved" in raw:
        return _dec(raw["v"]), (time.time() - raw["_saved"]) / 86400
    return _dec(raw), 1e9  # eski bicim: tarihi bilinmiyor

def cached(name, fn, max_age_days=0):
    """Kaynaktan cek; basarisiz olursa son basarili sonucu kullan.
    max_age_days > 0 ise bu kadar yeni bir kayit varsa kaynaga hic gitme."""
    path = os.path.join(CACHE, name + ".json")
    t = time.time()
    old, age = load(name)
    if max_age_days and old is not None and age < max_age_days:
        log(f"[{name}] {age:.1f} gunluk kayit kullaniliyor")
        return old
    try:
        v = fn()
        os.makedirs(CACHE, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f: json.dump({"_saved": time.time(), "v": _enc(v)}, f, ensure_ascii=False)
        log(f"[{name}] guncellendi ({time.time() - t:.0f} sn)")
        return v
    except Exception as e:
        log(f"[{name}] kaynak basarisiz: {e}")
        if old is not None:
            log(f"[{name}] onceki kayit kullaniliyor")
            return old
        raise

# ---------------------------------------------------------------- NBA takimlari
NBA_TEAMS = {
 "ATL": ["Atlanta Hawks", "St. Louis Hawks", "Milwaukee Hawks", "Tri-Cities Blackhawks"],
 "BOS": ["Boston Celtics"], "BKN": ["Brooklyn Nets", "New Jersey Nets", "New York Nets"],
 "CHA": ["Charlotte Hornets", "Charlotte Bobcats"], "CHI": ["Chicago Bulls"], "CLE": ["Cleveland Cavaliers"],
 "DAL": ["Dallas Mavericks"], "DEN": ["Denver Nuggets"], "DET": ["Detroit Pistons", "Fort Wayne Pistons"],
 "GSW": ["Golden State Warriors", "San Francisco Warriors", "Philadelphia Warriors"],
 "HOU": ["Houston Rockets", "San Diego Rockets"], "IND": ["Indiana Pacers"],
 "LAC": ["Los Angeles Clippers", "LA Clippers", "San Diego Clippers", "Buffalo Braves"],
 "LAL": ["Los Angeles Lakers", "Minneapolis Lakers"], "MEM": ["Memphis Grizzlies", "Vancouver Grizzlies"],
 "MIA": ["Miami Heat"], "MIL": ["Milwaukee Bucks"], "MIN": ["Minnesota Timberwolves"],
 "NOP": ["New Orleans Pelicans", "New Orleans Hornets", "New Orleans/Oklahoma City Hornets"],
 "NYK": ["New York Knicks"], "OKC": ["Oklahoma City Thunder", "Seattle SuperSonics"],
 "ORL": ["Orlando Magic"], "PHI": ["Philadelphia 76ers", "Syracuse Nationals"], "PHX": ["Phoenix Suns"],
 "POR": ["Portland Trail Blazers"], "SAC": ["Sacramento Kings", "Kansas City Kings", "Kansas City-Omaha Kings", "Cincinnati Royals", "Rochester Royals"],
 "SAS": ["San Antonio Spurs"], "TOR": ["Toronto Raptors"], "UTA": ["Utah Jazz", "New Orleans Jazz"],
 "WAS": ["Washington Wizards", "Washington Bullets", "Capital Bullets", "Baltimore Bullets", "Chicago Packers", "Chicago Zephyrs"],
}
NBA_NAME = {norm(n): c for c, ns in NBA_TEAMS.items() for n in ns}
NBA_FULL = {c: ns[0] for c, ns in NBA_TEAMS.items()}

# Wikidata kulup adi -> EuroLeague kulubu bulmak icin anahtar kelimeler (2000 oncesi kariyerler icin)
EURO_KEYS = ["fenerbahce", "efes", "real madrid", "barcelona", "cska", "olympiacos", "olympiakos", "panathinaikos",
             "maccabi tel aviv", "zalgiris", "olimpia milano", "baskonia", "tau ceramica", "partizan", "crvena zvezda",
             "red star", "monaco", "bayern", "virtus bologna", "valencia", "galatasaray", "darussafaka", "unicaja",
             "khimki", "unics", "lokomotiv kuban", "asvel", "alba berlin", "brose", "bamberg", "zenit", "cibona",
             "olimpija", "benetton", "treviso", "montepaschi", "mens sana", "joventut", "aek", "paok", "ulker", "besiktas",
             "hapoel tel aviv", "paris basketball", "dubai"]

POS = {"point guard": "G", "shooting guard": "G", "guard": "G", "combo guard": "G", "swingman": "GF",
       "small forward": "F", "power forward": "F", "forward": "F", "point forward": "F",
       "center": "C", "centre": "C", "forward-center": "FC", "forward center": "FC", "guard-forward": "GF"}

# ---------------------------------------------------------------- 1. EuroLeague API
def euroleague(prev=None):
    """Gecmis sezonlar degismez: onceki kayit varsa sadece son iki sezonu (ve eksikleri) cek."""
    prev = prev or {}
    clubs, people, done = prev.get("clubs", {}), prev.get("people", {}), set(prev.get("done", []))
    year = datetime.date.today().year
    for y in range(2000, year + 1):
        sc = f"E{y}"
        if sc in done and y < year - 1: continue
        r = get(f"{EL}/{sc}/people", {"personType": "J"})
        if r is None or not r.ok:
            log(f"EL {sc}: kadro yok ({r.status_code if r else '-'})"); continue
        data = r.json().get("data", [])
        n = 0
        for e in data:
            if e.get("type") != "J" or not e.get("club"): continue
            c = e["club"]; code = c.get("code")
            if not code: continue
            if code not in clubs or clubs[code]["season"] <= y:
                clubs[code] = {"name": c.get("name") or code, "ab": c.get("tvCode") or code,
                               "alias": c.get("clubPermanentAlias") or c.get("abbreviatedName") or "", "season": y}
            p = e["person"]; pc = p["code"]
            d = people.setdefault(pc, {"name": p.get("name", ""), "birth": (p.get("birthDate") or "")[:10],
                                       "country": (p.get("country") or {}).get("name", ""),
                                       "ccode": (p.get("country") or {}).get("code", ""),
                                       "pos": set(), "clubs": set(), "seasons": set()})
            d["clubs"].add(code); d["seasons"].add(f"{y}:{code}"); n += 1
            pn = (e.get("positionName") or "").lower()
            if pn: d["pos"].add(POS.get(pn, ""))
        if n: done.add(sc)
        log(f"EL {sc}: {n} oyuncu kaydi")
        time.sleep(2)
    log(f"EuroLeague: {len(clubs)} kulup, {len(people)} oyuncu")
    return {"clubs": clubs, "people": people, "done": done}

def el_name(raw):
    if "," in raw:
        last, first = [x.strip() for x in raw.split(",", 1)]
        raw = f"{first} {last}".strip()
    def cap(w):
        w = w.lower()
        if w.startswith("mc") and len(w) > 2: return "Mc" + w[2:].capitalize()
        if "'" in w: return "'".join(x.capitalize() for x in w.split("'"))
        return "-".join(x.capitalize() for x in w.split("-"))
    return " ".join(cap(w) for w in raw.split())

# ---------------------------------------------------------------- 2. Wikidata
NBA_PLAYERS = "?t wdt:P118 wd:Q155223 . ?p wdt:P54 ?t ; wdt:P106 wd:Q3665646 ."

def wd_all_ids():
    return sorted({qid(r["p"]) for r in sparql(f"""SELECT DISTINCT ?p WHERE {{ {NBA_PLAYERS} }}""")})

def wd_active_ids():
    """NBA takimiyla bitis tarihi olmayan kaydi bulunan, 42 yasindan genc oyuncular (aktif sayilir)."""
    y = datetime.date.today().year - 42
    rows = sparql(f"""SELECT DISTINCT ?p WHERE {{ ?p p:P54 ?st . ?st ps:P54 ?t . ?t wdt:P118 wd:Q155223 .
        FILTER NOT EXISTS {{ ?st pq:P582 ?e }} ?p wdt:P106 wd:Q3665646 ; wdt:P569 ?b . FILTER(YEAR(?b) >= {y}) }}""")
    return sorted({qid(r["p"]) for r in rows})

def wd_details(ids, P):
    """Verilen oyuncularin bilgilerini Wikidata'dan bastan cekip P icine yaz (eskisinin yerine)."""
    ids = sorted(ids)
    def batched(body, n=300):
        for i in range(0, len(ids), n):
            vals = " ".join("wd:" + q for q in ids[i:i + n])
            yield from sparql(f"""SELECT DISTINCT * WHERE {{ VALUES ?p {{ {vals} }} {body} }}""")
    fresh = {}
    for r in batched("""OPTIONAL { ?p rdfs:label ?l FILTER(LANG(?l)="en") } OPTIONAL { ?p rdfs:label ?lm FILTER(LANG(?lm)="mul") } OPTIONAL { ?p wdt:P569 ?birth }
        OPTIONAL { ?art schema:about ?p ; schema:isPartOf <https://en.wikipedia.org/> } OPTIONAL { ?p wikibase:sitelinks ?links }"""):
        q = qid(r["p"])
        d = fresh.setdefault(q, {"name": r.get("l") or r.get("lm", ""), "birth": r.get("birth", "")[:10], "title": "", "links": int(r.get("links", 0) or 0),
                                 "nat": "", "nat2": "", "pos": set(), "nba": set(), "euro": set(), "ach": set(), "alias": set()})
        if r.get("art"): d["title"] = requests.utils.unquote(r["art"].rsplit("/wiki/", 1)[-1]).replace("_", " ")
    pairs = list(batched("?p wdt:P54 ?team ."))
    tids = sorted({qid(r["team"]) for r in pairs})
    tlabel = {}
    for i in range(0, len(tids), 400):
        vals = " ".join("wd:" + t for t in tids[i:i + 400])
        for r in sparql(f"""SELECT ?team ?tl WHERE {{ VALUES ?team {{ {vals} }} ?team rdfs:label ?tl FILTER(LANG(?tl) IN ("en", "mul")) }}"""):
            tlabel.setdefault(qid(r["team"]), set()).add(norm(r["tl"]))
    for r in pairs:
        d = fresh.get(qid(r["p"]))
        if not d: continue
        for n in tlabel.get(qid(r["team"]), ()):
            if n in NBA_NAME: d["nba"].add(NBA_NAME[n]); break
            k = next((k for k in EURO_KEYS if k in n), None)
            if k: d["euro"].add(k); break
    for prop, key in (("P1532", "nat"), ("P27", "nat2")):
        for r in batched(f"?p wdt:{prop} ?c . ?c wdt:P984 ?ioc ."):
            d = fresh.get(qid(r["p"]))
            if d and not d[key]: d[key] = r["ioc"]
    for r in batched('?p wdt:P413 ?pos . ?pos rdfs:label ?pl FILTER(LANG(?pl) IN ("en", "mul"))'):
        d = fresh.get(qid(r["p"]))
        if d and POS.get(r["pl"].lower()): d["pos"].add(POS[r["pl"].lower()])
    for r in batched("VALUES ?a { wd:Q222047 wd:Q644357 } ?p wdt:P166 ?a ."):
        d = fresh.get(qid(r["p"]))
        if d: d["ach"].add({"Q222047": "MVP", "Q644357": "ROY"}[qid(r["a"])])
    for r in batched('?p skos:altLabel ?al FILTER(LANG(?al) IN ("en", "mul"))'):
        d = fresh.get(qid(r["p"]))
        if d and len(r["al"]) < 40: d["alias"].add(r["al"])
    if len(fresh) < len(ids) * 0.9: raise RuntimeError(f"Wikidata eksik cevap verdi ({len(fresh)}/{len(ids)})")
    P.update(fresh)
    return P

def countries():
    C = {}
    for r in sparql("""SELECT ?ioc ?en ?tr ?dem WHERE { ?c wdt:P984 ?ioc . OPTIONAL { ?c rdfs:label ?en FILTER(LANG(?en)="en") } OPTIONAL { ?c rdfs:label ?mul FILTER(LANG(?mul)="mul") }
        OPTIONAL { ?c rdfs:label ?tr FILTER(LANG(?tr)="tr") } }"""):
        en = r.get("en") or r.get("mul") or r["ioc"]
        C.setdefault(r["ioc"], {"en": en, "tr": r.get("tr") or en})
    return C

def match_el_to_wikidata(people, P, prev=None):
    """EuroLeague oyuncularini dogum tarihi + soyadi ile Wikidata'ya esle. Daha once denenenleri tekrar deneme."""
    prev = prev or {}
    link = dict(prev.get("link", {}))
    tried = set(prev.get("tried", link.keys()))
    extra = {q: v for q, v in prev.get("extra", {}).items() if q in set(link.values())}
    todo = {pc: d for pc, d in people.items() if pc not in tried}
    log(f"Eslestirilecek yeni EuroLeague oyuncusu: {len(todo)} (daha once denenen: {len(tried)})")
    by_birth = defaultdict(list)
    for q, p in P.items():
        if p.get("birth"): by_birth[p["birth"]].append(q)
    cand = {}
    need = sorted({d["birth"] for d in todo.values() if d["birth"]})
    for i in range(0, len(need), 60):
        vals = " ".join(f'"{b}T00:00:00Z"^^xsd:dateTime' for b in need[i:i + 60])
        for r in sparql(f"""SELECT DISTINCT ?p ?l ?birth WHERE {{ VALUES ?birth {{ {vals} }} ?p wdt:P569 ?birth . ?p wdt:P106 wd:Q3665646 .
            OPTIONAL {{ ?p rdfs:label ?l FILTER(LANG(?l)="en") }} OPTIONAL {{ ?p rdfs:label ?lm FILTER(LANG(?lm)="mul") }} }}"""):
            q = qid(r["p"])
            if q in P or q in cand: continue
            cand[q] = {"name": r.get("l") or r.get("lm", ""), "birth": r["birth"][:10], "links": 0, "nat": "", "title": ""}
            by_birth[r["birth"][:10]].append(q)
    new = {}
    for pc, d in todo.items():
        last = norm(d["name"].split(",")[0]).split()
        for q in by_birth.get(d["birth"], []):
            nm = norm((P.get(q) or cand.get(q) or extra.get(q) or {}).get("name", ""))
            if last and any(w in nm.split() for w in last):
                new[pc] = q; break
    need_info = sorted({q for q in new.values() if q in cand and q not in extra})
    for i in range(0, len(need_info), 300):
        vals = " ".join("wd:" + q for q in need_info[i:i + 300])
        for r in sparql(f"""SELECT ?p ?art ?links ?ioc WHERE {{ VALUES ?p {{ {vals} }} OPTIONAL {{ ?art schema:about ?p ; schema:isPartOf <https://en.wikipedia.org/> }}
            OPTIONAL {{ ?p wikibase:sitelinks ?links }} OPTIONAL {{ ?p wdt:P1532 ?c . ?c wdt:P984 ?ioc }} }}"""):
            e = cand[qid(r["p"])]
            if r.get("art"): e["title"] = requests.utils.unquote(r["art"].rsplit("/wiki/", 1)[-1]).replace("_", " ")
            e["links"] = int(r.get("links", 0) or 0)
            if r.get("ioc") and not e["nat"]: e["nat"] = r["ioc"]
    for q in need_info: extra[q] = cand[q]
    link.update(new); tried |= set(todo)
    log(f"EuroLeague-Wikidata eslesmesi: yeni {len(new)}/{len(todo)}, toplam {len(link)}/{len(people)}")
    return {"link": link, "extra": extra, "tried": tried}

def fill_names(D):
    """Adi bos kalan Wikidata kayitlarinin adini (en, yoksa mul) doldur."""
    ids = sorted(q for q, v in D.items() if not v.get("name"))
    for i in range(0, len(ids), 300):
        vals = " ".join("wd:" + q for q in ids[i:i + 300])
        for r in sparql(f"""SELECT ?p ?l ?lang WHERE {{ VALUES ?p {{ {vals} }} ?p rdfs:label ?l . BIND(LANG(?l) AS ?lang) FILTER(?lang IN ("en", "mul")) }}"""):
            d = D[qid(r["p"])]
            if not d["name"] or r["lang"] == "en": d["name"] = r["l"]
    log(f"Adi doldurulan kayit: {len(ids) - sum(1 for q in ids if not D[q]['name'])}/{len(ids)}")
    return D

def award_winners():
    """MVP ve Yilin Caylagi kazananlari (odul maddesindeki 'kazanan' kayitlari)."""
    out = {"MVP": set(), "ROY": set()}
    for r in sparql("""SELECT ?a ?p WHERE { VALUES ?a { wd:Q222047 wd:Q644357 } { ?a p:P1346 ?s . ?s ps:P1346 ?p } UNION { ?p wdt:P166 ?a } }"""):
        out[{"Q222047": "MVP", "Q644357": "ROY"}[qid(r["a"])]].add(qid(r["p"]))
    log(f"Odul kazananlari: MVP {len(out['MVP'])}, ROY {len(out['ROY'])}")
    return out

# ---------------------------------------------------------------- 3. Wikipedia
def wp(params):
    r = get(WP, dict(params, format="json", formatversion=2))
    r.raise_for_status(); time.sleep(0.3); return r.json()

def cat_members(cat):
    out, cont = [], {}
    while True:
        j = wp(dict(action="query", list="categorymembers", cmtitle=cat, cmlimit=500, cmnamespace=10, **cont))
        out += [m["title"] for m in j["query"]["categorymembers"]]
        if "continue" not in j: return out
        cont = j["continue"]

def page_text(titles):
    out = {}
    for i in range(0, len(titles), 40):
        j = wp(dict(action="query", prop="revisions", rvprop="content", rvslots="main", titles="|".join(titles[i:i + 40])))
        for p in j["query"]["pages"]:
            if "revisions" in p: out[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
    return out

def roster_links(txt):
    """Sablonun sadece list1 (oyuncular) bolumundeki baglantilar."""
    m = re.search(r"\|\s*list1\s*=(.*?)(?:\n\s*\|\s*(?:list2|group2|below)\s*=|\Z)", txt, re.S)
    if m: body = m.group(1)
    else:  # milli takim kadro sablonlari: | p1 = [[...]]
        body = "\n".join(re.findall(r"^\s*\|\s*p\d+\s*=(.*)$", txt, re.M))
    return [l.split("|")[0].strip() for l in re.findall(r"\[\[([^\]]+)\]\]", body)
            if not l.lower().startswith(("file:", "image:"))]

def resolve(titles):
    """Yonlendirmeleri asil makale adina cevir."""
    res = {}
    titles = list(set(t.replace("_", " ") for t in titles))
    for i in range(0, len(titles), 50):
        j = wp(dict(action="query", titles="|".join(titles[i:i + 50]), redirects=1))
        norm_map = {n["from"]: n["to"] for n in j["query"].get("normalized", [])}
        red = {r["from"]: r["to"] for r in j["query"].get("redirects", [])}
        for t in titles[i:i + 50]:
            a = norm_map.get(t, t); res[t] = red.get(a, a)
    return res

def champions(cat, filt=None):
    tl = [t for t in cat_members(cat) if (filt is None or filt(t))]
    txt = page_text(tl)
    names = set()
    for t, x in txt.items(): names.update(roster_links(x))
    log(f"{cat}: {len(tl)} sablon, {len(names)} oyuncu baglantisi")
    return names

def award_navbox(phrase):
    """Odul navbox sablonundaki (sadece kazananlar) baglantilar."""
    j = wp(dict(action="query", list="search", srsearch=f'intitle:"{phrase}"', srnamespace=10, srlimit=20))
    cands = [h["title"] for h in j["query"]["search"] if phrase.lower() in h["title"].lower() and "/" not in h["title"]]
    if not cands:
        log(f"{phrase}: sablon bulunamadi"); return set()
    txt = page_text(cands[:1]).get(cands[0], "")
    links = {l.split("|")[0].strip() for l in re.findall(r"\[\[([^\]]+)\]\]", txt)}
    log(f"{phrase}: {cands[0]} -> {len(links)} baglanti")
    return links

def allstars():
    names, cont = set(), {}
    while True:
        j = wp(dict(action="query", prop="links", titles="List of NBA All-Stars", plnamespace=0, pllimit=500, **cont))
        for p in j["query"]["pages"]:
            names.update(l["title"] for l in p.get("links", []))
        if "continue" not in j: break
        cont = j["continue"]
    log(f"All-Star listesi: {len(names)} baglanti")
    return names

# ---------------------------------------------------------------- birlestirme
def main():
    os.makedirs(OUT, exist_ok=True)
    FULL_DAYS = 90  # arsivin (emekli oyuncular dahil) bastan yenilenme araligi

    prevE, _ = load("euroleague")
    E = cached("euroleague", lambda: euroleague(prevE))
    clubs, people = E["clubs"], E["people"]

    def wd():
        P, _ = load("wikidata_nba")
        meta_old, _ = load("archive_info")
        age = (time.time() - meta_old["full"]) / 86400 if meta_old else 0.0
        if P is None or age > FULL_DAYS:
            log("Wikidata: tum NBA oyunculari bastan cekiliyor (arsiv)")
            ids = wd_all_ids(); P = wd_details(ids, {})
            if len(P) < 3000: raise RuntimeError("Wikidata NBA verisi beklenenden az")
            with open(os.path.join(CACHE, "archive_info.json"), "w") as f: json.dump({"_saved": time.time(), "v": {"full": time.time()}}, f)
        else:
            act = wd_active_ids()
            log(f"Wikidata: arsiv {len(P)} oyuncu ({age:.0f} gunluk), sadece aktif {len(act)} oyuncu guncelleniyor")
            if len(act) < 200: raise RuntimeError(f"aktif oyuncu sayisi supheli: {len(act)}")
            P = wd_details(act, P)
        return fill_names(P)
    P = cached("wikidata_nba", wd)
    C = cached("countries", countries, 30)
    prevM, _ = load("el_wikidata_match")
    def mt():
        m = match_el_to_wikidata(people, P, prevM)
        fill_names(m["extra"]); return m
    M = cached("el_wikidata_match", mt)
    link, extra = M["link"], M["extra"]
    try: AW = cached("awards", award_winners, 6)
    except Exception: AW = {}
    for k, qs in AW.items():
        for q in qs:
            if q in P: P[q]["ach"].add(k)

    def wiki():
        og_f = lambda t: " men " in (" " + t.lower().replace("men's", "men") + " ") and not any(w in t.lower() for w in ("women", "youth", "girls", "boys", "winners"))
        return {"nc": champions("Category:NBA champions navigational boxes"),
                "ec": champions("Category:EuroLeague champions navigational boxes", lambda t: "Suproleague" not in t),
                "og": champions("Category:Basketball Olympic champions navigational boxes", og_f),
                "awards": {k: award_navbox(ph) for k, ph in (("MVP", "NBA Most Valuable Player"), ("ROY", "NBA Rookie of the Year"))},
                "asr": allstars()}
    W = cached("wikipedia", wiki, 6)
    nc, ec, og, asr, award_links = W["nc"], W["ec"], W["og"], W["asr"], W["awards"]
    R = cached("redirects", max_age_days=6, fn=lambda: resolve(list(nc | ec | og | asr | award_links["MVP"] | award_links["ROY"])))
    nc, ec, og, asr = ({R.get(t, t) for t in s} for s in (nc, ec, og, asr))
    award_links = {k: {R.get(t, t) for t in v} for k, v in award_links.items()}

    # EuroLeague kulup kodlari: Wikidata anahtar kelimesi -> EL kulup kodu
    def club_for(key):
        cands = [(v["season"], c) for c, v in clubs.items() if key in norm(v["name"] + " " + v["alias"])]
        return max(cands)[1] if cands else None
    key2club = {k: club_for(k) for k in EURO_KEYS}

    rows = {}
    def row(key):
        return rows.setdefault(key, {"name": "", "nat": "", "pos": set(), "teams": set(), "ach": set(), "alias": set(),
                                     "links": 0, "elseasons": 0, "title": ""})
    for q, p in P.items():
        if not p["name"] or not p["nba"]: continue
        r = row(q); r.update(name=p["name"], nat=p["nat"] or p["nat2"], links=p["links"], title=p["title"])
        r["pos"] |= p["pos"]; r["teams"] |= p["nba"]; r["ach"] |= p["ach"]; r["alias"] |= p["alias"]
        for k in p["euro"]:
            if key2club.get(k): r["teams"].add("e" + key2club[k])
    for pc, d in people.items():
        q = link.get(pc)
        key = q or ("el" + pc)
        r = row(key)
        if not r["name"]:
            w = (P.get(q) or extra.get(q) or {}) if q else {}
            r["name"] = w.get("name") or el_name(d["name"])
            r["links"] = w.get("links", 0); r["title"] = w.get("title", "")
            r["nat"] = w.get("nat", "")
        if not r["nat"]:
            ioc = d["ccode"] if d["ccode"] in C else next((k for k, v in C.items() if v["en"] == d["country"]), d["ccode"])
            r["nat"] = ioc
            if ioc and ioc not in C and d["country"]: C[ioc] = {"en": d["country"], "tr": d["country"]}
        r["pos"] |= {x for x in d["pos"] if x}
        r["teams"] |= {"e" + c for c in d["clubs"]}
        r["elseasons"] = len({x.split(":")[0] for x in d["seasons"]})
        alt = el_name(d["name"])
        if norm(alt) != norm(r["name"]): r["alias"].add(alt)

    for r in rows.values():
        t = r["title"]
        if t in nc: r["ach"].add("NC")
        if t in ec: r["ach"].add("EC")
        if t in og: r["ach"].add("OG")
        if t in asr and any(x[0] != "e" for x in r["teams"]): r["ach"].add("AS")
        nba = any(x[0] != "e" for x in r["teams"])
        for k, v in award_links.items():
            if nba and t in v: r["ach"].add(k)

    lines, used = [], set()
    for r in sorted(rows.values(), key=lambda r: (-r["links"], r["name"])):
        if not r["name"] or not r["teams"]: continue
        name = r["name"].replace("|", " ").strip()
        if name in used:
            continue
        used.add(name)
        pos = "".join(x for x in "GFC" if any(x in p for p in r["pos"])) or "F"
        notable = 1 if (r["links"] >= 12 or r["ach"] or r["elseasons"] >= 3) else 0
        alias = ";".join(sorted(a.replace("|", " ").replace(";", " ") for a in r["alias"] if a != name))[:200]
        lines.append("|".join([name, r["nat"] or "UNK", pos, " ".join(sorted(r["teams"])), " ".join(sorted(r["ach"])), alias, str(notable)]))

    teams = {c: {"ab": c, "name": NBA_FULL[c], "lg": "NBA"} for c in NBA_TEAMS}
    NICE = {"ULK": "Fenerbahçe", "IST": "Anadolu Efes", "GAL": "Galatasaray", "BES": "Beşiktaş", "DAR": "Darüşşafaka",
            "KSK": "Karşıyaka", "MIL": ("EA7", "Olimpia Milano"), "TEL": "Maccabi Tel Aviv", "FOR": "Fortitudo Bologna",
            "RED": "Crvena Zvezda", "ZAL": "Žalgiris", "BER": "ALBA Berlin", "TRE": "Benetton Treviso", "ROM": "Virtus Roma",
            "SIE": "Mens Sana Siena", "PAM": "Valencia", "MAL": "Unicaja Málaga", "ASV": "ASVEL", "HTA": "Hapoel Tel Aviv",
            "LJU": "Olimpija Ljubljana", "PAO": "PAOK", "ORL": ("ORLN", "Orléans"), "CHA": ("CHRL", "Charleroi"),
            "MUN": "Bayern Munich", "MCO": "AS Monaco", "PRS": "Paris Basketball", "JER": "Hapoel Jerusalem"}
    for c, v in clubs.items():
        nice = NICE.get(c)
        ab, name = (nice if isinstance(nice, tuple) else (v["ab"], nice or v["alias"] or v["name"]))
        if ab in NBA_TEAMS: ab = ab + "*"
        teams["e" + c] = {"ab": ab, "name": name, "lg": "EL", "last": v["season"]}
    used_nat = {l.split("|")[1] for l in lines}
    meta = {"generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "players": len(lines),
            "notable": sum(l.endswith("|1") for l in lines), "teams": teams,
            "nations": {k: v for k, v in C.items() if k in used_nat},
            "sources": ["EuroLeague API (api-live.euroleague.net)", "Wikidata (CC0)", "Wikipedia (CC BY-SA)"]}
    with open(os.path.join(OUT, "players.txt"), "w", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")
    with open(os.path.join(OUT, "meta.json"), "w", encoding="utf-8") as f: json.dump(meta, f, ensure_ascii=False, indent=1)
    cnt = defaultdict(int)
    for l in lines:
        for a in l.split("|")[4].split(): cnt[a] += 1
    log(f"BITTI: {len(lines)} oyuncu, {meta['notable']} onemli, basarilar: {dict(cnt)}")
    for nm in ["LeBron James", "Hidayet Türkoğlu", "Mehmet Okur", "Melih Mahmutoğlu", "Vasilije Micić", "Luka Dončić", "Šarūnas Jasikevičius", "Kostas Sloukas"]:
        log("  ornek:", next((l for l in lines if l.startswith(nm + "|")), nm + " YOK"))

if __name__ == "__main__":
    main()
