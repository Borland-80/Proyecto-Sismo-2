import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import os

# --- Estilos importados de la ventana principal para consistencia ---
COLOR_FONDO = "#f0f0f0"
COLOR_ACCENT_LIGHT = "#B0D0D3"
COLOR_SECONDARY = "#B0D0D3"
COLOR_ACCENT_MAIN = "#EDB648"
COLOR_ACCENT_PEACH = "#EAE0CC"
COLOR_TEXTO = "#333333"
FONT_PRINCIPAL = ("Helvetica", 12)
FONT_BOTON = ("Helvetica", 12, "bold")

class DataFilterApp(tk.Toplevel):
    """
    Una ventana secundaria (Toplevel) para cargar, filtrar y guardar datos sísmicos.
    Está diseñada para ser integrada en una aplicación principal de Tkinter.
    """
    def __init__(self, master=None, project_root=None):
        super().__init__(master)

        # --- Configuración de la Ventana Principal ---
        self.project_root = project_root or os.path.dirname(os.path.abspath(__file__))
        self.title("Visor y Filtro de Datos - PEER Ground Motion Database")
        self.geometry("1280x800")
        self.configure(bg=COLOR_FONDO)

        # Hacer la ventana modal para que el usuario deba interactuar con ella
        self.transient(master)
        self.grab_set()
        
        # --- Atributos de datos ---
        self.ruta_archivos_cargados = tk.StringVar()
        self.df_original = None
        self.df_mostrado = None

        # --- Creación de la Interfaz ---
        self._crear_widgets()

    def _crear_widgets(self):
        """Crea y organiza todos los widgets de la interfaz."""

        # --- Frame principal ---
        main_frame = ttk.Frame(self, padding="20 20 20 20", style="Main.TFrame")
        main_frame.pack(fill=tk.BOTH, expand=True)

        self._crear_estilos()

        # --- Título y descripción ---
        titulo_label = ttk.Label(
            main_frame,
            text="Visor y Filtro de Datos - PEER Ground Motion Database",
            font=("Helvetica", 18, "bold"),
            style="Title.TLabel"
        )
        titulo_label.pack(pady=(0, 5))

        subtitulo_label = ttk.Label(
            main_frame,
            text="Datos obtenidos del PEER Ground Motion Database, desarrollado por el Pacific Earthquake Engineering Research Center (PEER), Universidad de California, Berkeley.",
            style="Path.TLabel",
            wraplength=1200, justify=tk.CENTER
        )
        subtitulo_label.pack(pady=(0, 16))

        # --- Frame para mostrar rutas seleccionadas ---
        frame_rutas = ttk.Frame(main_frame, style="Main.TFrame")
        frame_rutas.pack(fill="x", pady=5)
        frame_rutas.columnconfigure(1, weight=1)

        label_ruta_title = ttk.Label(frame_rutas, text="📁 Archivos Cargados:", style="Path.TLabel", font=("Helvetica", 10, "bold"))
        label_ruta_title.grid(row=0, column=0, padx=(0, 5), sticky="w")
        label_ruta = ttk.Label(frame_rutas, textvariable=self.ruta_archivos_cargados, style="Path.TLabel", wraplength=1000)
        label_ruta.grid(row=0, column=1, sticky="ew")

        # --- Frame de Controles (Carga y Reinicio) ---
        controls_frame = ttk.Frame(main_frame, style="Main.TFrame")
        controls_frame.pack(fill=tk.X, pady=(15, 10))
        controls_frame.columnconfigure(0, weight=1)
        controls_frame.columnconfigure(1, weight=1)

        self.load_button = ttk.Button(controls_frame, text="📁 Cargar Datos", command=self.cargar_archivos, style="Accent.TButton")
        self.load_button.grid(row=0, column=0, padx=5, sticky="ew")

        self.reset_button = ttk.Button(controls_frame, text="🗑️ Limpiar Filtros y Vista", command=self.reiniciar_vista)
        self.reset_button.grid(row=0, column=1, padx=5, sticky="ew")

        # --- Frame de Filtros ---
        filter_labelframe = ttk.LabelFrame(main_frame, text="Herramientas de Filtrado", padding="15 10")
        filter_labelframe.pack(fill=tk.X, pady=(10, 20))

        # Selector de Columna para filtrar
        ttk.Label(filter_labelframe, text="Columna:", style="Filter.TLabel").pack(side=tk.LEFT, padx=(0, 5))
        self.filter_column_cb = ttk.Combobox(filter_labelframe, state="readonly", width=25)
        self.filter_column_cb.pack(side=tk.LEFT, padx=(0, 15))

        # Selector de Operador
        ttk.Label(filter_labelframe, text="Condición:", style="Filter.TLabel").pack(side=tk.LEFT, padx=(0, 5))
        self.operator_cb = ttk.Combobox(filter_labelframe, state="readonly", values=['>', '<', '=', '>=', '<=', 'entre'])
        self.operator_cb.pack(side=tk.LEFT, padx=(0, 15))
        self.operator_cb.bind("<<ComboboxSelected>>", self.actualizar_entradas_valor)

        # Entradas de Valor
        self.value1_entry = ttk.Entry(filter_labelframe, width=10)
        self.value1_entry.pack(side=tk.LEFT, padx=(0, 5))

        self.value2_label = ttk.Label(filter_labelframe, text="y", style="Filter.TLabel")
        self.value2_entry = ttk.Entry(filter_labelframe, width=10)

        # Botón para aplicar filtro
        self.filter_button = ttk.Button(filter_labelframe, text="🔎 Aplicar Filtro", command=self.aplicar_filtro)
        self.filter_button.pack(side=tk.LEFT, padx=(20, 0))

        # --- Frame de la Tabla de Datos (Centro) ---
        table_frame = ttk.Frame(main_frame, style="Main.TFrame")
        table_frame.pack(fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(table_frame, show="headings")

        # Scrollbars para la tabla
        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(table_frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        vsb.pack(side='right', fill='y')
        hsb.pack(side='bottom', fill='x')
        self.tree.pack(side='left', fill='both', expand=True)

        # --- Frame Inferior (Exportar) ---
        bottom_frame = ttk.Frame(main_frame, style="Main.TFrame")
        bottom_frame.pack(fill=tk.X, pady=(20, 0))
        bottom_frame.columnconfigure(0, weight=1)
        bottom_frame.columnconfigure(1, weight=1)

        self.save_rsn_button = ttk.Button(bottom_frame, text="💾 Exportar Números de Secuencia (RSN) para PEER (.txt)", command=self.guardar_rsn_txt)
        self.save_rsn_button.grid(row=0, column=0, padx=5, sticky="ew")

        self.save_button = ttk.Button(bottom_frame, text="💾 Guardar (.xlsx)", command=self.guardar_excel)
        self.save_button.grid(row=0, column=1, padx=5, sticky="ew")

        # Deshabilitar botones que requieren datos
        self._actualizar_estado_botones(False)

    def cargar_archivos(self):
        """Abre un diálogo para seleccionar archivos y los carga en un DataFrame."""
        file_paths = filedialog.askopenfilenames(
            title="Selecciona uno o más archivos de datos",
            filetypes=[("Archivos CSV", "*.csv"), ("Archivos Excel", "*.xlsx")]
        )
        if not file_paths:
            return

        try:
            dfs = []
            for file_path in file_paths:
                if file_path.endswith('.csv'):
                    df = pd.read_csv(file_path, low_memory=False)
                else:
                    df = pd.read_excel(file_path)
                dfs.append(df)
            
            self.df_original = pd.concat(dfs, ignore_index=True)
            self.df_mostrado = self.df_original.copy()

            # Mostrar rutas de archivos cargados
            display_paths = ", ".join([os.path.basename(p) for p in file_paths])
            self.ruta_archivos_cargados.set(display_paths)

            # Actualiza los widgets con las columnas del nuevo DataFrame
            columnas = sorted(list(self.df_original.columns))
            self.filter_column_cb['values'] = columnas
            if columnas:
                self.filter_column_cb.set(columnas[0])
            
            self._actualizar_estado_botones(True)
            messagebox.showinfo("Éxito", f"{len(file_paths)} archivo(s) cargado(s) con éxito.\nTotal de registros: {len(self.df_original)}")
            self.mostrar_dataframe()

        except Exception as e:
            messagebox.showerror("Error de Carga", f"No se pudo leer el archivo.\nError: {e}")

    def mostrar_dataframe(self):
        """Limpia la tabla y la rellena con los datos del DataFrame actual."""
        # Limpiar tabla anterior
        for item in self.tree.get_children():
            self.tree.delete(item)
        
        if self.df_mostrado is None:
            return
            
        # Pregunta al usuario qué columnas desea ver
        columnas_a_mostrar = self.seleccionar_columnas()
        if not columnas_a_mostrar:
            # Si el usuario cierra la ventana de selección, no muestra nada
            return
        
        df_vista = self.df_mostrado[columnas_a_mostrar]
        
        # Configurar las columnas de la tabla Treeview
        self.tree["columns"] = list(df_vista.columns)
        self.tree["show"] = "headings"

        for col in df_vista.columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, anchor=tk.W, width=150)

        # Insertar datos en la tabla
        for index, row in df_vista.iterrows():
            self.tree.insert("", "end", values=list(row))

    def seleccionar_columnas(self):
        """Muestra una ventana para que el usuario elija las columnas a visualizar."""
        if self.df_original is None:
            return []

        # Crear una nueva ventana Toplevel
        win = tk.Toplevel(self)
        win.title("Seleccionar Columnas")
        win.geometry("400x500")
        win.transient(self) # Mantener la ventana por encima de la principal
        win.grab_set()      # Bloquear la ventana principal
        
        ttk.Label(win, text="Elige las columnas que quieres ver:", font=("Helvetica", 12, "bold")).pack(pady=10)

        listbox_frame = ttk.Frame(win)
        listbox_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        listbox = tk.Listbox(listbox_frame, selectmode=tk.MULTIPLE, font=("Helvetica", 11))
        
        # Añadir scrollbar a la Listbox
        scrollbar = ttk.Scrollbar(listbox_frame, orient="vertical", command=listbox.yview)
        listbox.config(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        for col in self.df_original.columns:
            listbox.insert(tk.END, col)
            # Pre-seleccionar columnas por defecto según requerimiento
            if col in ["Record Sequence Number", "Station Name", "Earthquake Magnitude", "PGA(g)"]:
                 listbox.selection_set(tk.END)

        selected_columns = []
        def on_ok():
            nonlocal selected_columns
            selected_indices = listbox.curselection()
            selected_columns = [listbox.get(i) for i in selected_indices]
            win.destroy()

        ok_button = ttk.Button(win, text="Aceptar", command=on_ok)
        ok_button.pack(pady=10)

        self.wait_window(win) # Esperar a que la ventana se cierre
        return selected_columns

    def aplicar_filtro(self):
        """Filtra el DataFrame según las condiciones seleccionadas por el usuario."""
        if self.df_original is None:
            messagebox.showwarning("Advertencia", "Primero debes cargar un archivo.")
            return

        col = self.filter_column_cb.get()
        op = self.operator_cb.get()
        val1_str = self.value1_entry.get()

        if not all([col, op, val1_str]):
            messagebox.showwarning("Advertencia", "Completa todos los campos del filtro.")
            return

        try:
            # Convierte la columna a tipo numérico, ignorando errores
            self.df_mostrado = self.df_original.copy()
            self.df_mostrado[col] = pd.to_numeric(self.df_mostrado[col], errors='coerce')
            self.df_mostrado = self.df_mostrado.dropna(subset=[col])
            
            val1 = float(val1_str)
            
            if op == '>':
                self.df_mostrado = self.df_mostrado[self.df_mostrado[col] > val1]
            elif op == '<':
                self.df_mostrado = self.df_mostrado[self.df_mostrado[col] < val1]
            elif op == '=':
                self.df_mostrado = self.df_mostrado[self.df_mostrado[col] == val1]
            elif op == '>=':
                self.df_mostrado = self.df_mostrado[self.df_mostrado[col] >= val1]
            elif op == '<=':
                self.df_mostrado = self.df_mostrado[self.df_mostrado[col] <= val1]
            elif op == 'entre':
                val2_str = self.value2_entry.get()
                if not val2_str:
                    messagebox.showwarning("Advertencia", "Debes ingresar el segundo valor para el intervalo.")
                    return
                val2 = float(val2_str)
                self.df_mostrado = self.df_mostrado[self.df_mostrado[col].between(val1, val2)]

            self.mostrar_dataframe()
            self.title(f"PEER Database - {len(self.df_mostrado)} registros filtrados")

        except ValueError:
            messagebox.showerror("Error de Valor", "El valor del filtro debe ser numérico.")
        except Exception as e:
            messagebox.showerror("Error de Filtro", f"Ocurrió un error al filtrar: {e}")

    def reiniciar_vista(self):
        """Reinicia la vista para mostrar el DataFrame original completo."""
        if self.df_original is None:
            return
        self.df_mostrado = self.df_original.copy()
        self.ruta_archivos_cargados.set("")
        self.value1_entry.delete(0, tk.END)
        self.value2_entry.delete(0, tk.END)
        self.operator_cb.set('')
        self.filter_column_cb.set('')
        self.title("Visor y Filtro de Datos - PEER Ground Motion Database")
        self._actualizar_estado_botones(True) # Los botones se pueden usar con datos originales
        self.mostrar_dataframe()

    def guardar_excel(self):
        """Guarda el DataFrame actualmente mostrado en un archivo Excel (.xlsx)."""
        if self.df_mostrado is None or self.df_mostrado.empty:
            messagebox.showwarning("Advertencia", "No hay datos filtrados para guardar.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Archivos Excel", "*.xlsx"), ("Todos los archivos", "*.*")],
            title="Guardar vista filtrada como..."
        )
        if not file_path:
            return

        try:
            self.df_mostrado.to_excel(file_path, index=False)
            if messagebox.askyesno("Éxito", f"Los datos se han guardado correctamente.\n\n¿Desea abrir el archivo ahora?"):
                os.startfile(file_path)
        except Exception as e:
            messagebox.showerror("Error al Guardar", f"No se pudo guardar el archivo.\nError: {e}")
            
    def guardar_rsn_txt(self):
        """
        Guarda los 'Record Sequence Number' de los datos filtrados en un archivo .txt,
        separados por comas en una sola línea.
        """
        if self.df_mostrado is None or self.df_mostrado.empty:
            messagebox.showwarning("Advertencia", "No hay datos filtrados para guardar.")
            return

        rsn_col = "Record Sequence Number"
        if rsn_col not in self.df_mostrado.columns:
            messagebox.showerror(
                "Columna no Encontrada",
                f"La columna '{rsn_col}' es necesaria y no se encuentra en los datos mostrados.\n"
                "Asegúrate de que el archivo cargado contenga esta columna."
            )
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Archivos de Texto", "*.txt"), ("Todos los archivos", "*.*")],
            title="Guardar RSN para consulta en PEER"
        )
        if not file_path:
            return

        try:
            # Extraer la columna, eliminar valores nulos, convertir a entero y luego a string.
            rsn_series = self.df_mostrado[rsn_col].dropna()
            
            if rsn_series.empty:
                messagebox.showwarning("Datos Vacíos", f"La columna '{rsn_col}' no contiene valores válidos para exportar.")
                return

            rsn_list = rsn_series.astype(int).astype(str).tolist()
            
            # Unir los números con una coma y un espacio, como en el ejemplo.
            rsn_string = ", ".join(rsn_list)

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(rsn_string)
            
            # Preguntar al usuario si desea abrir el archivo guardado
            if messagebox.askyesno("Éxito", f"Los 'Record Sequence Number' se han guardado correctamente.\n\n¿Desea abrir el archivo ahora?"):
                os.startfile(file_path)

        except ValueError:
             messagebox.showerror("Error de Tipo de Dato", f"No se pudieron convertir los valores de la columna '{rsn_col}' a números enteros.")
        except Exception as e:
            messagebox.showerror("Error al Guardar", f"No se pudo guardar el archivo.\nError: {e}")
            
    def actualizar_entradas_valor(self, event=None):
        """Muestra u oculta la segunda entrada de valor si se selecciona 'entre'."""
        if self.operator_cb.get() == 'entre':
            self.value2_label.pack(side=tk.LEFT, padx=(5, 5))
            self.value2_entry.pack(side=tk.LEFT, padx=(0, 5))
        else:
            self.value2_label.pack_forget()
            self.value2_entry.pack_forget()
            
    def _actualizar_estado_botones(self, hay_datos):
        """Habilita o deshabilita los botones según si hay datos cargados."""
        estado = "normal" if hay_datos else "disabled"
        self.reset_button.config(state=estado)
        self.filter_button.config(state=estado)
        self.save_button.config(state=estado)
        self.save_rsn_button.config(state=estado)
        self.filter_column_cb.config(state=estado)
        self.operator_cb.config(state=estado)
        self.value1_entry.config(state=estado)
        self.value2_entry.config(state=estado)

    def _crear_estilos(self):
        """Define los estilos personalizados para los widgets usando ttk.Style."""
        style = ttk.Style(self)
        style.theme_use('clam')

        style.configure("Main.TFrame", background=COLOR_FONDO)
        style.configure("Title.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO, anchor="center")
        style.configure("Path.TLabel", background=COLOR_FONDO, foreground="#555555", font=("Helvetica", 10))
        style.configure("Filter.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO, font=("Helvetica", 11))

        style.configure(
            "TButton",
            font=FONT_BOTON,
            background=COLOR_ACCENT_PEACH,
            foreground=COLOR_TEXTO,
            borderwidth=1,
            bordercolor=COLOR_SECONDARY,
            focusthickness=0,
            padding=(10, 8)
        )
        style.map("TButton", background=[('active', COLOR_ACCENT_LIGHT)])

        style.configure("Accent.TButton", foreground="#ffffff", background=COLOR_ACCENT_MAIN)
        style.map("Accent.TButton", background=[('active', '#D17A22')])
        style.configure("Treeview.Heading", font=("Helvetica", 12, "bold"))
        style.configure("Treeview", rowheight=28, font=("Helvetica", 11))


if __name__ == "__main__":
    # --- Bloque para probar la ventana de forma independiente ---
    # Esto no se ejecutará cuando el archivo sea importado por otra aplicación.
    root = tk.Tk()
    root.title("Ventana Principal de Prueba")
    
    def open_filter_window():
        DataFilterApp(master=root)

    ttk.Button(root, text="Abrir Ventana de Filtro", command=open_filter_window).pack(pady=50, padx=50)
    root.mainloop()