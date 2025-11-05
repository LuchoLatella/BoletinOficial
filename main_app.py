# /// main_app.py
import spacy
import sys
import os 
import json 
import re 
from PyQt6.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QWidget, 
                             QMessageBox, QFileDialog, QScrollArea, QSplitter) # Importar QSplitter
from PyQt6.QtGui import QAction
from PyQt6.QtCore import Qt # Importar Qt

from database_manager import (create_database, load_labels, load_tipos_tramite) 
from ui_utils import (create_input_section, create_salida_tags_section, 
                      create_desglose_section, create_sub_sub_etiqueta_section,
                      create_button_layout, VerDatosWindow, show_detailed_error_message)
from gestion_windows import (GestionTiposTramiteWindow, GestionEtiquetasWindow)
from training_window import TrainingHubWindow
import traceback

class IADescriptivaApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.conn = create_database() 
        
        self.labels_df = load_labels(self.conn) 
        self.tipos_tramite_df = load_tipos_tramite(self.conn)
        
        self.ner_model_path = "./modelo_ner_entrenado"
        self.nlp_ner = self.load_spacy_model(self.ner_model_path)

        self.id_bo_actual_cargado = None 
        self.contenido_bo_actual_cargado = None
        self.posicion_inicio_actual = None 
        self.posicion_fin_actual = None

        # --- Estructuras de datos para los 3 niveles ---
        self.etiquetas_generales_actuales = []
        self.desglose_data = {} # {etiqueta_principal_key: [(sub_etiqueta, valor), ...]}
        self.sub_desglose_data = {} # {sub_etiqueta_key: [(sub_sub_etiqueta, valor), ...]}

        self.setupUi() 

    def load_spacy_model(self, path):
        if os.path.exists(path):
            try:
                print(f"Cargando modelo NER existente desde: {path}")
                return spacy.load(path)
            except Exception as e:
                print(f"Error al cargar modelo NER. Se usará un modelo vacío. Error: {e}")
        return spacy.blank("es")

    def setupUi(self):
        self.setWindowTitle("DataMaker For AI - Flujo de Etiquetado")
        self.setGeometry(50, 50, 1200, 950) 

        menu_bar = self.menuBar()
        tools_menu = menu_bar.addMenu("Herramientas")

        training_action = QAction("Centro de Entrenamiento de IA", self)
        training_action.triggered.connect(self.abrir_centro_entrenamiento)
        tools_menu.addAction(training_action)

        management_menu = menu_bar.addMenu("Gestión de Datos")
        gestionar_etiquetas_action = QAction("Gestionar Etiquetas Generales", self)
        gestionar_etiquetas_action.triggered.connect(self.gestionar_etiquetas_generales)
        management_menu.addAction(gestionar_etiquetas_action)

        gestionar_tipos_action = QAction("Gestionar Tipos de Trámite", self)
        gestionar_tipos_action.triggered.connect(self.gestionar_tipos_tramite)
        management_menu.addAction(gestionar_tipos_action)
        
        ver_datos_action = QAction("Ver/Consultar Base de Datos", self)
        ver_datos_action.triggered.connect(self.ver_datos)
        management_menu.addAction(ver_datos_action)

        main_widget = QWidget()
        
        # --- CORRECCIÓN 1: Layout Flexible ---
        # Usamos un layout "wrapper" para el widget principal
        main_layout_wrapper = QVBoxLayout(main_widget) 
        
        # Creamos el QSplitter vertical
        main_splitter = QSplitter(Qt.Orientation.Vertical)
        # Añadimos el splitter al layout wrapper
        main_layout_wrapper.addWidget(main_splitter)
        
        # --- FIN DE CORRECCIÓN ---

        # Pasamos el 'main_splitter' a las funciones de creación de UI.
        
        (self.text_input, self.label_combobox,
         self.cargar_bo_button, self.bo_file_path_display,
         self.bo_content_display, self.extraer_docres_button,
         self.detectar_documentos_button, self.lista_documentos_detectados
        ) = create_input_section(main_splitter, self.tipos_tramite_df['tipo_tramite'].tolist() if not self.tipos_tramite_df.empty else [])

        (self.salida_tags_combobox, self.salida_tags_value_entry, self.salida_tags_list,
         self.agregar_etiqueta_button, self.borrar_etiqueta_button, self.borrar_todas_etiquetas_button
        ) = create_salida_tags_section(main_splitter, self.labels_df['etiqueta'].tolist() if not self.labels_df.empty else [])

        (self.desglose_group, self.desglose_label_entry, self.desglose_value_entry, self.desglose_list,
         self.add_desglose_button, self.del_desglose_button, self.del_all_desglose_button
        ) = create_desglose_section(main_splitter)

        (self.sub_desglose_group, self.sub_desglose_label_entry, self.sub_desglose_value_entry, self.sub_desglose_list,
         self.add_sub_desglose_button, self.del_sub_desglose_button, self.del_all_sub_desglose_button
        ) = create_sub_sub_etiqueta_section(main_splitter)

        (self.nuevo_button, self.predecir_button, self.guardar_docres_button
        ) = create_button_layout(main_splitter) 

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True) 
        scroll_area.setWidget(main_widget) 
        self.setCentralWidget(scroll_area) 

        # --- Conexiones de la lógica (Sin cambios) ---
        self.cargar_bo_button.clicked.connect(self.cargar_archivo_bo)
        self.extraer_docres_button.clicked.connect(self.extraer_docres_de_seleccion)
        self.detectar_documentos_button.clicked.connect(self.detectar_documentos_en_bo)
        self.nuevo_button.clicked.connect(self.accion_limpiar_campos_manualmente) 
        self.predecir_button.clicked.connect(self.predecir_con_ner)
        self.guardar_docres_button.clicked.connect(self.guardar_docres_actual) 
        
        self.agregar_etiqueta_button.clicked.connect(self.agregar_etiqueta_general)
        self.borrar_etiqueta_button.clicked.connect(self.borrar_etiqueta_general)
        self.borrar_todas_etiquetas_button.clicked.connect(self.borrar_todas_etiquetas_generales)
        self.salida_tags_list.currentItemChanged.connect(self.actualizar_panel_desglose)
        
        self.add_desglose_button.clicked.connect(self.agregar_sub_etiqueta)
        self.del_desglose_button.clicked.connect(self.borrar_sub_etiqueta)
        self.del_all_desglose_button.clicked.connect(self.borrar_todas_sub_etiquetas)
        self.desglose_list.currentItemChanged.connect(self.actualizar_panel_sub_desglose)
        
        self.add_sub_desglose_button.clicked.connect(self.agregar_sub_sub_etiqueta)
        self.del_sub_desglose_button.clicked.connect(self.borrar_sub_sub_etiqueta)
        self.del_all_sub_desglose_button.clicked.connect(self.borrar_todas_sub_sub_etiquetas)
        
        self.actualizar_panel_desglose(None)
        self.actualizar_panel_sub_desglose(None)
        
    def guardar_docres_actual(self):
        texto_docres = self.text_input.toPlainText().strip()
        tipo_tramite = self.label_combobox.currentText()
        if self.id_bo_actual_cargado is None: QMessageBox.warning(self, "Error", "No hay un BO cargado."); return
        if self.posicion_inicio_actual is None: QMessageBox.warning(self, "Error", "La posición del DocRes no fue capturada. Use 'Extraer'."); return
        if not texto_docres: QMessageBox.warning(self, "Error", "El texto del DocRes no puede estar vacío."); return
        if tipo_tramite == "Seleccione opción": QMessageBox.warning(self, "Error", "Debe seleccionar un Tipo de Trámite."); return
        if not self.etiquetas_generales_actuales: QMessageBox.warning(self, "Error", "Debe haber al menos una etiqueta general."); return

        final_structure = []
        for etiqueta, valor in self.etiquetas_generales_actuales:
            item_key = f"{etiqueta}: {valor}"
            sub_etiquetas = self.desglose_data.get(item_key, [])
            
            item_dict = {"etiqueta": etiqueta, "valor": valor, "desglose": []}
            
            for sub_etiqueta, sub_valor in sub_etiquetas:
                sub_item_key = f"{sub_etiqueta}: {sub_valor}"
                sub_sub_etiquetas = self.sub_desglose_data.get(sub_item_key, [])
                
                sub_item_dict = {"sub_etiqueta": sub_etiqueta, "valor": sub_valor, "desglose": []}

                for sub_sub_etiqueta, sub_sub_valor in sub_sub_etiquetas:
                    sub_item_dict["desglose"].append({"sub_sub_etiqueta": sub_sub_etiqueta, "valor": sub_sub_valor})
                
                item_dict["desglose"].append(sub_item_dict)

            final_structure.append(item_dict)

        hierarchical_json_str = json.dumps(final_structure, indent=2)

        entities = []
        for label, value in self.etiquetas_generales_actuales:
            try:
                for match in re.finditer(re.escape(value), texto_docres):
                    start, end = match.span()
                    entities.append((start, end, label))
            except re.error:
                print(f"Advertencia: Valor '{value}' contiene caracteres especiales de regex. No se buscará su posición.")
        
        salida_etiquetas_ner_json = json.dumps({"entities": entities})
        salida_etiquetas_str = str(self.etiquetas_generales_actuales)

        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO datos (texto, tipo_tramite, descripcion, salida_etiquetas, salida_etiquetas_ner, id_bo_fk, posicion_inicio_bo, posicion_fin_bo, detalle_articulos_json) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (texto_docres, tipo_tramite, "", salida_etiquetas_str, salida_etiquetas_ner_json, self.id_bo_actual_cargado, self.posicion_inicio_actual, self.posicion_fin_actual, hierarchical_json_str))
            cursor.execute("UPDATE boletines_oficiales SET cantidad_docres = cantidad_docres + 1 WHERE id_bo = ?", (self.id_bo_actual_cargado,))
            self.conn.commit()
            QMessageBox.information(self, "Éxito", "DocRes guardado correctamente.")
            self.accion_limpiar_campos_manualmente()
        except Exception as e:
            show_detailed_error_message(self, "Error al Guardar", str(e))

    def accion_limpiar_campos_manualmente(self):
        self.text_input.clear()
        self.lista_documentos_detectados.clear()
        self.posicion_inicio_actual = None
        self.posicion_fin_actual = None
        self.borrar_todas_etiquetas_generales(confirm=False)
        if self.label_combobox.count() > 0: self.label_combobox.setCurrentIndex(0)
        self.text_input.setPlaceholderText("Seleccione un documento detectado o extráigalo manualmente.")
        print("Campos del DocRes limpiados.")
    
    # --- CORRECCIÓN 2: Lógica del NER ---
    def predecir_con_ner(self):
        texto = self.text_input.toPlainText().strip()
        if not texto:
            QMessageBox.warning(self, "Texto Faltante", "No hay texto de DocRes para analizar."); return
        if not self.nlp_ner or not self.nlp_ner.has_pipe("ner"):
             QMessageBox.warning(self, "Modelo no Listo", "El modelo NER no está cargado o no tiene un extractor de entidades.")
             return
        try:
            doc = self.nlp_ner(texto)
            # Limpia todo antes de agregar nuevas predicciones
            self.borrar_todas_etiquetas_generales(confirm=False) 
            
            predicciones = [(ent.label_, ent.text) for ent in doc.ents]
            
            if not predicciones:
                QMessageBox.information(self, "Predicción Completa", "El modelo NER no encontró ninguna entidad en el texto.")
                return

            # Bucle para agregar predicciones directamente
            for label, text in predicciones:
                item_text = f"{label}: {text}"
                
                # Evitar duplicados (por si el modelo predice lo mismo varias veces)
                if not any(item_text == self.salida_tags_list.item(i).text() for i in range(self.salida_tags_list.count())):
                    # Añadir a las estructuras de datos
                    self.etiquetas_generales_actuales.append((label, text))
                    self.desglose_data[item_text] = [] # Inicializa su desglose
                    
                    # Añadir a la lista de la UI
                    self.salida_tags_list.addItem(item_text)

            QMessageBox.information(self, "Predicción Completa", f"Se encontraron {len(predicciones)} entidades. Revise y corrija antes de guardar.")
        except Exception as e:
            show_detailed_error_message(self, "Error de Predicción NER", str(e))

    def agregar_etiqueta_general(self):
        etiqueta = self.salida_tags_combobox.currentText()
        valor = self.salida_tags_value_entry.text().strip()
        if etiqueta.startswith("Seleccione") or not valor: return
        
        item_text = f"{etiqueta}: {valor}"
        if any(item_text == self.salida_tags_list.item(i).text() for i in range(self.salida_tags_list.count())):
            QMessageBox.information(self, "Duplicado", "Esa etiqueta y valor ya existen en la lista.")
            return

        self.etiquetas_generales_actuales.append((etiqueta, valor))
        self.salida_tags_list.addItem(item_text)
        self.desglose_data[item_text] = []
        self.salida_tags_value_entry.clear() # <- Esto está bien aquí, solo para el agregado manual

    def borrar_etiqueta_general(self):
        currentItem = self.salida_tags_list.currentItem()
        if not currentItem: return
        
        item_key_to_delete = currentItem.text()
        
        try:
            etiqueta_a_borrar, valor_a_borrar = item_key_to_delete.split(":", 1)
            self.etiquetas_generales_actuales.remove((etiqueta_a_borrar.strip(), valor_a_borrar.strip()))
        except ValueError:
             print(f"Error al parsear para borrar: {item_key_to_delete}")
        
        if item_key_to_delete in self.desglose_data:
            del self.desglose_data[item_key_to_delete]
            
        self.salida_tags_list.takeItem(self.salida_tags_list.row(currentItem))

    def borrar_todas_etiquetas_generales(self, confirm=True):
        if not self.etiquetas_generales_actuales: return
        if confirm:
            reply = QMessageBox.question(self, "Confirmar", "¿Borrar todas las etiquetas de la lista principal y sus desgloses?")
            if reply != QMessageBox.StandardButton.Yes: return

        self.salida_tags_list.clear()
        self.etiquetas_generales_actuales = []
        self.desglose_data = {}
        self.sub_desglose_data = {}
        self.actualizar_panel_desglose(None)

    def actualizar_panel_desglose(self, current_item):
        self.desglose_list.clear()
        if not current_item:
            self.desglose_group.setEnabled(False)
            self.desglose_group.setTitle("Paso 3: Desglose de Sub-Etiquetas")
        else:
            self.desglose_group.setEnabled(True)
            self.desglose_group.setTitle(f"Paso 3: Desglose de [{current_item.text().split(':')[0]}]")
            item_key = current_item.text()
            sub_etiquetas = self.desglose_data.get(item_key, [])
            for sub_etiqueta, sub_valor in sub_etiquetas:
                self.desglose_list.addItem(f"{sub_etiqueta}: {sub_valor}")
        self.actualizar_panel_sub_desglose(None)

    def agregar_sub_etiqueta(self):
        etiqueta_principal_item = self.salida_tags_list.currentItem()
        if not etiqueta_principal_item: return

        sub_etiqueta = self.desglose_label_entry.text().strip().upper()
        sub_valor = self.desglose_value_entry.text().strip()
        if not sub_etiqueta or not sub_valor: return

        item_key = etiqueta_principal_item.text()
        sub_item_key = f"{sub_etiqueta}: {sub_valor}"

        self.desglose_data[item_key].append((sub_etiqueta, sub_valor))
        self.sub_desglose_data[sub_item_key] = []
        
        self.desglose_list.addItem(sub_item_key)
        self.desglose_label_entry.clear()
        self.desglose_value_entry.clear()

    def borrar_sub_etiqueta(self):
        etiqueta_principal_item = self.salida_tags_list.currentItem()
        sub_etiqueta_item = self.desglose_list.currentItem()
        if not etiqueta_principal_item or not sub_etiqueta_item: return

        item_key = etiqueta_principal_item.text()
        sub_item_key_to_delete = sub_etiqueta_item.text()
        
        try:
            sub_etiqueta, sub_valor = sub_item_key_to_delete.split(":", 1)
            self.desglose_data[item_key].remove((sub_etiqueta.strip(), sub_valor.strip()))
        except ValueError:
            print(f"Error al parsear para borrar sub-etiqueta: {sub_item_key_to_delete}")
            
        if sub_item_key_to_delete in self.sub_desglose_data:
            del self.sub_desglose_data[sub_item_key_to_delete]
            
        self.desglose_list.takeItem(self.desglose_list.row(sub_etiqueta_item))

    def borrar_todas_sub_etiquetas(self, confirm=True):
        etiqueta_principal_item = self.salida_tags_list.currentItem()
        if not etiqueta_principal_item or not self.desglose_data.get(etiqueta_principal_item.text()): return
        if confirm:
            reply = QMessageBox.question(self, "Confirmar", f"¿Borrar todas las sub-etiquetas de '{etiqueta_principal_item.text().split(':')[0]}'")
            if reply != QMessageBox.StandardButton.Yes: return
            
        item_key = etiqueta_principal_item.text()
        for sub_etiqueta, sub_valor in self.desglose_data[item_key]:
            sub_item_key = f"{sub_etiqueta}: {sub_valor}"
            if sub_item_key in self.sub_desglose_data:
                del self.sub_desglose_data[sub_item_key]

        self.desglose_data[item_key] = []
        self.desglose_list.clear()
        self.actualizar_panel_sub_desglose(None)

    def actualizar_panel_sub_desglose(self, current_sub_item):
        self.sub_desglose_list.clear()
        if not current_sub_item:
            self.sub_desglose_group.setEnabled(False)
            self.sub_desglose_group.setTitle("Paso 4: Desglose de Sub-Sub-Etiquetas")
        else:
            self.sub_desglose_group.setEnabled(True)
            self.sub_desglose_group.setTitle(f"Paso 4: Desglose de [{current_sub_item.text().split(':')[0]}]")
            item_key = current_sub_item.text()
            sub_sub_etiquetas = self.sub_desglose_data.get(item_key, [])
            for sub_sub_etiqueta, sub_sub_valor in sub_sub_etiquetas:
                self.sub_desglose_list.addItem(f"{sub_sub_etiqueta}: {sub_sub_valor}")

    def agregar_sub_sub_etiqueta(self):
        sub_etiqueta_item = self.desglose_list.currentItem()
        if not sub_etiqueta_item: return

        sub_sub_etiqueta = self.sub_desglose_label_entry.text().strip().upper()
        sub_sub_valor = self.sub_desglose_value_entry.text().strip()
        if not sub_sub_etiqueta or not sub_sub_valor: return
        
        sub_item_key = sub_etiqueta_item.text()
        self.sub_desglose_data[sub_item_key].append((sub_sub_etiqueta, sub_sub_valor))
        self.sub_desglose_list.addItem(f"{sub_sub_etiqueta}: {sub_sub_valor}")
        self.sub_desglose_label_entry.clear()
        self.sub_desglose_value_entry.clear()

    def borrar_sub_sub_etiqueta(self):
        sub_etiqueta_item = self.desglose_list.currentItem()
        sub_sub_etiqueta_item = self.sub_desglose_list.currentItem()
        if not sub_etiqueta_item or not sub_sub_etiqueta_item: return

        sub_item_key = sub_etiqueta_item.text()
        sub_sub_key_to_delete = sub_sub_etiqueta_item.text()

        try:
            sub_sub_etiqueta, sub_sub_valor = sub_sub_key_to_delete.split(":", 1)
            self.sub_desglose_data[sub_item_key].remove((sub_sub_etiqueta.strip(), sub_sub_valor.strip()))
        except ValueError:
            print(f"Error al parsear para borrar sub-sub-etiqueta: {sub_sub_key_to_delete}")
        
        self.sub_desglose_list.takeItem(self.sub_desglose_list.row(sub_sub_etiqueta_item))

    def borrar_todas_sub_sub_etiquetas(self, confirm=True):
        sub_etiqueta_item = self.desglose_list.currentItem()
        if not sub_etiqueta_item or not self.sub_desglose_data.get(sub_etiqueta_item.text()): return
        if confirm:
            reply = QMessageBox.question(self, "Confirmar", f"¿Borrar todas las sub-sub-etiquetas de '{sub_etiqueta_item.text().split(':')[0]}'")
            if reply != QMessageBox.StandardButton.Yes: return

        sub_item_key = sub_etiqueta_item.text()
        self.sub_desglose_data[sub_item_key] = []
        self.sub_desglose_list.clear()

    def abrir_centro_entrenamiento(self):
        dialog = TrainingHubWindow(self.conn, self.ner_model_path, self)
        dialog.exec()
    def reload_ner_model(self):
        print("Recargando modelo NER después del entrenamiento...")
        self.nlp_ner = self.load_spacy_model(self.ner_model_path)
        QMessageBox.information(self, "Modelo Actualizado", "El modelo de extracción (NER) ha sido actualizado con la nueva versión entrenada.")
    def cargar_archivo_bo(self):
        filePath, _ = QFileDialog.getOpenFileName(self, "Seleccionar Archivo BO (.txt)", "", "Text Files (*.txt)")
        if not filePath: return
        try:
            nombre_archivo = os.path.basename(filePath)
            with open(filePath, 'r', encoding='utf-8') as f:
                self.contenido_bo_actual_cargado = f.read()
            self.bo_content_display.setPlainText(self.contenido_bo_actual_cargado)
            self.bo_file_path_display.setText(filePath)
            cursor = self.conn.cursor()
            cursor.execute("SELECT id_bo FROM boletines_oficiales WHERE nombre_archivo_bo = ?", (nombre_archivo,))
            bo = cursor.fetchone()
            if bo: self.id_bo_actual_cargado = bo[0]
            else:
                cursor.execute("INSERT INTO boletines_oficiales (nombre_archivo_bo, contenido_bo, fecha_carga) VALUES (?, ?, datetime('now'))",
                               (nombre_archivo, self.contenido_bo_actual_cargado))
                self.conn.commit()
                self.id_bo_actual_cargado = cursor.lastrowid
            self.accion_limpiar_campos_manualmente()
            QMessageBox.information(self, "BO Cargado", f"'{nombre_archivo}' cargado (ID: {self.id_bo_actual_cargado}).\nPaso siguiente: 'Detectar Documentos' o seleccionar texto manualmente.")
        except Exception as e:
            show_detailed_error_message(self, "Error al Cargar BO", str(e))
    def detectar_documentos_en_bo(self):
        if not self.contenido_bo_actual_cargado:
            QMessageBox.warning(self, "BO no cargado", "Primero debe cargar un archivo de Boletín Oficial.")
            return
        QMessageBox.information(self, "Funcionalidad en Desarrollo", "Esta función detectará automáticamente los documentos en el BO. Por ahora, use la selección manual.")
        self.lista_documentos_detectados.clear()
        self.lista_documentos_detectados.addItem("Simulación: Resolución N° 123 (pos 100-500)")
        self.lista_documentos_detectados.addItem("Simulación: Decreto N° 456 (pos 800-1200)")
        
    def extraer_docres_de_seleccion(self):
        cursor = self.bo_content_display.textCursor()
        if not cursor.hasSelection():
            QMessageBox.warning(self, "Sin Selección", "Seleccione el texto de un DocRes en el panel de selección manual.")
            return
        self.posicion_inicio_actual = cursor.selectionStart()
        self.posicion_fin_actual = cursor.selectionEnd()
        texto_seleccionado = cursor.selectedText()
        self.text_input.setPlainText(texto_seleccionado)
        
        # --- ESTA ES LA CORRECCIÓN ---
        # Limpiamos solo los paneles de etiquetas, sin borrar las nuevas posiciones
        self.borrar_todas_etiquetas_generales(confirm=False)
        if self.label_combobox.count() > 0: self.label_combobox.setCurrentIndex(0)
        # --- FIN DE LA CORRECCIÓN ---

        self.text_input.setFocus()
        QMessageBox.information(self, "DocRes Extraído Manualmente", f"Texto extraído (Pos: {self.posicion_inicio_actual}-{self.posicion_fin_actual}).\nAhora puede usar 'Predecir con IA'.")
        
    def gestionar_etiquetas_generales(self):
        win = GestionEtiquetasWindow(self.conn, self)
        win.exec()
        self.actualizar_combobox_etiquetas_generales()
    def actualizar_combobox_etiquetas_generales(self):
        self.labels_df = load_labels(self.conn)
        self.salida_tags_combobox.clear()
        self.salida_tags_combobox.addItem("Seleccione etiqueta")
        if not self.labels_df.empty:
            self.salida_tags_combobox.addItems(self.labels_df["etiqueta"].tolist())
    def gestionar_tipos_tramite(self):
        win = GestionTiposTramiteWindow(self.conn, self)
        win.exec()
        self.actualizar_combobox_tipos_tramite()
    def actualizar_combobox_tipos_tramite(self):
        self.tipos_tramite_df = load_tipos_tramite(self.conn)
        self.label_combobox.clear()
        self.label_combobox.addItem("Seleccione opción")
        if not self.tipos_tramite_df.empty:
            self.label_combobox.addItems(self.tipos_tramite_df["tipo_tramite"].tolist())
    def ver_datos(self):
        win = VerDatosWindow(self.conn, self)
        win.exec()
    def closeEvent(self, event):
        if self.conn: self.conn.close()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    try:
        ia_descriptiva_app = IADescriptivaApp()
        ia_descriptiva_app.show()
        sys.exit(app.exec())
    except Exception as e:
        # Esto capturará la excepción no manejada.
        print("\n" + "="*70)
        print("🛑 ERROR CRÍTICO DETECTADO ANTES DE INICIAR LA GUI 🛑")
        print(f"Mensaje de error: {e}")
        # Muestra la traza de la pila para identificar la línea de fallo.
        traceback.print_exc() 
        print("="*70 + "\n")
        sys.exit(1)