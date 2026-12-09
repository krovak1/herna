"""Herna – vyhledávání informací o hrách v několika databázích.

Bez klíče:  Steam, GOG, Wikidata/Wikipedie
S klíčem:   IGDB (Twitch Client ID + Secret), SteamGridDB (obaly)

Každý zdroj vrací při hledání seznam {source, id, name, year, thumb}
a při detailu {name, description, genres, developers, release, cover_url,
header_url, steam_appid, url}.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import core

SOURCE_LABEL = {"steam": "Steam", "gog": "GOG", "wiki": "Wikipedie", "igdb": "IGDB"}


def _get(url: str, timeout=15, headers=None):
    h = {"User-Agent": core.UA, "Accept": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _post(url: str, body: str | bytes, headers=None, timeout=15):
    h = {"User-Agent": core.UA, "Accept": "application/json"}
    h.update(headers or {})
    data = body.encode() if isinstance(body, str) else body
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>|</p>", "\n", text or "", flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    import html
    text = html.unescape(text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _short(text: str, limit=900) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(". ", 1)[0]
    return cut + "."


def _year(value) -> str:
    m = re.search(r"(19|20)\d\d", str(value or ""))
    return m.group(0) if m else ""


def _cz_date(value) -> str:
    """2003.10.14 / 2003-10-14T.. -> 14. 10. 2003"""
    m = re.match(r"(\d{4})[.\-/](\d\d)[.\-/](\d\d)", str(value or ""))
    if not m:
        return str(value or "")
    y, mo, d = m.groups()
    return f"{int(d)}. {int(mo)}. {y}"


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


# --------------------------------------------------------------------------- #
# Steam
# --------------------------------------------------------------------------- #
def steam_search(term: str, cfg=None) -> list[dict]:
    return [{"source": "steam", "id": it["id"], "name": it["name"], "year": "",
             "thumb": it.get("image", "")} for it in core.steam_search(term)]


def steam_details(appid, cfg=None, hit=None) -> dict:
    d = core.steam_details(int(appid))
    if not d:
        return {}
    cdn = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}"
    return {"name": d["name"], "description": d["description"], "genres": d["genres"],
            "developers": d["developers"], "release": d["release"],
            "cover_url": f"{cdn}/library_600x900_2x.jpg", "cover_fallback": f"{cdn}/library_600x900.jpg",
            "header_url": d.get("header", ""), "steam_appid": int(appid),
            "url": f"https://store.steampowered.com/app/{appid}"}


# --------------------------------------------------------------------------- #
# GOG (bez klíče)
# --------------------------------------------------------------------------- #
def gog_search(term: str, cfg=None) -> list[dict]:
    out = []
    try:
        q = urllib.parse.quote(term)
        data = _get(f"https://catalog.gog.com/v1/catalog?limit=8&order=desc:score&productType=in:game,pack"
                    f"&query=like:{q}&countryCode=CZ&locale=en-US&currencyCode=EUR")
        for p in data.get("products", []):
            out.append({"source": "gog", "id": str(p.get("id")), "name": p.get("title", ""),
                        "year": _year(p.get("releaseDate")),
                        "thumb": p.get("coverHorizontal") or p.get("coverVertical") or "",
                        "_cover": p.get("coverVertical", ""),
                        "_genres": [g.get("name", "") for g in p.get("genres", []) if isinstance(g, dict)],
                        "_developers": p.get("developers", []),
                        "_release": p.get("releaseDate", ""), "_slug": p.get("slug", "")})
    except Exception:
        # záložní starší endpoint
        data = _get("https://embed.gog.com/games/ajax/filtered?mediaType=game&search="
                    + urllib.parse.quote(term))
        for p in data.get("products", [])[:8]:
            img = p.get("image", "")
            img = ("https:" + img if img.startswith("//") else img)
            out.append({"source": "gog", "id": str(p.get("id")), "name": p.get("title", ""),
                        "year": _year(p.get("releaseDate")),
                        "thumb": img + "_product_tile_256.jpg" if img else "",
                        "_genres": p.get("genres", []), "_developers": [p.get("developer", "")],
                        "_slug": (p.get("url") or "").rsplit("/", 1)[-1]})
    return out


def gog_details(gid, cfg=None, hit: dict | None = None) -> dict:
    hit = hit or {}
    res = {"name": hit.get("name", ""), "genres": hit.get("_genres", []),
           "developers": [d for d in hit.get("_developers", []) if d],
           "release": str(hit.get("_release", "") or ""), "cover_url": hit.get("_cover", ""),
           "header_url": hit.get("thumb", ""), "description": "", "steam_appid": 0,
           "url": f"https://www.gog.com/game/{hit.get('_slug')}" if hit.get("_slug") else ""}
    try:
        p = _get(f"https://api.gog.com/products/{gid}?expand=description&locale=en-US")
        res["name"] = p.get("title") or res["name"]
        desc = (p.get("description") or {})
        res["description"] = _short(_strip_html(desc.get("lead") or desc.get("full") or ""))
        if not res["release"] and p.get("release_date"):
            res["release"] = str(p["release_date"])[:10]
        imgs = p.get("images") or {}
        bg = imgs.get("background") or imgs.get("logo2x") or ""
        if bg and not res["header_url"]:
            res["header_url"] = "https:" + bg if bg.startswith("//") else bg
        links = p.get("links") or {}
        if links.get("product_card") and not res["url"]:
            res["url"] = links["product_card"]
    except Exception:
        pass
    try:  # v2 API má obal na výšku a vývojáře
        v2 = _get(f"https://api.gog.com/v2/games/{gid}?locale=en-US")
        box = ((v2.get("_links") or {}).get("boxArtImage") or {}).get("href")
        if box and not res["cover_url"]:
            res["cover_url"] = box
        emb = v2.get("_embedded") or {}
        if not res["developers"]:
            res["developers"] = [d.get("name", "") for d in emb.get("developers", []) if d.get("name")]
        if not res["genres"]:
            res["genres"] = [t.get("name", "") for t in emb.get("tags", [])[:4] if t.get("name")]
        if not res["description"] and v2.get("description"):
            res["description"] = _short(_strip_html(v2["description"]))
        if not res["release"]:
            res["release"] = str((emb.get("product") or {}).get("globalReleaseDate", ""))[:10]
    except Exception:
        pass
    res["release"] = _cz_date(res["release"])
    return res


# --------------------------------------------------------------------------- #
# Wikidata + Wikipedie (bez klíče, popis česky, pokud existuje)
# --------------------------------------------------------------------------- #
WD_API = "https://www.wikidata.org/w/api.php"
VIDEO_GAME_CLASSES = {"Q7889", "Q21125433", "Q4393107", "Q64170203", "Q116741", "Q1137116",
                      "Q209163", "Q7058673", "Q865493", "Q1755420", "Q60947", "Q29581478"}


def _wd(params: dict) -> dict:
    params = dict(params, format="json")
    return _get(WD_API + "?" + urllib.parse.urlencode(params))


def _claim_ids(entity: dict, prop: str) -> list[str]:
    out = []
    for c in entity.get("claims", {}).get(prop, []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(v, dict) and "id" in v:
            out.append(v["id"])
        elif isinstance(v, str):
            out.append(v)
        elif isinstance(v, dict) and "time" in v:
            out.append(v["time"])
    return out


def _label(entity: dict) -> str:
    labels = entity.get("labels", {})
    for lang in ("cs", "en"):
        if lang in labels:
            return labels[lang]["value"]
    return next(iter(labels.values()), {}).get("value", "") if labels else ""


def wiki_search(term: str, cfg=None) -> list[dict]:
    seen, ids = set(), []
    for lang in ("cs", "en"):
        data = _wd({"action": "wbsearchentities", "search": term, "language": lang,
                    "uselang": lang, "type": "item", "limit": 12})
        for s in data.get("search", []):
            if s["id"] not in seen:
                seen.add(s["id"])
                ids.append(s["id"])
    if not ids:
        return []
    ents = _wd({"action": "wbgetentities", "ids": "|".join(ids[:40]),
                "props": "labels|descriptions|claims", "languages": "cs|en"}).get("entities", {})
    out = []
    for qid in ids:
        e = ents.get(qid) or {}
        kinds = set(_claim_ids(e, "P31"))
        desc = " ".join(d.get("value", "") for d in e.get("descriptions", {}).values()).lower()
        if not (kinds & VIDEO_GAME_CLASSES or "video game" in desc or "videohra" in desc
                or "počítačová hra" in desc):
            continue
        dates = _claim_ids(e, "P577")
        out.append({"source": "wiki", "id": qid, "name": _label(e), "year": _year(dates[0] if dates else ""),
                    "thumb": "", "_desc": desc})
    return out[:8]


def _commons_url(filename: str, width=600) -> str:
    return ("https://commons.wikimedia.org/wiki/Special:FilePath/"
            + urllib.parse.quote(filename.replace(" ", "_")) + f"?width={width}")


def _wikipedia_summary(lang: str, title: str) -> dict:
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    try:
        return _get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{t}")
    except Exception:
        return {}


def wiki_details(qid, cfg=None, hit=None) -> dict:
    e = _wd({"action": "wbgetentities", "ids": qid, "props": "labels|claims|sitelinks",
             "languages": "cs|en"}).get("entities", {}).get(qid, {})
    if not e:
        return {}
    dev_ids, genre_ids = _claim_ids(e, "P178")[:3], _claim_ids(e, "P136")[:4]
    names = {}
    if dev_ids or genre_ids:
        ents = _wd({"action": "wbgetentities", "ids": "|".join(dev_ids + genre_ids),
                    "props": "labels", "languages": "cs|en"}).get("entities", {})
        names = {k: _label(v) for k, v in ents.items()}
    dates = _claim_ids(e, "P577")
    release = ""
    if dates:
        m = re.match(r"\+?(\d{4})-(\d\d)-(\d\d)", dates[0])
        if m:
            y, mo, d = m.groups()
            release = y if mo == "00" else (f"{int(d)}. {int(mo)}. {y}" if d != "00" else f"{int(mo)}/{y}")
    steam = next((s for s in _claim_ids(e, "P1733") if s.isdigit()), "")
    res = {"name": _label(e), "developers": [names.get(i, "") for i in dev_ids if names.get(i)],
           "genres": [names.get(i, "") for i in genre_ids if names.get(i)], "release": release,
           "steam_appid": int(steam) if steam else 0, "description": "", "cover_url": "",
           "header_url": "", "url": f"https://www.wikidata.org/wiki/{qid}"}
    sitelinks = e.get("sitelinks", {})
    for lang in ("cs", "en"):                          # popis – čeština má přednost
        sl = sitelinks.get(f"{lang}wiki")
        if not sl:
            continue
        summ = _wikipedia_summary(lang, sl["title"])
        if summ.get("extract") and not res["description"]:
            res["description"] = _short(summ["extract"])
            res["url"] = (summ.get("content_urls", {}).get("desktop", {}).get("page") or res["url"])
        img = (summ.get("originalimage") or summ.get("thumbnail") or {}).get("source", "")
        if img and not res["cover_url"]:              # infobox (obal) – obvykle na en.wiki
            res["cover_url"] = img
    if not res["cover_url"]:
        imgs = _claim_ids(e, "P18") or _claim_ids(e, "P154")
        if imgs:
            res["cover_url"] = _commons_url(imgs[0])
    res["header_url"] = res["cover_url"]
    return res


# --------------------------------------------------------------------------- #
# IGDB (volitelné – Twitch Client ID + Secret, zdarma na dev.twitch.tv)
# --------------------------------------------------------------------------- #
_igdb_token = {"value": "", "exp": 0}


def _igdb_headers(cfg) -> dict:
    cid, secret = cfg.get("igdb_client_id", "").strip(), cfg.get("igdb_client_secret", "").strip()
    if not (cid and secret):
        raise RuntimeError("IGDB není nastavené")
    if time.time() > _igdb_token["exp"]:
        q = urllib.parse.urlencode({"client_id": cid, "client_secret": secret,
                                    "grant_type": "client_credentials"})
        tok = _post(f"https://id.twitch.tv/oauth2/token?{q}", b"")
        _igdb_token.update(value=tok["access_token"], exp=time.time() + tok.get("expires_in", 3600) - 60)
    return {"Client-ID": cid, "Authorization": f"Bearer {_igdb_token['value']}"}


def _igdb_img(image_id: str, size="t_cover_big_2x") -> str:
    return f"https://images.igdb.com/igdb/image/upload/{size}/{image_id}.jpg" if image_id else ""


def igdb_search(term: str, cfg=None) -> list[dict]:
    if not cfg or not cfg.get("igdb_client_id"):
        return []
    term = term.replace('"', "")
    body = f'search "{term}"; fields name,first_release_date,cover.image_id; limit 8;'
    data = _post("https://api.igdb.com/v4/games", body, _igdb_headers(cfg))
    return [{"source": "igdb", "id": str(g["id"]), "name": g.get("name", ""),
             "year": time.strftime("%Y", time.gmtime(g["first_release_date"])) if g.get("first_release_date") else "",
             "thumb": _igdb_img((g.get("cover") or {}).get("image_id", ""), "t_cover_small")} for g in data]


def igdb_details(gid, cfg=None, hit=None) -> dict:
    body = (f"fields name,summary,first_release_date,cover.image_id,artworks.image_id,screenshots.image_id,"
            f"genres.name,involved_companies.company.name,involved_companies.developer,"
            f"external_games.category,external_games.external_game_source,external_games.uid,url; "
            f"where id = {int(gid)};")
    data = _post("https://api.igdb.com/v4/games", body, _igdb_headers(cfg))
    if not data:
        return {}
    g = data[0]
    steam = 0
    for ex in g.get("external_games", []):
        src = ex.get("external_game_source", ex.get("category"))
        src = src.get("id") if isinstance(src, dict) else src
        if src == 1 and str(ex.get("uid", "")).isdigit():
            steam = int(ex["uid"])
            break
    art = (g.get("artworks") or g.get("screenshots") or [{}])[0].get("image_id", "")
    return {"name": g.get("name", ""), "description": _short(g.get("summary", "")),
            "genres": [x["name"] for x in g.get("genres", [])],
            "developers": [c["company"]["name"] for c in g.get("involved_companies", [])
                           if c.get("developer") and c.get("company")],
            "release": time.strftime("%d. %m. %Y", time.gmtime(g["first_release_date"]))
            if g.get("first_release_date") else "",
            "cover_url": _igdb_img((g.get("cover") or {}).get("image_id", "")),
            "header_url": _igdb_img(art, "t_screenshot_big"), "steam_appid": steam, "url": g.get("url", "")}


# --------------------------------------------------------------------------- #
# SteamGridDB (volitelné – jen obaly, klíč zdarma na steamgriddb.com)
# --------------------------------------------------------------------------- #
def steamgriddb_cover(name: str, cfg, steam_appid: int = 0) -> str:
    key = (cfg or {}).get("steamgriddb_key", "").strip()
    if not key:
        return ""
    h = {"Authorization": f"Bearer {key}"}
    base = "https://www.steamgriddb.com/api/v2"
    try:
        if steam_appid:
            gid = _get(f"{base}/games/steam/{steam_appid}", headers=h)["data"]["id"]
        else:
            hits = _get(f"{base}/search/autocomplete/{urllib.parse.quote(name)}", headers=h).get("data", [])
            if not hits:
                return ""
            gid = hits[0]["id"]
        grids = _get(f"{base}/grids/game/{gid}?dimensions=600x900,342x482,660x930", headers=h).get("data", [])
        return grids[0]["url"] if grids else ""
    except Exception:
        return ""


# --------------------------------------------------------------------------- #
# Společné rozhraní
# --------------------------------------------------------------------------- #
SEARCHERS = {"steam": steam_search, "gog": gog_search, "wiki": wiki_search, "igdb": igdb_search}
DETAILS = {"steam": steam_details, "gog": gog_details, "wiki": wiki_details, "igdb": igdb_details}
DEFAULT_SOURCES = ["steam", "gog", "wiki", "igdb"]


def enabled_sources(cfg) -> list[str]:
    src = [s for s in cfg.get("meta_sources", DEFAULT_SOURCES) if s in SEARCHERS]
    if "igdb" in src and not cfg.get("igdb_client_id"):
        src.remove("igdb")
    return src


def search_all(term: str, cfg) -> tuple[list[dict], dict]:
    """Hledá paralelně ve všech zapnutých zdrojích. Vrací (výsledky, chyby)."""
    sources = enabled_sources(cfg)
    results, errors = {}, {}
    with ThreadPoolExecutor(max_workers=len(sources) or 1) as ex:
        futs = {s: ex.submit(SEARCHERS[s], term, cfg) for s in sources}
        for s, f in futs.items():
            try:
                results[s] = f.result(timeout=25)
            except Exception as e:  # noqa
                errors[s] = str(e)
                results[s] = []
    # řazení: přesná shoda názvu nahoru, jinak pořadí zdrojů
    nterm = _norm(term)
    merged = []
    for s in sources:
        for i, r in enumerate(results.get(s, [])):
            exact = _norm(r["name"]) == nterm
            starts = _norm(r["name"]).startswith(nterm)
            r["_rank"] = (0 if exact else 1 if starts else 2, sources.index(s), i)
            merged.append(r)
    merged.sort(key=lambda r: r["_rank"])
    return merged, errors


def details(hit: dict, cfg) -> dict:
    """Detail vybraného výsledku + ProtonDB (pokud je známé Steam ID) + případný obal ze SteamGridDB."""
    fn = DETAILS[hit["source"]]
    d = fn(hit["id"], cfg, hit) or {}
    d.setdefault("name", hit.get("name", ""))
    d["source"], d["source_id"] = hit["source"], str(hit["id"])
    if not d.get("steam_appid") and hit["source"] != "steam":
        d["steam_appid"] = find_steam_appid(d["name"])
    d["protondb"] = core.protondb_summary(d["steam_appid"]) if d.get("steam_appid") else {}
    sgdb = steamgriddb_cover(d["name"], cfg, d.get("steam_appid", 0))
    if sgdb:
        d["cover_url"] = sgdb
    return d


def find_steam_appid(name: str) -> int:
    """Hra mimo Steam může na Steamu přesto být (kvůli ProtonDB) – jen přesná shoda názvu."""
    try:
        for r in core.steam_search(name):
            if _norm(r["name"]) == _norm(name):
                return int(r["id"])
    except Exception:
        pass
    return 0


def download_image(urls, dest_stem) -> str:
    """Stáhne první funkční obrázek ze seznamu URL. Vrací cestu nebo ''."""
    core.COVERS_DIR.mkdir(parents=True, exist_ok=True)
    for url in [u for u in urls if u]:
        try:
            data = core.http_get(url, 20)
        except Exception:
            continue
        if len(data) < 2000:
            continue
        ext = ".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".webp" if data[8:12] == b"WEBP" else ".jpg"
        for old in dest_stem.parent.glob(dest_stem.name + ".*"):
            old.unlink(missing_ok=True)
        p = dest_stem.with_suffix(ext)
        p.write_bytes(data)
        return str(p)
    return ""


def fetch_cover(d: dict, dest_stem) -> str:
    return download_image([d.get("cover_url"), d.get("cover_fallback"), d.get("header_url")], dest_stem)


def apply_details(g, d: dict):
    """Zapíše detail do objektu Game (bez obalu)."""
    if not d:
        return
    g.description = d.get("description", "") or g.description
    g.genres = d.get("genres") or g.genres
    g.developers = d.get("developers") or g.developers
    g.release = d.get("release", "") or g.release
    g.meta_source, g.meta_id = d.get("source", ""), d.get("source_id", "")
    g.meta_url = d.get("url", "")
    if d.get("steam_appid"):
        g.steam_appid = int(d["steam_appid"])
    summ = d.get("protondb") or {}
    g.protondb_tier = (summ.get("trendingTier") or summ.get("tier") or "").lower() if summ else ""
