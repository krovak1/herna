# Herna 🎮

Jednoduchý správce Windows her pro Linux přes **Proton / Proton-GE** – Lutris bez složitostí.

## Co umí
- **Přetáhni** instalátor (.exe/.msi), **ISO** nebo složku do okna, nebo **vlož disk** (Herna ho sama pozná a nabídne instalaci).
- Najde informace o hře – **obal, popis, žánr, vývojář, datum vydání** – i u her, které **nejsou na Steamu**:
  - **Steam** + hodnocení **ProtonDB**
  - **GOG** – starší a DRM-free hry (bez klíče)
  - **Wikipedie / Wikidata** – i hry mimo obchody, popis česky, pokud existuje (bez klíče)
  - **IGDB** – největší herní databáze (volitelně, klíč zdarma na dev.twitch.tv)
  - **SteamGridDB** – hezké obaly skoro ke všemu (volitelně, klíč zdarma)
  - Pokud hra na Steamu existuje (Wikidata/IGDB znají Steam ID, nebo sedí přesný název), načte se i hodnocení ProtonDB.
  - Informace jdou kdykoliv změnit tlačítkem „Info o hře…“ a obal lze nastavit vlastní.
- Podle hodnocení **doporučí verzi Protonu** (dá se změnit).
- Spouštění přes **Proton** (přes umu-launcher) nebo klasické **Wine** – volí se u každé hry.
- Stáhne přímo z GitHubu: **GE-Proton, Proton-CachyOS, Proton-EM, Proton-Sarek, Wine-GE, Wine (Kron4ek)** – vždy pro architekturu počítače.
- Najde i Protony ze Steamu a Wine z Lutrisu, Heroicu, Bottles a systémové Wine (WineHQ staging v /opt).
- Vytvoří prefix, připojí ISO bez hesla (udisks) jako **mechaniku D:**, umí **výměnu disků** u vícediskových her.
- Po instalaci **sám najde spouštěcí soubor** v instalační složce hry – podle zástupců (.lnk), které vytvořil instalátor, GOG metadat (`goggame-*.info`) a hodnocení .exe (odinstalátory, redisty a launchery bokem). Převezme i parametry ze zástupce. V Nastavení hry je tlačítko „Najít automaticky“.
- Vytáhne ikonu z .exe a vytvoří **ikonu v nabídce Start** (volitelně i na ploše).
- Tři vzhledy: **tmavý, světlý, světle šedý** (tlačítko ◐ nahoře) – přizpůsobí se i systémové dialogy.
- Knihovna her s herním časem; hry jdou spouštět z Herny i z menu. Tlačítko **▶ Hrát → ⏳ Spouštím → ⏹ Zastavit** ukazuje stav hry (i spuštěné z menu).
- Na hru: verze Protonu, parametry, DXVK/esync/fsync/NVAPI, MangoHud, GameMode, vlastní proměnné, winecfg, winetricks, spuštění patche/traineru v prefixu.

## Instalace balíčku
Stáhni balíček z [Releases](https://github.com/krovak1/herna/releases/latest):

| Distribuce | Příkaz |
|---|---|
| Fedora | `sudo dnf install ./herna-1.1.0-1.noarch.rpm` |
| Kubuntu / KDE Neon / Debian | `sudo apt install ./herna_1.1.0_all.deb` |
| Arch / Manjaro | `sudo pacman -U herna-1.1.0-1-any.pkg.tar.zst` |

## Spuštění ze zdrojáků
```bash
./run.sh          # ze složky
./install.sh      # instalace pro uživatele (~/.local), příkaz `herna`
./build-rpm.sh    # RPM pro Fedoru  (sudo dnf install rpm-build)
./build-deb.sh    # DEB pro Kubuntu / Neon
./build-arch.sh   # balíček pro Arch / Manjaro (makepkg)
```

### Závislosti (Fedora)
```bash
sudo dnf install python3-pyqt6 udisks2
sudo dnf install umu-launcher icoutils winetricks gamemode mangohud   # doporučené
```
`umu-launcher` = spouštění ve stejném prostředí jako Steam (protonfixes podle hry). Bez něj se volá skript `proton` přímo.

## Kde co je
| Co | Cesta |
|---|---|
| Prefixy (výchozí, mění se v Nastavení) | `~/Games/Herna/<hra>` |
| Stažené Proton-GE | `~/.local/share/herna/proton` |
| Knihovna, obaly, ikony | `~/.local/share/herna/` |
| Nastavení | `~/.config/herna/config.json` |
| Ikony her v menu | `~/.local/share/applications/herna-*.desktop` |

Prefix má stejnou strukturu jako u umu (`pfx -> .`), takže funguje s Protonem, umu i winetricks.
Herna najde i Protony ze Steamu (`compatibilitytools.d`, oficiální Proton).

## CLI
```
herna                 GUI
herna soubor.iso      rovnou průvodce instalací
herna --run ID        spustí hru (používají ikony v menu, zapisuje herní čas)
herna --list          výpis knihovny
```
