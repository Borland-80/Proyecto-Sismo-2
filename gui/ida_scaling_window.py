import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import os
import json
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl.utils import get_column_letter
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# Importar la lógica de cálculo
from scaling.ida_scaler import escalar_para_ida, exportar_datos_txt

# --- Estilos ---
COLOR_FONDO = "#f0f0f0"
COLOR_ACCENT_MAIN = "#EDB648"
COLOR_ACCENT_PEACH = "#EAE0CC"
COLOR_TEXTO = "#333333"
FONT_BOTON = ("Helvetica", 11, "bold")

class IdaScalingWindow(tk.Toplevel):
    """
    Ventana para la funcionalidad de "Escalamiento para el Análisis Dinámico Incremental (IDA)".
    """
    def __init__(self, master=None):
        super().__init__(master)
        self.title("Escalamiento para Análisis Dinámico Incremental (IDA)")
        self.geometry("1200x800")
        self.configure(bg=COLOR_FONDO)

        self.ruta_pseudo_aceleraciones = tk.StringVar()
        self.ruta_repo_aceleraciones = tk.StringVar()
        self.config_file_path = "ida_scaling_params.json"
        initial_params = self._cargar_parametros_iniciales()
        self.parametros_e030 = {key: tk.DoubleVar(value=val) for key, val in initial_params.items()}
        self.escala_var = tk.StringVar(value="normal")
        self.ultimos_resultados = None
        self.ultima_figura = None

        self.crear_widgets()
        self.estilizar_widgets()
        self._actualizar_estado_botones()

    def crear_widgets(self):
        main_frame = ttk.Frame(self, style="Main.TFrame")
        main_frame.pack(fill="both", expand=True, padx=15, pady=15)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=3)
        main_frame.rowconfigure(1, weight=1)

        controles_frame = ttk.Frame(main_frame, style="Controls.TFrame", padding=15)
        controles_frame.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 10))

        self.grafica_frame = ttk.Frame(main_frame, style="Main.TFrame")
        self.grafica_frame.grid(row=1, column=1, sticky="nsew")
        self.canvas = None

        titulo_frame = ttk.Frame(main_frame, style="Main.TFrame")
        titulo_frame.grid(row=0, column=1, sticky="new", pady=(0, 10))
        titulo_frame.columnconfigure(0, weight=1)

        titulo_label = ttk.Label(titulo_frame, text="Visor de Espectros Escalados para IDA", font=("Helvetica", 16, "bold"), style="Title.TLabel")
        titulo_label.grid(row=0, column=0, sticky="w")

        ruta_pseudo_label_title = ttk.Label(titulo_frame, text="Carpeta de Pseudo Aceleraciones:", font=("Helvetica", 10, "bold"), style="Path.TLabel")
        ruta_pseudo_label_title.grid(row=1, column=0, sticky="w", pady=(5, 0))
        ruta_pseudo_label = ttk.Label(titulo_frame, textvariable=self.ruta_pseudo_aceleraciones, style="Path.TLabel", wraplength=600)
        ruta_pseudo_label.grid(row=2, column=0, sticky="ew")

        ruta_repo_label_title = ttk.Label(titulo_frame, text="Carpeta de Aceleraciones de Repositorio:", font=("Helvetica", 10, "bold"), style="Path.TLabel")
        ruta_repo_label_title.grid(row=3, column=0, sticky="w", pady=(5, 0))
        ruta_repo_label = ttk.Label(titulo_frame, textvariable=self.ruta_repo_aceleraciones, style="Path.TLabel", wraplength=600)
        ruta_repo_label.grid(row=4, column=0, sticky="ew")

        # --- Contenido del Panel de Controles ---
        datos_labelframe = ttk.LabelFrame(controles_frame, text="1. Carga de Datos", padding=10)
        datos_labelframe.pack(fill="x", pady=(0, 15))
        btn_cargar_datos = ttk.Button(datos_labelframe, text="📂 Cargar Aceleraciones", command=self.cargar_carpetas_aceleraciones)
        btn_cargar_datos.pack(fill="x", pady=5)

        params_labelframe = ttk.LabelFrame(controles_frame, text="2. Parámetros Norma E.030", padding=10)
        params_labelframe.pack(fill="x", pady=(0, 15))
        items = list(self.parametros_e030.items())
        for i, (key, var) in enumerate(items):
            row, col = divmod(i, 2)
            label_text = f"Factor {key}:" if len(key) == 1 else f"{key}:"
            ttk.Label(params_labelframe, text=label_text).grid(row=row, column=col*2, sticky="w", pady=2, padx=(0,2))
            entry = ttk.Entry(params_labelframe, textvariable=var, width=10)
            entry.grid(row=row, column=col*2 + 1, sticky="ew", pady=2, padx=(0, 10))
        params_labelframe.columnconfigure(1, weight=1)
        params_labelframe.columnconfigure(3, weight=1)

        io_params_labelframe = ttk.LabelFrame(controles_frame, text="3. Gestión de Parámetros", padding=10)
        io_params_labelframe.pack(fill="x", pady=(0, 20))
        btn_guardar_params = ttk.Button(io_params_labelframe, text="💾 Guardar Parámetros", command=self.guardar_parametros)
        btn_guardar_params.pack(fill="x", pady=5)
        btn_cargar_params = ttk.Button(io_params_labelframe, text="📥 Cargar Parámetros", command=self.cargar_parametros)
        btn_cargar_params.pack(fill="x", pady=5)

        grafico_opts_labelframe = ttk.LabelFrame(controles_frame, text="4. Opciones de Gráfico", padding=10)
        grafico_opts_labelframe.pack(fill="x", pady=(0, 15))
        ttk.Radiobutton(grafico_opts_labelframe, text="Escala Normal", variable=self.escala_var, value="normal").pack(anchor="w", padx=5)
        ttk.Radiobutton(grafico_opts_labelframe, text="Escala Logarítmica", variable=self.escala_var, value="log").pack(anchor="w", padx=5)

        accion_labelframe = ttk.LabelFrame(controles_frame, text="5. Acción", padding=15)
        accion_labelframe.pack(fill="x")
        self.btn_escalar = ttk.Button(accion_labelframe, text="📈 Escalar y Graficar", command=self.iniciar_escalado, style="Accent.TButton")
        self.btn_escalar.pack(fill="x", ipady=8, pady=(0, 5))

        # Frame para los botones de exportación para una mejor organización
        export_frame = ttk.Frame(accion_labelframe, style="Controls.TFrame")
        export_frame.pack(fill="x", pady=(5, 0))
        export_frame.columnconfigure((0, 1), weight=1)

        self.btn_exportar_xlsx = ttk.Button(export_frame, text="💾 XLSX", command=self.exportar_resultados_xlsx)
        self.btn_exportar_xlsx.grid(row=0, column=0, sticky="ew", padx=(0, 2))
        self.btn_exportar_pseudo_txt = ttk.Button(export_frame, text="📄 Pseudo TXT", command=self.exportar_pseudo_aceleraciones_txt)
        self.btn_exportar_pseudo_txt.grid(row=1, column=0, sticky="ew", padx=(0, 2), pady=(2,0))
        self.btn_exportar_repo_txt = ttk.Button(export_frame, text="📄 Repo TXT", command=self.exportar_repo_aceleraciones_txt)
        self.btn_exportar_repo_txt.grid(row=1, column=1, sticky="ew", padx=(2, 0), pady=(2,0))

        self.btn_ver_externo = ttk.Button(accion_labelframe, text="🖥️ Ver en Ventana", command=self.ver_grafica_externa, padding=(8, 4))
        self.btn_ver_externo.pack(fill="x")

    def _actualizar_estado_botones(self):
        estado_accion = "normal" if self.ultimos_resultados else "disabled"
        self.btn_exportar_xlsx.config(state=estado_accion)
        self.btn_exportar_pseudo_txt.config(state=estado_accion)
        self.btn_exportar_repo_txt.config(state=estado_accion)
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

    def cargar_carpetas_aceleraciones(self):
        ruta_pseudo = filedialog.askdirectory(title="1. Seleccione la carpeta con las Pseudo Aceleraciones (Espectros)")
        if not ruta_pseudo:
            messagebox.showinfo("Cancelado", "No se seleccionó la carpeta de Pseudo Aceleraciones.")
            return
        self.ruta_pseudo_aceleraciones.set(os.path.normpath(ruta_pseudo))

        ruta_repo = filedialog.askdirectory(title="2. Seleccione la carpeta con las Aceleraciones de Repositorio (Originales)")
        if not ruta_repo:
            messagebox.showinfo("Cancelado", "No se seleccionó la carpeta de Aceleraciones de Repositorio.")
            self.ruta_repo_aceleraciones.set("") # Limpiar si cancela
        else:
            self.ruta_repo_aceleraciones.set(os.path.normpath(ruta_repo))

    def guardar_parametros(self):
        try:
            params_to_save = {key: var.get() for key, var in self.parametros_e030.items()}
            with open(self.config_file_path, 'w') as f:
                json.dump(params_to_save, f, indent=4)
            messagebox.showinfo("Éxito", f"Parámetros guardados en '{self.config_file_path}'.")
        except Exception as e:
            messagebox.showerror("Error al Guardar", f"No se pudieron guardar los parámetros: {e}")

    def cargar_parametros(self):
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
        defaults = {'Z': 0.45, 'U': 1.0, 'S': 1.0, 'Tp': 0.4, 'Tl': 2.5, 'R': 1.0, 'T': 0.311}
        if not os.path.exists(self.config_file_path):
            return defaults
        try:
            with open(self.config_file_path, 'r') as f:
                params_cargados = json.load(f)
            return {**defaults, **params_cargados}
        except (json.JSONDecodeError, TypeError):
            return defaults

    def preguntar_formato_y_direccion(self):
        formato_win = tk.Toplevel(self)
        formato_win.title("Seleccionar Formato")
        formato_win.geometry("400x150")
        formato_win.transient(self)
        formato_win.grab_set()
        ttk.Label(formato_win, text="¿En qué formato están sus datos de aceleración?", font=("Helvetica", 11)).pack(pady=10)
        formato_var = tk.StringVar()
        def on_select():
            formato_win.destroy()
        ttk.Radiobutton(formato_win, text="Nacional (un archivo con EW, NS, UD)", variable=formato_var, value="nacional").pack(anchor="w", padx=20)
        ttk.Radiobutton(formato_win, text="Internacional (archivos separados por dirección)", variable=formato_var, value="internacional").pack(anchor="w", padx=20)
        ttk.Button(formato_win, text="Aceptar", command=on_select).pack(pady=10)
        self.wait_window(formato_win)
        formato = formato_var.get()
        if not formato: return None, None

        direccion_prompt_text = "Seleccione la componente a escalar (EW o NS):"
        direccion = simpledialog.askstring("Seleccionar Componente", direccion_prompt_text, parent=self)
        if not direccion or direccion.upper() not in ["EW", "NS"]:
            messagebox.showerror("Componente Inválida", "Debe ingresar 'EW' o 'NS'.")
            return None, None
        return formato, direccion.upper()

    def iniciar_escalado(self):
        ruta_pseudo = self.ruta_pseudo_aceleraciones.get()
        ruta_repo = self.ruta_repo_aceleraciones.get()

        if not ruta_pseudo or not os.path.isdir(ruta_pseudo):
            messagebox.showerror("Error", "Por favor, seleccione una carpeta válida para las Pseudo Aceleraciones.")
            return
        
        if not ruta_repo:
            messagebox.showwarning("Advertencia", "No se seleccionó una carpeta de Aceleraciones de Repositorio. Solo se escalarán y graficarán las Pseudo Aceleraciones.")

        formato, direccion = self.preguntar_formato_y_direccion()
        if not formato: return

        try:
            params = {key: var.get() for key, var in self.parametros_e030.items()}
        except tk.TclError as e:
            messagebox.showerror("Error de Parámetro", f"Valor inválido en los parámetros de la norma E.030.\nError: {e}")
            return

        try:
            resultados = escalar_para_ida(
                ruta_pseudo_aceleraciones=ruta_pseudo,
                parametros_e030=params,
                ruta_repo_aceleraciones=ruta_repo,
                formato_datos=formato,
                direccion_componente=direccion
            )
            if resultados is None: return
        except Exception as e:
            messagebox.showerror("Error en el Cálculo", f"Ocurrió un error inesperado durante el escalado: {e}")
            import traceback
            traceback.print_exc()
            return

        self.graficar_resultados(resultados)
        self.ultimos_resultados = resultados
        self.ultimos_resultados['formato'] = formato
        self.ultimos_resultados['direccion'] = direccion
        self.ultimos_resultados['hay_repo_aceleraciones'] = bool(ruta_repo)
        self._actualizar_estado_botones()
        self.guardar_parametros()

    def graficar_resultados(self, resultados):
        if self.canvas:
            self.canvas.get_tk_widget().destroy()

        fig, ax = plt.subplots(figsize=(10, 7))

        periodos = resultados['periodos']
        sa_diseno = resultados['espectro_diseno']
        sismos_escalados = resultados['sismos_escalados']
        punto_escalado = resultados['punto_escalado']

        # Graficar espectro de diseño
        ax.plot(periodos, sa_diseno, label='Espectro de Diseño E.030', color='#d62728', linewidth=2.5, zorder=10)

        # Graficar cada sismo escalado
        # Usamos un solo color gris claro para todos los sismos escalados para no saturar la gráfica.
        for i, (nombre, sa_escalado) in enumerate(sismos_escalados.items()):
            ax.plot(periodos, sa_escalado, alpha=0.6, color='#cccccc', zorder=5)

        # Marcar el punto de escalado
        ax.plot(punto_escalado['periodo'], punto_escalado['sa_objetivo'], 'ko', markersize=4, zorder=11, label=f"Punto de Escalado (T={punto_escalado['periodo']:.3f}s)")

        ax.set_xlabel("Periodo (s)", fontsize=12)
        ax.set_ylabel("Aceleración Espectral, Sa (cm/s²)", fontsize=12)
        ax.set_title("Escalamiento de Espectros para Análisis Dinámico Incremental (IDA)", fontsize=14, weight='bold')
        ax.legend(fontsize=8)
        ax.grid(True, which="both", linestyle='--', linewidth=0.5)
        
        if self.escala_var.get() == 'log':
            ax.set_xscale('log')
            ax.set_yscale('log')

        fig.tight_layout()

        self.canvas = FigureCanvasTkAgg(fig, master=self.grafica_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.ultima_figura = fig

    def ver_grafica_externa(self):
        if self.ultima_figura:
            # Clonar la figura para evitar conflictos con Tkinter y el error de la ventana en blanco
            nueva_figura = plt.figure()
            ax_old = self.ultima_figura.axes[0]
            ax_new = nueva_figura.add_subplot(111)

            # Copiar todas las líneas (plots, axvline, etc.)
            for line in ax_old.lines:
                ax_new.plot(line.get_xdata(), line.get_ydata(),
                            label=line.get_label(), color=line.get_color(),
                            linestyle=line.get_linestyle(), linewidth=line.get_linewidth(),
                            marker=line.get_marker(), markersize=line.get_markersize(),
                            alpha=line.get_alpha(), zorder=line.get_zorder())

            # Copiar propiedades del eje
            ax_new.set(
                xlabel=ax_old.get_xlabel(),
                ylabel=ax_old.get_ylabel(),
                title=ax_old.get_title(),
                xscale=ax_old.get_xscale(),
                yscale=ax_old.get_yscale()
            )
            
            ax_new.grid(True, which="both", linestyle='--', linewidth=0.5)
            ax_new.legend(fontsize=8)
            nueva_figura.tight_layout()
            plt.show()
        else:
            messagebox.showinfo("Sin Gráfica", "Primero debes generar una gráfica.")

    def exportar_resultados_xlsx(self):
        if not self.ultimos_resultados:
            messagebox.showwarning("Sin Datos", "Primero debe realizar un cálculo para poder exportar.")
            return

        ruta_archivo = filedialog.asksaveasfilename(
            title="Guardar datos de escalado IDA como Excel",
            defaultextension=".xlsx",
            filetypes=[("Archivos Excel", "*.xlsx")]
        )
        if not ruta_archivo: return

        def auto_adjust_column_width(df, writer, sheet_name):
            """Ajusta el ancho de las columnas en una hoja de Excel."""
            worksheet = writer.sheets[sheet_name]
            for idx, col in enumerate(df.columns):
                series = df[col]
                max_len = max((
                    series.astype(str).map(len).max(),
                    len(str(series.name))
                )) + 2
                column_letter = get_column_letter(idx + 1)
                worksheet.column_dimensions[column_letter].width = max_len

        try:
            with pd.ExcelWriter(ruta_archivo, engine='openpyxl') as writer:
                # --- Hoja 1: Resumen y Parámetros ---
                params = self.ultimos_resultados['parametros_e030'].copy()
                punto_esc = self.ultimos_resultados['punto_escalado']
                params[f"Periodo de Escalado Objetivo"] = punto_esc['periodo']
                params[f"Sa Objetivo en T={punto_esc['periodo']:.3f}s"] = punto_esc['sa_objetivo']
                df_params = pd.DataFrame(list(params.items()), columns=['Parámetro', 'Valor'])
                df_factores = pd.DataFrame(list(self.ultimos_resultados['factores_escala'].items()), columns=['Archivo', 'Factor de Escala (F)'])
                
                # Escribir ambos DataFrames en la misma hoja
                df_params.to_excel(writer, sheet_name='Resumen y Parámetros', index=False, startrow=0)
                df_factores.to_excel(writer, sheet_name='Resumen y Parámetros', index=False, startrow=len(df_params) + 2)
                auto_adjust_column_width(df_params, writer, 'Resumen y Parámetros')

                # --- Hoja 2: Pseudo-Aceleraciones Escaladas ---
                df_escalados = pd.DataFrame({'Periodo(s)': self.ultimos_resultados['periodos']})
                df_escalados['Sa_Diseño_E030'] = self.ultimos_resultados['espectro_diseno']
                for nombre, data in self.ultimos_resultados['sismos_escalados'].items():
                    df_escalados[f'Sa_Esc_{nombre}'] = data
                df_escalados.to_excel(writer, sheet_name='Pseudo-Aceleraciones Escaladas', index=False)

                # --- Hoja 3: Pseudo-Aceleraciones Originales ---
                df_originales = pd.DataFrame({'Periodo(s)': self.ultimos_resultados['periodos']})
                for nombre, data in self.ultimos_resultados['pseudo_aceleraciones_originales'].items():
                    df_originales[f'Sa_Orig_{nombre}'] = data
                df_originales.to_excel(writer, sheet_name='Pseudo-Aceleraciones Originales', index=False)
                
                # --- Hoja 4: Aceleraciones de Repositorio Escaladas ---
                if self.ultimos_resultados.get('repo_aceleraciones_escaladas'):
                    df_repo_esc = pd.DataFrame.from_dict(self.ultimos_resultados['repo_aceleraciones_escaladas'], orient='index').transpose()
                    df_repo_esc.to_excel(writer, sheet_name='Repo Aceleraciones Escaladas', index=False)

                # --- Hoja 5: Aceleraciones de Repositorio Originales ---
                if self.ultimos_resultados.get('repo_aceleraciones_originales'):
                    df_repo_orig = pd.DataFrame.from_dict(self.ultimos_resultados['repo_aceleraciones_originales'], orient='index').transpose()
                    df_repo_orig.to_excel(writer, sheet_name='Repo Aceleraciones Originales', index=False)

            if messagebox.askyesno("Exportación Exitosa", f"Los datos se han guardado en:\n{ruta_archivo}\n\n¿Desea abrir el archivo?"):
                os.startfile(ruta_archivo)
        except Exception as e:
            messagebox.showerror("Error de Exportación", f"No se pudo guardar el archivo Excel.\nError: {e}")

    def _exportar_txt_base(self, tipo_dato, titulo_carpeta, necesita_dt_usuario):
        if not self.ultimos_resultados:
            messagebox.showwarning("Sin Datos", "Primero debe realizar un cálculo para poder exportar.")
            return

        datos_a_exportar = self.ultimos_resultados.get(tipo_dato)
        if not datos_a_exportar:
            messagebox.showwarning("Sin Datos", f"No se encontraron datos para '{titulo_carpeta}'.\nAsegúrese de haber cargado la carpeta correspondiente y realizado el cálculo.")
            return

        dt = 0.0 # Valor por defecto
        if necesita_dt_usuario:
            # Solicitar al usuario el intervalo de tiempo (dt) solo si es necesario
            dt = simpledialog.askfloat("Intervalo de Tiempo (dt)", 
                                       "Por favor, ingrese el intervalo de tiempo (dt) en segundos para los registros:",
                                       parent=self, minvalue=0.0)
            
            if dt is None: # El usuario canceló
                return

        ruta_base = filedialog.askdirectory(title=f"Seleccione la carpeta para guardar los archivos TXT de {titulo_carpeta}")
        if not ruta_base: return

        formato = self.ultimos_resultados['formato']
        direccion = self.ultimos_resultados['direccion']
        repo_metadata = self.ultimos_resultados.get('repo_metadata')
        
        ruta_salida, num_guardados = exportar_datos_txt(
            ruta_base=ruta_base,
            datos_escalados=datos_a_exportar,
            formato=formato,
            direccion=direccion,
            dt_general=dt,
            subfolder_prefix=titulo_carpeta,
            repo_metadata=repo_metadata if not necesita_dt_usuario else None
        )

        if ruta_salida:
            msg = f"Se guardaron {num_guardados} archivos de aceleraciones escaladas en la carpeta:\n\n{ruta_salida}\n\n¿Desea abrir esta carpeta?"
            if messagebox.askyesno("Exportación Exitosa", msg):
                os.startfile(ruta_salida)

    def exportar_pseudo_aceleraciones_txt(self):
        """
        Exporta las pseudo-aceleraciones (espectros) escaladas a archivos TXT.
        """
        self._exportar_txt_base(
            tipo_dato='sismos_escalados', 
            titulo_carpeta='Pseudo_Aceleraciones_Escaladas',
            necesita_dt_usuario=True
        )

    def exportar_repo_aceleraciones_txt(self):
        """
        Exporta las aceleraciones de repositorio escaladas a archivos TXT.
        """
        self._exportar_txt_base(
            tipo_dato='repo_aceleraciones_escaladas', 
            titulo_carpeta='Repo_Aceleraciones_Escaladas',
            necesita_dt_usuario=False
        )