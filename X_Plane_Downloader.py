"""QGIS Plugin Implementation."""
import os
import logging
from PyQt5.QtWidgets import QAction, QMessageBox
from PyQt5.QtGui import QIcon
from qgis.core import QgsProject, QgsVectorLayer
from .X_Plane_Downloader_dialog import XPlaneDownloaderDialog
from xplane_airports import AptDat
from xplane_airports.gateway import scenery_pack
from .apt_converter import ParsedAirport
from .sign_renderer import generate_sign_images

class XPlaneDownloaderPlugin:
    """QGIS Plugin Implementation."""

    def __init__(self, iface):
        """Constructor.
        
        :param iface: An interface instance that will be passed to this class
            which provides the hook by which you can manipulate the QGIS
            application at run time.
        :type iface: QgsInterface
        """
        # Initialize basic plugin properties first
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.actions = []
        self.menu = 'X-Plane Downloader'
        self.dlg = None
        self.is_processing = False
        
        # Set up logging
        self._setup_logging()

    def _setup_logging(self):
        """Set up logging configuration."""
        try:
            log_dir = os.path.join(os.path.expanduser("~"), "XPlaneDownloader", "logs")
            os.makedirs(log_dir, exist_ok=True)
            
            log_file = os.path.join(log_dir, "xplane_downloader.log")
            
            self.logger = logging.getLogger("XPlaneDownloader")
            self.logger.setLevel(logging.DEBUG)
            
            # Only add handlers if they don't exist
            if not self.logger.handlers:
                # File handler
                fh = logging.FileHandler(log_file)
                fh.setLevel(logging.DEBUG)
                
                # Console handler
                ch = logging.StreamHandler()
                ch.setLevel(logging.INFO)
                
                # Formatter
                formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
                fh.setFormatter(formatter)
                ch.setFormatter(formatter)
                
                self.logger.addHandler(fh)
                self.logger.addHandler(ch)
            
            self.logger.info("Plugin initialized")
        
        except Exception as e:
            # Fallback logging in case something goes wrong during setup
            print(f"Error setting up logging: {str(e)}")
            raise

    def get_selected_features(self):
        """Get list of selected features from UI checkboxes."""
        if not self.dlg:
            return []
            
        feature_mapping = {
            self.dlg.runwaysCheckBox: "runways",
            self.dlg.boundariesCheckBox: "boundary",
            self.dlg.windsocksCheckBox: "windsocks",
            self.dlg.signsCheckBox: "signs",
            self.dlg.startupLocationsCheckBox: "startup_locations",
            self.dlg.paintMarkingsCheckBox: "linear_features",
            self.dlg.lightingCheckBox: "linear_features",
        }
        
        selected_features = []
        for checkbox, feature in feature_mapping.items():
            if checkbox.isChecked() and feature not in selected_features:
                selected_features.append(feature)
                
        return selected_features

    def validate_icao(self, icao: str) -> bool:
        """Validate ICAO code format."""
        if not icao:
            return False
        
        # ICAO codes are typically 4 letters
        if len(icao) != 4:
            return False
            
        # ICAO codes should be letters only
        if not icao.isalpha():
            return False
            
        return True

    def initGui(self):
        """Create the menu entries and toolbar icons inside QGIS."""
        try:
            # Create icon path
            icon_path = os.path.join(self.plugin_dir, 'icon.png')

            # Create action with icon
            if os.path.exists(icon_path):
                self.action = QAction(
                    QIcon(icon_path),
                    'X-Plane Downloader',
                    self.iface.mainWindow()
                )
            else:
                # Fallback without icon if file doesn't exist
                self.action = QAction(
                    'X-Plane Downloader',
                    self.iface.mainWindow()
                )
                self.logger.warning(f"Icon file not found at: {icon_path}")

            # Connect action to run method
            self.action.triggered.connect(self.run)
            self.action.setEnabled(True)

            # Add to toolbar and menu
            self.iface.addToolBarIcon(self.action)
            self.iface.addPluginToMenu(self.menu, self.action)
            self.actions.append(self.action)

            self.logger.debug("Plugin GUI initialized successfully")

        except Exception as e:
            self.logger.error(f"Error initializing GUI: {str(e)}", exc_info=True)
            raise

    def unload(self):
        """Removes the plugin menu item and icon."""
        try:
            for action in self.actions:
                self.iface.removePluginMenu(self.menu, action)
                self.iface.removeToolBarIcon(action)
                
            # Clean up logging handlers
            if hasattr(self, 'logger'):
                for handler in self.logger.handlers[:]:
                    handler.close()
                    self.logger.removeHandler(handler)
                    
        except Exception as e:
            if hasattr(self, 'logger'):
                self.logger.error(f"Error unloading plugin: {str(e)}", exc_info=True)
            else:
                print(f"Error unloading plugin: {str(e)}")

    def run(self):
        """Run method that loads and starts the plugin."""
        try:
            if not self.dlg:
                self.dlg = XPlaneDownloaderDialog()

                # Connect signals
                self.dlg.selectAllCheckBox.stateChanged.connect(self.handle_select_all)

                # Connect OK button to download handler
                self.dlg.accepted_handler = self.handle_download

                # Hide split type checkboxes (not supported by xplane_apt_convert)
                if hasattr(self.dlg, 'splitPaintTypesCheckBox'):
                    self.dlg.splitPaintTypesCheckBox.setVisible(False)
                if hasattr(self.dlg, 'splitLightingTypesCheckBox'):
                    self.dlg.splitLightingTypesCheckBox.setVisible(False)

            # Reset UI state
            self.dlg.progressBar.setValue(0)
            self.dlg.statusLabel.clear()
            self.is_processing = False
            self.dlg.button_box.setEnabled(True)
            
            self.dlg.show()
            
        except Exception as e:
            self.logger.error(f"Error running plugin: {str(e)}", exc_info=True)
            QMessageBox.critical(
                self.iface.mainWindow(),
                "Error",
                f"Failed to start plugin: {str(e)}"
            )

    def update_progress(self, value: int, status: str = None):
        """Update the progress bar and status label."""
        if self.dlg:
            self.dlg.progressBar.setValue(value)
            if status:
                self.dlg.statusLabel.setText(status)
                self.logger.info(status)

    def handle_download(self):
        """Handle the download process."""
        if self.is_processing:
            return

        try:
            # Get and validate ICAO code
            icao = self.dlg.icaoLineEdit.text().strip().upper()
            if not self.validate_icao(icao):
                QMessageBox.warning(self.dlg, "Error", "Please enter a valid ICAO code (4 letters).")
                return

            # Get selected features
            selected_features = self.get_selected_features()
            if not selected_features:
                QMessageBox.warning(self.dlg, "Error", "Please select at least one feature to download.")
                return

            # Update UI state
            self.is_processing = True
            self.dlg.button_box.setEnabled(False)
            self.update_progress(10, f"Starting download for {icao}")

            try:
                # Get recommended scenery pack
                recommended_pack = scenery_pack(icao, retries_on_error=1)
                if not recommended_pack or not recommended_pack.apt:
                    raise ValueError(f"No scenery data available for {icao}")
                
                self.update_progress(30, "Retrieved airport data")

                # Get the airport data
                airport = recommended_pack.apt
                
                # Create output directory
                output_dir = self.dlg.get_output_directory()
                os.makedirs(output_dir, exist_ok=True)
                
                self.update_progress(50, "Converting data")

                # Convert using ParsedAirport
                parsed_airport = ParsedAirport(airport)

                self.update_progress(70, "Exporting to shapefiles")

                # Export to shapefiles with selected features only
                output_base = os.path.join(output_dir, icao)
                parsed_airport.export(
                    output_base,
                    driver="ESRI Shapefile",
                    crs="EPSG:4326",
                    features=selected_features
                )

                # Track which features were actually exported
                exported_features = []
                missing_features = []
                for feature_type in selected_features:
                    layer_path = f"{output_base}.{feature_type}.shp"
                    if os.path.exists(layer_path):
                        exported_features.append(feature_type)
                    else:
                        missing_features.append(feature_type)

                self.update_progress(90, "Adding layers to QGIS")

                # Add to QGIS if requested
                added_layers = 0
                if self.dlg.addToQgisCheckBox.isChecked() and exported_features:
                    root = QgsProject.instance().layerTreeRoot()
                    airport_group = root.findGroup(icao)
                    if not airport_group:
                        airport_group = root.addGroup(icao)

                    # Remove existing layers in the group to avoid duplicates
                    for child in airport_group.children():
                        airport_group.removeChildNode(child)

                    signs_layer = None

                    for feature_type in exported_features:
                        layer_path = f"{output_base}.{feature_type}.shp"
                        layer_name = f"{icao}_{feature_type}"

                        for existing in QgsProject.instance().mapLayersByName(layer_name):
                            QgsProject.instance().removeMapLayer(existing.id())

                        layer = QgsVectorLayer(layer_path, layer_name, "ogr")
                        if layer and layer.isValid():
                            QgsProject.instance().addMapLayer(layer, False)
                            airport_group.addLayer(layer)
                            added_layers += 1

                            if feature_type == "signs":
                                signs_layer = layer

                    if signs_layer and "signs" in exported_features:
                        self.update_progress(95, "Generating sign images")
                        signs_shp = f"{output_base}.signs.shp"
                        signs_img_dir = os.path.join(output_dir, f"{icao}_signs")
                        try:
                            generated = generate_sign_images(signs_shp, signs_img_dir)
                            if generated:
                                self._setup_sign_map_tips(signs_layer, signs_img_dir)
                                self.logger.info(f"Generated {len(generated)} sign images")
                        except Exception as e:
                            self.logger.warning(f"Sign image generation failed: {e}")

                self.update_progress(100, "Processing complete")

                # Build success message with details
                message = f"Successfully processed {icao} airport data.\n\n"
                message += f"Exported features ({len(exported_features)}):\n"
                message += "\n".join([f"  ✓ {f}" for f in exported_features])

                if missing_features:
                    message += f"\n\nFeatures not available for this airport ({len(missing_features)}):\n"
                    message += "\n".join([f"  - {f}" for f in missing_features])

                if self.dlg.addToQgisCheckBox.isChecked():
                    message += f"\n\n{added_layers} layer(s) added to QGIS."

                QMessageBox.information(
                    self.dlg,
                    "Success",
                    message
                )
                
            except Exception as e:
                self.logger.error(f"Error processing {icao}: {str(e)}")
                QMessageBox.warning(self.dlg, "Error", f"Failed to process {icao}: {str(e)}")

        except Exception as e:
            self.logger.error(f"Error in handle_download: {str(e)}", exc_info=True)
            QMessageBox.critical(self.dlg, "Error", f"An error occurred: {str(e)}")
            
        finally:
            # Reset UI state
            self.is_processing = False
            self.dlg.button_box.setEnabled(True)

    def _setup_sign_map_tips(self, layer, signs_img_dir):
        """Configure map tips on the signs layer to show rendered sign images on hover."""
        img_dir_uri = signs_img_dir.replace("\\", "/")
        tip_template = (
            '<img src="file:///' + img_dir_uri
            + "/png/sign_[% lpad($id, 4, '0') %].png\" />"
        )
        layer.setMapTipTemplate(tip_template)
        self.iface.actionMapTips().setChecked(True)

    def handle_select_all(self, state):
        """Handle the select all checkbox state change."""
        if not self.dlg:
            return
            
        checkboxes = [
            self.dlg.runwaysCheckBox,
            self.dlg.boundariesCheckBox,
            self.dlg.paintMarkingsCheckBox,
            self.dlg.lightingCheckBox,
            self.dlg.signsCheckBox,
            self.dlg.windsocksCheckBox,
            self.dlg.startupLocationsCheckBox,
            self.dlg.otherObjectsCheckBox
        ]
        for checkbox in checkboxes:
            checkbox.setChecked(state)
