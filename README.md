# Platinen-BOM

[Deutsch](README.de.md)

Turns a KiCad board into one HTML page that guides you through picking, placing and testing its parts by hand. The page works offline, needs nothing but a browser and can be used entirely from the keyboard. It speaks English and German.

![Assemble: list on the left, zoom in the middle, map and part on the right](images/assemble.jpg)

## What it does

**Parts list:** all parts by kind and value, to tick off while picking. Optionally with storage place and stock from your InvenTree server.

![Parts list](images/parts-list.jpg)

**Assemble:** part by part, equal values in a row. The map shows where on the board you are, the colors show the functional block. (Picture at the top) If you set the vias yourself, for example on a home-milled board, switch them on with <kbd>V</kbd>: they are listed before the parts, stand out on the map and can be ticked off one by one.

**Nets:** highlight nets, keep several visible and give them colors. The top side is green, the bottom side blue.

![Nets on both sides](images/nets.jpg)

**Test:** a guided continuity test. Put the probes on A and B, press "Beeps" or "No beep", and it moves on to the next pair.

![Continuity test with the points A and B](images/test.jpg)

There are three views: **Workbench**, **Focus** and **Both sides**. Your progress is kept in the browser. **Save progress** writes it to a file, **Load progress** brings it back, also on another computer.

## Install

In KiCad, open the **Plugin and Content Manager**, choose **Manage…** and add this repository:

```
https://raw.githubusercontent.com/id3vi5er/platinen-bom/main/repository/repository.json
```

Select it, install **Platinen-BOM** and apply the changes. You can also download the zip from the [releases](https://github.com/id3vi5er/platinen-bom/releases) and use **Install from File…**.

Made for KiCad 8 to 10, tested with KiCad 10 on Windows. No other plugin is needed.

## Use

Save the board and click <img src="platinen_bom/icon.png" height="20" alt="the Platinen-BOM icon"> in the PCB editor. The browser opens with the page. It is stored as `bom/assembly.html` next to the board, which itself is never changed. After changing the board, click again.

**Without KiCad:** with Python 3.8 or newer, no packages needed:

```
python -m platinen_bom path/to/board.kicad_pcb --open
```

On Windows you can also drag the board onto `Drop board here.bat`.

## Keys

| Key | Action |
|---|---|
| <kbd>P</kbd> <kbd>A</kbd> <kbd>N</kbd> <kbd>T</kbd> | parts list, assemble, nets, test |
| <kbd>←</kbd> <kbd>→</kbd> | previous, next |
| <kbd>↑</kbd> <kbd>↓</kbd> | other kind of part, other net or other row |
| <kbd>Space</kbd> | done, show net or "beeps" |
| <kbd>X</kbd> | no beep |
| <kbd>F</kbd> | flip the board |
| <kbd>+</kbd> <kbd>−</kbd> | zoom |
| <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> | view |
| <kbd>C</kbd> | colors |
| <kbd>V</kbd> | vias on / off while assembling |
| <kbd>H</kbd> | hide all nets |
| <kbd>Esc</kbd> | deselect net |
| <kbd>D</kbd> | light / dark |
| <kbd>L</kbd> | English / German |
| <kbd>Ctrl</kbd>+<kbd>S</kbd> <kbd>Ctrl</kbd>+<kbd>O</kbd> | save progress to a file, load it |

## Settings

In the PCB editor: **Tools → External Plugins → Platinen-BOM settings**. They are stored in `~/.config/platinen-bom/config.json`.

### Storage places from InvenTree

Off by default. Tick the box, enter the server address and an API token and test the connection. A user with read access is enough, the plugin never writes to InvenTree. The token stays in the settings file and is never put into a page; storage places and part names are, so think of that before passing a page on.

Parts are matched in this order:

1. The BOM of an InvenTree assembly, if you enter its IPN for the board.
2. A footprint field named `IPN`, `InvenTree`, `MPN` or `Part Number`.
3. Value and package. Such guesses are marked in the list.

The places are as of the moment the page was made. Two settings exist only in the file: `token_file` reads the token from another file, `location_prefix` hides the leading part of location paths.

## Good to know

- **Blocks** come from the schematic: a bold text is a title, and parts belong to the title above and to the left of them. On sub-sheets without titles the sheet name is used. Without either, colors show the kind of part.
- Parts marked **do not populate** or **exclude from BOM** are left out.
- Fill the copper areas (<kbd>B</kbd>) before saving, otherwise they are missing on the page.
- Boards saved by KiCad 5 or older have to be opened and saved with a current KiCad first.
- Not shown: images, tables, dimensions and barcodes on the silkscreen.

## Development

```
python -m unittest discover tests     # tests
python tools/install_dev.py           # copy this checkout into KiCad
python tools/build_package.py         # build the package, see PUBLISHING.md
```

The look of the page is all in `platinen_bom/page.html`, including the translations.

The idea of a clickable BOM comes from [Interactive HTML BOM](https://github.com/openscopeproject/InteractiveHtmlBom). Platinen-BOM shares no code with it.

[MIT license](LICENSE)
