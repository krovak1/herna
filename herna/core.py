"""Herna – jádro: konfigurace, knihovna her, Proton, ProtonDB/Steam, disky, .desktop."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.parse
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

APP_NAME = "Herna"
APP_ID = "herna"
VERSION = "1.4.1"

HOME = Path.home()
XDG_CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
XDG_DATA = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share"))
CONFIG_DIR = XDG_CONFIG / APP_ID
DATA_DIR = XDG_DATA / APP_ID
CONFIG_FILE = CONFIG_DIR / "config.json"
LIBRARY_FILE = DATA_DIR / "library.json"
COVERS_DIR = DATA_DIR / "covers"
ICONS_DIR = DATA_DIR / "icons"
APPS_DIR = XDG_DATA / "applications"
UA = f"{APP_NAME}/{VERSION} (+https://github.com/krovak1/herna)"

IS_LINUX = sys.platform.startswith("linux")


# --------------------------------------------------------------------------- #
# Pomocné funkce
# --------------------------------------------------------------------------- #
def slugify(text: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    t = re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-").lower()
    return t or "hra"


def http_get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def http_json(url: str, timeout: int = 20):
    return json.loads(http_get(url, timeout).decode("utf-8", "replace"))


def human_time(seconds: float) -> str:
    seconds = int(seconds or 0)
    if seconds < 60:
        return "méně než minuta" if seconds else "zatím nehráno"
    h, m = divmod(seconds // 60, 60)
    return f"{h} h {m} min" if h else f"{m} min"


def clean_title(raw: str) -> str:
    """Z názvu souboru / štítku disku udělá rozumný název hry."""
    t = Path(raw).stem if "." in raw[-5:] else raw
    t = re.sub(r"(?i)[_\s\-]v?\d+(\.\d+){1,3}(?=[_\s\-]|$)", " ", t)
    t = re.sub(r"[_\.]+", " ", t)
    t = re.sub(r"\b(setup|install(er)?|cd\d*|dvd\d*|disc\s*\d+|disk\s*\d+|gog)\b",
               " ", t, flags=re.I)
    t = re.sub(r"[\[\(].*?[\]\)]", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" -")
    return t.title() if t.isupper() or t.islower() else t


# --------------------------------------------------------------------------- #
# Konfigurace
# --------------------------------------------------------------------------- #
DEFAULT_CONFIG = {
    "prefix_dir": str(HOME / "Games" / "Herna"),
    "proton_download_dir": str(DATA_DIR / "proton"),
    "wine_download_dir": str(DATA_DIR / "wine"),
    "extra_proton_dirs": [],
    "default_proton": "",            # prázdné = nejnovější GE
    "use_umu": True,                 # pokud je umu-run k dispozici
    "desktop_shortcut": False,       # ikona i na plochu
    "theme": "dark",
    "meta_sources": ["steam", "gog", "wiki", "igdb"],   # databáze her
    "igdb_client_id": "",
    "igdb_client_secret": "",
    "steamgriddb_key": "",
}


class Config(dict):
    def __init__(self):
        super().__init__(DEFAULT_CONFIG)
        try:
            self.update(json.loads(CONFIG_FILE.read_text()))
        except Exception:
            pass

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(self, indent=2, ensure_ascii=False))
        try:
            CONFIG_FILE.chmod(0o600)   # obsahuje i API klíče
        except OSError:
            pass


# --------------------------------------------------------------------------- #
# Knihovna her
# --------------------------------------------------------------------------- #
@dataclass
class Game:
    id: str
    name: str
    prefix: str
    proton: str = ""                 # cesta ke spouštěči (adresář Protonu nebo Wine)
    runner: str = "proton"           # "proton" nebo "wine"
    exe: str = ""                    # absolutní linuxová cesta k exe
    workdir: str = ""
    args: str = ""
    env: dict = field(default_factory=dict)
    steam_appid: int = 0
    protondb_tier: str = ""
    meta_source: str = ""            # steam / gog / wiki / igdb
    meta_id: str = ""
    meta_url: str = ""
    description: str = ""
    genres: list = field(default_factory=list)
    developers: list = field(default_factory=list)
    release: str = ""
    cover: str = ""
    icon: str = ""
    # volby
    dxvk: bool = True
    esync: bool = True
    fsync: bool = True
    nvapi: bool = False
    mangohud: bool = False
    gamemode: bool = False
    # statistiky
    added: float = field(default_factory=time.time)
    last_played: float = 0
    playtime: float = 0

    @staticmethod
    def from_dict(d: dict) -> "Game":
        known = {k: v for k, v in d.items() if k in Game.__dataclass_fields__}
        for k, v in known.items():                       # nulové znaky (např. z .lnk) rozbijí spuštění
            if isinstance(v, str) and "\x00" in v:
                known[k] = v.replace("\x00", "").strip()
        if isinstance(known.get("env"), dict):
            known["env"] = {str(k).replace("\x00", ""): str(v).replace("\x00", "")
                            for k, v in known["env"].items() if str(k).replace("\x00", "")}
        return Game(**known)

    @property
    def drive_c(self) -> Path:
        return Path(self.prefix) / "pfx" / "drive_c"

    @property
    def desktop_file(self) -> Path:
        return APPS_DIR / f"herna-{self.id}.desktop"


class Library:
    def __init__(self):
        self.games: dict[str, Game] = {}
        self.load()

    def load(self):
        try:
            data = json.loads(LIBRARY_FILE.read_text())
            self.games = {g["id"]: Game.from_dict(g) for g in data.get("games", [])}
        except Exception:
            self.games = {}

    def save(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = LIBRARY_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"version": 1, "games": [asdict(g) for g in self.games.values()]},
                                  indent=2, ensure_ascii=False))
        tmp.replace(LIBRARY_FILE)

    def add(self, g: Game):
        self.games[g.id] = g
        self.save()

    def remove(self, gid: str, delete_prefix: bool = False):
        g = self.games.pop(gid, None)
        if not g:
            return
        remove_desktop_entry(g)
        for p in (g.cover, g.icon):
            if p and p.startswith(str(DATA_DIR)):
                Path(p).unlink(missing_ok=True)
        if delete_prefix and g.prefix and Path(g.prefix).is_dir():
            shutil.rmtree(g.prefix, ignore_errors=True)
        self.save()

    def sorted(self) -> list[Game]:
        return sorted(self.games.values(), key=lambda g: g.name.lower())


def new_game_id() -> str:
    return uuid.uuid4().hex[:10]


# --------------------------------------------------------------------------- #
# Proton
# --------------------------------------------------------------------------- #
GE_RELEASES = "https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases?per_page=15"


@dataclass
class ProtonBuild:
    name: str
    path: str
    source: str  # "Herna", "Steam", "Steam (oficiální)", "vlastní", "Lutris", "systém"…
    arch: str = ""
    kind: str = "proton"          # "proton" nebo "wine"

    @property
    def label(self) -> str:
        return f"{'Proton' if self.kind == 'proton' else 'Wine'}: {self.name}   [{self.source}]"

    @property
    def compatible(self) -> bool:
        return not self.arch or self.arch == host_arch() or (self.arch == "i386" and host_arch() == "x86_64")

    @property
    def is_ge(self) -> bool:
        return "GE" in self.name.upper()


def _version_key(name: str):
    nums = [int(x) for x in re.findall(r"\d+", name)]
    return (("GE" in name.upper()), nums)


def proton_search_dirs(cfg: Config) -> list[tuple[Path, str]]:
    dirs = [(Path(cfg["proton_download_dir"]), "Herna")]
    for steam in (HOME / ".steam/root", HOME / ".local/share/Steam", HOME / ".steam/steam",
                  HOME / ".var/app/com.valvesoftware.Steam/data/Steam"):
        dirs.append((steam / "compatibilitytools.d", "Steam"))
        dirs.append((steam / "steamapps/common", "Steam (oficiální)"))
    for d in cfg.get("extra_proton_dirs", []):
        dirs.append((Path(d), "vlastní"))
    return dirs


def find_protons(cfg: Config, include_incompatible: bool = False) -> list[ProtonBuild]:
    """Nalezené Protony; ty pro jinou architekturu (ARM na x64) jen s include_incompatible."""
    allp = _find_all_protons(cfg)
    return allp if include_incompatible else [p for p in allp if p.compatible]


def _find_all_protons(cfg: Config) -> list[ProtonBuild]:
    found: dict[str, ProtonBuild] = {}
    for d, src in proton_search_dirs(cfg):
        if not d.is_dir():
            continue
        for sub in d.iterdir():
            try:
                if (sub / "proton").is_file():
                    real = str(sub.resolve())
                    if real not in found:
                        found[real] = ProtonBuild(sub.name, str(sub), src, proton_arch(str(sub)))
            except OSError:
                pass
    return sorted(found.values(), key=lambda p: _version_key(p.name), reverse=True)


def wine_search_dirs(cfg: Config) -> list[tuple[Path, str]]:
    return [(Path(cfg.get("wine_download_dir", DATA_DIR / "wine")), "Herna"),
            (XDG_DATA / "lutris/runners/wine", "Lutris"),
            (HOME / ".var/app/net.lutris.Lutris/data/lutris/runners/wine", "Lutris (Flatpak)"),
            (XDG_CONFIG / "heroic/tools/wine", "Heroic"),
            (HOME / ".var/app/com.heroicgameslauncher.hgl/config/heroic/tools/wine", "Heroic (Flatpak)"),
            (HOME / ".local/share/bottles/runners", "Bottles")] + \
        [(Path(d), "vlastní") for d in cfg.get("extra_wine_dirs", [])]


def _wine_version(wine: str) -> str:
    try:
        out = subprocess.run([wine, "--version"], capture_output=True, text=True, timeout=10).stdout.strip()
        return out or "wine"
    except Exception:
        return "wine"


def find_wines(cfg: Config, include_incompatible: bool = False) -> list[ProtonBuild]:
    found: dict[str, ProtonBuild] = {}
    for d, src in wine_search_dirs(cfg):
        if not d.is_dir():
            continue
        for sub in d.iterdir():
            wine = sub / "bin" / "wine"
            try:
                if wine.is_file() and not (sub / "proton").exists():
                    real = str(sub.resolve())
                    if real not in found:
                        arch = binary_arch(sub / "bin" / "wineserver") or binary_arch(wine)
                        found[real] = ProtonBuild(sub.name, str(sub), src, arch, "wine")
            except OSError:
                pass
    # systémové Wine (distribuce, WineHQ /opt/wine-*)
    for root in [Path("/opt") / n for n in ("wine-staging", "wine-devel", "wine-stable")] + [Path("/usr")]:
        wine = root / "bin" / "wine"
        if wine.is_file() and str(root.resolve()) not in found:
            label = "WineHQ " + root.name.replace("wine-", "") if root.name.startswith("wine-") else "systémové"
            found[str(root.resolve())] = ProtonBuild(f"{_wine_version(str(wine))} ({label})", str(root),
                                                     "systém", "", "wine")
    out = sorted(found.values(), key=lambda p: (p.source == "systém", _version_key(p.name)), reverse=True)
    out.sort(key=lambda p: p.source == "systém")
    return out if include_incompatible else [p for p in out if p.compatible]


def find_runners(cfg: Config, include_incompatible: bool = False) -> list[ProtonBuild]:
    return find_protons(cfg, include_incompatible) + find_wines(cfg, include_incompatible)


def runner_ok(g) -> bool:
    if g.runner == "wine":
        return Path(wine_binary(g)).is_file()
    return bool(g.proton) and (Path(g.proton) / "proton").exists()


def latest_ge(protons: list[ProtonBuild]) -> ProtonBuild | None:
    ge = [p for p in protons if p.is_ge]
    return ge[0] if ge else (protons[0] if protons else None)


ARCH_ALIASES = {"x86_64": ("x86_64", "amd64", "x64"), "aarch64": ("aarch64", "arm64", "armv8")}
ELF_MACHINE = {0x3E: "x86_64", 0xB7: "aarch64", 0x03: "i386"}


def host_arch() -> str:
    import platform
    m = platform.machine().lower()
    return "aarch64" if m in ARCH_ALIASES["aarch64"] else "x86_64" if m in ARCH_ALIASES["x86_64"] else m


def asset_arch(name: str) -> str:
    low = name.lower()
    for arch, names in ARCH_ALIASES.items():
        if any(n in low for n in names):
            return arch
    return ""


def pick_asset(assets: list[dict], arch: str | None = None) -> dict | None:
    """Archiv Protonu pro architekturu tohoto počítače (ne ARM na x64 a naopak)."""
    arch = arch or host_arch()
    tars = [a for a in assets if a["name"].endswith((".tar.gz", ".tar.xz", ".tar.zst"))]
    exact = [a for a in tars if asset_arch(a["name"]) == arch]
    neutral = [a for a in tars if not asset_arch(a["name"])]
    return (exact or neutral or [None])[0]


def binary_arch(path: Path) -> str:
    try:
        with open(path, "rb") as f:
            head = f.read(20)
        if head[:4] != b"\x7fELF":
            return ""
        return ELF_MACHINE.get(int.from_bytes(head[18:20], "little"), "?")
    except OSError:
        return ""


def proton_arch(path: str) -> str:
    for rel in ("files/bin/wineserver", "files/bin/wine64", "files/bin/wine", "dist/bin/wineserver",
                "dist/bin/wine64", "dist/bin/wine"):
        a = binary_arch(Path(path) / rel)
        if a:
            return a
    return ""


RUNNER_SOURCES = [
    {"key": "ge", "label": "GE-Proton", "repo": "GloriousEggroll/proton-ge-custom", "kind": "proton",
     "desc": "Nejrozšířenější komunitní Proton – opravy pro jednotlivé hry, kodeky videí. Doporučeno."},
    {"key": "cachyos", "label": "Proton-CachyOS", "repo": "CachyOS/proton-cachyos", "kind": "proton",
     "release_filter": "slr",
     "desc": "Postavený na Proton Experimental s extra opravami (HDR, FSR4, starší GPU). "
             "Varianta SLR = pro umu/Steam Runtime."},
    {"key": "em", "label": "Proton-EM", "repo": "Etaash-mathamsetty/Proton", "kind": "proton",
     "desc": "Odnož s vylepšeným Wayland ovladačem, NTSync a FSR4."},
    {"key": "sarek", "label": "Proton-Sarek", "repo": "pythonlover02/Proton-Sarek", "kind": "proton",
     "desc": "Pro starší grafiky bez Vulkan 1.3 (DXVK-Sarek)."},
    {"key": "winege", "label": "Wine-GE", "repo": "GloriousEggroll/wine-ge-custom", "kind": "wine",
     "desc": "Klasické Wine s opravami GE (pro Lutris). Vývoj ukončen – poslední verze 8-26."},
    {"key": "kron4ek", "label": "Wine (Kron4ek)", "repo": "Kron4ek/Wine-Builds", "kind": "wine",
     "desc": "Aktuální Wine – vanilla, staging, staging-tkg. Hodí se pro starší hry, kde Proton nejde."},
]
ARCHIVE_EXT = (".tar.gz", ".tar.xz", ".tar.zst", ".tgz", ".txz")


def _asset_score(name: str, kind: str, arch: str) -> int | None:
    """Vyšší = lepší. None = nehodí se (jiná architektura, není archiv)."""
    low = name.lower()
    if not low.endswith(ARCHIVE_EXT) or any(x in low for x in ("sha", "sum", "debug", "source", "-src")):
        return None
    a = asset_arch(low)
    if re.search(r"[-_]x86\.(tar|t)", low) or "i386" in low or "i686" in low:
        a = "i386"
    if a and a != arch:
        return None
    score = 10 if a == arch else 5
    if re.search(r"x86_64_v[234]", low):
        score -= 4                                    # vyžaduje novější CPU – konzervativně ne
    if kind == "proton" and "slr" in low:
        score += 3
    if kind == "wine":
        score += 2 if "staging" in low else 0
        score -= 1 if "wow64" in low else 0
    return score


def fetch_runner_releases(source: dict, limit: int = 15) -> list[dict]:
    """Releasy zdroje s archivy pro tuto architekturu: [{tag, date, assets:[{name,url,size,score}]}]"""
    arch = host_arch()
    data = http_json(f"https://api.github.com/repos/{source['repo']}/releases?per_page=30")
    out = []
    for rel in data:
        if rel.get("draft"):
            continue
        filt = source.get("release_filter")
        assets = []
        for a in rel.get("assets", []):
            sc = _asset_score(a["name"], source["kind"], arch)
            if sc is not None:
                assets.append({"name": a["name"], "url": a["browser_download_url"],
                               "size": a.get("size", 0), "score": sc})
        if filt:
            tagged = filt in rel.get("tag_name", "").lower()
            in_assets = any(filt in a["name"].lower() for a in assets)
            if not (tagged or in_assets):
                continue
        if assets:
            assets.sort(key=lambda a: a["score"], reverse=True)
            out.append({"tag": rel["tag_name"], "date": (rel.get("published_at") or "")[:10],
                        "prerelease": rel.get("prerelease", False), "assets": assets})
        if len(out) >= limit:
            break
    return out


def download_dir_for(kind: str, cfg) -> Path:
    return Path(cfg["proton_download_dir"] if kind == "proton" else cfg.get("wine_download_dir",
                                                                             DATA_DIR / "wine"))


def fetch_ge_releases() -> list[dict]:
    out = []
    for rel in http_json(GE_RELEASES):
        asset = pick_asset(rel.get("assets", []))
        if asset:
            out.append({"tag": rel["tag_name"], "url": asset["browser_download_url"],
                        "size": asset.get("size", 0), "date": rel.get("published_at", "")[:10]})
    return out


def download_proton(url: str, dest_dir: Path, progress=None, cancelled=lambda: False) -> Path:
    """Stáhne a rozbalí Proton-GE. progress(done, total)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp = dest_dir / (Path(urllib.parse.urlparse(url).path).name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while chunk := r.read(1 << 20):
            if cancelled():
                f.close()
                tmp.unlink(missing_ok=True)
                raise RuntimeError("Zrušeno")
            f.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    if tmp.name.endswith((".tar.zst.part", ".zst.part")):
        import zstandard  # noqa – volitelné
        raw = tmp.with_suffix("")
        with open(tmp, "rb") as fi, open(raw, "wb") as fo:
            zstandard.ZstdDecompressor().copy_stream(fi, fo)
        tmp.unlink(missing_ok=True)
        tmp = raw
    with tarfile.open(tmp) as tar:
        top = tar.getnames()[0].split("/")[0]
        if top and (dest_dir / top).exists():       # stará / jiná architektura stejného jména
            shutil.rmtree(dest_dir / top, ignore_errors=True)
        members = [m for m in tar.getmembers()
                   if not (m.name.startswith("/") or ".." in Path(m.name).parts)]
        try:
            tar.extractall(dest_dir, members=members, filter="tar")
        except TypeError:  # Python < 3.12
            tar.extractall(dest_dir, members=members)
    tmp.unlink(missing_ok=True)
    return dest_dir / top


# --------------------------------------------------------------------------- #
# Steam / ProtonDB
# --------------------------------------------------------------------------- #
TIER_CZ = {
    "platinum": ("Platinum", "#b4c7dc", "Funguje perfektně bez úprav."),
    "gold": ("Gold", "#cfb53b", "Funguje výborně, občas drobné úpravy."),
    "silver": ("Silver", "#a6a6a6", "Hratelné, ale s menšími problémy."),
    "bronze": ("Bronze", "#cd7f32", "Spustí se, ale hraní kazí chyby."),
    "borked": ("Borked", "#ff4444", "Podle hráčů nefunguje."),
    "pending": ("Čeká", "#777777", "Zatím málo hlášení."),
    "native": ("Nativní", "#4caf50", "Hra má linuxovou verzi."),
}


def steam_search(term: str) -> list[dict]:
    url = ("https://store.steampowered.com/api/storesearch/?l=czech&cc=CZ&term="
           + urllib.parse.quote(term))
    data = http_json(url)
    return [{"id": it["id"], "name": it["name"], "image": it.get("tiny_image", "")}
            for it in data.get("items", []) if it.get("type") in (None, "app", "game")]


def steam_details(appid: int) -> dict:
    data = http_json(f"https://store.steampowered.com/api/appdetails?appids={appid}&l=czech")
    entry = data.get(str(appid), {})
    if not entry.get("success"):
        return {}
    d = entry["data"]
    desc = re.sub(r"<[^>]+>", "", d.get("short_description", "")).strip()
    return {
        "name": d.get("name", ""),
        "description": desc,
        "genres": [g["description"] for g in d.get("genres", [])],
        "developers": d.get("developers", []),
        "release": d.get("release_date", {}).get("date", ""),
        "header": d.get("header_image", ""),
        "linux": d.get("platforms", {}).get("linux", False),
    }


def protondb_summary(appid: int) -> dict:
    try:
        return http_json(f"https://www.protondb.com/api/v1/reports/summaries/{appid}.json")
    except Exception:
        return {}


def recommend_proton(summary: dict, protons: list[ProtonBuild], cfg: Config):
    """Vrátí (doporučený ProtonBuild | None, text). ProtonDB neposkytuje veřejně
    doporučenou verzi, takže se rozhoduje podle hodnocení."""
    tier = (summary.get("trendingTier") or summary.get("tier") or "").lower()
    default = next((p for p in protons if p.path == cfg.get("default_proton")), None)
    ge = latest_ge(protons)
    official = next((p for p in protons if not p.is_ge and "experimental" not in p.name.lower()), None)
    if not protons:
        return None, "Nemáš žádný Proton – stáhni Proton-GE tlačítkem vedle."
    n = summary.get("total", 0)
    info = f"ProtonDB: {TIER_CZ.get(tier, (tier or 'bez hodnocení',))[0]}"
    if n:
        info += f" ({n} hlášení)"
    if tier in ("platinum", "gold"):
        pick = default or official or ge
        return pick, f"{info}. Hra běží dobře, stačí výchozí/stabilní Proton."
    if tier in ("silver", "bronze"):
        return ge, f"{info}. Doporučuji Proton-GE – obsahuje opravy (protonfixes) pro problémové hry."
    if tier == "borked":
        return ge, f"{info}. Hráči hlásí problémy, zkus nejnovější Proton-GE a mrkni na ProtonDB."
    return default or ge, f"{info}. Bez dat – použije se Proton-GE (nejširší kompatibilita)."


def download_cover(appid: int, dest_stem: Path) -> str:
    """Stáhne obal (600x900), jinak header. Vrací cestu nebo ''."""
    COVERS_DIR.mkdir(parents=True, exist_ok=True)
    cdn = f"https://cdn.cloudflare.steamstatic.com/steam/apps/{appid}"
    for name in ("library_600x900_2x.jpg", "library_600x900.jpg", "header.jpg"):
        try:
            data = http_get(f"{cdn}/{name}", 15)
            if len(data) > 2000:
                p = dest_stem.with_suffix(".jpg")
                p.write_bytes(data)
                return str(p)
        except Exception:
            continue
    return ""


# --------------------------------------------------------------------------- #
# Disky / ISO
# --------------------------------------------------------------------------- #
def _run(cmd: list[str], timeout=30) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout


def optical_drives() -> list[dict]:
    """[{dev, label, mount}] pro všechny CD/DVD mechaniky (i prázdné)."""
    try:
        data = json.loads(_run(["lsblk", "-J", "-o", "NAME,TYPE,LABEL,MOUNTPOINT,RM"]))
    except Exception:
        return []
    out = []
    for b in data.get("blockdevices", []):
        if b.get("type") == "rom":
            out.append({"dev": "/dev/" + b["name"], "label": b.get("label") or "",
                        "mount": b.get("mountpoint") or ""})
    return out


def _mountpoint_of(dev: str) -> str:
    lines = [l.strip() for l in _run(["lsblk", "-no", "MOUNTPOINT", dev]).splitlines() if l.strip()]
    return lines[0] if lines else ""


def _run_all(cmd: list[str], timeout=60) -> tuple[int, str]:
    """Spustí příkaz a vrátí (kód, stdout+stderr)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except Exception as e:  # noqa
        return 1, str(e)


def _block_tree(dev: str) -> list[dict]:
    """Zařízení + jeho oddíly: [{dev, fstype, mount}]"""
    try:
        data = json.loads(_run(["lsblk", "-J", "-o", "NAME,FSTYPE,MOUNTPOINT", dev]))
    except Exception:
        return [{"dev": dev, "fstype": "", "mount": _mountpoint_of(dev)}]
    out = []

    def walk(nodes):
        for n in nodes:
            out.append({"dev": "/dev/" + n["name"], "fstype": n.get("fstype") or "",
                        "mount": n.get("mountpoint") or ""})
            walk(n.get("children") or [])
    walk(data.get("blockdevices", []))
    return out


def mount_device(dev: str) -> str:
    """Připojí zařízení (nebo jeho oddíl s filesystémem). Vrací mountpoint, při chybě výjimku."""
    tree = _block_tree(dev)
    for b in tree:
        if b["mount"]:
            return b["mount"]
    errors = []
    for b in sorted(tree, key=lambda b: not b["fstype"]):   # nejdřív ty s filesystémem
        code, out = _run_all(["udisksctl", "mount", "-b", b["dev"]], 60)
        m = re.search(r" at (.+?)\.?$", out.splitlines()[-1] if out else "")
        if code == 0 and m:
            return m.group(1)
        mp = _mountpoint_of(b["dev"])
        if mp:
            return mp
        errors.append(f"{b['dev']} ({b['fstype'] or 'bez FS'}): {out}")
    raise RuntimeError("Disk se nepodařilo připojit:\n" + "\n".join(errors))


def mount_iso(iso: str) -> tuple[str, str]:
    """Připojí ISO přes udisks (bez roota). Vrací (loop_dev, mountpoint).
    Když to nejde, zkusí ISO rozbalit (7z / bsdtar) – pak loop_dev začíná 'extract:'."""
    errors = []
    if shutil.which("udisksctl"):
        loop = ""
        code, out = _run_all(["losetup", "-j", iso])        # už připojené?
        m = re.match(r"(/dev/loop\d+)", out) if code == 0 else None
        if m:
            loop = m.group(1)
        else:
            code, out = _run_all(["udisksctl", "loop-setup", "-r", "-f", iso], 60)
            m = re.search(r"(/dev/loop\d+)", out)
            if m:
                loop = m.group(1)
            else:
                errors.append(f"udisksctl loop-setup: {out}")
        if loop:
            for _ in range(20):                               # KDE často připojí samo
                for b in _block_tree(loop):
                    if b["mount"]:
                        return loop, b["mount"]
                time.sleep(0.3)
            try:
                return loop, mount_device(loop)
            except RuntimeError as e:
                errors.append(str(e))
                unmount_iso(loop)
    else:
        errors.append("Chybí udisksctl (balíček udisks2).")
    # záloha: rozbalení ISO
    dest = HOME / ".cache" / APP_ID / "iso" / slugify(Path(iso).stem)
    if extract_iso(iso, dest):
        return "extract:" + str(dest), str(dest)
    raise RuntimeError("ISO se nepodařilo připojit ani rozbalit.\n\n" + "\n".join(errors)
                       + "\n\nTip: nainstaluj p7zip (sudo dnf install p7zip p7zip-plugins) – "
                         "Herna pak ISO umí rozbalit, nebo ISO připoj ručně a přetáhni do Herny složku.")


def extract_iso(iso: str, dest: Path) -> bool:
    tool = shutil.which("7z") or shutil.which("7za") or shutil.which("7zz")
    if dest.exists():
        shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True, exist_ok=True)
    if tool:
        code, _ = _run_all([tool, "x", "-y", f"-o{dest}", iso], 3600)
    elif shutil.which("bsdtar"):
        code, _ = _run_all(["bsdtar", "-xf", iso, "-C", str(dest)], 3600)
    else:
        return False
    if code == 0 and any(dest.iterdir()):
        return True
    shutil.rmtree(dest, ignore_errors=True)
    return False


def unmount_iso(loop: str):
    if not loop:
        return
    if loop.startswith("extract:"):
        shutil.rmtree(loop[len("extract:"):], ignore_errors=True)
        return
    for b in reversed(_block_tree(loop)):
        if b["mount"]:
            subprocess.run(["udisksctl", "unmount", "-b", b["dev"]], capture_output=True)
    subprocess.run(["udisksctl", "loop-delete", "-b", loop], capture_output=True)


def media_label(path: str) -> str:
    try:
        return _run(["lsblk", "-no", "LABEL", path]).strip() or ""
    except Exception:
        return ""


def find_installer(root: str) -> tuple[str, str]:
    """Najde instalátor na médiu. Vrací (exe, název z autorun.inf)."""
    rootp = Path(root)
    label = ""
    autorun = next((p for p in rootp.iterdir() if p.name.lower() == "autorun.inf"), None) \
        if rootp.is_dir() else None
    if autorun:
        try:
            text = autorun.read_text(errors="ignore")
            m = re.search(r"^\s*label\s*=\s*(.+)$", text, re.I | re.M)
            label = m.group(1).strip() if m else ""
            m = re.search(r"^\s*open\s*=\s*(.+)$", text, re.I | re.M)
            if m:
                rel = m.group(1).strip().split(" ")[0].replace("\\", "/")
                cand = _ci_path(rootp, rel)
                if cand and cand.suffix.lower() in (".exe", ".msi"):
                    return str(cand), label
        except Exception:
            pass
    for name in ("setup.exe", "install.exe", "autorun.exe", "installer.exe", "setup.msi"):
        cand = _ci_path(rootp, name)
        if cand:
            return str(cand), label
    exes = sorted(rootp.glob("*.[eE][xX][eE]"))
    return (str(exes[0]) if exes else ""), label


def _ci_path(root: Path, rel: str) -> Path | None:
    """Case-insensitive dohledání cesty (CD bývají VELKÝMI písmeny)."""
    cur = root
    for part in [p for p in rel.split("/") if p]:
        try:
            match = next((c for c in cur.iterdir() if c.name.lower() == part.lower()), None)
        except OSError:
            return None
        if not match:
            return None
        cur = match
    return cur if cur.is_file() else None


# --------------------------------------------------------------------------- #
# Spouštění
# --------------------------------------------------------------------------- #
WIN_MSIEXEC = "C:\\windows\\system32\\msiexec.exe"
WIN_WINECFG = "C:\\windows\\system32\\winecfg.exe"


UMU_DIR = DATA_DIR / "umu"
UMU_RELEASES = "https://api.github.com/repos/Open-Wine-Components/umu-launcher/releases/latest"


def umu_available() -> str | None:
    """umu-run ze systému, jinak verze stažená Hernou."""
    local = UMU_DIR / "umu-run"
    return shutil.which("umu-run") or (str(local) if local.is_file() else None)


def download_umu(progress=None) -> str:
    """Stáhne umu-launcher (zipapp, potřebuje jen python3) do ~/.local/share/herna/umu."""
    rel = http_json(UMU_RELEASES)
    asset = next((a for a in rel.get("assets", []) if a["name"].endswith("zipapp.tar")), None)
    if not asset:
        raise RuntimeError("V releasu umu-launcher chybí zipapp.")
    UMU_DIR.mkdir(parents=True, exist_ok=True)
    tmp = UMU_DIR / asset["name"]
    req = urllib.request.Request(asset["browser_download_url"], headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        total, done = int(r.headers.get("Content-Length") or 0), 0
        while chunk := r.read(1 << 18):
            f.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    with tarfile.open(tmp) as tar:
        member = next((m for m in tar.getmembers() if Path(m.name).name == "umu-run" and m.isfile()), None)
        if not member:
            raise RuntimeError("V archivu umu-launcher chybí umu-run.")
        data = tar.extractfile(member).read()
    tmp.unlink(missing_ok=True)
    target = UMU_DIR / "umu-run"
    target.write_bytes(data)
    target.chmod(0o755)
    (UMU_DIR / "version").write_text(rel.get("tag_name", ""))
    return str(target)


def prepare_prefix(prefix: Path):
    """Struktura kompatibilní s Protonem i umu: prefix/pfx -> '.'."""
    prefix.mkdir(parents=True, exist_ok=True)
    pfx = prefix / "pfx"
    if not pfx.exists() and not pfx.is_symlink():
        pfx.symlink_to(".")


def build_env(g: Game, cfg: Config) -> dict:
    if g.runner == "wine":
        return build_wine_env(g)
    env = os.environ.copy()
    prefix = Path(g.prefix)
    env.update({
        "STEAM_COMPAT_DATA_PATH": str(prefix),
        "STEAM_COMPAT_CLIENT_INSTALL_PATH": str(_steam_root() or prefix),
        "WINEPREFIX": str(prefix),
        "PROTONPATH": g.proton,
        "GAMEID": f"umu-{g.steam_appid}" if g.steam_appid else "umu-default",
        "STORE": "none",
        "PROTON_LOG_DIR": str(prefix),
    })
    if g.steam_appid:
        env["SteamAppId"] = env["SteamGameId"] = str(g.steam_appid)
    if not g.dxvk:
        env["PROTON_USE_WINED3D"] = "1"
    if not g.esync:
        env["PROTON_NO_ESYNC"] = "1"
    if not g.fsync:
        env["PROTON_NO_FSYNC"] = "1"
    if g.nvapi:
        env["PROTON_ENABLE_NVAPI"] = "1"
    env.update({k: str(v) for k, v in (g.env or {}).items()})
    return env


def build_wine_env(g: Game) -> dict:
    env = os.environ.copy()
    for k in ("STEAM_COMPAT_DATA_PATH", "PROTONPATH", "GAMEID", "STORE", "SteamAppId", "SteamGameId"):
        env.pop(k, None)
    env["WINEPREFIX"] = str(Path(g.prefix))
    env.setdefault("WINEDEBUG", "-all")
    env["WINEDLLOVERRIDES"] = env.get("WINEDLLOVERRIDES", "winemenubuilder.exe=d")
    if g.esync:
        env["WINEESYNC"] = "1"
    if g.fsync:
        env["WINEFSYNC"] = "1"
    if g.nvapi:
        env["DXVK_ENABLE_NVAPI"] = "1"
    root = Path(g.proton)
    if (root / "lib").is_dir() and root != Path("/usr"):          # knihovny přibaleného Wine
        libs = [str(p) for p in (root / "lib64", root / "lib") if p.is_dir()]
        env["LD_LIBRARY_PATH"] = ":".join(libs + [env.get("LD_LIBRARY_PATH", "")]).strip(":")
    env.update({k: str(v) for k, v in (g.env or {}).items()})
    return env


def _steam_root() -> Path | None:
    for p in (HOME / ".local/share/Steam", HOME / ".steam/root", HOME / ".steam/steam"):
        if p.is_dir():
            return p
    return None


def build_command(g: Game, cfg: Config, exe: str, args: list[str] | None = None,
                  verb: str = "waitforexitandrun", wrappers: bool = True) -> list[str]:
    args = args or []
    umu = umu_available() if cfg.get("use_umu", True) else None
    if g.runner == "wine":
        cmd = [wine_binary(g), exe, *args]
    elif umu:
        cmd = [umu, exe, *args]
    else:
        cmd = [str(Path(g.proton) / "proton"), verb, exe, *args]
    if wrappers:
        if g.gamemode and shutil.which("gamemoderun"):
            cmd = ["gamemoderun", *cmd]
        if g.mangohud and shutil.which("mangohud"):
            cmd = ["mangohud", *cmd]
    return cmd


def wineserver_binary(g: Game) -> str:
    for rel in ("files/bin/wineserver", "dist/bin/wineserver", "bin/wineserver"):
        p = Path(g.proton) / rel
        if p.exists():
            return str(p)
    return shutil.which("wineserver") or ""


def wineserver_env(g: Game) -> dict:
    env = os.environ.copy()
    env["WINEPREFIX"] = str(Path(g.prefix) / "pfx") if g.runner != "wine" else str(Path(g.prefix))
    return env


WINE_ERROR_PATTERNS = ("version mismatch", "could not exec", "could not load", "no such file or directory",
                       "cannot open shared object", "bad exe format", "wine: cannot find",
                       "not owned by you", "is not a valid", "failed to start", "err:module:import_dll")


def wine_problem(g: Game) -> str:
    """Zjevný problém se spouštěčem Wine, který jde vysvětlit (jinak '')."""
    if g.runner != "wine":
        return ""
    wine = Path(wine_binary(g))
    if not wine.is_file():
        return f"Wine nenalezeno: {wine}"
    if binary_arch(wine) == "i386" and not any(Path(p).exists() for p in
                                               ("/lib/ld-linux.so.2", "/usr/lib/ld-linux.so.2")):
        return ("Toto Wine má 32bitový spouštěč, ale v systému chybí 32bitové knihovny.\n"
                "Fedora: sudo dnf install glibc.i686 libgcc.i686 freetype.i686 mesa-libGL.i686 "
                "vulkan-loader.i686\nNebo použij novější Wine (Kron4ek wow64) / Proton.")
    return ""


def proton_made_prefix(g: Game) -> bool:
    p = Path(g.prefix)
    return any((p / n).exists() for n in ("tracked_files", "config_info", "version"))


def kill_prefix(g: Game) -> bool:
    """Ukončí všechny Wine procesy v prefixu (visící wineboot, instalátor, hru)."""
    ws = wineserver_binary(g)
    if not ws or not (Path(g.prefix) / "pfx").exists():
        return False
    try:
        subprocess.run([ws, "-k"], env=wineserver_env(g), timeout=15,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def wine_binary(g: Game) -> str:
    if g.runner == "wine" and Path(g.proton).is_file():
        return g.proton
    rels = ("bin/wine",) if g.runner == "wine" else ("files/bin/wine", "dist/bin/wine")
    for rel in rels:
        p = Path(g.proton) / rel
        if p.exists():
            return str(p)
    return "wine"


def launch_game(g: Game, cfg: Config, wait: bool = False) -> subprocess.Popen:
    import shlex
    exe = g.exe
    if not exe or not Path(exe).exists():
        raise FileNotFoundError(f"Spouštěcí soubor neexistuje:\n{exe}")
    args = [a for a in shlex.split((g.args or "").replace("\x00", "")) if a]
    cmd = [c.replace("\x00", "") for c in build_command(g, cfg, exe, args)]
    log = open(Path(g.prefix) / "herna-last-run.log", "w")
    log.write("$ " + " ".join(shlex.quote(c) for c in cmd) + "\n\n")
    log.flush()
    env = {k: v.replace("\x00", "") for k, v in build_env(g, cfg).items() if "\x00" not in k}
    return subprocess.Popen(cmd, env=env, cwd=g.workdir or str(Path(exe).parent),
                            stdout=log, stderr=subprocess.STDOUT, start_new_session=not wait)


# --------------------------------------------------------------------------- #
# Běžící hry
# --------------------------------------------------------------------------- #
def _proc_cmdlines():
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            raw = (d / "cmdline").read_bytes()
        except OSError:
            continue
        if raw:
            yield int(d.name), [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a]


def game_pids(g: Game, procs=None) -> list[int]:
    """PID běžících Windows procesů hry. Wine přepisuje argv[0] na cestu exe (C:\\…\\Hra.exe),
    takže se pozná skutečně běžící hra – ne jen spouštěč (proton/umu), který ji teprve chystá."""
    if not g.exe:
        return []
    name = Path(g.exe).name.lower()
    pids = []
    for pid, args in (procs if procs is not None else _proc_cmdlines()):
        first = args[0].replace("\\", "/").lower()
        if first.endswith("/" + name) or first == name:
            pids.append(pid)
    return pids


def launcher_pids(g: Game, procs=None) -> list[int]:
    """Procesy 'herna --run <id>' (spouštěč z menu nebo z GUI)."""
    out = []
    for pid, args in (procs if procs is not None else _proc_cmdlines()):
        if "--run" in args and g.id in args and any("herna" in a for a in args[:3]):
            out.append(pid)
    return out


def snapshot_procs() -> list:
    return list(_proc_cmdlines())


def stop_game(g: Game):
    """Ukončí hru: wineserver -k v prefixu, pak zbylé procesy hry a spouštěče."""
    import signal
    kill_prefix(g)
    time.sleep(0.5)
    for pid in game_pids(g):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    # spouštěč (herna --run) má skončit sám a zapsat herní čas – dát mu chvíli
    for _ in range(16):
        if not game_pids(g) and not launcher_pids(g):
            return
        time.sleep(0.5)
    for pid in game_pids(g):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    for pid in launcher_pids(g):
        if pid != os.getpid():
            try:
                os.kill(pid, signal.SIGTERM)       # run_and_track čas i tak uloží
            except OSError:
                pass


def run_and_track(gid: str) -> int:
    """CLI režim (z ikony v menu i z tlačítka Hrát): spustí hru, počká a zapíše herní čas."""
    cfg, lib = Config(), Library()
    g = lib.games.get(gid)
    if not g:
        print(f"Hra {gid} není v knihovně.", file=sys.stderr)
        return 1
    if game_pids(g):
        print(f"{g.name} už běží.", file=sys.stderr)
        return 0
    # Visící procesy z minula (zaseklá hra, launcher, explorer) by Proton nechaly
    # před startem čekat donekonečna (waitforexitandrun) – uklidit.
    if (Path(g.prefix) / "pfx" / "drive_c").is_dir():
        kill_prefix(g)
    start = time.time()
    try:
        proc = launch_game(g, cfg, wait=True)
    except Exception as e:
        try:
            with open(Path(g.prefix) / "herna-last-run.log", "a") as f:
                f.write(f"\nCHYBA: {e}\n")
        except OSError:
            pass
        print(f"CHYBA: {e}", file=sys.stderr)
        return 2
    import signal

    def on_term(_sig, _frm):
        raise SystemExit(143)
    signal.signal(signal.SIGTERM, on_term)
    rc = 143
    try:
        rc = proc.wait()
    finally:
        lib.load()  # mohla se mezitím změnit v GUI
        if gid in lib.games:
            lib.games[gid].playtime += time.time() - start
            lib.games[gid].last_played = start
            lib.save()
    return rc


# --------------------------------------------------------------------------- #
# Nalezení exe po instalaci
# --------------------------------------------------------------------------- #
SKIP_EXE = re.compile(
    r"(unins|uninst|setup|install|redist|vcredist|vc_redist|dxsetup|dxwebsetup|directx|dotnet|"
    r"crash|report|update|patch|config|launcherhelper|ue4prereq|prereq|physx|oalinst|helper|"
    r"cefprocess|webhelper|7z|easyanticheat_setup|register|activation)", re.I)
SYSTEM_DIRS = ("windows", "programdata", "users/steamuser/appdata",
               "program files (x86)/internet explorer", "program files/internet explorer",
               "program files (x86)/windows", "program files/windows", "program files/common files",
               "program files (x86)/common files", "program files (x86)/steam", "program files/steam")


def snapshot_exes(drive_c: Path) -> set[str]:
    out = set()
    if not drive_c.is_dir():
        return out
    for root, dirs, files in os.walk(drive_c):
        rel = os.path.relpath(root, drive_c).replace("\\", "/").lower()
        if any(rel == s or rel.startswith(s + "/") for s in SYSTEM_DIRS):
            dirs[:] = []
            continue
        for f in files:
            if f.lower().endswith(".exe"):
                out.add(os.path.join(root, f))
    return out


def rank_exes(paths, hint: str = "") -> list[str]:
    hint_words = [w for w in re.findall(r"[a-z0-9]+", hint.lower()) if len(w) > 2]

    def score(p: str):
        name = Path(p).stem.lower()
        s = 0
        if SKIP_EXE.search(name):
            s -= 100
        if any(w in name for w in hint_words):
            s += 40
        if any(w in p.lower() for w in hint_words):
            s += 10
        if "launcher" in name:
            s += 5
        try:
            s += min(os.path.getsize(p) / (1 << 20), 60)  # větší exe = spíš hra
        except OSError:
            pass
        s -= p.count(os.sep)  # mělčí cesta je lepší
        return s

    return sorted(paths, key=score, reverse=True)


# --------------------------------------------------------------------------- #
# Ikony a .desktop
# --------------------------------------------------------------------------- #
def extract_exe_icon(exe: str, dest: Path) -> str:
    """Vytáhne největší ikonu z exe (icoutils). Vrací cestu k PNG nebo ''."""
    if not (shutil.which("wrestool") and shutil.which("icotool")):
        return ""
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["wrestool", "-x", "-t", "14", "-o", td, exe], capture_output=True)
        for ico in Path(td).glob("*.ico"):
            subprocess.run(["icotool", "-x", "-o", td, str(ico)], capture_output=True)
        pngs = sorted(Path(td).glob("*.png"), key=lambda p: p.stat().st_size, reverse=True)
        if pngs:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(pngs[0], dest)
            return str(dest)
    return ""


def launcher_command() -> list[str]:
    """Spouštěč téže verze Herny, která právě běží (ne případná starší z PATH)."""
    main = Path(__file__).resolve().parent.parent / "herna.py"
    if main.is_file():
        return [sys.executable, str(main)]
    exe = shutil.which(APP_ID)
    return [exe] if exe else [sys.executable, "-m", "herna"]


def _desktop_quote(arg: str) -> str:
    if re.search(r'[\s"\'\\$`]', arg):
        return '"' + re.sub(r'(["`$\\])', r"\\\1", arg) + '"'
    return arg


def write_desktop_entry(g: Game, cfg: Config):
    APPS_DIR.mkdir(parents=True, exist_ok=True)
    cmd = " ".join(_desktop_quote(a) for a in launcher_command() + ["--run", g.id])
    comment = g.description[:120].replace("\n", " ") if g.description else "Hra přes Proton (Herna)"
    content = (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={g.name}\n"
        f"Comment={comment}\n"
        f"Exec={cmd}\n"
        f"Icon={g.icon or 'applications-games'}\n"
        f"Path={g.workdir or str(Path(g.exe).parent) if g.exe else ''}\n"
        "Terminal=false\n"
        "Categories=Game;\n"
        f"X-Herna-Id={g.id}\n"
        "Actions=prefix;\n\n"
        "[Desktop Action prefix]\n"
        "Name=Otevřít složku prefixu\n"
        f"Exec=xdg-open {_desktop_quote(g.prefix)}\n"
    )
    g.desktop_file.write_text(content)
    g.desktop_file.chmod(0o755)
    if cfg.get("desktop_shortcut"):
        desk = desktop_dir()
        if desk:
            target = desk / g.desktop_file.name
            target.write_text(content)
            target.chmod(0o755)
            subprocess.run(["gio", "set", str(target), "metadata::trusted", "true"],
                           capture_output=True)
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(APPS_DIR)], capture_output=True)


def desktop_dir() -> Path | None:
    try:
        p = Path(subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True,
                                text=True).stdout.strip())
        return p if p.is_dir() and p != HOME else None
    except Exception:
        d = HOME / "Desktop"
        return d if d.is_dir() else None


def remove_desktop_entry(g: Game):
    g.desktop_file.unlink(missing_ok=True)
    desk = desktop_dir()
    if desk:
        (desk / g.desktop_file.name).unlink(missing_ok=True)


# --------------------------------------------------------------------------- #
# Automatické nalezení spouštěcího souboru
# --------------------------------------------------------------------------- #
import struct  # noqa: E402

LNK_SKIP_DIRS = ("windows",)


def snapshot_lnks(drive_c: Path) -> set[str]:
    """Všechny zástupce (.lnk) v prefixu – Start menu, plochy uživatelů, ProgramData."""
    out = set()
    if not drive_c.is_dir():
        return out
    for root, dirs, files in os.walk(drive_c):
        rel = os.path.relpath(root, drive_c).replace("\\", "/").lower()
        if rel.split("/")[0] in LNK_SKIP_DIRS:
            dirs[:] = []
            continue
        for f in files:
            if f.lower().endswith(".lnk"):
                out.add(os.path.join(root, f))
    return out


def parse_lnk(path: str) -> dict:
    """Minimální parser Windows .lnk (MS-SHLLINK). Vrací {target, args, workdir, name}."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return {}
    if len(data) < 0x4C or struct.unpack_from("<I", data, 0)[0] != 0x4C:
        return {}
    flags = struct.unpack_from("<I", data, 0x14)[0]
    pos = 0x4C
    if flags & 0x01:                                   # HasLinkTargetIDList
        pos += 2 + struct.unpack_from("<H", data, pos)[0]
    target = ""
    if flags & 0x02 and pos + 28 <= len(data):         # HasLinkInfo
        li = pos
        li_size, li_hdr, li_flags, _vol, base_off, _net, suf_off = struct.unpack_from("<7I", data, li)

        def cstr(off, wide=False):
            if wide:
                end = off
                while end + 1 < len(data) and data[end:end + 2] != b"\0\0":
                    end += 2
                return data[off:end].decode("utf-16-le", "ignore")
            end = data.find(b"\0", off)
            return data[off:end].decode("cp1252", "ignore")

        if li_flags & 1:
            if li_hdr >= 0x24:
                ub_off = struct.unpack_from("<I", data, li + 28)[0]
                target = cstr(li + ub_off, True) if ub_off else ""
            if not target:
                target = cstr(li + base_off)
            suffix = cstr(li + suf_off) if suf_off else ""
            target += suffix
        pos = li + li_size
    unicode = bool(flags & 0x80)
    strings = {}
    for bit, key in ((0x04, "name"), (0x08, "relpath"), (0x10, "workdir"), (0x20, "args"),
                     (0x40, "icon")):
        if flags & bit and pos + 2 <= len(data):
            n = struct.unpack_from("<H", data, pos)[0]
            pos += 2
            if unicode:
                strings[key] = data[pos:pos + 2 * n].decode("utf-16-le", "ignore")
                pos += 2 * n
            else:
                strings[key] = data[pos:pos + n].decode("cp1252", "ignore")
                pos += n
    if not target and strings.get("relpath"):
        rel = strings["relpath"].replace("\\", "/")
        target = str((Path(path).parent / rel).resolve())
    clean = lambda v: (v or "").replace("\x00", "").strip()   # noqa: E731
    return {"target": clean(target), "args": clean(strings.get("args", "")),
            "workdir": clean(strings.get("workdir", "")), "name": clean(strings.get("name", ""))}


def win_to_linux(drive_c: Path, winpath: str) -> str:
    """C:\\Hry\\X.exe -> <prefix>/drive_c/Hry/X.exe (bez ohledu na velikost písmen)."""
    if not winpath:
        return ""
    if winpath.startswith("/"):
        return winpath if Path(winpath).exists() else ""
    m = re.match(r"^([A-Za-z]):[\\/](.*)$", winpath)
    if not m:
        return ""
    letter, rest = m.group(1).lower(), m.group(2).replace("\\", "/")
    dosdev = drive_c.parent / "dosdevices" / f"{letter}:"
    base = dosdev.resolve() if dosdev.exists() else (drive_c if letter == "c" else None)
    if base is None:
        return ""
    found = _ci_path(base, rest)
    return str(found) if found else ""


def find_install_dir(new_exes, drive_c: Path) -> str:
    """Společná složka nově nainstalovaných exe, aspoň na úrovni 'Program Files/<Hra>'."""
    paths = [p for p in new_exes if not SKIP_EXE.search(Path(p).stem)] or list(new_exes)
    if not paths:
        return ""
    common = Path(os.path.commonpath(paths))
    if common.is_file():
        common = common.parent
    try:
        rel = common.relative_to(drive_c)
    except ValueError:
        return str(common)
    parts = rel.parts
    if not parts:                       # instalace rozházená po celém C:
        return ""
    if parts[0].lower() in ("program files", "program files (x86)", "games", "gog games") \
            and len(parts) == 1:
        return ""
    return str(common)


def gog_play_tasks(folder: Path) -> list[tuple[str, str]]:
    """goggame-*.info (GOG instalátory) -> [(exe, args)] – primární úloha první."""
    out = []
    try:
        infos = list(folder.glob("goggame-*.info")) + list(folder.glob("*/goggame-*.info"))
    except OSError:
        return out
    for info in infos:
        try:
            data = json.loads(info.read_text(errors="ignore"))
        except Exception:
            continue
        tasks = sorted(data.get("playTasks", []), key=lambda t: not t.get("isPrimary"))
        for t in tasks:
            if t.get("type") == "FileTask" and t.get("path", "").lower().endswith(".exe"):
                cand = _ci_path(info.parent, t["path"].replace("\\", "/"))
                if cand:
                    out.append((str(cand), t.get("arguments", "")))
    return out


def detect_game_exes(drive_c: Path, before_exes: set, before_lnks: set, hint: str = "",
                     search_root: str = "") -> tuple[list[dict], str]:
    """Najde kandidáty na spouštěcí soubor.
    Vrací ([{path, args, reason, score}], instalační_složka). Seřazeno od nejlepšího."""
    cands: dict[str, dict] = {}

    def add(path, reason, score, args=""):
        if not path or not path.lower().endswith(".exe") or not Path(path).is_file():
            return
        if SKIP_EXE.search(Path(path).stem) and score < 900:
            score -= 300
        c = cands.get(path)
        if not c or c["score"] < score:
            cands[path] = {"path": path, "args": args or (c or {}).get("args", ""),
                           "reason": reason, "score": score}

    if search_root:                                     # už nainstalovaná hra ve složce
        root = Path(search_root)
        all_exes = {str(p) for p in root.rglob("*") if p.suffix.lower() == ".exe"} \
            if root.is_dir() else set()
        install_dir = str(root)
        new_exes = all_exes
        new_lnks: set = set()
    else:
        all_exes = snapshot_exes(drive_c)
        new_exes = all_exes - before_exes
        new_lnks = snapshot_lnks(drive_c) - before_lnks
        install_dir = find_install_dir(new_exes, drive_c)

    # 1) zástupci vytvoření instalátorem – nejspolehlivější
    for lnk in new_lnks:
        info = parse_lnk(lnk)
        target = win_to_linux(drive_c, info.get("target", ""))
        name = Path(lnk).stem
        if SKIP_EXE.search(name) or not target:
            continue
        bonus = 30 if any(w in name.lower() for w in re.findall(r"[a-z0-9]{3,}", hint.lower())) else 0
        add(target, f"zástupce „{name}“ z instalace", 1000 + bonus, info.get("args", ""))
        if not install_dir:
            install_dir = str(Path(target).parent)

    # 2) GOG metadata
    if install_dir:
        for exe, args in gog_play_tasks(Path(install_dir)):
            add(exe, "GOG – hlavní spouštěč", 950, args)

    # 3) exe v instalační složce podle heuristiky
    pool = [p for p in new_exes if not install_dir or p.startswith(install_dir)] or list(new_exes)
    ranked = rank_exes(pool, hint)
    for i, p in enumerate(ranked[:30]):
        add(p, "v instalační složce" if install_dir else "nový soubor", 500 - i * 10)

    # 4) záloha – cokoliv dalšího v prefixu
    if not cands:
        for i, p in enumerate(rank_exes(all_exes, hint)[:30]):
            add(p, "nalezeno v prefixu", 100 - i)

    return sorted(cands.values(), key=lambda c: c["score"], reverse=True), install_dir
