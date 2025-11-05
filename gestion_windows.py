# /// gestion_windows.py
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem, 
                             QMessageBox, QGroupBox) 
import sqlite3 

class BaseGestionWindow(QDialog):
    """Clase base para ventanas de gestión de etiquetas y tipos de trámite."""
    def __init__(self, conn, parent, window_title, table_name, main_column_name, 
                 main_column_header, description_column_name=None, 
                 description_column_header=None, update_combobox_callback=None):
        super().__init__(parent)
        self.conn = conn
        self.main_app_instance = parent 
        self.setWindowTitle(window_title)
        self.setGeometry(200, 200, 700, 500)

        self.table_name = table_name
        self.main_column_name = main_column_name
        self.main_column_header = main_column_header
        self.description_column_name = description_column_name
        self.description_column_header = description_column_header
        self.update_combobox_callback = update_combobox_callback

        main_layout = QVBoxLayout()

        toolbar_group = QGroupBox("Acciones")
        toolbar_layout = QHBoxLayout()
        self.nuevo_button = QPushButton(f"Nuevo/a {main_column_header}")
        self.nuevo_button.clicked.connect(self.nuevo_item)
        toolbar_layout.addWidget(self.nuevo_button)
        self.editar_button = QPushButton("Editar Seleccionado/a")
        self.editar_button.clicked.connect(self.editar_item)
        toolbar_layout.addWidget(self.editar_button)
        self.eliminar_button = QPushButton("Eliminar Seleccionado/a")
        self.eliminar_button.clicked.connect(self.eliminar_item)
        toolbar_layout.addWidget(self.eliminar_button)
        toolbar_group.setLayout(toolbar_layout)
        main_layout.addWidget(toolbar_group)

        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel(f"Buscar {main_column_header}:"))
        self.search_entry = QLineEdit()
        self.search_entry.setPlaceholderText("Escriba para filtrar...")
        self.search_entry.textChanged.connect(self.buscar_items)
        search_layout.addWidget(self.search_entry)
        main_layout.addLayout(search_layout)

        self.tree_widget = QTreeWidget()
        headers = [main_column_header]
        if description_column_header:
            headers.append(description_column_header)
        self.tree_widget.setHeaderLabels(headers)
        self.tree_widget.setColumnCount(len(headers))
        main_layout.addWidget(self.tree_widget)
        
        self.cargar_items()
        self.tree_widget.itemDoubleClicked.connect(self.editar_item)
        
        self.setLayout(main_layout)

    def cargar_items(self):
        self.tree_widget.clear()
        cursor = self.conn.cursor()
        query = f"SELECT {self.main_column_name}"
        if self.description_column_name:
            query += f", {self.description_column_name}"
        query += f" FROM {self.table_name} ORDER BY {self.main_column_name}"
        
        try:
            cursor.execute(query)
            rows = cursor.fetchall()
            for row in rows:
                item_data = [str(col if col is not None else "") for col in row]
                item = QTreeWidgetItem(item_data)
                self.tree_widget.addTopLevelItem(item)
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Error al Cargar", f"No se pudieron cargar los items: {e}")
            return
        
        for i in range(self.tree_widget.columnCount()):
            self.tree_widget.resizeColumnToContents(i)

    def nuevo_item(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Nuevo/a {self.main_column_header}")
        dialog_layout = QVBoxLayout()
        
        dialog_layout.addWidget(QLabel(f"Nombre del/de la {self.main_column_header} (único):"))
        nombre_input = QLineEdit()
        dialog_layout.addWidget(nombre_input)
        
        descripcion_input = None
        if self.description_column_name:
            dialog_layout.addWidget(QLabel(f"{self.description_column_header}:"))
            descripcion_input = QLineEdit()
            dialog_layout.addWidget(descripcion_input)
        
        button_box = QHBoxLayout()
        guardar_button = QPushButton("Guardar")
        cancelar_button = QPushButton("Cancelar")
        button_box.addWidget(guardar_button)
        button_box.addWidget(cancelar_button)
        dialog_layout.addLayout(button_box)
        
        guardar_button.clicked.connect(lambda: self.guardar_nuevo_item(nombre_input, descripcion_input, dialog))
        cancelar_button.clicked.connect(dialog.reject)
        
        dialog.setLayout(dialog_layout)
        dialog.exec()

    def guardar_nuevo_item(self, nombre_input, descripcion_input, dialog):
        nombre = nombre_input.text().strip()
        descripcion = descripcion_input.text().strip() if descripcion_input and self.description_column_name else None

        if not nombre:
            QMessageBox.warning(self, "Entrada Inválida", f"El nombre de {self.main_column_header} no puede estar vacío.")
            return
        # Si la descripción es relevante pero se dejó vacía, se guarda como string vacío
        if self.description_column_name and descripcion is None: 
             descripcion = "" 

        try:
            cursor = self.conn.cursor()
            if self.description_column_name:
                query = f"INSERT INTO {self.table_name} ({self.main_column_name}, {self.description_column_name}) VALUES (?, ?)"
                params = (nombre, descripcion)
            else:
                query = f"INSERT INTO {self.table_name} ({self.main_column_name}) VALUES (?)"
                params = (nombre,)
            
            cursor.execute(query, params)
            self.conn.commit()
            self.cargar_items()
            if self.update_combobox_callback: 
                self.update_combobox_callback()
            dialog.accept()
        except sqlite3.IntegrityError:
            QMessageBox.critical(self, "Error de Base de Datos", f"El/La {self.main_column_header} '{nombre}' ya existe.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Ocurrió un error inesperado: {e}")

    def editar_item(self):
        seleccionado = self.tree_widget.currentItem()
        if not seleccionado:
            QMessageBox.warning(self, "Sin Selección", f"Seleccione un/a {self.main_column_header} de la lista para editar.")
            return
        
        item_actual_nombre = seleccionado.text(0)
        item_actual_descripcion = seleccionado.text(1) if self.description_column_name and self.tree_widget.columnCount() > 1 else None
        
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Editar {self.main_column_header}: {item_actual_nombre}")
        dialog_layout = QVBoxLayout()
        
        dialog_layout.addWidget(QLabel(f"Nuevo Nombre para {self.main_column_header}:"))
        nombre_input = QLineEdit(item_actual_nombre)
        dialog_layout.addWidget(nombre_input)
        
        descripcion_input = None
        if self.description_column_name:
            dialog_layout.addWidget(QLabel(f"Nueva {self.description_column_header}:"))
            descripcion_input = QLineEdit(item_actual_descripcion if item_actual_descripcion is not None else "")
            dialog_layout.addWidget(descripcion_input)
        
        button_box = QHBoxLayout()
        guardar_button = QPushButton("Guardar Cambios")
        cancelar_button = QPushButton("Cancelar")
        button_box.addWidget(guardar_button)
        button_box.addWidget(cancelar_button)
        dialog_layout.addLayout(button_box)

        guardar_button.clicked.connect(lambda: self.guardar_edicion_item(nombre_input, descripcion_input, dialog, item_actual_nombre))
        cancelar_button.clicked.connect(dialog.reject)
        
        dialog.setLayout(dialog_layout)
        dialog.exec()

    def guardar_edicion_item(self, nombre_input, descripcion_input, dialog, item_actual_nombre):
        nuevo_nombre = nombre_input.text().strip()
        nueva_descripcion = descripcion_input.text().strip() if descripcion_input and self.description_column_name else None

        if not nuevo_nombre:
            QMessageBox.warning(self, "Entrada Inválida", f"El nuevo nombre de {self.main_column_header} no puede estar vacío.")
            return
        
        item_actual_descripcion_original = self.tree_widget.currentItem().text(1) if self.description_column_name and self.tree_widget.columnCount() > 1 else None
        if nuevo_nombre == item_actual_nombre and (nueva_descripcion == item_actual_descripcion_original or (not self.description_column_name and nueva_descripcion is None)):
            dialog.accept() 
            return

        try:
            cursor = self.conn.cursor()
            if self.description_column_name:
                query = f"UPDATE {self.table_name} SET {self.main_column_name} = ?, {self.description_column_name} = ? WHERE {self.main_column_name} = ?"
                params = (nuevo_nombre, nueva_descripcion if nueva_descripcion is not None else "", item_actual_nombre)
            else:
                query = f"UPDATE {self.table_name} SET {self.main_column_name} = ? WHERE {self.main_column_name} = ?"
                params = (nuevo_nombre, item_actual_nombre)

            cursor.execute(query, params)
            self.conn.commit()
            self.cargar_items()
            if self.update_combobox_callback:
                self.update_combobox_callback()
            dialog.accept()
        except sqlite3.IntegrityError:
            QMessageBox.critical(self, "Error de Base de Datos", f"El/La {self.main_column_header} '{nuevo_nombre}' ya existe.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Ocurrió un error inesperado: {e}")

    def eliminar_item(self):
        seleccionado = self.tree_widget.currentItem()
        if not seleccionado:
            QMessageBox.warning(self, "Sin Selección", f"Seleccione un/a {self.main_column_header} de la lista para eliminar.")
            return
        
        item_nombre = seleccionado.text(0)
        confirm = QMessageBox.question(
            self, "Confirmar Eliminación",
            f"¿Está seguro de que desea eliminar el/la {self.main_column_header.lower()} '{item_nombre}'?\nEsta acción no se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            try:
                cursor = self.conn.cursor()
                cursor.execute(f"DELETE FROM {self.table_name} WHERE {self.main_column_name} = ?", (item_nombre,))
                self.conn.commit()
                self.cargar_items()
                if self.update_combobox_callback:
                    self.update_combobox_callback()
            except Exception as e:
                 QMessageBox.critical(self, "Error", f"No se pudo eliminar el/la {self.main_column_header.lower()}: {e}")

    def buscar_items(self, text):
        search_term = text.lower()
        for i in range(self.tree_widget.topLevelItemCount()):
            item = self.tree_widget.topLevelItem(i)
            match = search_term in item.text(0).lower()
            if self.description_column_name and self.tree_widget.columnCount() > 1:
                # Asegurarse de que item.text(1) no sea None antes de llamar a lower()
                desc_text = item.text(1)
                if desc_text:
                    match = match or (search_term in desc_text.lower())
            item.setHidden(not match)


class GestionTiposTramiteWindow(BaseGestionWindow):
    def __init__(self, conn, parent=None):
        super().__init__(conn, parent, 
                         window_title="Gestión de Tipos de Trámite",
                         table_name="tipos_tramite",
                         main_column_name="tipo_tramite",
                         main_column_header="Tipo de Trámite",
                         update_combobox_callback=parent.actualizar_combobox_tipos_tramite if parent and hasattr(parent, 'actualizar_combobox_tipos_tramite') else None)

class GestionEtiquetasWindow(BaseGestionWindow): 
    def __init__(self, conn, parent=None):
        super().__init__(conn, parent,
                         window_title="Gestión de Etiquetas Generales",
                         table_name="etiquetas",
                         main_column_name="etiqueta",
                         main_column_header="Etiqueta General",
                         description_column_name="descripcion",
                         description_column_header="Descripción",
                         update_combobox_callback=parent.actualizar_combobox_etiquetas_generales if parent and hasattr(parent, 'actualizar_combobox_etiquetas_generales') else None)

class GestionEtiquetasArticuloWindow(BaseGestionWindow): 
    def __init__(self, conn, parent=None):
        super().__init__(conn, parent,
                         window_title="Gestión de Etiquetas de Artículo",
                         table_name="etiquetas_articulo",
                         main_column_name="etiqueta_articulo",
                         main_column_header="Etiqueta de Artículo",
                         description_column_name="descripcion_articulo",
                         description_column_header="Descripción de Etiqueta de Artículo",
                         update_combobox_callback=parent.actualizar_combobox_etiquetas_articulo if parent and hasattr(parent, 'actualizar_combobox_etiquetas_articulo') else None)
