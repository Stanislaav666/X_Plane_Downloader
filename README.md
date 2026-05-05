# X-Plane Downloader Plugin for QGIS

Download and convert X-Plane airport data directly into QGIS-compatible formats (Shapefiles, GeoJSON, etc.).

## Features

- 🛫 Download airport data from X-Plane Gateway using ICAO codes
- 🗺️ Convert X-Plane airport data to GIS formats
- 📦 Export multiple feature types:
  - Runways
  - Boundaries
  - Taxiways/Pavements
  - Linear features (paint markings, lighting)
  - Signs
  - Windsocks
  - Startup locations
- 🎨 Automatically add layers to QGIS with proper organization
- 🔧 Built-in dependency installer

## Installation

### Method 1: QGIS Plugin Manager (Recommended)

1. Open QGIS
2. Go to **Plugins** → **Manage and Install Plugins**
3. Search for "X-Plane Downloader"
4. Click **Install Plugin**
5. When prompted, allow the plugin to install required Python packages
6. **Restart QGIS** after installation

### Method 2: Manual Installation

1. Download the plugin ZIP file
2. Extract to your QGIS plugins directory:
   - **Windows**: `C:\Users\<YourUsername>\AppData\Roaming\QGIS\QGIS3\profiles\default\python\plugins\`
   - **macOS**: `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/`
   - **Linux**: `~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/`
3. Restart QGIS
4. Enable the plugin in **Plugins** → **Manage and Install Plugins**

## Dependencies

The plugin requires the following Python packages:

- `numpy` (>=1.20.0, <2.3)
- `bezier`
- `rich`
- `fiona`
- `xplane_airports` (requires Git)

### Automatic Installation

On first use, the plugin will automatically detect missing dependencies and offer to install them. You have two options:

**Option 1: Auto Install (Recommended)**
- Click "Auto Install" when prompted
- Wait for installation to complete
- Restart QGIS

**Option 2: Manual Install**
- Click "Manual Install" to generate an installation script
- Close QGIS
- Run the generated `install_dependencies.bat` (Windows) script
- Restart QGIS

### Manual Dependency Installation

If automatic installation fails, you can install dependencies manually:

#### Windows

```cmd
# Open Command Prompt as Administrator
cd "C:\Program Files\QGIS 3.44.0\bin"

# For xplane_airports, Git must be installed first
# Download Git from: https://git-scm.com/

# Add Git to PATH
set "PATH=C:\Program Files\Git\cmd;%PATH%"

# Install all dependencies
python-qgis.bat -m pip install numpy>=1.20.0,<2.3 bezier rich fiona
python-qgis.bat -m pip install git+https://github.com/X-Plane/xplane_airports.git
```

#### macOS/Linux

```bash
# Navigate to QGIS Python directory
cd /Applications/QGIS.app/Contents/MacOS/bin  # macOS
# or
cd /usr/bin  # Linux

# Install dependencies
python3 -m pip install numpy>=1.20.0 bezier rich fiona
python3 -m pip install git+https://github.com/X-Plane/xplane_airports.git
```

## Usage

1. Click the **X-Plane Downloader** toolbar button or go to **Plugins** → **X-Plane Downloader**
2. Enter an ICAO airport code (e.g., "EHAM", "KJFK", "EDDF")
3. Select which features to download:
   - ✅ Runways
   - ✅ Boundaries
   - ✅ Paint Markings
   - ✅ Lighting
   - ✅ Signs
   - ✅ Windsocks
   - ✅ Startup Locations
4. Choose output directory
5. Optionally enable "Add to QGIS" to automatically load layers
6. Click **OK** to download and convert

## Troubleshooting

### "No module named 'xplane_airports'"

**Cause**: Git is not installed or not in PATH

**Solution**:
1. Install Git from [https://git-scm.com/](https://git-scm.com/)
2. Restart QGIS
3. Reload the plugin
4. Choose "Auto Install" or run the manual installation script

### "Failed to download airport data"

**Cause**: Invalid ICAO code or airport not in X-Plane Gateway

**Solution**:
- Verify the ICAO code is correct (4 letters)
- Check [X-Plane Gateway](https://gateway.x-plane.com/) to see if the airport exists
- Some small airports may not be available

### Dependencies installation fails

**Solution**:
1. Close QGIS completely
2. Open Command Prompt/Terminal as Administrator
3. Run the manual installation commands (see above)
4. Restart QGIS

### Plugin doesn't appear after installation

**Solution**:
1. Check if the plugin is enabled: **Plugins** → **Manage and Install Plugins** → **Installed**
2. Look for any error messages in: **Plugins** → **Python Console** → Check log
3. Try reinstalling the plugin
4. Make sure QGIS is updated to the latest version

## Requirements

- QGIS 3.0 or higher
- Internet connection (for downloading airport data)
- Git (for installing xplane_airports dependency)

## Credits

- Built on [xplane_airports](https://github.com/X-Plane/xplane_airports) by X-Plane
- Uses [xplane_apt_convert](https://github.com/catsr/xplane_apt_convert) for data conversion

## License

[Your License Here]

## Support

For issues, questions, or feature requests:
- GitHub Issues: [Your Repository URL]
- Email: [Your Email]

## Changelog

### Version 1.0
- Initial release
- Basic airport data download and conversion
- Automatic dependency installation
- Support for multiple export formats
