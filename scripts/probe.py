"""Kaynaklara erisim testi: her API'ye kucuk bir istek atar, durumu ve ornek cevabi yazar."""
import json, requests, time
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
     "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9"}
NBA = dict(H, **{"Referer": "https://www.nba.com/", "Origin": "https://www.nba.com", "x-nba-stats-origin": "stats", "x-nba-stats-token": "true"})
tests = [
 ("EL v2 clubs", "https://api-live.euroleague.net/v2/competitions/E/seasons/E2024/clubs", H),
 ("EL v2 people", "https://api-live.euroleague.net/v2/competitions/E/seasons/E2024/clubs/ULK/people", H),
 ("EL v1 teams", "https://api-live.euroleague.net/v1/teams?seasonCode=E2003", H),
 ("NBA gamelog", "https://stats.nba.com/stats/leaguegamelog?Counter=1000&DateFrom=&DateTo=&Direction=DESC&LeagueID=00&PlayerOrTeam=P&Season=1999-00&SeasonType=Playoffs&Sorter=DATE", NBA),
 ("NBA playerawards", "https://stats.nba.com/stats/playerawards?PlayerID=2544", NBA),
 ("NBA cdn players", "https://cdn.nba.com/static/json/staticData/playerIndex.json", H),
 ("Wikidata", "https://query.wikidata.org/sparql?format=json&query=SELECT%20(COUNT(*)%20AS%20%3Fn)%20WHERE%20%7B%20%3Fp%20wdt%3AP54%20wd%3AQ121783%20%7D", H),
 ("BBRef", "https://www.basketball-reference.com/players/t/turkohe01.html", H),
]
for name, url, h in tests:
    t = time.time()
    try:
        r = requests.get(url, headers=h, timeout=40)
        body = r.text
        print(f"### {name}: HTTP {r.status_code} in {time.time()-t:.1f}s, {len(body)} bytes")
        print(body[:1500].replace("\n", " "))
    except Exception as e:
        print(f"### {name}: ERROR {type(e).__name__}: {e}")
    print()
