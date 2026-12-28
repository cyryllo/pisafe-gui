# PiSafe GUI 🫐

Graficzny interfejs (PyQt5) dla narzędzia [pisafe](https://github.com/RichardMidnight/pi-safe) — prosty sposób na wgrywanie obrazów dysków na karty SD, pendrive'y i inne dyski wymienne oraz na tworzenie z nich kopii zapasowych do plików obrazów, bez używania terminala.

To uniwersalne narzędzie do obrazów, nie tylko dla Raspberry Pi: wgraj instalacyjny `.iso` Linuksa, żeby zrobić bootowalnego pendrive'a, zapisz dowolny `.img` (skompresowany lub nie) na kartę SD albo pendrive, albo sklonuj dysk do obrazu i przywróć go później.

🌐 **Strona projektu i instrukcja:** [cyryllo.github.io/pisafe-gui/pl](https://cyryllo.github.io/pisafe-gui/pl/) ([instrukcja użytkownika](https://cyryllo.github.io/pisafe-gui/pl/guide.html))

![Python](https://img.shields.io/badge/python-3.7+-blue.svg)
![PyQt5](https://img.shields.io/badge/PyQt5-5.15+-green.svg)
![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Raspberry%20Pi%20OS-lightgrey.svg)
![License](https://img.shields.io/badge/license-GPLv3-yellow.svg)

---

## 📸 Podgląd

![Interfejs PiSafe GUI](doc/screenshot.png)

---

## ✨ Funkcje

- **⚡ Flash obrazu → SD/USB** — wybierz plik obrazu (`.iso`, `.img`, `.zip`, `.xz`, `.gz`, `.zst`) i dysk docelowy (karta SD, pendrive, dysk USB), jednym kliknięciem
- **💾 Backup SD/USB → obraz** — twórz kopie zapasowe kart SD i dysków USB do pliku obrazu, z wyborem formatu kompresji
- **🗂️ Zarządzanie wersjami obrazów** — grupuj backupy w nazwane projekty z własnym folderem bazowym, etykietuj każdy z nich dowolnym tekstem (v1, v2, "stable" itd.) i przeglądaj/usuwaj je w osobnej zakładce (baza SQLite). Dla każdego backupu zapisywana jest jego suma SHA256, dowolną wersję można jednym przyciskiem **Wgraj tę wersję** przenieść do zakładki Flash, a stare wersje można czyścić według reguły (zostaw tylko N najnowszych i/lub usuń starsze niż X dni, opcjonalnie razem z plikami obrazów). W zakładce Wersje widać też, ile miejsca na dysku zajmują obrazy każdego projektu
- **✅ Weryfikacja sumy kontrolnej** — opcjonalnie zweryfikuj flashowanie porównując SHA256 pliku źródłowego `.img`/`.iso` z tym, co faktycznie zapisano na dysku, z automatycznym wynikiem zgodności/niezgodności
- **🔎 Sprawdzanie obrazu** — sprawdź integralność obrazu przed flashowaniem: aplikacja użyje sumy SHA256 zapisanej dla Twoich backupów, sama wykryje plik `.sha256`/`.sha256sum`/`.md5` obok pobranego obrazu albo pozwoli wkleić oczekiwaną sumę ze strony pobierania
- **📀 Flashowanie wielu dysków naraz** — dodaj do 8 dysków docelowych przyciskami `+`/`-` i wgraj ten sam obraz na wszystkie równolegle, z osobnym paskiem postępu dla każdego dysku i podsumowaniem na koniec
- **🌐 Wgrywanie na działającą płytkę przez sieć** (eksperymentalne) — zapis nowego obrazu systemu na kartę SD albo eMMC działającej płytki ARM (Armbian albo Debian, kabel sieciowy, SSH) bez wyjmowania karty. Program szuka płytek w sieci lokalnej, przed pytaniem pokazuje model, obecny system i kartę, po zapisie odczytuje kartę do kontroli i restartuje płytkę. Korzysta z dołączonego [netflash](https://github.com/cyryllo/banana-a20/tree/master/netflash)
- **🔧 Szybkie formatowanie** — formatuj dysk (FAT32/exFAT/NTFS/ext4), ograniczone do dysków USB/SD tak jak przy flashowaniu
- **🛡️ Ochrona dysków systemowych** — aplikacja automatycznie wykrywa i **ukrywa** dyski, na których zamontowany jest system (`/`, `/boot`, `/home` itd.), więc nie ma ryzyka przypadkowego nadpisania własnego systemu
- **📋 Lista dysków** — pełny podgląd podłączonych urządzeń blokowych (`lsblk`)
- **📜 Logi w czasie rzeczywistym** — pełny output komend widoczny w aplikacji
- **🎨 Ciemny motyw** — interfejs w stylu Catppuccin Mocha

---

## 🌐 Języki

Interfejs jest dostępny w wersjach:

- 🇬🇧 angielski (domyślny)
- 🇵🇱 polski
- 🇪🇸 hiszpański
- 🇵🇹 portugalski
- 🇮🇹 włoski
- 🇩🇪 niemiecki

Język można zmienić z listy rozwijanej w nagłówku aplikacji — po zmianie aplikacja uruchamia się ponownie, aby zastosować nowy język. Tłumaczenia znajdują się w pliku [`translations.py`](translations.py) jako proste słowniki klucz → tekst, więc dodanie nowego języka nie wymaga zmian w kodzie interfejsu. Chcesz dodać swój język? Zobacz sekcję [Wsparcie i wkład](#-wsparcie-i-wkład) poniżej.

---

## 🖥️ Wymagania

- Linux / Raspberry Pi OS
- Python 3.7+
- [PyQt5](https://pypi.org/project/PyQt5/)
- [pisafe](https://github.com/RichardMidnight/pi-safe) (narzędzie bazowe, instalowane jako zależność pakietu `.deb` albo przez `install.sh`)

---

## 🚀 Instalacja

### Instalacja z repozytorium (Debian, Ubuntu i pochodne)

```bash
curl -fsSLo /tmp/cyryllo-archive-keyring.deb https://deb.cyryllo.pl/cyryllo-archive-keyring.deb
sudo apt install /tmp/cyryllo-archive-keyring.deb
sudo apt update && sudo apt install pisafe-gui
```

Narzędzie `pisafe` dojdzie jako zależność, a kolejne wersje przychodzą ze zwykłą aktualizacją systemu. Pozostałe programy: https://deb.cyryllo.pl

### Pakiet Debiana (Debian, Ubuntu, Raspberry Pi OS, Mint, ...)

Są dwa pakiety: `pisafe` (oryginalne narzędzie pisafe razem z [PiShrink](https://github.com/Drewsif/PiShrink), którego używa do zmniejszania backupów) oraz zależny od niego `pisafe-gui`. Pobierz oba z [najnowszego wydania](https://github.com/cyryllo/pisafe-gui/releases/latest) i zainstaluj je razem — `apt` doinstaluje resztę zależności (PyQt5, `pv`, PolicyKit, ...):

```bash
sudo apt install ./pisafe_*_all.deb ./pisafe-gui_*_all.deb
```

Żeby zbudować pakiety samodzielnie:

```bash
git clone https://github.com/cyryllo/pisafe-gui.git
cd pisafe-gui
packaging/build-deb.sh
sudo apt install ./dist/pisafe_*_all.deb ./dist/pisafe-gui_*_all.deb
```

`packaging/build-deb.sh` pobiera aktualne skrypty pisafe i PiShrink z ich oryginalnych repozytoriów i zapisuje oba pakiety w `dist/`. `packaging/build-deb.sh gui` albo `packaging/build-deb.sh pisafe` buduje tylko jeden z nich. W spakowanym pisafe automatyczne sprawdzanie aktualizacji przy starcie jest domyślnie wyłączone, bo aktualizacje przychodzą przez menedżer pakietów.

> Jeśli wcześniej instalowałeś przez `install.sh`, najpierw usuń starą kopię, żeby nie przesłaniała wersji z pakietu: `rm -rf ~/.local/share/pisafe-gui/*.py ~/.local/share/applications/pisafe-gui.desktop` oraz `sudo rm /usr/local/bin/pisafe /usr/local/bin/pishrink.sh` (baza wersji w `~/.local/share/pisafe-gui/images.db` zostaje i jest używana przez aplikację z pakietu).

Odinstalowanie: `sudo apt remove pisafe-gui pisafe`.

### install.sh (instalacja dla użytkownika)

```bash
git clone https://github.com/cyryllo/pisafe-gui.git
cd pisafe-gui
bash install.sh
```

Skrypt `install.sh`:
1. Instaluje `python3-pyqt5`, `pv`, `sqlite3` i narzędzia do wgrywania przez sieć (`openssh-client`, `curl`, `xz-utils`)
2. Instaluje PolicyKit (`pkexec`), potrzebny do uruchamiania flash/backup z prawami administratora
3. Instaluje narzędzie `pisafe`, jeśli nie jest jeszcze obecne w systemie
4. Tworzy skrót aplikacji w menu systemowym

---

## ▶️ Uruchomienie

Z menu aplikacji: Akcesoria/Narzędzia > PiSafe GUI

Z konsoli:

```bash
pisafe-gui              # po instalacji z pakietu .deb
python3 pisafe_gui.py   # z folderu ze źródłami
```

> Operacje flash/backup wymagają uprawnień administratora, ponieważ `pisafe` operuje bezpośrednio na urządzeniach blokowych. Aplikacja uruchamia je przez `pkexec` (PolicyKit), który pokazuje natywne graficzne okno z prośbą o hasło — bez potrzeby terminala. `pkexec` jest zależnością pakietu `.deb`, instaluje go też `install.sh` (`polkitd` + `pkexec`, a na starszych systemach pakiet `policykit-1`).

---

## 📁 Struktura projektu

```
pisafe-gui/
├── pisafe_gui.py       # Główna aplikacja PyQt5
├── translations.py     # Teksty i18n oraz zapis wybranego języka
├── db.py               # Baza SQLite dla zarządzania wersjami obrazów
├── netboard.py         # Wgrywanie na płytkę przez sieć, uruchamia netflash
├── netflash.sh         # Dołączona kopia netflash (aktualizacja: packaging/update-netflash.sh)
├── requirements.txt    # Zależności Pythona
├── install.sh          # Skrypt instalacyjny (dla użytkownika)
├── packaging/
│   └── build-deb.sh    # Buduje pakiety .deb pisafe i pisafe-gui do dist/
├── site/               # Strona projektu i instrukcja (EN + PL), publikowana na GitHub Pages
├── .github/workflows/  # Pakiety do wydań po tagu wersji, publikacja strony
├── icon.png            # Ikona aplikacji
├── VERSION             # Numer bieżącej wersji
├── LICENSE             # Treść licencji GPLv3
├── doc/                # Zrzuty ekranu i inne materiały
├── README.md
└── README_pl.md        # Ten plik (polska wersja README)
```

---

## 🤝 Wsparcie i wkład

Pull requesty i zgłoszenia (issues) są mile widziane! Jeśli znajdziesz błąd lub masz propozycję funkcji, otwórz issue w tym repozytorium.

**Dodawanie tłumaczenia:** otwórz plik [`translations.py`](translations.py), dodaj kod i nazwę swojego języka do `LANGUAGES`, a następnie skopiuj słownik `"en"` pod nowym kluczem i przetłumacz wartości (zachowując `{placeholdery}` bez zmian). To wszystko — żadne inne zmiany w kodzie nie są potrzebne. PR-y z nowymi językami są bardzo mile widziane!

---

## 📄 Licencja

Ten projekt jest dostępny na licencji [GNU GPLv3](LICENSE).

Bazuje na narzędziu [pisafe](https://github.com/RichardMidnight/pi-safe) autorstwa RichardMidnight (również GPLv3).

---

## 🙏 Podziękowania

- [RichardMidnight](https://github.com/RichardMidnight) — za stworzenie narzędzia `pisafe`
- [Catppuccin](https://github.com/catppuccin/catppuccin) — za paletę kolorów motywu
