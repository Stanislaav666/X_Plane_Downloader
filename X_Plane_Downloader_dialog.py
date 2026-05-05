import os
from PyQt5 import uic
from PyQt5.QtWidgets import QDialog, QDialogButtonBox

FORM_CLASS, _ = uic.loadUiType(os.path.join(os.path.dirname(__file__), 'X_Plane_Downloader_dialog_base.ui'))

class XPlaneDownloaderDialog(QDialog, FORM_CLASS):
    def __init__(self, parent=None):
        """Constructor."""
        super().__init__(parent)
        self.setupUi(self)
        
        # Disconnect default button behavior
        self.button_box.accepted.disconnect()
        self.button_box.rejected.disconnect()
        
        # Connect new behavior
        self.button_box.accepted.connect(self.handle_ok)
        self.button_box.rejected.connect(self.reject)
        
        # Set up default values
        self.icaoLineEdit.setMaxLength(4)
        self.icaoLineEdit.setPlaceholderText("EHAM")
        
        # Initialize feature checkboxes
        self.selectAllCheckBox.setChecked(False)
        self.runwaysCheckBox.setChecked(True)  # Enable runways by default
        
        # Initialize progress bar and status
        self.progressBar.setValue(0)
        self.statusLabel.clear()
        
        # Set window title
        self.setWindowTitle("X-Plane Downloader")
        
    def handle_ok(self):
        """Handle OK button click by initiating download"""
        if hasattr(self, 'accepted_handler'):
            self.accepted_handler()
            
    def get_output_directory(self):
        """Get the output directory for converted files."""
        output_dir = os.path.join(os.path.expanduser("~"), "XPlaneDownloader", "output")
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        return output_dir
