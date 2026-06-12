import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import os
import json
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# Importar la lógica de cálculo
from scaling.time_history_scaler import escalar_espectros

# --- Estilos ---
COLOR_FONDO = "#f0f0f0"
COLOR_ACCENT_MAIN = "#EDB648"
COLOR_ACCENT_PEACH = "#EAE0CC"
COLOR_TEXTO = "#333333"
FONT_BOTON = ("Helvetica", 11, "bold")

class TimeHistoryScalingWindow(tk.Toplevel):
    """
    Ventana para la funcionalidad de "Escalado de Aceleraciones a Espectro de Diseño".
    """
    def __init__(self, master=None):
        super().__init__(master)
        self.title("Escalado para Análisis Tiempo Historia")
        self.geometry("1200x800")
        self.configure(bg=COLOR_FONDO)

        self.ruta_espectros = tk.StringVar()
        self.config_file_path = "scaling_params.json"
        initial_params = self._cargar_parametros_iniciales()
        self.parametros_e030 = {key: tk.DoubleVar(value=val) for key, val in initial_params.items()}
        self.escala_var = tk.StringVar(value="normal") # Opción de escala
        self.ultimos_resultados = None # Para guardar los últimos resultados para exportar
        self.ultima_figura = None # Para guardar la última figura para ver en ventana externa

        self.crear_widgets()
        self.estilizar_widgets()
        self._actualizar_estado_botones() # Deshabilitar botones al inicio

    def crear_widgets(self):
        # --- Layout principal ---
        main_frame = ttk.Frame(self, style="Main.TFrame")
        main_frame.pack(fill="both", expand=True, padx=15, pady=15)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=3)
        main_frame.rowconfigure(1, weight=1)

        # --- Panel de Controles (Izquierda) ---
        controles_frame = ttk.Frame(main_frame, style="Controls.TFrame", padding=15)
        controles_frame.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 10))

        # --- Panel de Gráfica (Derecha) ---
        self.grafica_frame = ttk.Frame(main_frame, style="Main.TFrame")
        self.grafica_frame.grid(row=1, column=1, sticky="nsew")
        self.canvas = None

        # --- Título y Ruta (Arriba) ---
        titulo_frame = ttk.Frame(main_frame, style="Main.TFrame")
        titulo_frame.grid(row=0, column=1, sticky="new", pady=(0, 10))
        titulo_frame.columnconfigure(0, weight=1)

        titulo_label = ttk.Label(titulo_frame, text="Visor de Espectros Escalados", font=("Helvetica", 16, "bold"), style="Title.TLabel")
        titulo_label.grid(row=0, column=0, sticky="w")

        ruta_label_title = ttk.Label(titulo_frame, text="Carpeta de Espectros:", font=("Helvetica", 10, "bold"), style="Path.TLabel")
        ruta_label_title.grid(row=1, column=0, sticky="w", pady=(10, 0))
        ruta_label = ttk.Label(titulo_frame, textvariable=self.ruta_espectros, style="Path.TLabel", wraplength=600)
        ruta_label.grid(row=2, column=0, sticky="ew")

        # --- Contenido del Panel de Controles ---
        # 1. Carga de Datos
        datos_labelframe = ttk.LabelFrame(controles_frame, text="1. Carga de Datos", padding=10)
        datos_labelframe.pack(fill="x", pady=(0, 15))

        btn_cargar_datos = ttk.Button(datos_labelframe, text="📂 Cargar Carpeta de Espectros", command=self.cargar_carpeta_espectros)
        btn_cargar_datos.pack(fill="x", pady=5)

        # 2. Parámetros Norma E.030
        params_labelframe = ttk.LabelFrame(controles_frame, text="2. Parámetros Norma E.030", padding=10)
        params_labelframe.pack(fill="x", pady=(0, 15))

        # Organizar los parámetros en una cuadrícula para ahorrar espacio vertical
        items = list(self.parametros_e030.items())
        for i, (key, var) in enumerate(items):
            row, col = divmod(i, 2) # 2 columnas de parámetros
            label_text = f"Factor {key}:" if len(key) == 1 else f"{key}:"
            ttk.Label(params_labelframe, text=label_text).grid(row=row, column=col*2, sticky="w", pady=2, padx=(0,2))
            entry = ttk.Entry(params_labelframe, textvariable=var, width=10)
            entry.grid(row=row, column=col*2 + 1, sticky="ew", pady=2, padx=(0, 10))
        
        params_labelframe.columnconfigure(1, weight=1)
        params_labelframe.columnconfigure(3, weight=1)

        # 3. Guardar/Cargar Parámetros
        io_params_labelframe = ttk.LabelFrame(controles_frame, text="3. Gestión de Parámetros", padding=10)
        io_params_labelframe.pack(fill="x", pady=(0, 20))

        btn_guardar_params = ttk.Button(io_params_labelframe, text="💾 Guardar Parámetros", command=self.guardar_parametros)
        btn_guardar_params.pack(fill="x", pady=5)

        btn_cargar_params = ttk.Button(io_params_labelframe, text="📥 Cargar Parámetros", command=self.cargar_parametros)
        btn_cargar_params.pack(fill="x", pady=5)

        # 4. Opciones de Gráfico
        grafico_opts_labelframe = ttk.LabelFrame(controles_frame, text="4. Opciones de Gráfico", padding=10)
        grafico_opts_labelframe.pack(fill="x", pady=(0, 15))
        
        ttk.Radiobutton(grafico_opts_labelframe, text="Escala Normal", variable=self.escala_var, value="normal").pack(anchor="w", padx=5)
        ttk.Radiobutton(grafico_opts_labelframe, text="Escala Logarítmica", variable=self.escala_var, value="log").pack(anchor="w", padx=5)

        # 5. Acción Principal
        accion_labelframe = ttk.LabelFrame(controles_frame, text="5. Acción", padding=15)
        accion_labelframe.pack(fill="x")

        self.btn_escalar = ttk.Button(accion_labelframe, text="📈 Escalar y Graficar", command=self.iniciar_escalado, style="Accent.TButton")
        self.btn_escalar.pack(fill="x", ipady=8, pady=(0, 5))

        self.btn_exportar = ttk.Button(accion_labelframe, text="💾 Exportar a XLSX", command=self.exportar_resultados, padding=(8, 4))
        self.btn_exportar.pack(fill="x", pady=(0, 5))

        self.btn_ver_externo = ttk.Button(accion_labelframe, text="🖥️ Ver en Ventana", command=self.ver_grafica_externa, padding=(8, 4))
        self.btn_ver_externo.pack(fill="x")

    def _actualizar_estado_botones(self):
        """Habilita o deshabilita botones según el estado."""
        estado_accion = "normal" if self.ultimos_resultados else "disabled"
        self.btn_exportar.config(state=estado_accion)
        self.btn_ver_externo.config(state=estado_accion)

    def estilizar_widgets(self):
        style = ttk.Style(self)
        style.theme_use('clam')

        style.configure("Main.TFrame", background=COLOR_FONDO)
        style.configure("Controls.TFrame", background="#e0e0e0", borderwidth=1, relief="solid")
        style.configure("Title.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO)
        style.configure("Path.TLabel", background=COLOR_FONDO, foreground="#555555")
        style.configure("TLabelFrame", background=COLOR_FONDO, bordercolor="#cccccc")
        style.configure("TLabelFrame.Label", background=COLOR_FONDO, foreground=COLOR_TEXTO, font=("Helvetica", 10, "bold"))

        style.configure("TButton", font=FONT_BOTON, background=COLOR_ACCENT_PEACH, foreground=COLOR_TEXTO, borderwidth=1, focusthickness=0, padding=(8, 6))
        style.map("TButton", background=[('active', '#d0c5b0')])

        style.configure("Accent.TButton", font=FONT_BOTON, foreground="#ffffff", background=COLOR_ACCENT_MAIN)
        style.map("Accent.TButton", background=[('active', '#D17A22')])

    def cargar_carpeta_espectros(self):
        ruta = filedialog.askdirectory(title="Seleccione la carpeta con los Espectros de Respuesta")
        if ruta:
            self.ruta_espectros.set(os.path.normpath(ruta))

    def guardar_parametros(self):
        """Guarda los parámetros actuales en un archivo JSON."""
        try:
            params_to_save = {key: var.get() for key, var in self.parametros_e030.items()}
            with open(self.config_file_path, 'w') as f:
                json.dump(params_to_save, f, indent=4)
            messagebox.showinfo("Éxito", f"Parámetros guardados en '{self.config_file_path}'.")
        except Exception as e:
            messagebox.showerror("Error al Guardar", f"No se pudieron guardar los parámetros: {e}")

    def cargar_parametros(self):
        """Carga los parámetros desde un archivo JSON."""
        if not os.path.exists(self.config_file_path):
            messagebox.showwarning("Archivo no encontrado", f"No se encontró el archivo '{self.config_file_path}'.\nGuarde primero los parámetros para crearlo.")
            return
        try:
            with open(self.config_file_path, 'r') as f:
                params_loaded = json.load(f)
            for key, value in params_loaded.items():
                if key in self.parametros_e030:
                    self.parametros_e030[key].set(value)
            messagebox.showinfo("Éxito", "Parámetros cargados correctamente.")
        except Exception as e:
            messagebox.showerror("Error al Cargar", f"No se pudieron cargar los parámetros: {e}")

    def _cargar_parametros_iniciales(self):
        """Carga los parámetros desde JSON al iniciar, o usa valores por defecto."""
        defaults = {
            'Z': 0.45, 'U': 1.0, 'S': 1.0, 
            'Tp': 0.4, 'Tl': 2.5, 'R': 1.0, 'T': 1.0
        }
        if not os.path.exists(self.config_file_path):
            return defaults
        try:
            with open(self.config_file_path, 'r') as f:
                params_cargados = json.load(f)
            return {**defaults, **params_cargados} # Combina cargados con defaults por si faltan claves
        except (json.JSONDecodeError, TypeError):
            return defaults

    def preguntar_formato_y_direccion(self):
        """
        Pregunta al usuario el formato de los datos (Nacional/Internacional)
        y la dirección (EW/NS) si es internacional.
        """
        # Ventana para elegir formato
        formato_win = tk.Toplevel(self)
        formato_win.title("Seleccionar Formato")
        formato_win.geometry("350x150")
        formato_win.transient(self)
        formato_win.grab_set()
        
        ttk.Label(formato_win, text="¿En qué formato están sus datos?", font=("Helvetica", 11)).pack(pady=10)
        
        formato_var = tk.StringVar()
        
        def on_select():
            formato_win.destroy()

        ttk.Radiobutton(formato_win, text="Nacional (un archivo con EW, NS, UD)", variable=formato_var, value="nacional").pack(anchor="w", padx=20)
        ttk.Radiobutton(formato_win, text="Internacional (archivos separados por dirección)", variable=formato_var, value="internacional").pack(anchor="w", padx=20)
        
        ttk.Button(formato_win, text="Aceptar", command=on_select).pack(pady=10)
        
        self.wait_window(formato_win)
        formato = formato_var.get()

        if not formato:
            return None, None # El usuario cerró la ventana

        # Se pregunta la dirección tanto para nacional como para internacional
        direccion_prompt_text = (
            "Para el formato Nacional, indique con qué dirección se calculará el SRSS (EW o NS):" 
            if formato == 'nacional' else 
            "Para el formato Internacional, ingrese la dirección a usar (EW o NS):"
        )
        
        direccion = simpledialog.askstring("Seleccionar Dirección", 
                                           direccion_prompt_text,
                                           parent=self)

        if not direccion: # El usuario canceló el diálogo de dirección
            return None, None

        if direccion.upper() not in ["EW", "NS"]:
            messagebox.showerror("Dirección Inválida", "Debe ingresar 'EW' o 'NS'.")
            return None, None
        
        direccion = direccion.upper()

        return formato, direccion

    def iniciar_escalado(self):
        """
        Función principal que recolecta datos, llama a la lógica y muestra el gráfico.
        """
        # 1. Validar ruta de espectros
        ruta_espectros = self.ruta_espectros.get()
        if not ruta_espectros or not os.path.isdir(ruta_espectros):
            messagebox.showerror("Error", "Por favor, seleccione una carpeta válida con espectros.")
            return

        # 2. Preguntar formato y dirección
        formato, direccion = self.preguntar_formato_y_direccion()
        if not formato:
            return # El usuario canceló

        # 3. Recolectar parámetros de la GUI
        try:
            params = {key: var.get() for key, var in self.parametros_e030.items()}
        except tk.TclError as e:
            messagebox.showerror("Error de Parámetro", f"Valor inválido en los parámetros de la norma E.030.\nPor favor, revise los campos.\n\nError: {e}")
            return

        # 4. Llamar a la lógica de cálculo en segundo plano
        try:
            resultados = escalar_espectros(
                ruta_espectros=ruta_espectros,
                parametros_e030=params,
                formato_datos=formato,
                direccion_internacional=direccion
            )
            if resultados is None:
                # La función de escalado ya debería haber mostrado un error específico.
                return

        except Exception as e:
            messagebox.showerror("Error en el Cálculo", f"Ocurrió un error inesperado durante el escalado: {e}")
            import traceback
            traceback.print_exc()
            return

        # 5. Graficar los resultados
        self.graficar_resultados(resultados, params)
        
        self.ultimos_resultados = resultados
        self._actualizar_estado_botones()

        # 6. Guardar parámetros para la próxima vez
        self.guardar_parametros()

    def graficar_resultados(self, resultados, params):
        """
        Dibuja los resultados del escalado en el canvas de la ventana.
        """
        if self.canvas:
            self.canvas.get_tk_widget().destroy()

        fig, ax = plt.subplots(figsize=(10, 7))

        # Extraer datos de los resultados
        periodos = resultados['periodos']
        sa_srss = resultados['sa_srss']
        sa_diseno = resultados['sa_diseno']
        sa_escalado = resultados['sa_escalado']
        rango_inicial = resultados['rango_inicial']
        rango_final = resultados['rango_final']

        # Graficar las curvas
        ax.plot(periodos, sa_srss, label='Sa_SRSS (Raíz Cuadrada Suma de Cuadrados)', color='#1f77b4', linestyle='--')
        ax.plot(periodos, sa_diseno, label='Sa_E.Diseño (Espectro de Diseño E.030)', color='#d62728', linewidth=2)
        ax.plot(periodos, sa_escalado, label='Espectro Escalado (Sa_SRSS * FA)', color='#2ca02c', linewidth=2.5)

        # Graficar las líneas verticales del rango de evaluación
        ax.axvline(x=rango_inicial, color='#ff7f0e', linestyle=':', linewidth=2, label=f'Rango Inicial (0.2*T = {rango_inicial:.2f}s)')
        ax.axvline(x=rango_final, color='#9467bd', linestyle=':', linewidth=2, label=f'Rango Final (1.5*T = {rango_final:.2f}s)')

        # Configuración del gráfico
        ax.set_xlabel("Periodo (s)", fontsize=12)
        ax.set_ylabel("Aceleración Espectral, Sa (cm/s²)", fontsize=12)
        ax.set_title("Análisis de Escalado de Espectros", fontsize=14, weight='bold')
        ax.legend(fontsize=10)
        ax.grid(True, which="both", linestyle='--', linewidth=0.5)
        
        if self.escala_var.get() == 'log':
            ax.set_xscale('log')
            ax.set_yscale('log')

        # Añadir texto con el Factor de Escala (FA)
        fa = resultados['factor_escala']
        ax.text(0.95, 0.95, f'Factor de Escala (FA) = {fa:.4f}',
                transform=ax.transAxes, fontsize=12,
                verticalalignment='top', horizontalalignment='right',
                bbox=dict(boxstyle='round,pad=0.5', fc='yellow', alpha=0.6))

        fig.tight_layout()

        # Mostrar en la GUI
        self.canvas = FigureCanvasTkAgg(fig, master=self.grafica_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        # Guardar la figura para la opción "Ver en ventana externa"
        self.ultima_figura = fig

    def ver_grafica_externa(self):
        """Muestra la última gráfica en una ventana externa de Matplotlib."""
        if self.ultima_figura:
            # Clona la figura para evitar conflictos con Tkinter
            nueva_figura = plt.figure()
            ax_old = self.ultima_figura.axes[0]
            ax_new = nueva_figura.add_subplot(111)

            # Copiar líneas de plot
            for line in ax_old.get_lines():
                ax_new.plot(line.get_xdata(), line.get_ydata(),
                            label=line.get_label(), color=line.get_color(),
                            linestyle=line.get_linestyle(), linewidth=line.get_linewidth())
            
            # Copiar líneas verticales (axvline) que no están en get_lines()
            # ax.lines contiene todas, incluidas las de axvline
            for line in ax_old.lines:
                 # Usamos np.array_equal para evitar el ValueError por broadcasting.
                 # Esta es una forma segura de comprobar si la línea es una axvline por defecto.
                 is_axvline = np.array_equal(line.get_ydata(), [0, 1])
                 if is_axvline and len(line.get_xdata()) == 2 and line.get_xdata()[0] == line.get_xdata()[1]:
                     ax_new.axvline(x=line.get_xdata()[0], label=line.get_label(), 
                                    color=line.get_color(), linestyle=line.get_linestyle(), 
                                    linewidth=line.get_linewidth())
            
            # Copiar texto (Factor de Escala)
            for text in ax_old.texts:
                bbox_patch = text.get_bbox_patch()
                bbox_props = None
                if bbox_patch:
                    bbox_props = dict(boxstyle=bbox_patch.get_boxstyle(),
                                      fc=bbox_patch.get_facecolor(),
                                      alpha=bbox_patch.get_alpha())
                ax_new.text(text.get_position()[0], text.get_position()[1], text.get_text(),
                            transform=ax_new.transAxes, fontsize=text.get_fontsize(),
                            verticalalignment=text.get_verticalalignment(),
                            horizontalalignment=text.get_horizontalalignment(),
                            bbox=bbox_props)

            ax_new.set(xlabel=ax_old.get_xlabel(), ylabel=ax_old.get_ylabel(), title=ax_old.get_title(),
                       xscale=ax_old.get_xscale(), yscale=ax_old.get_yscale())
            ax_new.grid(True, which="both", linestyle='--', linewidth=0.5)
            ax_new.legend(fontsize=10)
            nueva_figura.tight_layout()
            plt.show()
        else:
            messagebox.showinfo("Sin Gráfica", "Primero debes generar una gráfica para poder verla en una ventana externa.")

    def exportar_resultados(self):
        """
        Guarda los datos del último escalado en un archivo Excel.
        """
        if not self.ultimos_resultados:
            messagebox.showwarning("Sin Datos", "Primero debe realizar un cálculo para poder exportar los resultados.")
            return

        ruta_archivo = filedialog.asksaveasfilename(
            title="Guardar datos de escalado como Excel",
            defaultextension=".xlsx",
            filetypes=[("Archivos Excel", "*.xlsx"), ("Todos los archivos", "*.*")]
        )

        if not ruta_archivo:
            return

        try:
            # --- Hoja 1: Resultados de Escalado ---
            df_resultados = pd.DataFrame({
                'Periodo(s)': self.ultimos_resultados['periodos'],
                'Sa_SRSS': self.ultimos_resultados['sa_srss'],
                'Sa_E.Diseño': self.ultimos_resultados['sa_diseno'],
                'Sa_Escalado': self.ultimos_resultados['sa_escalado']
            })

            # --- Hoja 2: Parámetros de Entrada ---
            params = self.ultimos_resultados['parametros_e030']
            params['Factor de Escala (FA)'] = self.ultimos_resultados['factor_escala']
            params['Rango Inicial (s)'] = self.ultimos_resultados['rango_inicial']
            params['Rango Final (s)'] = self.ultimos_resultados['rango_final']
            df_params = pd.DataFrame(list(params.items()), columns=['Parámetro', 'Valor'])

            # --- Hoja 3: Aceleraciones Originales ---
            df_originales = pd.DataFrame({'Periodo(s)': self.ultimos_resultados['periodos']})
            
            # El diccionario 'aceleraciones_originales' contiene {nombre_archivo: [array_aceleraciones]}
            aceleraciones_originales = self.ultimos_resultados.get('aceleraciones_originales', {})
            
            for nombre_archivo, aceleraciones in aceleraciones_originales.items():
                # Asegurarse de que la longitud coincida con los periodos de referencia
                if len(aceleraciones) == len(df_originales):
                    df_originales[f'Sa_{nombre_archivo}'] = aceleraciones
                else:
                    # Si hay una discrepancia de longitud, se rellena con NaN para no romper el DataFrame
                    temp_series = pd.Series(aceleraciones, name=f'Sa_{nombre_archivo}')
                    df_originales = pd.concat([df_originales, temp_series], axis=1)

            # --- Guardar todo en un solo archivo Excel con múltiples hojas ---
            with pd.ExcelWriter(ruta_archivo, engine='openpyxl') as writer:
                df_params.to_excel(writer, sheet_name='Parámetros y Resultados', index=False)
                df_resultados.to_excel(writer, sheet_name='Resultados de Escalado', index=False)
                if not df_originales.empty:
                    df_originales.to_excel(writer, sheet_name='Aceleraciones Originales', index=False)

                # Ajustar el ancho de las columnas para una mejor visualización
                for sheet_name in writer.sheets:
                    worksheet = writer.sheets[sheet_name]
                    for column in worksheet.columns:
                        max_length = 0
                        column_letter = column[0].column_letter
                        for cell in column:
                            try:
                                if len(str(cell.value)) > max_length:
                                    max_length = len(str(cell.value))
                            except:
                                pass
                        adjusted_width = (max_length + 2)
                        worksheet.column_dimensions[column_letter].width = adjusted_width

            # Mensaje de éxito y opción para abrir el archivo
            if messagebox.askyesno("Exportación Exitosa", f"Los datos se han guardado correctamente en:\n{ruta_archivo}\n\n¿Desea abrir el archivo ahora?"):
                os.startfile(ruta_archivo)
        except Exception as e:
            messagebox.showerror("Error de Exportación", f"No se pudo guardar el archivo.\nError: {e}")