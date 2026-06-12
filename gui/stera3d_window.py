import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import shutil
import subprocess
import threading
import queue
from tkinter import simpledialog
# --- Estilos ---
COLOR_FONDO = "#f0f0f0"
COLOR_ACCENT_MAIN = "#EDB648"
COLOR_ACCENT_PEACH = "#EAE0CC"
COLOR_TEXTO = "#333333"
FONT_BOTON = ("Helvetica", 11, "bold")

class Stera3dWindow(tk.Toplevel):
    """
    Ventana para la automatización y gestión de análisis con STERA3D.
    """
    def __init__(self, master=None):
        super().__init__(master)
        self.title("Automatización con STERA3D")
        self.geometry("800x500")
        self.configure(bg=COLOR_FONDO)

        # Rutas importantes del proyecto
        self.project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.stera3d_folder = os.path.join(self.project_root, "STERA3D")
        self.registros_dest_folder = os.path.join(self.stera3d_folder, "Mis_Registros")
        self.stera3d_exe_path = os.path.join(self.stera3d_folder, "App_STERA_3D", "Stera_3D.exe")

        self.crear_widgets()
        self.estilizar_widgets()

    def crear_widgets(self):
        main_frame = ttk.Frame(self, style="Main.TFrame", padding=20)
        main_frame.pack(fill="both", expand=True)

        titulo_label = ttk.Label(main_frame, text="Gestión de Análisis con STERA3D", font=("Helvetica", 16, "bold"), style="Title.TLabel")
        titulo_label.pack(pady=(0, 20))

        # --- Sección 1: Preparación de Registros ---
        registros_labelframe = ttk.LabelFrame(main_frame, text="1. Preparar Registros Sísmicos", padding=15)
        registros_labelframe.pack(fill="x", pady=10)

        info_label = ttk.Label(
            registros_labelframe,
            text="Seleccione la carpeta que contiene las subcarpetas de registros (ej. 'EW' y 'NS').\n"
                 "El programa los organizará en la estructura que STERA3D necesita.",
            justify="left",
            style="Info.TLabel"
        )
        info_label.pack(fill="x", pady=(0, 10))

        btn_organizar = ttk.Button(registros_labelframe, text="📂 Organizar Registros para STERA3D", command=self.organizar_registros)
        btn_organizar.pack(fill="x", ipady=5, pady=5)

        # --- Sección 2: Ejecución de Software ---
        ejecucion_labelframe = ttk.LabelFrame(main_frame, text="2. Ejecutar Software", padding=15)
        ejecucion_labelframe.pack(fill="x", pady=10)

        btn_abrir_stera = ttk.Button(ejecucion_labelframe, text=" Abrir Carpeta de STERA3D", command=self.abrir_stera3d_software)
        btn_abrir_stera.pack(fill="x", ipady=5, pady=5)

        # --- Sección 3: Análisis Automatizado ---
        auto_labelframe = ttk.LabelFrame(main_frame, text="3. Análisis Automatizado", padding=15)
        auto_labelframe.pack(fill="x", pady=10)

        btn_iniciar_analisis = ttk.Button(
            auto_labelframe,
            text="▶️ Iniciar Análisis Automatizado",
            command=self.iniciar_analisis_automatizado
        )
        btn_iniciar_analisis.pack(fill="x", ipady=5, pady=5)

    def estilizar_widgets(self):
        style = ttk.Style(self)
        style.theme_use('clam')

        style.configure("Main.TFrame", background=COLOR_FONDO)
        style.configure("Title.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO)
        style.configure("Info.TLabel", background=COLOR_FONDO, foreground="#555555")
        style.configure("TLabelFrame", background=COLOR_FONDO, bordercolor="#cccccc")
        style.configure("TLabelFrame.Label", background=COLOR_FONDO, foreground=COLOR_TEXTO, font=("Helvetica", 10, "bold"))

        style.configure("TButton", font=FONT_BOTON, background=COLOR_ACCENT_PEACH, foreground=COLOR_TEXTO, borderwidth=1, focusthickness=0, padding=(8, 6))
        style.map("TButton", background=[('active', '#d0c5b0')])

    def organizar_registros(self):
        """
        Lógica para seleccionar una carpeta con registros separados por dirección (EW, NS)
        y organizarlos en la estructura requerida por 'automatizar.py'.
        """
        # Pedir al usuario la carpeta para la dirección EW (X)
        ew_folder = filedialog.askdirectory(title="Seleccione la carpeta con los registros en dirección EW (X)")
        if not ew_folder:
            messagebox.showinfo("Cancelado", "Operación cancelada por el usuario.")
            return

        # Pedir al usuario la carpeta para la dirección NS (Y)
        ns_folder = filedialog.askdirectory(title="Seleccione la carpeta con los registros en dirección NS (Y)")
        if not ns_folder:
            messagebox.showinfo("Cancelado", "Operación cancelada por el usuario.")
            return

        if not os.path.isdir(ew_folder) or not os.path.isdir(ns_folder):
            messagebox.showerror("Carpetas no válidas", "Una o ambas rutas seleccionadas no son carpetas válidas.")
            return

        # Limpiar o crear la carpeta de destino
        if os.path.exists(self.registros_dest_folder):
            shutil.rmtree(self.registros_dest_folder)
        os.makedirs(self.registros_dest_folder)

        def get_base_name(filename):
            """
            Extrae un nombre base normalizado del nombre del archivo para facilitar la coincidencia.
            Ej: "RSN77_SFERN_PUL254_Escalado_EW.txt" -> "rsn77_sfern"
            Ej: "RSN126_GAZLI_GAZ090_Escalado_EW.txt" -> "rsn126_gazli"
            """
            name = os.path.splitext(filename)[0].lower()
            # Eliminar sufijos comunes de dirección y escalado
            for suffix in ["_escalado_ew", "_escalado_ns", "_ew", "_ns", "_ida", "_x", "_y"]:
                name = name.replace(suffix, "")
            
            # Para nombres internacionales que siguen el patrón RSN..._ESTACION_..., 
            # nos quedamos con las dos primeras partes para ignorar el ángulo.
            parts = name.split('_')
            if len(parts) > 2 and parts[0].startswith('rsn'):
                return '_'.join(parts[:2])
            return name

        files_ew = {get_base_name(f): f for f in os.listdir(ew_folder)}
        files_ns = {get_base_name(f): f for f in os.listdir(ns_folder)}

        sismos_completos_keys = set(files_ew.keys()) & set(files_ns.keys())

        sismos_completos = {key: (files_ew[key], files_ns[key]) for key in sismos_completos_keys}

        # Para encontrar los incompletos, consideramos todos los archivos
        all_ew_files = set(os.listdir(ew_folder))
        all_ns_files = set(os.listdir(ns_folder))
        matched_ew = {v[0] for v in sismos_completos.values()} # Archivos EW que sí tuvieron pareja
        matched_ns = {v[1] for v in sismos_completos.values()}
        sismos_incompletos = (all_ew_files - matched_ew) | (all_ns_files - matched_ns)

        if not sismos_completos:
            messagebox.showwarning("Sin Pares", "No se encontró ningún par de sismos (EW y NS) con nombres coincidentes.")
            return

        # Procesar sismos completos
        for sismo_base_name in sismos_completos:
            sismo_dest_folder = os.path.join(self.registros_dest_folder, sismo_base_name.replace(" ", "_"))
            os.makedirs(sismo_dest_folder)

            # Copiar y renombrar archivos
            shutil.copy2(
                os.path.join(ew_folder, sismos_completos[sismo_base_name][0]),
                os.path.join(sismo_dest_folder, "accel_x.txt") # EW -> X
            )
            shutil.copy2(
                os.path.join(ns_folder, sismos_completos[sismo_base_name][1]),
                os.path.join(sismo_dest_folder, "accel_y.txt") # NS -> Y
            )

        # Informar al usuario
        mensaje_final = f"Se organizaron {len(sismos_completos)} sismos correctamente en:\n{self.registros_dest_folder}"
        if sismos_incompletos:
            mensaje_final += "\n\nADVERTENCIA: Los siguientes sismos no tenían su par y fueron omitidos:\n- "
            mensaje_final += "\n- ".join(sismos_incompletos)
            messagebox.showwarning("Proceso Completado con Advertencias", mensaje_final)
        else:
            messagebox.showinfo("Proceso Completado", mensaje_final)

    def abrir_stera3d_software(self):
        """
        Abre la carpeta que contiene el software Stera_3D.exe para que el
        usuario pueda ejecutarlo manualmente.
        """
        stera3d_app_folder = os.path.dirname(self.stera3d_exe_path)

        if not os.path.isdir(stera3d_app_folder):
            messagebox.showerror("Carpeta no encontrada", f"No se pudo encontrar la carpeta de la aplicación en:\n{stera3d_app_folder}")
            return

        try:
            # Usamos startfile para un comportamiento más nativo en Windows
            os.startfile(stera3d_app_folder)
        except Exception as e:
            messagebox.showerror("Error al Abrir Carpeta", f"No se pudo abrir la carpeta.\nError: {e}")

    def _get_power_sets(self):
        """
        Abre diálogos para obtener los conjuntos de factores de amplificación (POWER) del usuario.
        """
        try:
            num_analisis = simpledialog.askinteger(
                "Número de Análisis",
                "¿Cuántos conjuntos de factores de amplificación (POWER) deseas analizar?",
                parent=self, minvalue=1
            )
            if not num_analisis:
                return None

            power_sets = []
            for i in range(num_analisis):
                while True:
                    try:
                        # Usamos un diálogo simple para pedir los 3 valores a la vez
                        prompt = f"Análisis #{i+1}/{num_analisis}\n\n" \
                                 f"Ingresa los factores de amplificación para X, Y, Z separados por comas." \
                                 f"\n\nEjemplo: 1.5, 1.5, 1.0"
                        
                        respuesta = simpledialog.askstring(
                            f"Factores de Amplificación ({i+1}/{num_analisis})",
                            prompt,
                            parent=self
                        )

                        if respuesta is None: # El usuario canceló
                            return None

                        parts = [p.strip() for p in respuesta.replace(" ", "").split(',')]
                        if len(parts) != 3:
                            raise ValueError("Debes ingresar exactamente 3 valores numéricos separados por comas.")

                        px, py, pz = float(parts[0]), float(parts[1]), float(parts[2])
                        power_sets.append((px, py, pz))
                        break # Sale del while si los valores son válidos
                    except ValueError as e:
                        messagebox.showerror("Entrada Inválida", str(e), parent=self)
            return power_sets
        except Exception:
            # Si el usuario cierra el primer diálogo, simpledialog.askinteger devuelve None y puede dar error.
            return None

    def iniciar_analisis_automatizado(self):
        """
        Inicia el proceso de automatización con STERA3D ejecutando el script 'automatizar.py'.
        """
        # 1. Verificar si hay registros preparados para analizar
        if not os.path.exists(self.registros_dest_folder) or not os.listdir(self.registros_dest_folder):
            messagebox.showwarning(
                "Sin Registros",
                "No se encontraron registros en la carpeta 'Mis_Registros'.\n"
                "Por favor, use la opción 'Organizar Registros para STERA3D' primero."
            )
            return

        # 1.5. Obtener los conjuntos de factores de amplificación (POWER)
        power_sets = self._get_power_sets()
        if not power_sets:
            messagebox.showinfo("Cancelado", "Análisis cancelado por el usuario.")
            return

        # 2. Preguntar al usuario dónde guardar los resultados
        ruta_resultados = filedialog.askdirectory(
            title="Seleccione una carpeta para guardar TODOS los resultados de los análisis"
        )
        if not ruta_resultados:
            messagebox.showinfo("Cancelado", "Análisis cancelado por el usuario.")
            return

        # 3. Iniciar el hilo principal que gestionará todos los análisis
        progress_queue = queue.Queue()
        progress_window, progress_bar, progress_label, analysis_label = self._crear_ventana_progreso()
        
        analysis_thread = threading.Thread(
            target=self._run_all_analyses_thread,
            args=(power_sets, ruta_resultados, progress_queue),
            daemon=True
        )
        analysis_thread.start()

        # Iniciar el chequeo de la cola de progreso
        self._chequear_progreso_analisis(progress_window, progress_bar, progress_label, analysis_label, progress_queue)

    def _run_all_analyses_thread(self, power_sets, base_results_path, progress_queue):
        """
        Hilo que itera sobre cada conjunto de POWER y ejecuta el script de automatización para cada uno.
        """
        python_executable = "python"
        script_path = os.path.join(self.stera3d_folder, "automatizar.py")
        total_analyses = len(power_sets)

        for i, (px, py, pz) in enumerate(power_sets):
            # Formatear nombre de subcarpeta (reemplazando '.' con 'p')
            power_str_x = str(px).replace('.', 'p')
            power_str_y = str(py).replace('.', 'p')
            power_str_z = str(pz).replace('.', 'p')
            subfolder_name = f"ADNL_POWER_{power_str_x}_{power_str_y}_{power_str_z}"
            current_results_path = os.path.join(base_results_path, subfolder_name)

            progress_queue.put(f"START_ANALYSIS:{i+1}:{total_analyses}:{subfolder_name}")

            try:
                # Usamos Popen para tener control en tiempo real
                proceso = subprocess.Popen(
                    [python_executable, script_path, current_results_path, str(px), str(py), str(pz)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding='utf-8',
                    bufsize=1,
                    errors='replace',
                    creationflags=subprocess.CREATE_NO_WINDOW
                )

                # Leer la salida línea por línea mientras el proceso se ejecuta
                for linea in iter(proceso.stdout.readline, ''):
                    progress_queue.put(linea.strip())
                
                proceso.stdout.close()
                return_code = proceso.wait()
                
                if return_code != 0:
                    error_output = proceso.stderr.read()
                    error_message = f"El análisis para '{subfolder_name}' falló con código {return_code}.\n\nError:\n{error_output}"
                    progress_queue.put(("error", error_message))
                    # Si un análisis falla, podríamos decidir detener todo. Por ahora, continuamos.

            except Exception as e:
                progress_queue.put(("error", f"Ocurrió un error inesperado al ejecutar el análisis para '{subfolder_name}': {e}"))

        progress_queue.put(("success", base_results_path))

    def _crear_ventana_progreso(self):
        """Crea y muestra una ventana de progreso, ahora determinada."""
        progress_window = tk.Toplevel(self)
        progress_window.title("Procesando Análisis")
        progress_window.geometry("500x200")
        progress_window.transient(self)
        progress_window.grab_set()
        progress_window.resizable(False, False)

        main_frame = ttk.Frame(progress_window, padding=20)
        main_frame.pack(fill="both", expand=True)

        # Etiqueta para el análisis general (ej. "Análisis 1 de 3...")
        analysis_label = ttk.Label(main_frame, text="Análisis automatizado con STERA3D en curso...", font=("Helvetica", 10, "bold"))
        analysis_label.pack(pady=(0, 5), fill="x")
        
        # Etiqueta para mostrar el sismo actual
        progress_label = ttk.Label(main_frame, text="Iniciando...", font=("Helvetica", 9, "italic"), foreground="gray")
        progress_label.pack(pady=(0, 10), fill="x")

        progress_bar = ttk.Progressbar(main_frame, mode='determinate', length=460)
        progress_bar.pack(pady=10)

        # No permitir cerrar la ventana de progreso manualmente
        progress_window.protocol("WM_DELETE_WINDOW", lambda: None)

        return progress_window, progress_bar, progress_label, analysis_label

    def _chequear_progreso_analisis(self, progress_window, progress_bar, progress_label, analysis_label, progress_queue):
        """Revisa la cola para actualizar el progreso o finalizar."""
        try:
            msg = progress_queue.get_nowait()

            if isinstance(msg, tuple): # Es un mensaje final (success o error)
                result_type, data = msg
                progress_window.destroy()
                if result_type == "success":
                    ruta_resultados = data
                    if messagebox.askyesno("Análisis Completado", f"El proceso ha finalizado exitosamente.\nLos resultados se guardaron en:\n{ruta_resultados}\n\n¿Desea abrir esta carpeta ahora?"):
                        os.startfile(ruta_resultados)
                elif result_type == "error":
                    messagebox.showerror("Error en el Análisis", data)
                return # Termina el bucle de chequeo

            elif isinstance(msg, str): # Es un mensaje de progreso
                if msg.startswith("START_ANALYSIS:"):
                    parts = msg.split(':')
                    analysis_num, total_analyses, subfolder_name = parts[1], parts[2], parts[3]
                    analysis_label.config(text=f"Análisis {analysis_num} de {total_analyses}: {subfolder_name}")
                elif msg.startswith("TOTAL_SISMOS:"):
                    total = int(msg.split(':')[1])
                    progress_bar.config(maximum=total)
                elif msg.startswith("PROGRESS:"):
                    parts = msg.split(':')
                    current_index = int(parts[1])
                    sismo_name = parts[2]
                    progress_bar['value'] = current_index + 1
                    progress_label.config(text=f"Analizando ({current_index + 1}/{progress_bar['maximum']}): {sismo_name}")

        except queue.Empty:
            pass # La cola está vacía, el hilo sigue trabajando.

        # Volvemos a llamar a esta función después de 100ms para seguir revisando.
        progress_window.after(100, self._chequear_progreso_analisis, progress_window, progress_bar, progress_label, analysis_label, progress_queue)