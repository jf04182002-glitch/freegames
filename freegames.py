"""Check Epic + CheapShark for free games, ping Discord on anything new."""
import json, os, sys, urllib.request, urllib.parse
from pathlib import Path

WEBHOOK   = os.environ.get("DISCORD_WEBHOOK", "")
STORES = {"1":"Steam","7":"GOG","8":"Origin","11":"Humble","13":"Uplay","15":"Fanatical","25":"Epic","27":"Gamesplanet","28":"GamersGate","30":"Blizzard"}
SEEN_FILE = Path(__file__).with_name("seen.json")
UA        = {"User-Agent": "freegames-notifier/1.0"}

def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())

def epic():
    data = get_json(
        "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
        "?locale=en-US&country=US"
    )
    out = []
    for g in data.get("data", {}).get("Catalog", {}).get("searchStore", {}).get("elements", []):
        promos = (g.get("promotions") or {}).get("promotionalOffers") or []
        if not promos: continue
        offers = promos[0].get("promotionalOffers") or []
        if not offers or offers[0].get("discountSetting", {}).get("discountPercentage") != 0:
            continue
        slug = (g.get("catalogNs", {}).get("mappings") or [{}])[0].get("pageSlug") \
               or g.get("productSlug") or g.get("urlSlug") or ""
        price = (((g.get("price") or {}).get("totalPrice") or {}).get("fmtPrice") or {}).get("originalPrice", "")
        out.append({
            "id":    f"epic:{g['id']}",
            "title": g["title"],
            "store": "Epic Games Store",
            "price": price,
            "ends":  offers[0].get("endDate", ""),
            "url":   f"https://store.epicgames.com/en-US/p/{slug}" if slug else
                     "https://store.epicgames.com/en-US/free-games",
        })
    return out

def cheapshark():
    q = urllib.parse.urlencode({"upperPrice": 0, "onSale": 1, "pageSize": 60, "sortBy": "recent"})
    deals = get_json(f"https://www.cheapshark.com/api/1.0/deals?{q}")
    out = []
    for d in deals:
        try:
            if float(d.get("normalPrice", "0")) < 0.5: continue
        except ValueError: continue
        store = STORES.get(d.get("storeID", ""), f"store#{d.get('storeID','?')}")
        np = d.get("normalPrice", "")
        out.append({
            "id":    f"cs:{d['storeID']}:{d.get('gameID') or d['dealID']}",
            "title": d.get("title", "(untitled)"),
            "store": store,
            "price": f"${np}" if np else "",
            "ends":  "",
            "url":   f"https://www.cheapshark.com/redirect?dealID={d['dealID']}",
        })
    return out

def notify(game):
    price = f"\nWas {game['price']} -> now **Free**" if game.get("price") else ""
    end   = f"\nEnds: `{game['ends']}`" if game.get("ends") else ""
    content = f"**Free on {game['store']}**\n[{game['title']}](<{game['url']}>){price}{end}"
    body = json.dumps({"content": content}).encode()
    req  = urllib.request.Request(WEBHOOK, data=body,
             headers={**UA, "Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=15).read()

def main():
    if not WEBHOOK: sys.exit("set DISCORD_WEBHOOK")
    seen = set(json.loads(SEEN_FILE.read_text())) if SEEN_FILE.exists() else set()
    games, errs = [], []
    for fn in (epic, cheapshark):
        try: games += fn()
        except Exception as e: errs.append(f"{fn.__name__}: {e}")
    new = [g for g in games if g["id"] not in seen]
    for g in new:
        try: notify(g); seen.add(g["id"])
        except Exception as e: errs.append(f"notify {g['title']}: {e}")
    SEEN_FILE.write_text(json.dumps(sorted(seen)))
    print(f"checked {len(games)} free, {len(new)} new, {len(errs)} errors")
    for e in errs: print(" !", e, file=sys.stderr)

if __name__ == "__main__":
    main()
