import requests, re, time
H = {"User-Agent": "PotacoDataBot/1.0 (https://github.com/ksenturk093-lab/potaco-data)"}
for u in ["https://api-live.euroleague.net/v1/teams?seasonCode=E2003",
          "https://api-live.euroleague.net/v2/competitions/E/seasons/E2003/people",
          "https://api-live.euroleague.net/v2/competitions/E/seasons/E2003/people?personType=J",
          "https://api-live.euroleague.net/v3/competitions/E/seasons/E2003/people"]:
    r = requests.get(u, headers=H, timeout=60); t = r.text
    print("###", u, r.status_code, len(t), dict((k, v) for k, v in r.headers.items() if "rate" in k.lower() or "retry" in k.lower()))
    i = t.find("<player"); print(t[i:i+700] if i >= 0 else t[:700]); print(); time.sleep(3)
