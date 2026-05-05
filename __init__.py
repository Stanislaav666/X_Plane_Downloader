import os
import sys
import subprocess
import importlib
import site
from pathlib import Path
from qgis.PyQt.QtWidgets import QMessageBox, QProgressDialog, QPushButton
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtCore import QUrl

class PluginInstaller:
    """Handles all plugin dependencies and initialization."""
    
    def __init__(self):
        self.dependencies = {
            'numpy': {'pip_name': 'numpy>=1.20.0,<2.3', 'import_name': 'numpy'},
            'bezier': {'pip_name': 'bezier', 'import_name': 'bezier'},
            'rich': {'pip_name': 'rich', 'import_name': 'rich'},
            'fiona': {'pip_name': 'fiona', 'import_name': 'fiona'},
            'Pillow': {'pip_name': 'Pillow', 'import_name': 'PIL'},
            'xplane_airports': {
                'pip_name': 'git+https://github.com/X-Plane/xplane_airports.git',
                'import_name': 'xplane_airports'
            }
        }
        self.qgis_python = str(Path(sys.executable))
        self.plugin_name = "X-Plane Downloader"
        self.plugin_dir = Path(__file__).parent

    def initialize_numpy(self):
        """Properly initialize numpy arrays."""
        try:
            import numpy as np
            if hasattr(np, '_import_array'):
                np._import_array()
            return True
        except Exception as e:
            QMessageBox.critical(
                None,
                f"{self.plugin_name} - Numpy Error",
                f"Failed to initialize numpy: {str(e)}\n"
                "Try restarting QGIS or reinstalling numpy."
            )
            return False

    def check_package(self, package_name):
        """Check if a package is installed and importable."""
        try:
            importlib.import_module(package_name)
            return True
        except ImportError:
            return False

    def create_install_script(self, missing_packages):
        """Create a batch/shell script for manual installation."""
        script_path = self.plugin_dir / "install_dependencies.bat"

        script_content = f"""@echo off
REM X-Plane Downloader Plugin - Dependency Installation Script
REM This script will install all required Python packages for QGIS

echo.
echo ========================================
echo X-Plane Downloader - Dependency Installer
echo ========================================
echo.
echo This will install the following packages:
"""
        for pkg_info in missing_packages:
            script_content += f'echo   - {pkg_info["import_name"]}\n'

        script_content += f"""echo.
pause

echo.
echo Installing packages...
echo.

REM Add Git to PATH if available
set "PATH=C:\\Program Files\\Git\\cmd;%PATH%"

REM Install each package
"""

        for pkg_info in missing_packages:
            pip_name = pkg_info['pip_name']
            script_content += f'echo Installing {pkg_info["import_name"]}...\n'
            script_content += f'"{self.qgis_python}" -m pip install {pip_name}\n'
            script_content += f'if %ERRORLEVEL% NEQ 0 (\n'
            script_content += f'    echo ERROR: Failed to install {pkg_info["import_name"]}\n'
            script_content += f'    pause\n'
            script_content += f'    exit /b 1\n'
            script_content += f')\n'
            script_content += f'echo.\n\n'

        script_content += """
echo.
echo ========================================
echo Installation Complete!
echo ========================================
echo.
echo Please restart QGIS to use the plugin.
echo.
pause
"""

        try:
            with open(script_path, 'w') as f:
                f.write(script_content)
            return script_path
        except Exception as e:
            return None

    def install_package(self, pip_name, progress_dialog=None):
        """Install a single package using pip."""
        try:
            if progress_dialog:
                progress_dialog.setLabelText(f"Installing {pip_name}...")

            # Add Git to PATH for Windows
            env = os.environ.copy()
            git_paths = [
                r"C:\Program Files\Git\cmd",
                r"C:\Program Files\Git\bin",
            ]
            for git_path in git_paths:
                if os.path.exists(git_path):
                    env['PATH'] = git_path + os.pathsep + env.get('PATH', '')

            # Voeg extra pip argumenten toe voor betere error handling
            cmd = [
                self.qgis_python,
                '-m',
                'pip',
                'install',
                '--upgrade',
                '--no-cache-dir',  # Voorkom cache problemen
                pip_name
            ]

            # Gebruik een timeout voor het geval er verbindingsproblemen zijn
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                env=env
            )

            try:
                stdout, stderr = process.communicate(timeout=300)  # 5 minuten timeout
                if process.returncode != 0:
                    raise subprocess.CalledProcessError(process.returncode, cmd, stderr)
                return True
            except subprocess.TimeoutExpired:
                process.kill()
                raise TimeoutError(f"Installation of {pip_name} timed out")

        except (subprocess.CalledProcessError, TimeoutError) as e:
            return False

    def check_and_install(self):
        """Check all dependencies and install if needed."""
        missing_packages = []

        # Check which packages are missing
        for pkg_info in self.dependencies.values():
            if not self.check_package(pkg_info['import_name']):
                missing_packages.append(pkg_info)

        if missing_packages:
            # Create install script first
            script_path = self.create_install_script(missing_packages)

            # Show which packages are missing
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Warning)
            msg.setWindowTitle(f"{self.plugin_name} - Missing Dependencies")
            msg.setText("Required Python packages need to be installed:")

            details = "\n".join([f"  • {pkg['import_name']}" for pkg in missing_packages])

            msg.setInformativeText(
                f"{details}\n\n"
                "You have two options:\n\n"
                "1. AUTO INSTALL (Recommended): Click 'Yes' to automatically install\n"
                "2. MANUAL INSTALL: Click 'No' to use the installation script\n\n"
                "Note: xplane_airports requires Git to be installed.\n"
                "QGIS must be restarted after installation."
            )

            yes_button = msg.addButton("Auto Install", QMessageBox.YesRole)
            no_button = msg.addButton("Manual Install", QMessageBox.NoRole)
            cancel_button = msg.addButton("Cancel", QMessageBox.RejectRole)

            msg.setDefaultButton(yes_button)
            result = msg.exec_()
            clicked_button = msg.clickedButton()

            if clicked_button == yes_button:
                # AUTO INSTALL
                progress = QProgressDialog(
                    "Installing dependencies...",
                    "Cancel",
                    0,
                    len(missing_packages)
                )
                progress.setWindowModality(Qt.WindowModal)
                progress.setMinimumDuration(0)

                failed_packages = []

                try:
                    # Install packages
                    for i, pkg_info in enumerate(missing_packages):
                        if progress.wasCanceled():
                            QMessageBox.warning(
                                None,
                                f"{self.plugin_name} - Installation Cancelled",
                                "Plugin installation was cancelled.\n"
                                "The plugin will not be loaded."
                            )
                            return False

                        progress.setLabelText(f"Installing {pkg_info['import_name']}...")

                        # Special handling for xplane_airports (requires git)
                        if pkg_info['import_name'] == 'xplane_airports':
                            # Skip for now if git is not available
                            try:
                                result = subprocess.run(
                                    ['git', '--version'],
                                    capture_output=True,
                                    timeout=5
                                )
                                if result.returncode != 0:
                                    failed_packages.append(pkg_info['import_name'])
                                    progress.setValue(i + 1)
                                    continue
                            except (subprocess.TimeoutExpired, FileNotFoundError):
                                failed_packages.append(pkg_info['import_name'])
                                progress.setValue(i + 1)
                                continue

                        if not self.install_package(pkg_info['pip_name'], progress):
                            failed_packages.append(pkg_info['import_name'])

                        progress.setValue(i + 1)

                    progress.close()

                    # Show results
                    if failed_packages:
                        QMessageBox.warning(
                            None,
                            f"{self.plugin_name} - Partial Installation",
                            f"Some packages could not be installed:\n" +
                            "\n".join([f"- {pkg}" for pkg in failed_packages]) +
                            "\n\nPlease install these manually:\n\n" +
                            "For xplane_airports:\n" +
                            "1. Install Git from https://git-scm.com/\n" +
                            '2. Run: python-qgis.bat -m pip install git+https://github.com/X-Plane/xplane_airports.git\n\n' +
                            "Then restart QGIS and reload the plugin."
                        )
                        return False
                    else:
                        QMessageBox.information(
                            None,
                            f"{self.plugin_name} - Installation Complete",
                            "All dependencies have been installed successfully.\n\n"
                            "Please restart QGIS to complete the setup."
                        )
                        return False

                except Exception as e:
                    QMessageBox.critical(
                        None,
                        f"{self.plugin_name} - Error",
                        f"An error occurred during installation:\n{str(e)}\n\n"
                        "Please check the QGIS message log for details."
                    )
                    return False

                finally:
                    if progress:
                        progress.close()

            elif clicked_button == no_button:
                # MANUAL INSTALL
                if script_path and os.path.exists(script_path):
                    msg_manual = QMessageBox()
                    msg_manual.setIcon(QMessageBox.Information)
                    msg_manual.setWindowTitle(f"{self.plugin_name} - Manual Installation")
                    msg_manual.setText("Installation script created!")
                    msg_manual.setInformativeText(
                        f"An installation script has been created at:\n\n"
                        f"{script_path}\n\n"
                        "Instructions:\n"
                        "1. Close QGIS\n"
                        "2. Run the script (double-click install_dependencies.bat)\n"
                        "3. Wait for installation to complete\n"
                        "4. Restart QGIS\n\n"
                        "Would you like to open the plugin folder now?"
                    )
                    msg_manual.setStandardButtons(QMessageBox.Yes | QMessageBox.No)

                    if msg_manual.exec_() == QMessageBox.Yes:
                        # Open folder in file explorer
                        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.plugin_dir)))
                else:
                    QMessageBox.critical(
                        None,
                        f"{self.plugin_name} - Error",
                        "Failed to create installation script.\n\n"
                        "Please install dependencies manually using:\n"
                        f'"{self.qgis_python}" -m pip install -r requirements.txt'
                    )
                return False

            else:
                # CANCEL
                return False

        # If we get here, all packages are installed
        # Try to initialize numpy
        try:
            import numpy as np
            if hasattr(np, '_import_array'):
                try:
                    np._import_array()
                except:
                    pass  # May already be initialized
            return True
        except ImportError:
            QMessageBox.critical(
                None,
                f"{self.plugin_name} - Error",
                "Numpy is not available even though it should be installed.\n"
                "Please restart QGIS."
            )
            return False

def classFactory(iface):
    """Load XPlaneDownloaderPlugin class."""
    try:
        # First check and install dependencies
        installer = PluginInstaller()
        if not installer.check_and_install():
            return None
            
        # If dependencies are OK, import and return the plugin
        from .X_Plane_Downloader import XPlaneDownloaderPlugin
        return XPlaneDownloaderPlugin(iface)
        
    except Exception as e:
        QMessageBox.critical(
            None,
            "Plugin Loading Error",
            f"Error loading X-Plane Downloader plugin:\n{str(e)}"
        )
        return None
