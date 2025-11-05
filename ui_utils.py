# /// ui_utils.py
from PyQt6.QtWidgets import (
    QWidget, QLabel, QTextEdit, QComboBox, QPushButton,QScrollArea,
    QDialog, QLineEdit, QMessageBox, QVBoxLayout, QHBoxLayout, QListWidget,
    QTableView, QSplitter, QGroupBox, QFileDialog, QApplication, QDialogButtonBox,
    QSpinBox, QDateEdit 
)
from PyQt6.QtCore import Qt, QAbstractTableModel, QModelIndex, QDate 
from PyQt6.QtGui import QGuiApplication 
import pandas as pd
import ast 
import sqlite3 
import json 
from database_manager import load_table_df, execute_query_df

# --- SIN CAMBIOS EN ESTAS CLASES ---
def show_detailed_error_message(parent, title, message, detailed_text=""):
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel(message))
    if detailed_text:
        details = QTextEdit(detailed_text)
        details.setReadOnly(True)
        layout.addWidget(QLabel("Detalles:"))
        layout.addWidget(details)
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
    buttons.accepted.connect(dialog.accept)
    layout.addWidget(buttons)
    dialog.exec()

class PandasModel(QAbstractTableModel):
    def __init__(self, data, parent=None):
        QAbstractTableModel.__init__(self, parent)
        self._data = data if data is not None else pd.DataFrame()
        self.checked_states = {}
    def rowCount(self, parent=QModelIndex()): return self._data.shape[0]
    def columnCount(self, parent=QModelIndex()): return self._data.shape[1] + 1
    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid(): return None
        row, col = index.row(), index.column()
        if col == 0:
            if role == Qt.ItemDataRole.CheckStateRole: return Qt.CheckState.Checked if self.checked_states.get(row, False) else Qt.CheckState.Unchecked
            return None
        if role == Qt.ItemDataRole.DisplayRole: return str(self._data.iloc[row, col - 1])
        return None
    def headerData(self, section, orientation, role):
        if role == Qt.ItemDataRole.DisplayRole:
            if orientation == Qt.Orientation.Horizontal:
                if section == 0: return "Sel."
                return str(self._data.columns[section - 1])
            return str(self._data.index[section])
        return None
    def flags(self, index):
        flags = super().flags(index)
        if index.column() == 0: flags |= Qt.ItemFlag.ItemIsUserCheckable
        return flags
    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):
        if not index.isValid(): return False
        if index.column() == 0 and role == Qt.ItemDataRole.CheckStateRole:
            self.checked_states[index.row()] = (value == Qt.CheckState.Checked)
            self.dataChanged.emit(index, index, [role])
            return True
        return False
    def update_data(self, new_data):
        self.beginResetModel()
        self._data = new_data if new_data is not None else pd.DataFrame()
        self.checked_states = {}
        self.endResetModel()
    def get_checked_row_ids(self, id_column_name='id'):
        if self._data.empty or id_column_name not in self._data.columns: return []
        return [self._data.iloc[row][id_column_name] for row, checked in self.checked_states.items() if checked]
    
class VerDatosWindow(QDialog):
    def __init__(self, conn, parent=None): 
        super().__init__(parent)
        self.conn = conn
        self.setWindowTitle("Visor y Gestor de Base de Datos")
        self.setGeometry(150, 150, 1050, 900) 
        layout = QVBoxLayout(self)
        self.table_selector_combo = QComboBox()
        self.table_selector_combo.addItems(["datos", "etiquetas", "tipos_tramite", "boletines_oficiales", "etiquetas_articulo"])
        self.table_selector_combo.currentIndexChanged.connect(self.cargar_tabla_seleccionada)
        layout.addWidget(self.table_selector_combo)
        self.tabla_datos = QTableView(self)
        self.pandas_model = PandasModel(pd.DataFrame()) 
        self.tabla_datos.setModel(self.pandas_model)
        layout.addWidget(self.tabla_datos)
        self.cargar_tabla_seleccionada()
    def cargar_tabla_seleccionada(self):
        df = load_table_df(self.conn, self.table_selector_combo.currentText())
        self.pandas_model.update_data(df)
    
class EditarRegistroDialog(QDialog):
    def __init__(self, conn, id_registro, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Editar Registro ID: {id_registro}")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Ventana de edición placeholder."))

# --- MODIFICADO ---
def create_input_section(layout, tipos_tramite_list):
    main_input_group = QGroupBox("Paso 1: Cargar y Procesar Boletín Oficial")
    main_input_layout = QVBoxLayout(main_input_group)
    
    file_input_layout = QHBoxLayout()
    cargar_bo_button = QPushButton("Cargar Archivo de Boletín Oficial (.txt)")
    file_input_layout.addWidget(cargar_bo_button)
    bo_file_path_display = QLineEdit()
    bo_file_path_display.setPlaceholderText("Ruta al archivo BO.txt...")
    bo_file_path_display.setReadOnly(True)
    file_input_layout.addWidget(bo_file_path_display)
    main_input_layout.addLayout(file_input_layout)
    
    input_splitter = QSplitter(Qt.Orientation.Horizontal)
    
    left_panel_widget = QWidget()
    left_panel_layout = QVBoxLayout(left_panel_widget)
    detection_group = QGroupBox("A. Detección Automática (Próximamente)")
    detection_layout = QVBoxLayout(detection_group)
    detectar_documentos_button = QPushButton("Detectar Documentos en BO")
    detection_layout.addWidget(detectar_documentos_button)
    lista_documentos_detectados = QListWidget()
    detection_layout.addWidget(QLabel("Documentos Detectados:"))
    detection_layout.addWidget(lista_documentos_detectados)
    left_panel_layout.addWidget(detection_group)
    manual_selection_group = QGroupBox("B. Selección Manual (Respaldo)")
    manual_selection_layout = QVBoxLayout(manual_selection_group)
    bo_content_display = QTextEdit()
    bo_content_display.setReadOnly(True)
    manual_selection_layout.addWidget(bo_content_display)
    extraer_docres_button = QPushButton("⬇️ Usar Texto Seleccionado Manualmente ⬇️")
    manual_selection_layout.addWidget(extraer_docres_button)
    left_panel_layout.addWidget(manual_selection_group)
    input_splitter.addWidget(left_panel_widget)
    
    docres_details_widget = QWidget()
    docres_details_layout = QVBoxLayout(docres_details_widget)
    docres_details_layout.addWidget(QLabel("Texto del Documento Resolutivo (DocRes) a Procesar:"))
    text_input = QTextEdit()
    docres_details_layout.addWidget(text_input)
    tramite_layout = QHBoxLayout()
    tramite_layout.addWidget(QLabel("Tipo de Trámite (Clasificación General):"))
    label_combobox = QComboBox()
    label_combobox.addItems(["Seleccione opción"] + tipos_tramite_list)
    tramite_layout.addWidget(label_combobox)
    docres_details_layout.addLayout(tramite_layout)
    input_splitter.addWidget(docres_details_widget)
    
    # --- LÍNEAS AÑADIDAS ---
    # Damos al panel izquierdo (índice 0) más peso inicial (2) que al panel derecho (índice 1, peso 1)
    # Esto soluciona tu queja de que "B. Selección Manual" es muy pequeño.
    input_splitter.setStretchFactor(0, 2)
    input_splitter.setStretchFactor(1, 1)
    
    main_input_layout.addWidget(input_splitter)
    # layout en este contexto es el QSplitter vertical del main_app
    layout.addWidget(main_input_group) 
    
    return (text_input, label_combobox, cargar_bo_button, bo_file_path_display,
            bo_content_display, extraer_docres_button, detectar_documentos_button, 
            lista_documentos_detectados)

# --- SIN CAMBIOS ---
def create_salida_tags_section(layout, labels_list):
    tags_group = QGroupBox("Paso 2: Etiquetado de Datos (Predecir con IA y Corregir)")
    tags_layout = QVBoxLayout(tags_group)
    controls_layout = QHBoxLayout()
    controls_layout.addWidget(QLabel("Etiqueta:"))
    salida_tags_combobox = QComboBox()
    salida_tags_combobox.addItems(["Seleccione etiqueta"] + labels_list)
    controls_layout.addWidget(salida_tags_combobox)
    controls_layout.addWidget(QLabel("Valor:"))
    salida_tags_value_entry = QLineEdit()
    controls_layout.addWidget(salida_tags_value_entry)
    tags_layout.addLayout(controls_layout)
    buttons_layout = QHBoxLayout()
    agregar_etiqueta_button = QPushButton("Añadir Manualmente")
    buttons_layout.addWidget(agregar_etiqueta_button)
    borrar_etiqueta_button = QPushButton("Borrar Seleccionada")
    buttons_layout.addWidget(borrar_etiqueta_button)
    borrar_todas_etiquetas_button = QPushButton("Borrar Todas")
    buttons_layout.addWidget(borrar_todas_etiquetas_button)
    tags_layout.addLayout(buttons_layout)
    salida_tags_list = QListWidget()
    tags_layout.addWidget(QLabel("Etiquetas Extraídas:"))
    tags_layout.addWidget(salida_tags_list)
    layout.addWidget(tags_group)
    return (salida_tags_combobox, salida_tags_value_entry, salida_tags_list, 
            agregar_etiqueta_button, borrar_etiqueta_button, borrar_todas_etiquetas_button)

# --- SIN CAMBIOS ---
def create_desglose_section(main_layout_container): 
    desglose_group = QGroupBox("Paso 3: Desglose de Sub-Etiquetas")
    desglose_layout = QVBoxLayout(desglose_group)
    controls_layout = QHBoxLayout()
    controls_layout.addWidget(QLabel("Sub-Etiqueta:"))
    desglose_label_entry = QLineEdit()
    desglose_label_entry.setPlaceholderText("Ej: NOMBRE_SANCIONADO")
    controls_layout.addWidget(desglose_label_entry)
    controls_layout.addWidget(QLabel("Valor:"))
    desglose_value_entry = QLineEdit()
    desglose_value_entry.setPlaceholderText("Ej: Juan Perez")
    controls_layout.addWidget(desglose_value_entry)
    desglose_layout.addLayout(controls_layout)
    buttons_layout = QHBoxLayout()
    add_desglose_button = QPushButton("Añadir Sub-Etiqueta")
    buttons_layout.addWidget(add_desglose_button)
    del_desglose_button = QPushButton("Borrar Seleccionada")
    buttons_layout.addWidget(del_desglose_button)
    del_all_desglose_button = QPushButton("Borrar Todas")
    buttons_layout.addWidget(del_all_desglose_button)
    desglose_layout.addLayout(buttons_layout)
    desglose_list = QListWidget()
    desglose_layout.addWidget(QLabel("Sub-Etiquetas Añadidas:"))
    desglose_layout.addWidget(desglose_list)
    main_layout_container.addWidget(desglose_group)
    return (desglose_group, desglose_label_entry, desglose_value_entry, desglose_list,
            add_desglose_button, del_desglose_button, del_all_desglose_button)

# --- SIN CAMBIOS ---
def create_sub_sub_etiqueta_section(main_layout_container):
    group = QGroupBox("Paso 4: Desglose de Sub-Sub-Etiquetas")
    layout = QVBoxLayout(group)

    controls_layout = QHBoxLayout()
    controls_layout.addWidget(QLabel("Sub-Sub-Etiqueta:"))
    label_entry = QLineEdit()
    label_entry.setPlaceholderText("Ej: PRIMER_NOMBRE")
    controls_layout.addWidget(label_entry)
    
    controls_layout.addWidget(QLabel("Valor:"))
    value_entry = QLineEdit()
    value_entry.setPlaceholderText("Ej: Juan")
    controls_layout.addWidget(value_entry)
    layout.addLayout(controls_layout)

    buttons_layout = QHBoxLayout()
    add_button = QPushButton("Añadir Sub-Sub-Etiqueta")
    buttons_layout.addWidget(add_button)
    del_button = QPushButton("Borrar Seleccionada")
    buttons_layout.addWidget(del_button)
    del_all_button = QPushButton("Borrar Todas")
    buttons_layout.addWidget(del_all_button)
    layout.addLayout(buttons_layout)

    list_widget = QListWidget()
    layout.addWidget(QLabel("Sub-Sub-Etiquetas Añadidas:"))
    layout.addWidget(list_widget)
    
    main_layout_container.addWidget(group)

    return (group, label_entry, value_entry, list_widget,
            add_button, del_button, del_all_button)

# --- SIN CAMBIOS ---
def create_button_layout(layout):
    actions_group = QGroupBox("Acciones del Documento")
    main_actions_layout = QHBoxLayout(actions_group)
    predecir_button = QPushButton("Predecir/Extraer con IA (NER)")
    predecir_button.setStyleSheet("background-color: #c8e6c9; font-weight: bold;")
    main_actions_layout.addWidget(predecir_button)
    guardar_docres_button = QPushButton("Guardar DocRes") 
    guardar_docres_button.setStyleSheet("background-color: #bbdefb;")
    main_actions_layout.addWidget(guardar_docres_button)
    nuevo_button = QPushButton("Limpiar Campos") 
    main_actions_layout.addWidget(nuevo_button)
    layout.addWidget(actions_group)
    return (nuevo_button, predecir_button, guardar_docres_button)


