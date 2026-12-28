# PiSafe GUI 🫐

A graphical interface (PyQt5) for the [pisafe](https://github.com/RichardMidnight/pi-safe) tool — an easy way to write disk images onto SD cards, USB flash drives and other removable disks, and to back those drives up to image files, without using the terminal.

It's a general-purpose imaging tool, not just for the Raspberry Pi: flash a Linux installation `.iso` to make a bootable USB stick, write any `.img` (compressed or not) to an SD card or pendrive, or clone a drive to an image and restore it later.

🌐 **Website and user guide:** [cyryllo.github.io/pisafe-gui](https://cyryllo.github.io/pisafe-gui/) ([user guide](https://cyryllo.github.io/pisafe-gui/guide.html))

![Python](https://img.shields.io/badge/python-3.7+-blue.svg)
![PyQt5](https://img.shields.io/badge/PyQt5-5.15+-green.svg)
![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Raspberry%20Pi%20OS-lightgrey.svg)
![License](https://img.shields.io/badge/license-GPLv3-yellow.svg)

---

## 📸 Preview

![PiSafe GUI interface](https://github.com/cyryllo/pisafe-gui/raw/main/doc/screenshot.png)

---

## ✨ Features

- **⚡ Flash image → SD/USB** — pick an image file (`.iso`, `.img`, `.zip`, `.xz`, `.gz`, `.zst`) and a target drive (SD card, USB flash drive, USB disk), flash it in one click
- **💾 Backup SD/USB → image** — back up SD cards and USB drives to an image file, with your choice of compression format
- **🗂️ Image version management** — group backups into named projects with their own base folder, tag each one with a free-text version label (v1, v2, "stable", ...), and browse/delete them in a dedicated tab (SQLite-backed). Each backup's SHA256 checksum is stored alongside it, any version can be sent straight to the Flash tab with **Flash this version**, and old versions can be cleaned up by rule (keep only the N newest and/or delete those older than X days, optionally removing the image files too). The Versions tab also shows how much disk space each project's images take
- **✅ Checksum verification** — optionally verify a flash by comparing the SHA256 of the source `.img`/`.iso` against what was actually written to the disk, reported automatically as a match/mismatch
- **🔎 Image check** — check an image's integrity before flashing it: uses the SHA256 stored for your own backups, auto-detects a `.sha256`/`.sha256sum`/`.md5` file next to a downloaded image, or lets you paste the expected checksum from the download page
- **📀 Flash to multiple disks at once** — add up to 8 target disks with `+`/`-` and flash the same image to all of them in parallel, with a per-disk progress row and a final success/failure summary
- **🌐 Flash a running board over the network** (experimental) — write a new system image to the SD card or eMMC of a running ARM board (Armbian or Debian, network cable, SSH) without taking the card out. The app finds boards in the local network, shows the model, current system and card before asking, reads the card back after writing and restarts the board. Uses the bundled [netflash](https://github.com/cyryllo/banana-a20/tree/master/netflash)
- **🔧 Quick format** — format a disk (FAT32/exFAT/NTFS/ext4), restricted to USB/SD disks just like flashing
- **🛡️ System disk protection** — the app automatically detects and **hides** disks where the system is mounted (`/`, `/boot`, `/home`, etc.), so there's no risk of accidentally overwriting your own system
- **📋 Disk list** — full overview of connected block devices (`lsblk`)
- **📜 Real-time logs** — full command output visible inside the app
- **🎨 Dark theme** — interface styled after Catppuccin Mocha

---

## 🌐 Languages

The interface is available in:

- 🇬🇧 English (default)
- 🇵🇱 Polski
- 🇪🇸 Español
- 🇵🇹 Português
- 🇮🇹 Italiano
- 🇩🇪 Deutsch

Switch language from the dropdown in the app's header — the app restarts to apply the change. Translations live in [`translations.py`](translations.py) as plain key → text dictionaries, so adding a new language doesn't require touching any UI code. Want to add yours? See [Contributing](#-contributing) below.

---

## 🖥️ Requirements

- Linux / Raspberry Pi OS
- Python 3.7+
- [PyQt5](https://pypi.org/project/PyQt5/)
- [pisafe](https://github.com/RichardMidnight/pi-safe) (the underlying tool, installed as a dependency of the `.deb` package or by `install.sh`)

---

## 🚀 Installation

### APT repository (Debian, Ubuntu and derivatives)

```bash
curl -fsSLo /tmp/cyryllo-archive-keyring.deb https://deb.cyryllo.pl/cyryllo-archive-keyring.deb
sudo apt install /tmp/cyryllo-archive-keyring.deb
sudo apt update && sudo apt install pisafe-gui
```

The `pisafe` tool comes as a dependency and updates arrive with regular system updates. Other programs: https://deb.cyryllo.pl

### Debian package (Debian, Ubuntu, Raspberry Pi OS, Mint, ...)

There are two packages: `pisafe` (the upstream pisafe CLI, bundled with [PiShrink](https://github.com/Drewsif/PiShrink) which it uses to shrink backups) and `pisafe-gui`, which depends on it. Download both from the [latest release](https://github.com/cyryllo/pisafe-gui/releases/latest) and install them together — `apt` pulls in the remaining dependencies (PyQt5, `pv`, PolicyKit, ...):

```bash
sudo apt install ./pisafe_*_all.deb ./pisafe-gui_*_all.deb
```

To build the packages yourself instead:

```bash
git clone https://github.com/cyryllo/pisafe-gui.git
cd pisafe-gui
packaging/build-deb.sh
sudo apt install ./dist/pisafe_*_all.deb ./dist/pisafe-gui_*_all.deb
```

`packaging/build-deb.sh` downloads the current pisafe and PiShrink scripts from their upstream repositories and writes both packages to `dist/`. Run `packaging/build-deb.sh gui` or `packaging/build-deb.sh pisafe` to build just one of them. In the packaged pisafe, the automatic update check on startup is off by default, since updates come through the package manager.

> If you previously installed with `install.sh`, remove the old copy first so it doesn't shadow the packaged one: `rm -rf ~/.local/share/pisafe-gui/*.py ~/.local/share/applications/pisafe-gui.desktop` and `sudo rm /usr/local/bin/pisafe /usr/local/bin/pishrink.sh` (your version database in `~/.local/share/pisafe-gui/images.db` is kept and used by the packaged app).

To uninstall: `sudo apt remove pisafe-gui pisafe`.

### install.sh (per-user install)

```bash
git clone https://github.com/cyryllo/pisafe-gui.git
cd pisafe-gui
bash install.sh
```

The `install.sh` script:

1. Installs `python3-pyqt5`, `pv`, `sqlite3` and the tools for flashing over the network (`openssh-client`, `curl`, `xz-utils`)
2. Installs PolicyKit (`pkexec`), needed to run flash/backup with administrator rights
3. Installs the `pisafe` tool if it's not already present on the system
4. Creates an application shortcut in the system menu

---

## ▶️ Running the app

From the application menu: Accessories/Utilities > PiSafe GUI

From the terminal:

```bash
pisafe-gui              # when installed from the .deb package
python3 pisafe_gui.py   # from the source folder
```

> Flash/backup operations require administrator privileges, since `pisafe` operates directly on block devices. The app runs them via `pkexec` (PolicyKit), which shows a native graphical password prompt — no terminal needed. `pkexec` is a dependency of the `.deb` package and is also installed by `install.sh` (`polkitd` + `pkexec`, falling back to the `policykit-1` package on older systems).

---

## 📁 Project structure

```
pisafe-gui/
├── pisafe_gui.py       # Main PyQt5 application
├── translations.py     # i18n strings and language persistence
├── db.py               # SQLite storage for image version management
├── netboard.py         # Flashing a running board over the network, runs netflash
├── netflash.sh         # Bundled copy of netflash (update: packaging/update-netflash.sh)
├── requirements.txt    # Python dependencies
├── install.sh          # Per-user installation script
├── packaging/
│   └── build-deb.sh    # Builds the pisafe and pisafe-gui .deb packages into dist/
├── site/               # Project website and user guide (EN + PL), published to GitHub Pages
├── .github/workflows/  # Release packages on version tags, deploy the website
├── icon.png            # App icon
├── VERSION             # Current version number
├── LICENSE             # GPLv3 license text
├── doc/                # Screenshots and other docs assets
├── README.md
└── README_pl.md        # Polish translation of this README
```

---

## 🤝 Contributing

Pull requests and issues are welcome! If you find a bug or have a feature idea, please open an issue in this repository.

**Adding a translation:** open [`translations.py`](translations.py), add your language code and name to `LANGUAGES`, then copy the `"en"` dictionary under a new key and translate the values (keep the `{placeholders}` as they are). That's it — no other code changes needed. PRs for new languages are very welcome!

---

## 📄 License

This project is available under the [GNU GPLv3](https://github.com/cyryllo/pisafe-gui/blob/main/LICENSE) license.

Built on top of [pisafe](https://github.com/RichardMidnight/pi-safe) by RichardMidnight (also GPLv3).

---

## 🙏 Acknowledgments

- [RichardMidnight](https://github.com/RichardMidnight) — for creating the `pisafe` tool
- [Catppuccin](https://github.com/catppuccin/catppuccin) — for the theme's color palette
