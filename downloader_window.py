# /// downloader_window.py
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QDateEdit, QMessageBox)
from PyQt6.QtCore import QDate

class DownloaderWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Herramienta de Descarga de Boletines Oficiales")
        self.setMinimumSize(400, 200)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("Seleccione el rango de fechas para la descarga:"))

        # Controles de fecha
        date_layout = QHBoxLayout()
        self.date_from_edit = QDateEdit(self)
        self.date_from_edit.setCalendarPopup(True)
        self.date_from_edit.setDate(QDate.currentDate().addDays(-7))
        
        self.date_to_edit = QDateEdit(self)
        self.date_to_edit.setCalendarPopup(True)
        self.date_to_edit.setDate(QDate.currentDate())
        
        date_layout.addWidget(QLabel("Desde:"))
        date_layout.addWidget(self.date_from_edit)
        date_layout.addWidget(QLabel("Hasta:"))
        date_layout.addWidget(self.date_to_edit)
        layout.addLayout(date_layout)

        # Botón de descarga
        self.download_button = QPushButton("Iniciar Descarga")
        self.download_button.clicked.connect(self.start_download)
        layout.addWidget(self.download_button)

    def start_download(self):
        fecha_desde = self.date_from_edit.date().toString("dd/MM/yyyy")
        fecha_hasta = self.date_to_edit.date().toString("dd/MM/yyyy")
        
        QMessageBox.information(self, "Funcionalidad en Desarrollo",
                                f"La lógica para descargar automáticamente los boletines desde {fecha_desde} hasta {fecha_hasta} se implementará aquí.")
