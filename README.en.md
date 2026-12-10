# SNES Super Everdrive Covers editor

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**
### 🎬 Video demonstration

<p align="center">
  <a href="https://www.youtube.com/watch?v=Dq482eQA1ss">
    <img src="video.png" width="720" alt="Watch the video: SNES covers with custom firmware">
  </a><br>
</p>
---

## 🇺🇸 English

Custom firmware for the **SNES Super EverDrive (clone)** that shows **each game's cover art** next to the game
list, plus **SNES Cover Tools**, a Windows program that reads the SD card, finds covers for your games, writes
everything to the card and installs the firmware.

<p align="center"><img src="https://raw.githubusercontent.com/Guga-Tavinho/Tavinho-SNES-Covers/main/ferramenta.png" width="560" alt="Cover editor tool screen"></p>

### What's new compared to the original firmware

| | Original | Custom |
|---|---|---|
| **Cover art** | — | Cover on the right of the list, up to **120 colors**, no flicker |
| **Cover format** | — | **Horizontal 128×96** or **vertical 96×128**, chosen **per game** |
| **Name in the list** | `001 Secret of Ma` + size/`DIR` | Game name only (13 characters), no row number |
| **Full name** | Only by scrolling with X/Y | **Gray bar** at the bottom with the full name (up to 60 characters) |
| **Page number** | Bottom left | **Bottom right** |
| **← →** (change page) | Keeps the cursor row | Jumps to the **first game of the page** |
| **About screen** | Manufacturer credits | Custom firmware credits + **shortcut keys** |


<p align="center"><img src="https://raw.githubusercontent.com/Guga-Tavinho/Tavinho-SNES-Covers/main/console_vertical.png" width="280" alt="Browser with vertical cover"> <img src="https://raw.githubusercontent.com/Guga-Tavinho/Tavinho-SNES-Covers/main/console_about.png" width="420" alt="About screen"></p>

Everything else works like the original firmware: loading games, saves (SRAM), options, OS update, etc.

### Requirements

- **Windows 10 or 11 (64-bit)** for the tool. Nothing to install (not even Python). Internet is only needed to
  download the firmware and the online covers.
- A **SNES Super EverDrive clone**. The firmware is based on that cartridge's **OS v12**.

### Download

- **SNES Cover Tools:** download **`SNES-Cover-Tools.exe`** from the [*Releases*](https://github.com/Guga-Tavinho/Tavinho-SNES-Covers/releases). It is a single file: no
  installation, just open it. The program is in English, Portuguese and Spanish.
- **Firmware:** SNES Cover Tools itself downloads the latest version and copies it to the card. To do it by hand,
  download `os-capas-….smc` from the latest firmware release in the [*Releases*](https://github.com/Guga-Tavinho/Tavinho-SNES-Covers/releases) and copy it to the root of
  the card.

> Windows may show "Windows protected your PC" (new program, no digital signature). Click
> **More info → Run anyway**.

### How to use

The tool works like the Mega Drive and Master System cover tools: choose the SD card at the top of the window and
use the pages in the menu on the left.

**1. Install the firmware (once)**
1. In **Install firmware**, click **Install to card**. The program downloads the firmware from the latest release
   and copies it to the root of the card.
2. Put the card in the Super EverDrive, turn on the console and go to **toolbox → update os**.
3. Choose the **`os-capas-….smc`** file, press **Start** and confirm with **B (YES)**.
4. Wait until it finishes (step1, step2, step3); the console restarts by itself.

After that, to change or add covers just write again: no need to reinstall the firmware.

**2. Add covers** (**My games** page)
- The list shows the games on the card (`.sfc`, `.smc`, `.fig`, `.swc`, subfolders included) and which already have
  a cover.
- **Look for covers online:** downloads covers from this repository's [`covers`](covers) folder, by game name.
- **Look for covers locally:** uses images from a folder on your computer (**PNG, JPG, BMP, GIF or WEBP**). The image
  name should look like the ROM name (e.g. `Super Metroid (Japan, USA).png`); small differences (region, version,
  `(Rev 1)`, `[!]`…) are matched automatically.
- **Choose cover…** or **Search online…:** picks the cover of a single game.
- The preview shows the **SNES screen** with the cover already converted, just like on the TV. Click it to zoom.

**3. Adjust each cover** (**Adjust cover…** button)

| Option | What it does |
|---|---|
| **Format** | Horizontal 128×96 (US boxes) or vertical 96×128 (Japanese/European boxes). |
| **Framing** | **Crop** (fills the cover), **stretch**, **fit** (black borders) or **manual** (drag the yellow box; the mouse wheel zooms). |
| **Sharpness** (10–200%) | Enhances edges and lettering when shrinking the image. Default is 70%. |

The default format for covers without their own settings is in **Write to card**.

**4. Write** (**Write to card** page)
1. Click **Write covers to card**. All covers go into a single file, `SEVD\COVERS.BIN`; the old file is kept in the
   reports folder.
2. Put the card in the Super EverDrive and browse your games.

On the same page:
- The table shows each folder with its games and items, and warns when it goes over 200 items.
- **Organize games…** splits the games of a folder into subfolders by letter (`0-9`, `A`, `B`… or `A-B`, `C-D`…).
  Each game moves with its save (`.srm`), and its cover keeps working.
- **Delete covers without a game** removes from `COVERS.BIN` covers of games no longer on the card.
- **My games** can also **delete all covers** and **export the list of games without a cover**.

**5. Alphabetical order**

The Super EverDrive OS sorts the list by the **first 2 letters** of the name only, so games starting the same way
(several "Super …") were out of order. The **Keep games in alphabetical order on the card** option (ticked by
default) writes the files in an order calculated so the console shows a **fully alphabetical list**, folders first,
with no need for FatSorter.
- Files only move inside the card: nothing is deleted or copied.
- Works on **FAT32** (or FAT16) cards, the format the EverDrive uses.
- If the card is removed halfway, the program warns next time and puts the files back.

Covers and choices are kept on the PC, in `%LOCALAPPDATA%\SNES-Cover-Tools`.

### Buttons in the file browser

| Button | Action |
|---|---|
| **B** | Open folder |
| **← →** | Previous / next page (jumps to the top of the page) |
| **A** | Back |
| **X / Y** | Scroll a long name in the list |
| **Start** | Select file / folder |

### Limitations

- **Up to 4,000 covers** per card (**3,851** if any cover is vertical).
- **Up to 200 items per folder** (limit of the cartridge's original OS).
- **No accented letters:** the console font has none; they are shown as spaces.
- **List order:** the original OS sorts by the **first 2 letters** only. SNES Cover Tools writes the files in an
  order that makes the list come out fully alphabetical (see above).
- The list shows **13 characters** of the name; the bar shows up to **60 characters**.
- The cover is found by the **ROM file name**. If you rename a ROM, write the covers again.
  ROMs with the same name in different folders share the same cover.
- Made and tested for the **Super EverDrive clone with OS v12**. Other versions/models were not tested.

### Safety

- The firmware is installed with the console's **original "update os"** and only writes the main OS area.
  The **reserve OS** (recovery system) is **never changed**.
- **If something goes wrong:** turn on the console **holding X + A** to enter the *reserve OS* and reinstall
  the original firmware (`os-v12.smc`) through **toolbox → update os**.
- Keep a copy of your cartridge's original firmware.

### Credits

- Custom firmware and tool: **Tavinho Games** —
  [Instagram](https://www.instagram.com/tavinho.games) ·
  [GitHub](https://github.com/Guga-Tavinho) ·
  [YouTube](https://www.youtube.com/@tavinho-games)
- Original Super EverDrive OS: **Krikzz** (I. Golubovskiy).

---

