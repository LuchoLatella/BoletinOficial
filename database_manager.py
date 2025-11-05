# /// database_manager.py
import pandas as pd
import sqlite3
import ast
import os
import json 

# --- SOLUCIÓN DE RUTA DINÁMICA ---
# Obtener la ruta absoluta del directorio donde se encuentra este script (database_manager.py)
_BASE_DIR = os.path.dirname(os.path.realpath(__file__))
# Unir esa ruta con el nombre del archivo de la base de datos
DATABASE_FULL_PATH = os.path.join(_BASE_DIR, "Contenedor Data Entrenamiento.db")
print(f"Ruta de la base de datos: {DATABASE_FULL_PATH}")
# --- FIN DE SOLUCIÓN ---

def check_and_add_column_if_not_exists(conn, table_name, column_name, column_type):
    """
    Verifica si una columna existe en una tabla y, si no, la añade.
    """
# ... (El resto del archivo no tiene cambios) ...
    cursor = conn.cursor()
    cursor.execute(f"PRAGMA table_info({table_name});")
    columns = [info[1] for info in cursor.fetchall()]
    if column_name not in columns:
        print(f"Columna '{column_name}' no encontrada en tabla '{table_name}'. Añadiéndola con tipo '{column_type}'...")
        try:
            cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type};")
            conn.commit()
            print(f"Columna '{column_name}' añadida a tabla '{table_name}'.")
        except sqlite3.Error as e:
            print(f"Error al añadir columna '{column_name}' a '{table_name}': {e}")
    else:
        # Ya no imprimimos si existe para no llenar la consola.
        pass

def create_database():
    """
    Crea la base de datos y las tablas si no existen.
    Asegura que todas las columnas, incluidas las más recientes para spaCy, estén presentes.
    """
    db_dir = os.path.dirname(DATABASE_FULL_PATH)
    if db_dir and not os.path.exists(db_dir): 
        try: 
            os.makedirs(db_dir)
            print(f"Directorio creado: {db_dir}")
        except OSError as e: 
            print(f"Error al crear directorio {db_dir}: {e}.")

    conn = sqlite3.connect(DATABASE_FULL_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS boletines_oficiales (
        id_bo INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre_archivo_bo TEXT UNIQUE NOT NULL,
        contenido_bo TEXT NOT NULL,
        fecha_carga TEXT NOT NULL,
        cantidad_docres INTEGER DEFAULT 0 
    )
    """)

    # Se añade la columna 'salida_etiquetas_ner' para almacenar los datos de entrenamiento
    # en el formato que spaCy requiere: {'entities': [(start, end, LABEL)]}
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS datos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        id_bo_fk INTEGER, 
        texto TEXT NOT NULL,
        tipo_tramite TEXT, 
        descripcion TEXT,
        salida_etiquetas TEXT NOT NULL,
        salida_etiquetas_ner TEXT,
        detalle_articulos_json TEXT,
        posicion_inicio_bo INTEGER,
        posicion_fin_bo INTEGER,
        FOREIGN KEY (id_bo_fk) REFERENCES boletines_oficiales (id_bo) ON DELETE SET NULL 
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS etiquetas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        etiqueta TEXT NOT NULL UNIQUE,
        descripcion TEXT
    )
    """)
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tipos_tramite (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tipo_tramite TEXT NOT NULL UNIQUE
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS etiquetas_articulo (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        etiqueta_articulo TEXT NOT NULL UNIQUE,
        descripcion_articulo TEXT 
    )
    """)
    conn.commit() 

    # Verificación de todas las columnas para compatibilidad con bases de datos antiguas.
    check_and_add_column_if_not_exists(conn, "datos", "tipo_tramite", "TEXT")
    check_and_add_column_if_not_exists(conn, "datos", "detalle_articulos_json", "TEXT")
    check_and_add_column_if_not_exists(conn, "datos", "id_bo_fk", "INTEGER") 
    check_and_add_column_if_not_exists(conn, "boletines_oficiales", "cantidad_docres", "INTEGER DEFAULT 0")
    check_and_add_column_if_not_exists(conn, "datos", "posicion_inicio_bo", "INTEGER")
    check_and_add_column_if_not_exists(conn, "datos", "posicion_fin_bo", "INTEGER")
    check_and_add_column_if_not_exists(conn, "datos", "salida_etiquetas_ner", "TEXT")
    
    return conn

def load_data(conn): 
    """
    Carga todos los datos de la tabla 'datos', incluyendo las columnas para NER.
    """
    try:
        query = "SELECT id, id_bo_fk, texto, tipo_tramite, descripcion, salida_etiquetas, salida_etiquetas_ner, detalle_articulos_json, posicion_inicio_bo, posicion_fin_bo FROM datos"
        df = pd.read_sql_query(query, conn)
        
        # Procesar etiquetas de clasificación (formato lista de tuplas)
        if 'salida_etiquetas' in df.columns and not df.empty:
            df['salida_etiquetas'] = df['salida_etiquetas'].apply(
                lambda x: ast.literal_eval(x) if pd.notnull(x) and isinstance(x, str) and x.strip().startswith('[') else x
            )
            
        # Procesar etiquetas NER (formato JSON de spaCy)
        if 'salida_etiquetas_ner' in df.columns and not df.empty:
            df['salida_etiquetas_ner'] = df['salida_etiquetas_ner'].apply(
                lambda x: json.loads(x) if pd.notnull(x) and isinstance(x, str) and x.strip().startswith('{') else None
            )
        elif 'salida_etiquetas_ner' not in df.columns and not df.empty:
            df['salida_etiquetas_ner'] = None

        # Procesar JSON de artículos (AHORA JERÁRQUICO)
        if 'detalle_articulos_json' in df.columns and not df.empty:
            df['detalle_articulos_json'] = df['detalle_articulos_json'].apply(
                lambda x: json.loads(x) if pd.notnull(x) and isinstance(x, str) and x.strip().startswith('[') else [] 
            )
        elif 'detalle_articulos_json' not in df.columns and not df.empty: 
            df['detalle_articulos_json'] = [[] for _ in range(len(df))]
        
        # Asegurar compatibilidad de columnas antiguas
        if 'id_bo_fk' not in df.columns and not df.empty: df['id_bo_fk'] = None
        if 'posicion_inicio_bo' not in df.columns and not df.empty: df['posicion_inicio_bo'] = None
        if 'posicion_fin_bo' not in df.columns and not df.empty: df['posicion_fin_bo'] = None

        return df
    except Exception as e:
        print(f"Error al cargar datos desde la tabla 'datos': {e}")
        return pd.DataFrame(columns=['id', 'id_bo_fk', 'texto', 'tipo_tramite', 'descripcion', 'salida_etiquetas', 'salida_etiquetas_ner', 'detalle_articulos_json', 'posicion_inicio_bo', 'posicion_fin_bo'])

def execute_query_df(conn, query, params=()):
    try:
        df = pd.read_sql_query(query, conn, params=params)
        return df
    except Exception as e:
        print(f"Error al ejecutar la consulta '{query}': {e}")
        return pd.DataFrame()

def load_table_df(conn, table_name):
    if table_name not in ["datos", "etiquetas", "tipos_tramite", "boletines_oficiales", "etiquetas_articulo"]: 
        return pd.DataFrame()
    
    if table_name == "datos":
        return load_data(conn)
        
    query = f"SELECT * FROM {table_name}"
    try:
        return pd.read_sql_query(query, conn)
    except Exception as e:
        print(f"Error al cargar la tabla '{table_name}': {e}")
        return pd.DataFrame()

def load_db_table_data(conn, table_name, main_column, description_column=None):
    cursor = conn.cursor()
    desc_col_sql = f", {description_column}" if description_column else ""
    df_return_columns = [main_column]
    if description_column:
        df_return_columns.append(description_column)
    
    try:
        cursor.execute(f"SELECT {main_column}{desc_col_sql} FROM {table_name} ORDER BY {main_column}")
        rows = cursor.fetchall()
        if not rows:
            return pd.DataFrame(columns=df_return_columns)
        return pd.DataFrame(rows, columns=df_return_columns)
    except sqlite3.Error as e:
        print(f"Error al cargar datos desde la tabla '{table_name}': {e}")
        return pd.DataFrame(columns=df_return_columns)

# Las siguientes funciones no requieren cambios
def load_labels(conn):
    return load_db_table_data(conn, "etiquetas", "etiqueta", description_column="descripcion")

def load_tipos_tramite(conn):
    return load_db_table_data(conn, "tipos_tramite", "tipo_tramite")

def load_etiquetas_articulo(conn): 
    return load_db_table_data(conn, "etiquetas_articulo", "etiqueta_articulo", description_column="descripcion_articulo")
