# Installation Guide for X-Plane Downloader Plugin

## Quick Start (Recommended for Most Users)

1. **Install the plugin in QGIS**:
   - Open QGIS
   - Go to **Plugins** → **Manage and Install Plugins**
   - Search for "X-Plane Downloader"
   - Click **Install Plugin**

2. **Install dependencies**:
   - The plugin will automatically prompt you to install required Python packages
   - Click **"Auto Install"** (recommended)
   - **Important**: You will need Git installed (see below)
   - Wait for installation to complete (may take 2-5 minutes)

3. **Restart QGIS**:
   - Close and reopen QGIS
   - The plugin is now ready to use!

---

## Prerequisites

### Git Installation (Required for xplane_airports package)

**Windows:**
1. Download Git from: https://git-scm.com/download/win
2. Run the installer
3. Use default options
4. **Restart your computer** after installation

**macOS:**
```bash
# Using Homebrew
brew install git

# Or download from: https://git-scm.com/download/mac
```

**Linux:**
```bash
# Ubuntu/Debian
sudo apt-get install git

# Fedora
sudo dnf install git

# Arch
sudo pacman -S git
```

---

## Installation Methods

### Method 1: Auto Install (Easiest)

1. Install plugin via QGIS Plugin Manager
2. When prompted, click **"Auto Install"**
3. Wait for dependencies to install
4. Restart QGIS when complete

**If auto install fails:**
- Make sure Git is installed (see above)
- Check your internet connection
- Try Method 2 (Manual Install)

### Method 2: Manual Install with Script

1. Install plugin via QGIS Plugin Manager
2. When prompted, click **"Manual Install"**
3. The plugin will create `install_dependencies.bat` (Windows) or `install_dependencies.sh` (macOS/Linux)
4. **Close QGIS completely**
5. Run the installation script:
   - **Windows**: Double-click `install_dependencies.bat`
   - **macOS/Linux**: Open Terminal, navigate to plugin folder, run `./install_dependencies.sh`
6. Wait for installation to complete
7. Restart QGIS

### Method 3: Command Line Install

For advanced users who prefer command line:

**Windows:**
```cmd
cd "C:\Program Files\QGIS 3.44.0\bin"
set "PATH=C:\Program Files\Git\cmd;%PATH%"
python-qgis.bat -m pip install numpy>=1.20.0,<2.3 bezier rich fiona
python-qgis.bat -m pip install git+https://github.com/X-Plane/xplane_airports.git
```

**macOS:**
```bash
cd /Applications/QGIS.app/Contents/MacOS/bin
python3 -m pip install numpy>=1.20.0 bezier rich fiona
python3 -m pip install git+https://github.com/X-Plane/xplane_airports.git
```

**Linux:**
```bash
python3 -m pip install numpy>=1.20.0 bezier rich fiona
python3 -m pip install git+https://github.com/X-Plane/xplane_airports.git
```

---

## Troubleshooting

### Problem: "No module named 'xplane_airports'"

**Solution:**
- Git is not installed or not in PATH
- Install Git (see Prerequisites section above)
- **Restart your computer** after installing Git
- Retry plugin installation

### Problem: "Command 'git' not found"

**Solution:**
- Git is not in your system PATH
- **Windows**: Reinstall Git and select "Git from the command line and also from 3rd-party software"
- **macOS/Linux**: Add Git to PATH or use full path to git executable

### Problem: "Failed to install numpy"

**Solution:**
- QGIS Python environment issue
- Try installing with compatible numpy version:
  ```cmd
  python-qgis.bat -m pip install "numpy>=1.20.0,<2.3"
  ```

### Problem: "Permission denied" errors

**Solution:**
- Run Command Prompt/Terminal as Administrator
- Or use `--user` flag:
  ```cmd
  python-qgis.bat -m pip install --user [package-name]
  ```

### Problem: Plugin doesn't appear after installation

**Solution:**
1. Check **Plugins** → **Manage and Install Plugins** → **Installed** tab
2. Make sure "X-Plane Downloader" is checked/enabled
3. Look for errors in Python Console: **Plugins** → **Python Console**
4. Try reinstalling the plugin
5. Make sure you're using QGIS 3.0 or higher

---

## Verification

To verify everything is installed correctly:

1. Open QGIS Python Console: **Plugins** → **Python Console**
2. Type and run:
```python
import numpy, bezier, rich, fiona, xplane_airports
print("All dependencies OK!")
```

If you see "All dependencies OK!", the installation was successful!

---

## Getting Help

If you continue to have issues:

1. Check the [README.md](README.md) for detailed documentation
2. Look at the troubleshooting section above
3. Check QGIS logs: **View** → **Panels** → **Log Messages**
4. Report issues on GitHub: [Your Repository URL]

---

## Next Steps

Once installed, see [README.md](README.md) for usage instructions!
