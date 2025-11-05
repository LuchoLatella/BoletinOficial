# /// training_window.py
import os
import random
import json
import spacy
from spacy.training.example import Example
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QMessageBox, QGroupBox, QProgressBar,
                             QTextEdit)
from PyQt6.QtCore import QThread, pyqtSignal

from database_manager import load_data

class TrainingWorker(QThread):
    """
    Ejecuta el entrenamiento de Spacy en un hilo separado para no congelar la UI.
    """
    progress = pyqtSignal(int)
    log_message = pyqtSignal(str)
    finished = pyqtSignal(bool, str)

    def __init__(self, model_path, train_data, iterations=15):
        super().__init__()
        self.model_path = model_path
        self.train_data = train_data
        self.iterations = iterations

    def run(self):
        try:
            self.log_message.emit("Iniciando preparación del modelo...")
            nlp = spacy.blank("es")
            ner = nlp.add_pipe("ner")

            self.log_message.emit("Añadiendo etiquetas al pipeline...")
            for _, annotations in self.train_data:
                for ent in annotations.get("entities", []):
                    ner.add_label(ent[2])

            optimizer = nlp.begin_training()
            self.log_message.emit("¡Comenzando ciclo de entrenamiento!")

            for itn in range(self.iterations):
                random.shuffle(self.train_data)
                losses = {}
                for text, annotations in self.train_data:
                    try:
                        doc = nlp.make_doc(text)
                        example = Example.from_dict(doc, annotations)
                        nlp.update([example], drop=0.5, sgd=optimizer, losses=losses)
                    except ValueError:
                        # Ignorar errores de alineación que son comunes
                        pass
                
                progress_percent = int(((itn + 1) / self.iterations) * 100)
                self.progress.emit(progress_percent)
                self.log_message.emit(f"Iteración {itn+1}/{self.iterations} completada. Pérdidas: {losses.get('ner', 0.0):.2f}")

            if not os.path.exists(self.model_path):
                os.makedirs(self.model_path)
            nlp.to_disk(self.model_path)
            self.log_message.emit(f"\n¡Entrenamiento finalizado! Modelo guardado en: {self.model_path}")
            self.finished.emit(True, "")
        except Exception as e:
            error_message = f"Ocurrió un error crítico durante el entrenamiento: {e}"
            self.log_message.emit(error_message)
            self.finished.emit(False, error_message)


class TrainingHubWindow(QDialog):
    def __init__(self, conn, ner_model_path, parent=None):
        super().__init__(parent)
        self.conn = conn
        self.ner_model_path = ner_model_path
        self.training_worker = None

        self.setWindowTitle("Centro de Entrenamiento de IA")
        self.setMinimumSize(600, 400)

        main_layout = QVBoxLayout(self)

        # --- Grupo de Segmentación ---
        segmentation_group = QGroupBox("Entrenamiento de Segmentación de Documentos")
        seg_layout = QVBoxLayout()
        seg_layout.addWidget(QLabel("Esta sección entrenará un modelo para que detecte automáticamente dónde empieza y termina cada documento en un Boletín Oficial."))
        train_segmentation_button = QPushButton("Entrenar Modelo de Segmentación")
        train_segmentation_button.setEnabled(False) # Deshabilitado por ahora
        seg_layout.addWidget(train_segmentation_button)
        segmentation_group.setLayout(seg_layout)
        main_layout.addWidget(segmentation_group)

        # --- Grupo de Extracción (NER) ---
        ner_group = QGroupBox("Entrenamiento de Extracción de Entidades (NER)")
        ner_layout = QVBoxLayout()
        ner_layout.addWidget(QLabel("Esta sección entrena el modelo que extrae datos específicos (Nro. Expediente, Fechas, etc.) del texto de un documento."))
        self.train_ner_button = QPushButton("Entrenar Modelo de Extracción (NER)")
        self.train_ner_button.clicked.connect(self.iniciar_entrenamiento_ner)
        ner_layout.addWidget(self.train_ner_button)
        ner_group.setLayout(ner_layout)
        main_layout.addWidget(ner_group)
        
        # --- Grupo de Progreso y Logs ---
        progress_group = QGroupBox("Progreso del Entrenamiento")
        progress_layout = QVBoxLayout()
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setValue(0)
        progress_layout.addWidget(self.progress_bar)
        self.log_console = QTextEdit()
        self.log_console.setReadOnly(True)
        self.log_console.setPlaceholderText("Los registros del proceso de entrenamiento aparecerán aquí...")
        progress_layout.addWidget(self.log_console)
        progress_group.setLayout(progress_layout)
        main_layout.addWidget(progress_group)

    def iniciar_entrenamiento_ner(self):
        reply = QMessageBox.question(self, 'Confirmar Entrenamiento NER', 
                                     "Esto iniciará el proceso de entrenamiento del modelo de extracción de entidades. Puede tardar varios minutos y consumirá recursos del sistema.\n\n¿Desea continuar?")
        if reply == QMessageBox.StandardButton.No:
            return

        df = load_data(self.conn)
        df_validos = df.dropna(subset=['texto', 'salida_etiquetas_ner'])
        
        train_data = []
        for _, row in df_validos.iterrows():
            if row['salida_etiquetas_ner'] and isinstance(row['salida_etiquetas_ner'], dict):
                train_data.append((row['texto'], row['salida_etiquetas_ner']))

        if not train_data:
            QMessageBox.warning(self, "Entrenamiento Fallido", "No se encontraron datos de entrenamiento NER válidos en la base de datos.");
            return

        self.log_console.clear()
        self.progress_bar.setValue(0)
        self.train_ner_button.setEnabled(False)
        
        self.training_worker = TrainingWorker(self.ner_model_path, train_data)
        self.training_worker.progress.connect(self.progress_bar.setValue)
        self.training_worker.log_message.connect(lambda msg: self.log_console.append(msg))
        self.training_worker.finished.connect(self.on_training_finished)
        self.training_worker.start()

    def on_training_finished(self, success, error_message):
        self.train_ner_button.setEnabled(True)
        if success:
            QMessageBox.information(self, "Entrenamiento Exitoso", f"El modelo NER ha sido entrenado y guardado correctamente.")
            # Notificar a la ventana principal para que recargue el modelo
            if self.parent() and hasattr(self.parent(), 'reload_ner_model'):
                self.parent().reload_ner_model()
        else:
            QMessageBox.critical(self, "Error de Entrenamiento", f"Ocurrió un error durante el entrenamiento:\n{error_message}")

    def closeEvent(self, event):
        if self.training_worker and self.training_worker.isRunning():
            reply = QMessageBox.question(self, "Entrenamiento en Progreso",
                                         "El entrenamiento aún está en curso. ¿Está seguro de que desea cerrar? Se perderá el progreso.",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                         QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.training_worker.terminate()
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()
