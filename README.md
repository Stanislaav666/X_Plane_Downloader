# X-Plane Downloader — QGIS Plugin

A QGIS plugin that downloads airport scenery data from the [X-Plane Gateway](https://gateway.x-plane.com/) and converts it into standard GIS layers you can explore, style, and analyse inside QGIS.

![QGIS 3.0+](https://img.shields.io/badge/QGIS-3.0%2B-green)
![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)
![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue)

## What it does

Enter any ICAO airport code (e.g. `EHAM`, `KJFK`, `EDDF`) and the plugin will:

1. **Download** the recommended scenery pack from the X-Plane Gateway API
2. **Parse** the apt.dat format — runways, taxiways, boundaries, bezier curves, signs, and more
3. **Export** each feature type to a GIS format of your choice (Shapefile, GeoJSON, GeoPackage, …)
4. **Load** the layers into QGIS, organised in a layer group named after the airport
5. **Render airport signs** as PNG images and show them as map tips when you hover over sign features

### Supported feature types

| Feature | Geometry | Description |
|---|---|---|
| Runways | LineString | Runway centrelines with surface type, width, markings, lighting |
| Boundaries | Polygon | Airport boundary polygons |
| Pavements | Polygon | Taxiway and apron surfaces |
| Linear features | LineString | Painted markings and edge lighting with line type classification |
| Signs | Point | Taxi signs — with rendered sign images on hover |
| Windsocks | Point | Windsock locations |
| Startup locations | Point | Gate and parking positions |

### Sign rendering

The plugin parses X-Plane's sign markup (e.g. `{@Y}A{@@}{@R}07L-25R`) and renders each sign as a pixel-accurate PNG showing the actual colour scheme and layout — yellow direction signs, red mandatory hold signs, black location signs, and so on. Hovering over a sign feature in QGIS displays the rendered image as a map tip.

## Installation

### From GitHub (recommended)

1. Download the [latest release](https://github.com/Stanislaav666/x_plane_downloader/releases) ZIP or clone this repository
2. Copy the `x_plane_downloader` folder to your QGIS plugins directory:
   - **Windows:** `%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\`
   - **macOS:** `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/`
   - **Linux:** `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/`
3. Restart QGIS and enable the plugin in **Plugins → Manage and Install Plugins → Installed**

### Dependencies

On first launch the plugin checks for missing Python packages and offers to install them automatically:

- `numpy` (≥1.20, <2.3)
- `bezier`
- `rich`
- `fiona`
- `Pillow`
- [`xplane_airports`](https://github.com/X-Plane/xplane_airports) (requires [Git](https://git-scm.com/) to be installed)

If auto-install doesn't work, see [INSTALL.md](INSTALL.md) for manual installation steps.

## Usage

1. Click the **X-Plane Downloader** toolbar button (or **Plugins → X-Plane Downloader**)
2. Enter an ICAO code — e.g. `EHAM`
3. Tick the features you want to export
4. Click **OK**
5. Layers are added to a new `EHAM` group in the layer panel
6. Enable **Map Tips** (View → Map Tips) and hover over a sign to see the rendered sign image

## Export formats

| Format | Extension | Multi-layer |
|---|---|---|
| ESRI Shapefile | `.shp` | No |
| GeoJSON | `.geojson` | No |
| GeoJSON Seq | `.geojsonl` | No |
| GeoPackage | `.gpkg` | Yes |
| FlatGeobuf | `.fgb` | No |
| GML | `.gml` | No |
| SQLite | `.sqlite` | Yes |

## How it works

The heavy lifting is done by three modules:

- **`apt_converter.py`** — parses the X-Plane `apt.dat` format into typed Python dataclasses (`Runway`, `Sign`, `LinearFeature`, …) and exports them via Fiona. Handles bezier curve interpolation for taxiway geometry.
- **`sign_renderer.py`** — renders X-Plane sign markup to PNG images using Pillow, reproducing the FAA/ICAO colour coding (yellow, red, black, white backgrounds with arrows and separators).
- **`sign_xml_generator.py`** — generates Presagis Creator-compatible XML for each sign (useful for 3D sign generation workflows).

## Requirements

- QGIS 3.0+
- Python 3.9+
- Internet connection (to reach the X-Plane Gateway API)
- Git (for installing the `xplane_airports` dependency)

## Credits

- Airport data provided by the [X-Plane Gateway](https://gateway.x-plane.com/)
- [`xplane_airports`](https://github.com/X-Plane/xplane_airports) library by Laminar Research / X-Plane
- Inspired by [`xplane_apt_convert`](https://github.com/catsr/xplane_apt_convert)

## License

This project is licensed under the GNU General Public License v3.0 — see [LICENSE](LICENSE) for details.
