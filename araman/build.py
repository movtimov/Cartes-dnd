#!/usr/bin/env python3
"""python build.py <dossier des 4 fichiers .ods>  ->  data.js   (pip install pandas odfpy)"""
import sys, json, collections, glob, re, pandas as pd

DIR = sys.argv[1] + "/"
d = pd.read_excel(DIR + "C4_AllRolls_Public.ods", engine="odf")
d = d[d.Episode.astype(str).str.startswith("C4E")]

# Sécurité : un épisode identique à un précédent est une erreur de copie -> exclu
seen, bad = {}, []
for ep, g in d.groupby("Episode"):
    key = g.drop(columns=["Episode", "Player"]).to_csv(index=False)
    if key in seen: bad.append([int(ep[3:]), int(seen[key][3:])])
    else: seen[key] = ep
d = d[d.Episode.isin(seen.values())]

def num(v):
    try:
        x = float(v); return x if x == x else None
    except (TypeError, ValueError): return None

rows, warn = {}, []
known = d[d.Player.notna() & (d.Player != "Brennan") & (d.Character.astype(str) != "0")]
who = known.groupby("Character").Player.first().to_dict()
pcs = d[d.Character.isin(who)]
for r in pcs.to_dict("records"):
    ep, c = int(r["Episode"][3:]), str(r["Character"]).strip()
    a = rows.setdefault((ep, c), dict(e=ep, c=c, p=who[c], dmg=0, max=0, heal=0, kill=0, hdy=0, sk={}))
    tot, raw = num(r["Dice Total"]), num(r["Dice Raw"])
    if raw is not None and not 1 <= raw <= 20:
        warn.append(f"E{ep} {c}: dé brut impossible {raw}"); raw = None
    if tot is not None or raw is not None:
        t = r["Type of Roll"] if isinstance(r["Type of Roll"], str) else "Attack"
        s = a["sk"].setdefault(t, [0, 0, 0, 0, 0, 0, 0, 0])  # jets, nTot, sTot, nBrut, sBrut, n20, n1
        s[0] += 1
        if tot is not None: s[1] += 1; s[2] += tot; s[7] += tot * tot
        if raw is not None: s[3] += 1; s[4] += raw; s[5] += raw == 20; s[6] += raw == 1
    v, kind = num(r["Damage/Healing"]), str(r["Type of Damage"])
    if v is not None:
        if kind == "Heal": a["heal"] += v
        elif kind != "Temp HP": a["dmg"] += v; a["max"] = max(a["max"], v)
    # distribution du dé naturel, réussite des sauvegardes, précision des attaques
    if raw is not None: a.setdefault("dist", [0]*20)[int(raw)-1] += 1
    res, typ = str(r["Success/Fail"]), str(r["Type of Roll"])
    if "Save" in typ and res in ("Success", "Fail"): a["ok" if res == "Success" else "ko"] = a.get("ok" if res == "Success" else "ko", 0) + 1
    if tot is not None or raw is not None:
        if str(r["Damage/Healing"]).strip() == "Miss": a["miss"] = a.get("miss", 0) + 1
        elif v is not None and kind not in ("Heal", "Temp HP"): a["hit"] = a.get("hit", 0) + 1
    k = str(r["KO/Kill/HDYWTDT"])
    a["kill"] += "Kill" in k; a["hdy"] += "HDYWTDT" in k

# Les fichiers récapitulatifs font foi pour dégâts et 20/1 naturels (tous les épisodes)
SKIP = {"Total", "Total (Minus Animals)", "Other Player-Controlled", "DM", "Sum of Above", "Total in Episode"}
players = {a["c"]: a["p"] for a in rows.values()}
new = lambda e, c: dict(e=e, c=c, p=players.get(c, ""), dmg=0, max=0, heal=0, kill=0, hdy=0, sk={}, taken=0, n20=0, n1=0)
for a in rows.values(): a["rolls_dmg"], a["dmg"] = a["dmg"], 0
for field, f, sheet in [("dmg", "C4_Damage_Dealt", 0), ("taken", "C4_Damage_Taken", 0),
                        ("n20", "C4_Crits", "Nat_20_totals"), ("n1", "C4_Crits", "Nat_1_totals")]:
    t = pd.read_excel(DIR + f + ".ods", sheet_name=sheet, engine="odf", index_col=0)
    for c, line in t.iterrows():
        if not isinstance(c, str) or c in SKIP: continue
        for col, v in line.items():
            v = num(v)
            if str(col).startswith("C4E") and v:
                rows.setdefault((int(col[3:]), c), new(int(col[3:]), c))[field] = v
diff = [(a["e"], a["c"], a["rolls_dmg"], a["dmg"]) for a in rows.values() if "rolls_dmg" in a and a["rolls_dmg"] != a["dmg"]]
print(len(diff), "écarts de dégâts entre tableau des jets et récapitulatif :", diff)
for a in rows.values():
    a.pop("rolls_dmg", None)
    for k in ("taken", "n20", "n1"): a.setdefault(k, 0)

# Temps de parole (estimation) : durée des sous-titres SRT, par joueur puis personnage principal
MAIN = dict(LAURA="Thimble", LUIS="Azune", ROBBIE="Kattigan", AABRIA="Thaisha", TALIESIN="Bolaire",
            ASHLEY="Vaelus", MATT="Julien", WHITNEY="Tyranny", LIAM="Halandil", MARISHA="Murray",
            SAM="Wicander", ALEXANDER="Occtis", TRAVIS="Teor")
files = {}
for f in sorted(glob.glob(DIR + "**/*.srt", recursive=True)):
    m = re.search(r"4-(\d{3})(_youtube)?\.srt$", f)  # ignore les versions twitch
    if m: files[int(m[1])] = f
def sec(t):
    h, m, s = t.replace(",", ".").split(":"); return int(h) * 3600 + int(m) * 60 + float(s)
dm = {}
for ep, f in files.items():
    talk, sp = collections.Counter(), None
    for block in re.split(r"\n\s*\n", open(f, encoding="utf-8-sig").read().replace("\r", "")):
        m = re.search(r"([\d:,]+) --> ([\d:,]+)\n(.*)", block, re.S)
        if not m: continue
        text = m[3].strip()
        if re.fullmatch(r"\(.*\)", text, re.S): continue  # rires, musique
        n = re.match(r"([A-Z][A-Z .']*):", text)
        if n: sp = n[1]
        talk[sp] += min(sec(m[2]) - sec(m[1]), 8)
    dm[ep] = round(talk["BRENNAN"])
    for name, c in MAIN.items():
        if c == "Teor" and ep > 30: continue  # Teor meurt à l’épisode 30
        t = round(talk[name])
        if (ep, c) in rows or t >= 600:  # < 10 min sans autre donnée : pub ou apparition
            rows.setdefault((ep, c), new(ep, c))["talk"] = t
for a in rows.values():
    a.setdefault("talk", 0); a["p"] = a["p"] or next((k.title() for k, v in MAIN.items() if v == a["c"]), "")
print("SRT lus :", len(files))

check = sum(a["dmg"] for a in rows.values() if 5 <= a["e"] <= 25 and a["c"] != "Wulferic")
print("Recoupement dégâts ép. 5-25 :", check, "(publié : 1608)")
print("Épisodes exclus (copie, original) :", bad)
print("\n".join(warn))
# Familiers et compagnons retirés : seuls les 13 personnages principaux
crit = {k: pd.read_excel(DIR + "C4_Crits.ods", sheet_name=s, engine="odf", index_col=0).loc["DM"] for k, s in [("n20", "Nat_20_totals"), ("n1", "Nat_1_totals")]}
dmrows = []
for ep, t in dm.items():
    a = dict(new(ep, "DM"), talk=t)
    for k in crit: a[k] = num(crit[k].get(f"C4E{ep:03}")) or 0
    for r in d[(d.Player == "Brennan") & (d.Episode == f"C4E{ep:03}")].to_dict("records"):
        tot, raw, res = num(r["Dice Total"]), num(r["Dice Raw"]), str(r["Success/Fail"])
        typ = r["Type of Roll"] if isinstance(r["Type of Roll"], str) else "Attack"
        if tot is None and raw is None: continue
        s = a["sk"].setdefault(typ, [0]*8); s[0] += 1
        if tot is not None: s[1] += 1; s[2] += tot
        if "Save" in typ and res in ("Success", "Fail"): k = "ok" if res == "Success" else "ko"; a[k] = a.get(k, 0) + 1
    dmrows.append(a)
data = dict(rows=dmrows + [a for a in rows.values() if a["c"] in MAIN.values()], bad=bad, check=check, dm=dm)
# données intégrées à la page : un seul fichier à publier
tag = '<script id="data">window.DATA=' + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ';</script>'
page = open("index.html", encoding="utf-8").read()
open("index.html", "w", encoding="utf-8").write(re.sub(r'<script id="data">.*?</script>', lambda m: tag, page, flags=re.S))
