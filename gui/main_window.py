import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import numpy as np
import threading
import queue
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import matplotlib.pyplot as plt

# Importar componentes usando rutas absolutas desde la raíz del proyecto
from processing.spectrum_calculator import calculate_and_save_spectrum
from gui.filter_window import DataFilterApp
from gui.ida_scaling_window import IdaScalingWindow
from gui.time_history_scaling_window import TimeHistoryScalingWindow
from gui.ida_plotter_window import IDAPlotterWindow
from gui.fragility_curves_window import FragilityCurvesWindow
from gui.stera3d_window import Stera3dWindow
from analysis.seismic_analyzer import analizar_datos, exportar_a_xlsx


# --- Estilos para la interfaz ---
# Paleta de colores proporcionada
COLOR_FONDO = "#f0f0f0"      # Blanco
COLOR_ACCENT_LIGHT = "#B0D0D3" # Rosa claro (para hover/activo)
COLOR_SECONDARY = "#B0D0D3"  # Azul grisáceo (para bordes/texto secundario)
COLOR_ACCENT_MAIN = "#EDB648" # Rosa oscuro (para botón principal)
COLOR_ACCENT_PEACH = "#EAE0CC"  # Durazno (para botones estándar)
COLOR_TEXTO = "#333333"      # Texto oscuro para legibilidad

FONT_PRINCIPAL = ("Helvetica", 12)
FONT_BOTON = ("Helvetica", 12, "bold")

class MainApplicationWindow:
    """
    Ventana principal que actúa como un centro de lanzamiento para las diferentes
    funcionalidades de la aplicación.
    """
    def __init__(self, root):
        self.root = root
        self.root.title("Analizador Sísmico Bendezú")
        self.root.geometry("800x650")
        self.root.configure(bg=COLOR_FONDO)
        self.root.resizable(False, False)

        self._crear_estilos()
        self._crear_widgets()

    def _crear_estilos(self):
        style = ttk.Style(self.root)
        style.theme_use('clam')
        style.configure("Main.TFrame", background=COLOR_FONDO)
        style.configure("Title.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO, font=("Helvetica", 22, "bold"))
        style.configure("Header.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO, font=("Helvetica", 16, "bold"))
        style.configure(
            "Menu.TButton",
            font=("Helvetica", 14, "bold"),
            padding=(20, 15),
            background=COLOR_ACCENT_PEACH,
            foreground=COLOR_TEXTO
        )
        style.map("Menu.TButton", background=[('active', COLOR_ACCENT_LIGHT)])

    def _crear_widgets(self):
        main_frame = ttk.Frame(self.root, style="Main.TFrame", padding=40)
        main_frame.pack(fill="both", expand=True)

        titulo_label = ttk.Label(main_frame, text="Analizador Sísmico", style="Title.TLabel")
        titulo_label.pack(pady=(0, 30))

        # --- Botones del Menú Principal ---
        btn_analisis_procesamiento = ttk.Button(
            main_frame,
            text="Análisis y Procesamiento",
            command=self.abrir_analisis_procesamiento,
            style="Menu.TButton"
        )
        btn_analisis_procesamiento.pack(fill="x", pady=10)

        btn_analisis_th = ttk.Button(
            main_frame,
            text="Escalamiento para el Análisis Tiempo Historia",
            command=self.abrir_analisis_tiempo_historia,
            style="Menu.TButton"
        )
        btn_analisis_th.pack(fill="x", pady=10)

        btn_ida = ttk.Button(
            main_frame,
            text="Escalamiento para el Análisis Dinámico Incremental",
            command=self.abrir_analisis_ida,
            style="Menu.TButton"
        )
        btn_ida.pack(fill="x", pady=10)

        btn_stera3d = ttk.Button(
            main_frame,
            text="STERA3D",
            command=self.abrir_stera3d,
            style="Menu.TButton"
        )
        btn_stera3d.pack(fill="x", pady=10)

        btn_ida_plotter = ttk.Button(
            main_frame,
            text="Curvas IDA",
            command=self.abrir_ida_plotter,
            style="Menu.TButton"
        )
        btn_ida_plotter.pack(fill="x", pady=10)

        btn_fragility = ttk.Button(
            main_frame,
            text="Curvas de Fragilidad",
            command=self.abrir_fragility_curves,
            style="Menu.TButton"
        )
        btn_fragility.pack(fill="x", pady=10)

    def abrir_analisis_procesamiento(self):
        AnalysisProcessingWindow(master=self.root)

    def abrir_analisis_tiempo_historia(self):
        TimeHistoryScalingWindow(master=self.root)

    def abrir_analisis_ida(self):
        IdaScalingWindow(master=self.root)

    def abrir_stera3d(self):
        Stera3dWindow(master=self.root)

    def abrir_ida_plotter(self):
        IDAPlotterWindow(master=self.root)

    def abrir_fragility_curves(self):
        # Intentar obtener la ruta de la última ventana IDA, si existe
        ida_window = None
        for w in self.root.winfo_children():
            if isinstance(w, IDAPlotterWindow):
                ida_window = w
                break
        FragilityCurvesWindow(master=self.root, ida_window_ref=ida_window)

    def placeholder_function(self):
        messagebox.showinfo("Función no implementada", "Esta funcionalidad se agregará en una futura versión.")

class AnalizadorSismicoApp:
    """
    Clase renombrada a MainApplicationWindow. Esta clase ahora es un alias
    para mantener la compatibilidad con `main.py`.
    """
    def __init__(self, root):
        MainApplicationWindow(root)

class AnalysisProcessingWindow(tk.Toplevel):
    """
    Ventana para la funcionalidad de "Análisis y Procesamiento".
    Este era el contenido original de AnalizadorSismicoApp.
    """
    def __init__(self, master=None):
        """
        Inicializa la aplicación, configura la ventana y crea los widgets.
        """
        super().__init__(master)
        self.configurar_ventana()
        self.ruta_datos_internacionales = tk.StringVar()
        self.ruta_datos_nacionales = tk.StringVar()
        self.ruta_entrada_at2 = tk.StringVar()
        self.ruta_procesados_at2 = tk.StringVar()
        self.ruta_exportacion_xlsx = tk.StringVar()
        
        # Atributos para guardar las rutas completas
        self._full_path_intl = ""
        self._full_path_nac = ""

        # Atributos para almacenar los datos del último análisis
        self.datos_intl_analizados = None
        self.datos_pu_analizados = None
        self.periodos_analizados = None
        self.datos_estadisticos_analizados = None

        # Atributos para las opciones de estadísticas
        self.mostrar_maximo = tk.BooleanVar(value=False)
        self.mostrar_media = tk.BooleanVar(value=False)
        self.mostrar_p84 = tk.BooleanVar(value=False)
        self.mostrar_p5 = tk.BooleanVar(value=False)

        self.crear_menu()
        self.crear_estilos()

        # --- Frame para controles (botones y selección) ---
        controles_frame = ttk.Frame(self, padding="20 20 10 10", style="Main.TFrame")
        controles_frame.pack(side="top", fill="x")

        # --- Frame para la gráfica ---
        self.frame_grafico = ttk.Frame(self, style="Main.TFrame")
        self.frame_grafico.pack(side="bottom", fill="both", expand=True) # Usar pack y expandir

        # --- Título y descripción ---
        titulo_label = ttk.Label(
            controles_frame,
            text="Análisis Comparativo de Espectros de Respuesta",
            font=("Helvetica", 18, "bold"),
            style="Title.TLabel"
        )
        titulo_label.pack(pady=(0, 16))

        # --- Frame para mostrar rutas seleccionadas ---
        frame_rutas = ttk.Frame(controles_frame, style="Main.TFrame")
        frame_rutas.pack(fill="x", pady=5)
        frame_rutas.columnconfigure(1, weight=1)

        label_intl_title = ttk.Label(frame_rutas, text="📁 Ruta Aceleraciones Interancionales:", style="Path.TLabel", font=("Helvetica", 10, "bold"))
        label_intl_title.grid(row=0, column=0, padx=(0, 5), sticky="w")
        label_intl = ttk.Label(frame_rutas, textvariable=self.ruta_datos_internacionales, style="Path.TLabel", wraplength=800)
        label_intl.grid(row=0, column=1, sticky="ew")

        label_nac_title = ttk.Label(frame_rutas, text="📁 Ruta Espectro de Peligro Uniforme:", style="Path.TLabel", font=("Helvetica", 10, "bold"))
        label_nac_title.grid(row=1, column=0, padx=(0, 5), sticky="w")
        label_nac = ttk.Label(frame_rutas, textvariable=self.ruta_datos_nacionales, style="Path.TLabel", wraplength=800)
        label_nac.grid(row=1, column=1, sticky="ew")

        label_at2_in_title = ttk.Label(frame_rutas, text="📁 Entrada Procesador AT2:", style="Path.TLabel", font=("Helvetica", 10, "bold"))
        label_at2_in_title.grid(row=2, column=0, padx=(0, 5), sticky="w")
        label_at2_in = ttk.Label(frame_rutas, textvariable=self.ruta_entrada_at2, style="Path.TLabel", wraplength=800)
        label_at2_in.grid(row=2, column=1, sticky="ew")

        label_at2_out_title = ttk.Label(frame_rutas, text="📁 Salida Procesador AT2:", style="Path.TLabel", font=("Helvetica", 10, "bold"))
        label_at2_out_title.grid(row=3, column=0, padx=(0, 5), sticky="w")
        label_at2_out = ttk.Label(frame_rutas, textvariable=self.ruta_procesados_at2, style="Path.TLabel", wraplength=800)
        label_at2_out.grid(row=3, column=1, sticky="ew")

        label_xlsx_title = ttk.Label(frame_rutas, text="📁 Salida Exportación XLSX:", style="Path.TLabel", font=("Helvetica", 10, "bold"))
        label_xlsx_title.grid(row=4, column=0, padx=(0, 5), sticky="w")
        label_xlsx = ttk.Label(frame_rutas, textvariable=self.ruta_exportacion_xlsx, style="Path.TLabel", wraplength=800)
        label_xlsx.grid(row=4, column=1, sticky="ew")

        # --- Botones de acción ---
        self.crear_botones_accion(controles_frame)

        self.canvas = None
        self.ultima_figura = None

    def configurar_ventana(self):
        """Configura los parámetros básicos de la ventana principal."""
        self.title("Análisis y Procesamiento Comparativo de Espectros")
        # Obtener tamaño de pantalla
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        # Calcular ancho (2/3 de la pantalla) y alto (95% de la pantalla)
        width = int(screen_width * 2 / 3)
        height = int(screen_height * 0.95)
        # Centrar la ventana
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.configure(bg=COLOR_FONDO)
        # Hacer la ventana no redimensionable verticalmente
        self.resizable(True, False)

    def crear_menu(self):
        """Crea la barra de menú superior de la aplicación."""
        menu_bar = tk.Menu(self)
        self.config(menu=menu_bar)

        # Definir una fuente más grande para los menús para mejorar la visibilidad
        MENU_FONT = ("Helvetica", 14, "bold")
        MENU_ITEM_FONT = ("Helvetica", 11)

        # --- Menú "Cargar Datos" ---
        menu_cargar = tk.Menu(menu_bar, tearoff=0, font=MENU_ITEM_FONT)
        menu_bar.add_cascade(label="📁Cargar Datos", menu=menu_cargar, font=MENU_FONT)
        menu_cargar.add_command(label="📁Aceleraciones Internacionales", command=self.seleccionar_ruta_internacional)
        menu_cargar.add_command(label="📁Espectros de Peligro Uniforme", command=self.seleccionar_ruta_nacional)

        # --- Menú "Periodos de Retorno" ---
        self.periodos_retornos = {
            100: tk.BooleanVar(value=True), 475: tk.BooleanVar(value=True),
            1000: tk.BooleanVar(value=True), 2475: tk.BooleanVar(value=True)
        }
        menu_periodos = tk.Menu(menu_bar, tearoff=0, font=MENU_ITEM_FONT)
        menu_bar.add_cascade(label="⏳Periodos de Retorno", menu=menu_periodos, font=MENU_FONT)
        for periodo, var in self.periodos_retornos.items():
            menu_periodos.add_checkbutton(label=f"⏳{periodo} años", variable=var)

        # --- Menú "Opciones de Escala" ---
        self.escala_var = tk.StringVar(value="normal")
        menu_escala = tk.Menu(menu_bar, tearoff=0, font=MENU_ITEM_FONT)
        menu_bar.add_cascade(label="📈Opciones de Escala", menu=menu_escala, font=MENU_FONT)
        menu_escala.add_radiobutton(label="📈Escala Normal", variable=self.escala_var, value="normal")
        menu_escala.add_radiobutton(label="📈Escala Logarítmica", variable=self.escala_var, value="log")

        # --- Menú "Estadísticas" ---
        menu_stats = tk.Menu(menu_bar, tearoff=0, font=MENU_ITEM_FONT)
        menu_bar.add_cascade(label="📊Estadísticas", menu=menu_stats, font=MENU_FONT)
        menu_stats.add_checkbutton(label="📊Máximo", variable=self.mostrar_maximo)
        menu_stats.add_checkbutton(label="📊Media", variable=self.mostrar_media)
        menu_stats.add_checkbutton(label="📊Percentil 84%", variable=self.mostrar_p84)
        menu_stats.add_checkbutton(label="📊Percentil 5%", variable=self.mostrar_p5)

        # --- Menú "Filtrar" ---
        menu_bar.add_command(label="🔎Filtrar", command=self.abrir_ventana_filtrado, font=MENU_FONT)        

        # --- Menús de Acción y Ayuda ---
        menu_bar.add_command(label="⚙️ Procesar Registros AT2", command=self.procesar_archivos_at2, font=MENU_FONT)
        menu_bar.add_command(label="Exportar a XLSX", command=self.exportar_datos, font=MENU_FONT)
        menu_bar.add_command(label="📄 INFO", command=self.mostrar_info, font=MENU_FONT)

    def crear_estilos(self):
        """Define los estilos personalizados para los widgets usando ttk.Style."""
        style = ttk.Style(self)
        style.theme_use('clam') # 'clam' es un tema base bueno para personalizar

        # Estilo para el frame principal
        style.configure("Main.TFrame", background=COLOR_FONDO)

        # Estilo para las etiquetas de título y texto
        style.configure("Title.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO, anchor="center")
        style.configure("Path.TLabel", background=COLOR_FONDO, foreground="#555555", font=("Helvetica", 10))

        # Estilo para los botones estándar
        # Usamos el color durazno como fondo
        style.configure(
            "TButton",
            font=FONT_BOTON,
            background=COLOR_ACCENT_PEACH,
            foreground=COLOR_TEXTO,
            borderwidth=1,
            bordercolor=COLOR_SECONDARY,
            focusthickness=0, # Elimina el feo borde de foco por defecto
            padding=(10, 8)
        )
        # Usamos el rosa claro para el estado activo/hover
        style.map("TButton", background=[('active', COLOR_ACCENT_LIGHT)])
        
        # Estilo especial para el botón principal (de análisis)
        # Usamos el rosa oscuro como color principal
        style.configure(
            "Accent.TButton",
            foreground="#ffffff",
            background=COLOR_ACCENT_MAIN
        )
        style.map("Accent.TButton", background=[('active', '#D17A22')]) # Un tono más oscuro para hover

        # Estilo para los checkboxes
        style.configure(
            "TCheckbutton",
            background=COLOR_FONDO,
            foreground=COLOR_TEXTO,
            font=FONT_PRINCIPAL
        )

    def crear_botones_accion(self, parent):
        """Crea los botones de acción principales en el frame proporcionado."""
        frame_botones_accion = ttk.Frame(parent, style="Main.TFrame")
        frame_botones_accion.pack(pady=(10, 8), fill="x")

        # Configurar 4 columnas equiespaciadas
        frame_botones_accion.columnconfigure(0, weight=1) # Columna para Analizar
        frame_botones_accion.columnconfigure(1, weight=1) # Columna para Limpiar
        frame_botones_accion.columnconfigure(2, weight=1) # Columna para Ver en Ventana

        # Botón Comparar y Analizar
        boton_analizar = ttk.Button(
            frame_botones_accion,
            text="▶ Comparar y Analizar",
            command=self.comparar_y_analizar,
            style="Accent.TButton",
            padding=(15, 10)
        )
        boton_analizar.grid(row=0, column=0, padx=5, sticky="ew")

        # Botón Limpiar Gráfica
        boton_limpiar = ttk.Button(
            frame_botones_accion,
            text=" 🗑️Limpiar Gráfica",
            command=self.limpiar_grafica,
            style="TButton",
            padding=(15, 10)
        )
        boton_limpiar.grid(row=0, column=1, padx=5, sticky="ew")

        # Botón Ver Gráfica en Ventana Externa
        boton_ver_externo = ttk.Button(
            frame_botones_accion,
            text="🖥️Ver en Ventana",
            command=self.ver_grafica_externa,
            style="TButton",
            padding=(15, 10)
        )
        boton_ver_externo.grid(row=0, column=2, padx=5, sticky="ew")


    def seleccionar_ruta(self, variable_ruta, titulo_dialogo):
        """
        Abre un diálogo para seleccionar una carpeta y guarda la ruta.
        Args:
            variable_ruta (tk.StringVar): La variable donde se guardará la ruta.
            titulo_dialogo (str): El título para la ventana de diálogo.
        """
        ruta_seleccionada = filedialog.askdirectory(title=titulo_dialogo)
        if ruta_seleccionada:
            display_path = os.path.normpath(ruta_seleccionada)
            variable_ruta.set(display_path)
            # Guardamos la ruta completa internamente
            if variable_ruta == self.ruta_datos_internacionales:
                self._full_path_intl = ruta_seleccionada
            else:
                self._full_path_nac = ruta_seleccionada

    def seleccionar_ruta_internacional(self):
        """Función específica para el botón de datos internacionales."""
        self.seleccionar_ruta(self.ruta_datos_internacionales, "Selecciona la carpeta de Aceleraciones Internacionales")

    def seleccionar_ruta_nacional(self):
        """Función específica para el botón de datos nacionales."""
        self.seleccionar_ruta(self.ruta_datos_nacionales, "Selecciona la carpeta de Espectros de Peligro Uniforme")

    def abrir_ventana_filtrado(self):
        """
        Abre la aplicación de filtrado de datos en una nueva ventana (Toplevel).
        """
        # Para que la ventana de filtro funcione correctamente al ser importada,
        # debemos pasarle la ruta de la carpeta raíz del proyecto.
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        DataFilterApp(master=self.root, project_root=project_root)

    def mostrar_info(self):
        """
        Abre una ventana para mostrar el contenido del archivo 'read me.txt'.
        """
        # Asumimos que 'read me.txt' está en el mismo directorio que el script.
        try:
            # Obtenemos la ruta del directorio donde se ejecuta el script
            # __file__ es la ruta del script actual.
            script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            readme_path = os.path.join(script_dir, "read me.txt")

            with open(readme_path, 'r', encoding='utf-8') as f:
                info_content = f.read()

            # Crear una nueva ventana Toplevel
            info_window = tk.Toplevel(self)
            info_window.title("Información de la Aplicación")
            info_window.geometry("700x550")
            info_window.configure(bg=COLOR_FONDO)
            info_window.transient(self)
            info_window.grab_set()

            # Frame para el texto y scrollbar
            text_frame = ttk.Frame(info_window, padding=(15, 15, 15, 5))
            text_frame.pack(fill="both", expand=True)

            text_widget = tk.Text(
                text_frame, wrap="word", font=("Helvetica", 11), bg="#ffffff",
                padx=10, pady=10, borderwidth=1, relief="solid"
            )
            scrollbar = ttk.Scrollbar(text_frame, command=text_widget.yview)
            text_widget.config(yscrollcommand=scrollbar.set)

            scrollbar.pack(side="right", fill="y")
            text_widget.pack(side="left", fill="both", expand=True)

            text_widget.insert("1.0", info_content)
            text_widget.config(state="disabled") # Hacer el texto de solo lectura

            # Botón para cerrar la ventana de información
            boton_cerrar = ttk.Button(info_window, text="Cerrar", command=info_window.destroy, style="TButton")
            boton_cerrar.pack(pady=(0, 10))

        except FileNotFoundError:
            messagebox.showerror("Archivo no encontrado", f"No se pudo encontrar el archivo 'read me.txt'.\nAsegúrate de que esté en el mismo directorio que la aplicación.")
        except Exception as e:
            messagebox.showerror("Error", f"Ocurrió un error al leer el archivo de información: {e}")

    def _show_progress_window(self, cancel_event, pause_event):
        """Crea y muestra la ventana de progreso."""
        progress_window = tk.Toplevel(self)
        progress_window.title("Procesando Registros...")
        progress_window.geometry("500x200")
        progress_window.transient(self)
        progress_window.grab_set()
        progress_window.resizable(False, False)

        # --- Widgets ---
        main_frame = ttk.Frame(progress_window, padding=20)
        main_frame.pack(fill="both", expand=True)

        self.progress_label = ttk.Label(main_frame, text="Iniciando...", font=("Helvetica", 10))
        self.progress_label.pack(pady=(0, 5), anchor="w")

        self.progress_bar = ttk.Progressbar(main_frame, orient="horizontal", length=460, mode="determinate")
        self.progress_bar.pack(pady=10)

        self.file_label = ttk.Label(main_frame, text="", font=("Helvetica", 9), foreground="gray")
        self.file_label.pack(pady=(5, 15), anchor="w")

        # --- Botones de control ---
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill="x")

        def toggle_pause():
            if pause_event.is_set(): # Si está corriendo (set), lo pausamos (clear)
                pause_event.clear()
                pause_button.config(text="▶ Reanudar")
            else: # Si está pausado (cleared), lo reanudamos (set)
                pause_event.set()
                pause_button.config(text="‖ Pausar")

        def cancel_process():
            if messagebox.askyesno("Cancelar Proceso", "¿Estás seguro de que quieres cancelar el cálculo?"):
                cancel_event.set()
                progress_window.destroy()

        pause_button = ttk.Button(button_frame, text="⏸ Pausar", command=toggle_pause)
        pause_button.pack(side="left", expand=True, padx=5)

        cancel_button = ttk.Button(button_frame, text="❌ Cancelar", command=cancel_process, style="Accent.TButton")
        cancel_button.pack(side="right", expand=True, padx=5)

        progress_window.protocol("WM_DELETE_WINDOW", cancel_process) # Manejar cierre de ventana

        return progress_window

    def _update_progress(self, progress_window, progress_queue):
        """Revisa la cola de progreso y actualiza la UI."""
        try:
            msg = progress_queue.get_nowait()
            status = msg.get('status')

            if status == 'progress':
                current = msg['current']
                total = msg['total']
                filename = msg['filename']
                
                progress_value = (current / total) * 100
                self.progress_bar['value'] = progress_value
                self.progress_label.config(text=f"Procesando archivo {current+1} de {total}...")
                self.file_label.config(text=filename)

            elif status == 'done':
                progress_window.destroy()
                total = msg['total']
                output_folder = msg['output_folder']
                errors = msg.get('errors', [])
                if not errors:
                    if messagebox.askyesno("Proceso Completado", f"Se procesaron {total} archivos exitosamente.\n\n¿Deseas abrir la carpeta de resultados?"):
                        try:
                            os.startfile(output_folder)
                        except Exception as e:
                            messagebox.showwarning("Error al abrir carpeta", f"No se pudo abrir la carpeta automáticamente.\n\nPuedes encontrar los archivos en:\n{output_folder}\n\nError: {e}")
                else:
                    num_errors = len(errors)
                    error_summary = "\n".join(errors[:5]) # Mostrar los primeros 5 errores
                    if num_errors > 5: error_summary += f"\n... y {num_errors - 5} más." # No mostrar todos los errores si son demasiados
                    messagebox.showwarning("Proceso Completado con Errores", f"Se procesaron {total} archivos, pero se encontraron {num_errors} errores.\n\nResumen de errores:\n{error_summary}")
                return  # Detener el bucle de actualización

            elif status == 'cancelled':
                messagebox.showinfo("Proceso Cancelado", "La operación fue cancelada por el usuario.")
                return

            elif status == 'error':
                progress_window.destroy()
                messagebox.showerror("Error en el Procesamiento", msg['message'])
                return

        except queue.Empty:
            pass # No hay mensajes nuevos, seguir esperando

        progress_window.after(100, lambda: self._update_progress(progress_window, progress_queue))

    def procesar_archivos_at2(self):
        """
        Orquesta el proceso de cálculo de espectros desde archivos .AT2.
        Ejecuta el cálculo en un hilo separado para no congelar la GUI.
        """
        input_folder = filedialog.askdirectory(title="Selecciona la carpeta con los archivos .AT2 de entrada")
        if not input_folder:
            return
        self.ruta_entrada_at2.set(os.path.normpath(input_folder))

        output_folder = filedialog.askdirectory(title="Selecciona la carpeta donde se guardarán los espectros (.csv)")
        if not output_folder:
            return
        self.ruta_procesados_at2.set(os.path.normpath(output_folder))

        # --- Configuración para el hilo y la comunicación ---
        progress_queue = queue.Queue()
        cancel_event = threading.Event()
        pause_event = threading.Event()
        pause_event.set() # Inicia en estado "corriendo" (set)

        # --- Mostrar la ventana de progreso ---
        progress_window = self._show_progress_window(cancel_event, pause_event)

        # --- Iniciar el hilo de cálculo ---
        args = (input_folder, output_folder, np.logspace(np.log10(0.05), np.log10(20.0), num=201), 0.05, 0.1, 25.0, 4, progress_queue, cancel_event, pause_event)
        thread = threading.Thread(target=calculate_and_save_spectrum, args=args, daemon=True)
        thread.start()

        # --- Iniciar el monitoreo de la cola de progreso ---
        self._update_progress(progress_window, progress_queue)

    def comparar_y_analizar(self):
        """
        Llama a la función de análisis y muestra la gráfica en la app.
        """
        ruta_intl = self._full_path_intl
        ruta_nac = self._full_path_nac
        if not ruta_intl or not ruta_nac:
            messagebox.showwarning(
                "Faltan Datos",
                "Por favor, selecciona las carpetas para los datos tanto nacionales como internacionales."
            )
            return

        periodos = [p for p, v in self.periodos_retornos.items() if v.get()]
        if not periodos:
            messagebox.showwarning(
                "Sin selección",
                "Selecciona al menos un periodo de retorno para comparar."
            )
            return

        escala = self.escala_var.get()
        # Recoger las opciones de estadísticas
        estadisticas = {
            'max': self.mostrar_maximo.get(),
            'mean': self.mostrar_media.get(),
            'p84': self.mostrar_p84.get(),
            'p5': self.mostrar_p5.get()
        }

        # Crear la figura y el eje para la gráfica
        fig, ax = plt.subplots(figsize=(10, 6))

        # Llamar a la función de análisis pasándole el eje y la escala
        datos_intl, datos_pu, datos_estadisticos = analizar_datos(ruta_intl, ruta_nac, periodos, ax=ax, escala=escala, estadisticas=estadisticas)
        
        # Guardar los datos procesados para poder exportarlos
        self.datos_intl_analizados = datos_intl
        self.datos_pu_analizados = datos_pu
        self.periodos_analizados = periodos
        self.datos_estadisticos_analizados = datos_estadisticos

        # Guardar la figura para la opción "Ver en ventana externa"
        self.ultima_figura = fig

        # Mostrar la gráfica en el frame de la aplicación
        if self.canvas:
            self.canvas.get_tk_widget().destroy()
        
        self.canvas = FigureCanvasTkAgg(fig, master=self.frame_grafico)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def limpiar_grafica(self):
        """Elimina la gráfica actual del frame y los datos almacenados."""
        if self.canvas:
            self.canvas.get_tk_widget().destroy()
            self.canvas = None
        self.ultima_figura = None
        self.datos_intl_analizados = None
        self.datos_pu_analizados = None
        self.periodos_analizados = None
        self.datos_estadisticos_analizados = None

    def ver_grafica_externa(self):
        """Muestra la última gráfica en una ventana externa de Matplotlib."""
        if self.ultima_figura:
            # Clona la figura para evitar conflictos con Tkinter
            nueva_figura = plt.figure()
            for ax_old in self.ultima_figura.axes:
                ax_new = nueva_figura.add_subplot(111)
                for line in ax_old.get_lines():
                    ax_new.plot(
                        line.get_xdata(),
                        line.get_ydata(),
                        label=line.get_label(),
                        color=line.get_color(),
                        linestyle=line.get_linestyle(),
                        linewidth=line.get_linewidth(),
                        alpha=line.get_alpha()
                    )
                ax_new.set_xscale(ax_old.get_xscale())
                ax_new.set_yscale(ax_old.get_yscale())
                ax_new.set_xlabel(ax_old.get_xlabel())
                ax_new.set_ylabel(ax_old.get_ylabel())
                ax_new.set_title(ax_old.get_title())
                ax_new.grid(True, which="both", ls="--", alpha=0.5)
                ax_new.legend(fontsize=8)
            nueva_figura.tight_layout()
            plt.show()
        else:
            messagebox.showinfo("Sin gráfica", "Primero genera una gráfica para poder verla en ventana externa.")

    def exportar_datos(self):
        """
        Abre un diálogo para guardar los datos analizados en un archivo CSV.
        """
        # 1. Verificar si hay datos para exportar
        if not self.datos_intl_analizados and not self.datos_pu_analizados:
            messagebox.showwarning(
                "Sin Datos para Exportar",
                "Primero debes 'Escalar y Analizar' los datos antes de poder exportarlos."
            )
            return

        # 2. Abrir el diálogo para guardar el archivo
        ruta_archivo = filedialog.asksaveasfilename(
            title="Guardar datos como Excel",
            defaultextension=".xlsx",
            filetypes=[("Archivos Excel", "*.xlsx"), ("Todos los archivos", "*.*")]
        )

        # 3. Si el usuario seleccionó una ruta, proceder con la exportación
        if ruta_archivo:
            self.ruta_exportacion_xlsx.set(os.path.normpath(ruta_archivo))
            exito, mensaje = exportar_a_xlsx(
                ruta_archivo,
                self.datos_intl_analizados,
                self.datos_pu_analizados,
                self.periodos_analizados,
                self.datos_estadisticos_analizados
            )

            # 4. Mostrar mensaje de éxito o error
            if exito:
                if messagebox.askyesno("Exportación Exitosa", f"{mensaje}\n\n¿Desea abrir el archivo ahora?"):
                    os.startfile(ruta_archivo)
            else:
                messagebox.showerror("Error de Exportación", mensaje)
# --- Fin del código ---
