import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import pandas as pd

# Importa la lógica de graficación IDA
from analysis.ida_plotter import plot_ida_curves, export_ida_data_to_xlsx, generate_and_save_ida_summary, parse_thresholds_from_dict_of_vars

# --- Estilos (copiados de main_window.py para consistencia) ---
COLOR_FONDO = "#f0f0f0"
COLOR_ACCENT_LIGHT = "#B0D0D3"
COLOR_SECONDARY = "#B0D0D3"
COLOR_ACCENT_MAIN = "#EDB648"
COLOR_ACCENT_PEACH = "#EAE0CC"
COLOR_TEXTO = "#333333"
FONT_BOTON = ("Helvetica", 11, "bold")

class IDAPlotterWindow(tk.Toplevel):
    """
    Ventana para visualizar las Curvas IDA (Incremental Dynamic Analysis).
    Permite al usuario seleccionar una carpeta de resultados de STERA3D
    y genera gráficos de IDA para las direcciones X e Y.
    """
    def __init__(self, master=None):
        super().__init__(master)
        self.title("Visualizador de Curvas IDA")
        self.geometry("1250x800")
        self.configure(bg=COLOR_FONDO)
        self.transient(master) # Hace que esta ventana esté siempre encima de la principal
        self.grab_set()      # Bloquea la interacción con la ventana principal
        self.resizable(True, True)

        self.results_folder_path = tk.StringVar()
        self.current_canvas_x = None
        self.current_canvas_y = None
        self.current_toolbar_x = None
        self.current_toolbar_y = None
        self.current_canvas_global = None
        self.current_toolbar_global = None
        self.ida_data_x = None
        self.ida_data_y = None
        self.fig_x = None
        self.fig_y = None
        self.fig_global = None
        self.summary_json_path = None # Nueva variable para la ruta del JSON
        self.show_legend = True # Variable para controlar la leyenda

        # Variables para los umbrales editables
        self.threshold_vars = {
            "Umbral 1": (tk.StringVar(value="1/300"), "1/300"), "Umbral 2": (tk.StringVar(value="1/150"), "1/150"),
            "Umbral 3": (tk.StringVar(value="1/100"), "1/100"), "Umbral 4": (tk.StringVar(value="1/75"), "1/75")
        }

        # Variables para los umbrales de PGA editables
        self.pga_threshold_vars = {
            "PGA Umbral 1 (Minor)": tk.StringVar(value=""), "PGA Umbral 2 (Moderate)": tk.StringVar(value=""),
            "PGA Umbral 3 (Severe)": tk.StringVar(value=""), "PGA Umbral 4 (Catastrophic)": tk.StringVar(value="")
        }
        self.use_custom_pga_thresholds_var = tk.BooleanVar(value=False)

        # Variable para el tipo de interpolación
        self.interpolation_kind = tk.StringVar(value='Cúbica')

        # Variable para mostrar/ocultar los puntos de datos
        self.show_points_var = tk.BooleanVar(value=True)

        # Variable para mostrar/ocultar los umbrales
        self.show_thresholds_var = tk.BooleanVar(value=True)

        # Variable para mostrar/ocultar los umbrales de PGA
        self.show_pga_thresholds_var = tk.BooleanVar(value=False)

        self._create_styles()
        self._create_widgets()
        self._update_button_states()

    def _create_styles(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure("Main.TFrame", background=COLOR_FONDO)
        style.configure("Title.TLabel", background=COLOR_FONDO, foreground=COLOR_TEXTO, font=("Helvetica", 16, "bold"))
        style.configure("Path.TLabel", background=COLOR_FONDO, foreground="#555555", font=("Helvetica", 10))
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

    def _create_widgets(self):
        # --- Contenedor principal con scrollbar ---
        canvas = tk.Canvas(self, bg=COLOR_FONDO, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas, style="Main.TFrame")

        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )

        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        # --- AGREGAR SOPORTE PARA RUEDA DEL RATÓN (CORREGIDO) ---
        def _on_mousewheel(event):
            try:
                if canvas.winfo_exists():
                    canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except tk.TclError:
                pass # El widget fue destruido, ignorar el evento

        def _on_linux_scroll(event):
            try:
                if canvas.winfo_exists():
                    if event.num == 4:
                        canvas.yview_scroll(-1, "units")
                    elif event.num == 5:
                        canvas.yview_scroll(1, "units")
            except tk.TclError:
                pass # El widget fue destruido, ignorar el evento

        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        # Estos bindings son globales, pero la lógica interna ahora es segura.
        canvas.bind_all("<Button-4>", _on_linux_scroll)
        canvas.bind_all("<Button-5>", _on_linux_scroll)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # --- Contenido dentro del frame scrolleable ---
        content_frame = ttk.Frame(scrollable_frame, style="Main.TFrame", padding=20)
        content_frame.pack(fill="both", expand=True)

        # --- Sección de Entrada ---
        input_frame = ttk.LabelFrame(content_frame, text="Selección de Carpeta de Resultados", padding=10)
        input_frame.pack(fill="x", pady=10)

        path_label = ttk.Label(input_frame, text="Carpeta de Resultados STERA3D:", style="Path.TLabel", font=("Helvetica", 10, "bold"))
        path_label.pack(side="left", padx=(0, 5))

        path_entry = ttk.Entry(input_frame, textvariable=self.results_folder_path, state="readonly", width=60)
        path_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

        browse_button = ttk.Button(input_frame, text="Explorar...", command=self._select_results_folder)
        browse_button.pack(side="left")

        # --- Frame para opciones de visualización (umbrales) ---
        options_frame = ttk.LabelFrame(content_frame, text="Opciones de Visualización y Cálculos", padding=10)
        options_frame.pack(fill="x", pady=5)

        # --- Frame para umbrales de Drift ---
        drift_frame = ttk.Frame(options_frame)
        drift_frame.pack(fill='x', pady=5)
        drift_threshold_title = ttk.Label(drift_frame, text="Umbrales de Daño (Drift):", font=("Helvetica", 10, "bold"))
        drift_threshold_title.pack(side="left", padx=(0, 15), anchor='w')
        for label, (var, _) in self.threshold_vars.items():
            lbl = ttk.Label(drift_frame, text=f"{label}:")
            lbl.pack(side="left", padx=(10, 2))
            entry = ttk.Entry(drift_frame, textvariable=var, width=10)
            entry.pack(side="left")
        
        ttk.Separator(options_frame, orient='horizontal').pack(fill='x', pady=10)

        # --- Frame para umbrales de PGA ---
        pga_frame = ttk.Frame(options_frame)
        pga_frame.pack(fill='x', pady=5)
        pga_threshold_title = ttk.Label(pga_frame, text="Umbrales de PGA (g) para cálculo de Drift:", font=("Helvetica", 10, "bold"))
        pga_threshold_title.pack(side="left", padx=(0, 15), anchor='w')
        for label, var in self.pga_threshold_vars.items():
            lbl = ttk.Label(pga_frame, text=f"{label.split('(')[0].strip()}:")
            lbl.pack(side="left", padx=(10, 2))
            entry = ttk.Entry(pga_frame, textvariable=var, width=10)
            entry.pack(side="left")

        custom_pga_cb = ttk.Checkbutton(pga_frame, text="Usar Umbrales de PGA personalizados", variable=self.use_custom_pga_thresholds_var)
        custom_pga_cb.pack(side="left", padx=(20, 10))

        # Separador visual
        ttk.Separator(options_frame, orient='vertical').pack(side='left', fill='y', padx=15, pady=5)

        # Opción para tipo de interpolación
        interp_label = ttk.Label(options_frame, text="Tipo de Curva:", font=("Helvetica", 10, "bold"))
        interp_label.pack(side="left", padx=(0, 5))
        interp_combo = ttk.Combobox(options_frame, textvariable=self.interpolation_kind, values=['Lineal', 'Cuadrática', 'Cúbica'], state='readonly', width=12)
        interp_combo.pack(side="left")

        # Separador y opción para mostrar puntos
        ttk.Separator(options_frame, orient='vertical').pack(side='left', fill='y', padx=15, pady=5)
        points_cb = ttk.Checkbutton(options_frame, text="Mostrar Puntos", variable=self.show_points_var)
        points_cb.pack(side="left", padx=10)

        thresholds_cb = ttk.Checkbutton(options_frame, text="Mostrar Umbrales DRIFT", variable=self.show_thresholds_var)
        thresholds_cb.pack(side="left", padx=10)

        pga_thresholds_cb = ttk.Checkbutton(options_frame, text="Mostrar Umbrales PGA", variable=self.show_pga_thresholds_var)
        pga_thresholds_cb.pack(side="left", padx=10)

        # --- Frame para botones de acción ---
        action_frame = ttk.Frame(content_frame, style="Main.TFrame")
        action_frame.pack(fill="x", pady=15)
        action_frame.columnconfigure((0, 1, 2), weight=1)

        plot_button = ttk.Button(action_frame, text="📊 Generar Curvas IDA", command=self._generate_ida_plots, style="Accent.TButton")
        plot_button.grid(row=0, column=0, padx=5, sticky="ew")
        self.export_button = ttk.Button(action_frame, text="💾 Exportar a Excel", command=self._export_to_excel, padding=(8,4))
        self.export_button.grid(row=0, column=1, padx=5, sticky="ew")
        self.view_external_button = ttk.Button(action_frame, text="🖥️ Ver en Ventana", command=self._view_in_external_window, padding=(8,4))
        self.view_external_button.grid(row=0, column=2, padx=5, sticky="ew")


        # --- Área de Gráficos ---
        self.plot_notebook = ttk.Notebook(content_frame)
        self.plot_notebook.pack(fill="both", expand=True, pady=(10, 0))

        self.frame_plot_x = ttk.Frame(self.plot_notebook, style="Main.TFrame")
        self.frame_plot_y = ttk.Frame(self.plot_notebook, style="Main.TFrame")
        self.frame_plot_global = ttk.Frame(self.plot_notebook, style="Main.TFrame")

        self.plot_notebook.add(self.frame_plot_x, text="Dirección X")
        self.plot_notebook.add(self.frame_plot_y, text="Dirección Y")
        self.plot_notebook.add(self.frame_plot_global, text="Global")

    def _select_results_folder(self):
        folder_selected = filedialog.askdirectory(
            title="Selecciona la carpeta base que contiene los resultados de STERA3D (ej. 'Resultados_IDA')"
        )
        if folder_selected:
            self.results_folder_path.set(folder_selected)

    def _update_button_states(self):
        """Habilita o deshabilita el botón de exportar si hay datos."""
        has_data = self.ida_data_x and self.ida_data_y
        state = "normal" if has_data else "disabled"
        self.export_button.config(state=state)
        self.view_external_button.config(state=state)

    def _clear_plots(self):
        """Limpia los gráficos existentes de los frames."""
        if self.current_canvas_x:
            self.current_canvas_x.get_tk_widget().destroy()
            self.current_canvas_x = None
        if self.current_toolbar_x:
            self.current_toolbar_x.destroy()
            self.current_toolbar_x = None
        if self.current_canvas_y:
            self.current_canvas_y.get_tk_widget().destroy()
            self.current_canvas_y = None
        if self.current_toolbar_y:
            self.current_toolbar_y.destroy()
            self.current_toolbar_y = None
        if self.current_canvas_global:
            self.current_canvas_global.get_tk_widget().destroy()
            self.current_canvas_global = None
        if self.current_toolbar_global:
            self.current_toolbar_global.destroy()
            self.current_toolbar_global = None
        # Limpiar datos almacenados
        self.ida_data_x = None
        self.ida_data_y = None
        self.fig_x = None
        self.fig_y = None
        self.fig_global = None
        self.summary_json_path = None
        self._update_button_states()
        plt.close('all') # Cierra todas las figuras de matplotlib para liberar memoria

    def _generate_ida_plots(self):
        results_folder = self.results_folder_path.get()
        if not results_folder:
            messagebox.showwarning("Carpeta no seleccionada", "Por favor, selecciona la carpeta base de resultados de STERA3D.")
            return

        self._clear_plots() # Limpiar gráficos anteriores antes de generar nuevos

        # Recolectar umbrales seleccionados
        thresholds_to_plot = None
        if self.show_thresholds_var.get():
            thresholds_to_plot, error = parse_thresholds_from_dict_of_vars(self.threshold_vars)
            if error:
                messagebox.showerror("Error de Umbral", error)
                return

        # Mapear la selección del combobox a los valores que espera la función
        interp_map = {
            'Lineal': 'linear',
            'Cuadrática': 'quadratic',
            'Cúbica': 'cubic'
        }
        selected_interp = interp_map.get(self.interpolation_kind.get(), 'cubic') # 'cubic' como fallback

        try:
            # --- Lógica para umbrales de PGA ---
            pga_dict_with_tuple = {k: (v, "") for k, v in self.pga_threshold_vars.items()}
            pga_thresholds_for_drift_calc, pga_parse_error = parse_thresholds_from_dict_of_vars(pga_dict_with_tuple, allow_empty=True)
            if pga_parse_error:
                messagebox.showerror("Error de Umbral PGA", pga_parse_error)
                return
            
            # Si no se usan umbrales personalizados, calculamos las medias de PGA y actualizamos la GUI
            if not self.use_custom_pga_thresholds_var.get():
                # Generamos los datos IDA primero para poder calcular las medias
                _, _, _, self.ida_data_x, self.ida_data_y, error_msg = plot_ida_curves(results_folder)
                if error_msg:
                    messagebox.showerror("Error al generar datos IDA", f"No se pudieron leer los datos para calcular las medias de PGA.\n{error_msg}")
                    return

                _, _, pga_stats, _ = generate_and_save_ida_summary(
                    self.threshold_vars, self.ida_data_x, self.ida_data_y, pga_thresholds_for_drift=None, calculate_only_pga=True
                )
                if pga_stats and isinstance(pga_stats, dict) and 'mean_pga_g' in pga_stats:
                    pga_threshold_keys = list(self.pga_threshold_vars.keys())
                    mean_pga_dict = pga_stats['mean_pga_g']
                    for i, (pga_label, mean_val) in enumerate(mean_pga_dict.items()):
                        if i < len(pga_threshold_keys):
                            key = pga_threshold_keys[i]
                            self.pga_threshold_vars[key].set(f"{mean_val:.4f}" if pd.notna(mean_val) else "")
                    pga_thresholds_for_drift_calc, _ = parse_thresholds_from_dict_of_vars({k: (v, "") for k, v in self.pga_threshold_vars.items()}, allow_empty=True)
                else:
                    messagebox.showwarning("Advertencia", "No se pudieron calcular las medias de PGA para rellenar los umbrales.")

            pga_thresholds_to_display = {k: v for k, v in pga_thresholds_for_drift_calc.items() if pd.notna(v)}

            self.fig_x, self.fig_y, self.fig_global, self.ida_data_x, self.ida_data_y, error_msg = plot_ida_curves(
                results_folder,
                interpolation_kind=selected_interp,
                thresholds_to_plot=thresholds_to_plot,
                pga_thresholds_to_plot=pga_thresholds_to_display,
                show_points=self.show_points_var.get(),
                show_pga_thresholds=self.show_pga_thresholds_var.get()
            )

            if error_msg:
                messagebox.showerror("Error al generar curvas IDA", error_msg)
                return
            
            if self.fig_x and self.fig_y and self.fig_global:
                # Limpiar los widgets de los canvas antes de dibujar los nuevos
                for widget in self.frame_plot_x.winfo_children(): widget.destroy()
                for widget in self.frame_plot_y.winfo_children(): widget.destroy()
                for widget in self.frame_plot_global.winfo_children(): widget.destroy()

                # Incrustar gráfico de dirección X
                # El orden correcto es: crear canvas, crear toolbar, empaquetar toolbar, empaquetar canvas.
                self.current_canvas_x = FigureCanvasTkAgg(self.fig_x, master=self.frame_plot_x)
                self.current_canvas_x.draw()
                self.current_toolbar_x = NavigationToolbar2Tk(self.current_canvas_x, self.frame_plot_x)
                self.current_toolbar_x.update()
                self.current_canvas_x.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

                # Incrustar gráfico de dirección Y
                self.current_canvas_y = FigureCanvasTkAgg(self.fig_y, master=self.frame_plot_y)
                self.current_canvas_y.draw()
                self.current_toolbar_y = NavigationToolbar2Tk(self.current_canvas_y, self.frame_plot_y)
                self.current_toolbar_y.update()
                self.current_canvas_y.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

                # Incrustar gráfico Global
                self.current_canvas_global = FigureCanvasTkAgg(self.fig_global, master=self.frame_plot_global)
                self.current_canvas_global.draw()
                self.current_toolbar_global = NavigationToolbar2Tk(self.current_canvas_global, self.frame_plot_global)
                self.current_toolbar_global.update()
                self.current_canvas_global.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

                # --- Generar y guardar el JSON de resumen automáticamente ---
                json_path, json_error_msg, _, _ = generate_and_save_ida_summary(
                    self.threshold_vars, self.ida_data_x, self.ida_data_y, pga_thresholds_for_drift=pga_thresholds_for_drift_calc
                )

                # Guardar el estado de la leyenda para usarlo en la ventana externa
                self.show_legend = len(self.ida_data_x) <= 5

                if json_error_msg:
                    messagebox.showwarning("Advertencia JSON", f"No se pudo generar el archivo JSON de estadísticas:\n{json_error_msg}")
                else:
                    self.summary_json_path = json_path

                messagebox.showinfo("Éxito", "Curvas IDA generadas exitosamente.")
                self._update_button_states() # Habilitar botón de exportar
            else:
                messagebox.showwarning("Sin Datos", "No se pudieron generar las curvas IDA. Verifica los archivos de entrada.")

        except Exception as e:
            messagebox.showerror("Error Inesperado", f"Ocurrió un error inesperado al generar las curvas IDA: {e}")
            self._clear_plots() # Asegurar que los gráficos se limpien en caso de error

    def _view_in_external_window(self):
        """Muestra las figuras actuales en ventanas de Matplotlib separadas."""
        if not self.fig_x or not self.fig_y or not self.fig_global:
            messagebox.showwarning("Sin Gráficos", "Primero debes generar las curvas IDA para poder verlas en una ventana externa.")
            return

        try:
            # Clonar las figuras para evitar que se cierren al cerrar la ventana de Tkinter
            # y para que `plt.show()` funcione correctamente.
            
            # --- Clonar Figura X ---
            fig_x_clone, ax_x_clone = plt.subplots(figsize=self.fig_x.get_size_inches())
            for line in self.fig_x.axes[0].get_lines():
                x_data = line.get_xdata()
                y_data = line.get_ydata()
                label = line.get_label()
                # Si la línea es una axvline (umbral)
                if 'Umbral Drift' in label and len(x_data) == 2 and x_data[0] == x_data[1]:
                    # Solo la dibujamos si la opción está activada
                    if self.show_thresholds_var.get():
                        ax_x_clone.axvline(x=x_data[0], label=label, color=line.get_color(), linestyle=line.get_linestyle(), linewidth=line.get_linewidth())
                # Si es una axhline (umbral de PGA)
                elif 'Umbral PGA' in label and len(y_data) == 2 and y_data[0] == y_data[1]:
                    if self.show_pga_thresholds_var.get():
                        ax_x_clone.axhline(y=y_data[0], label=label, color=line.get_color(), linestyle=line.get_linestyle(), linewidth=line.get_linewidth())
                else:  # Es una curva de datos
                    ax_x_clone.plot(x_data, y_data, label=label.replace("Sismo: ", "Sismo X: "), color=line.get_color(), linestyle=line.get_linestyle(), linewidth=line.get_linewidth(), marker=line.get_marker())
            # Clonar los puntos de scatter si la opción está activada
            if self.show_points_var.get():
                for collection in self.fig_x.axes[0].collections:
                    ax_x_clone.scatter(collection.get_offsets()[:, 0], collection.get_offsets()[:, 1], color=collection.get_facecolor(), s=collection.get_sizes()[0], zorder=collection.get_zorder())

            ax_x_clone.set(xlabel=self.fig_x.axes[0].get_xlabel(), ylabel=self.fig_x.axes[0].get_ylabel(), title=self.fig_x.axes[0].get_title())
            ax_x_clone.grid(True, which="both", ls="--", alpha=0.7)
            if self.show_legend:
                ax_x_clone.legend(fontsize=8)

            # --- Clonar Figura Y ---
            fig_y_clone, ax_y_clone = plt.subplots(figsize=self.fig_y.get_size_inches())
            for line in self.fig_y.axes[0].get_lines():
                x_data = line.get_xdata()
                y_data = line.get_ydata()
                label = line.get_label()
                if 'Umbral Drift' in label and len(x_data) == 2 and x_data[0] == x_data[1]: # Es un umbral
                    if self.show_thresholds_var.get():
                        ax_y_clone.axvline(x=x_data[0], label=label, color=line.get_color(), linestyle=line.get_linestyle(), linewidth=line.get_linewidth())
                # Si es una axhline (umbral de PGA)
                elif 'Umbral PGA' in label and len(y_data) == 2 and y_data[0] == y_data[1]:
                    if self.show_pga_thresholds_var.get():
                        ax_y_clone.axhline(y=y_data[0], label=label, color=line.get_color(), linestyle=line.get_linestyle(), linewidth=line.get_linewidth())
                else: # Es una curva de datos
                    ax_y_clone.plot(x_data, y_data, label=label.replace("Sismo: ", "Sismo Y: "), color=line.get_color(), linestyle=line.get_linestyle(), linewidth=line.get_linewidth(), marker=line.get_marker())
            if self.show_points_var.get():
                for collection in self.fig_y.axes[0].collections:
                    ax_y_clone.scatter(collection.get_offsets()[:, 0], collection.get_offsets()[:, 1], color=collection.get_facecolor(), s=collection.get_sizes()[0], zorder=collection.get_zorder())

            ax_y_clone.set(xlabel=self.fig_y.axes[0].get_xlabel(), ylabel=self.fig_y.axes[0].get_ylabel(), title=self.fig_y.axes[0].get_title())
            ax_y_clone.grid(True, which="both", ls="--", alpha=0.7)
            if self.show_legend:
                ax_y_clone.legend(fontsize=8)
            
            # --- Clonar Figura Global ---
            fig_global_clone, ax_global_clone = plt.subplots(figsize=self.fig_global.get_size_inches())
            for line in self.fig_global.axes[0].get_lines():
                x_data_global = line.get_xdata()  # ← Obtener x_data de ESTA línea
                y_data_global = line.get_ydata()
                label = line.get_label()
                if 'Umbral Drift' in label and len(x_data_global) == 2 and x_data_global[0] == x_data_global[1]: # Es un umbral
                    if self.show_thresholds_var.get():
                        ax_global_clone.axvline(x=x_data_global[0], label=label, color=line.get_color(), linestyle=line.get_linestyle(), linewidth=line.get_linewidth())
                # Si es una axhline (umbral de PGA)
                elif 'Umbral PGA' in label and len(y_data_global) == 2 and y_data_global[0] == y_data_global[1]:
                    if self.show_pga_thresholds_var.get():
                        ax_global_clone.axhline(y=y_data_global[0], label=label, color=line.get_color(), linestyle=line.get_linestyle(), linewidth=line.get_linewidth())
                else: # Es una curva de datos
                    ax_global_clone.plot(x_data_global, y_data_global, label=label, color=line.get_color(), linestyle=line.get_linestyle(), linewidth=line.get_linewidth(), marker=line.get_marker())
            if self.show_points_var.get():
                for collection in self.fig_global.axes[0].collections:
                    offsets = collection.get_offsets()                    
                    if len(offsets) > 0:
                        # Obtener propiedades de la colección de forma segura
                        facecolors = collection.get_facecolors()
                        sizes = collection.get_sizes()
                        
                        # Determinar color y tamaño, usando un valor por defecto si están vacíos
                        color = facecolors[0] if len(facecolors) > 0 else 'C0'
                        size = sizes[0] if len(sizes) > 0 else 20
                        
                        # Graficar usando un marcador por defecto ('o' para círculo)
                        # ya que obtener el marcador original es problemático.
                        ax_global_clone.scatter(offsets[:, 0], offsets[:, 1], 
                                              color=color, s=size, 
                                              zorder=collection.get_zorder(), marker='o')

            ax_global_clone.set(xlabel=self.fig_global.axes[0].get_xlabel(), ylabel=self.fig_global.axes[0].get_ylabel(), title=self.fig_global.axes[0].get_title())
            ax_global_clone.grid(True, which="both", ls="--", alpha=0.7)
            if self.show_legend:
                ax_global_clone.legend(fontsize=8)

            plt.show()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudieron mostrar los gráficos en una ventana externa: {e}")

    def _export_to_excel(self):
        """
        Abre un diálogo para guardar los datos de las curvas IDA en un archivo Excel.
        """
        if not self.ida_data_x or not self.ida_data_y:
            messagebox.showwarning("Sin Datos", "Primero debes generar las curvas IDA para poder exportar los datos.")
            return

        file_path = filedialog.asksaveasfilename(
            title="Guardar datos de Curvas IDA como Excel",
            defaultextension=".xlsx",
            filetypes=[("Archivos Excel", "*.xlsx"), ("Todos los archivos", "*.*")]
        )

        if not file_path:
            return # El usuario canceló el diálogo

        thresholds_to_plot, error = parse_thresholds_from_dict_of_vars(self.threshold_vars)
        if error:
            messagebox.showerror("Error de Umbral", error)
            return

        # Obtener los umbrales de PGA para el cálculo de drift, según la opción del usuario
        pga_dict_with_tuple = {k: (v, "") for k, v in self.pga_threshold_vars.items()}
        pga_thresholds_for_drift_calc, pga_error = parse_thresholds_from_dict_of_vars(pga_dict_with_tuple, allow_empty=True)
        if pga_error:
            messagebox.showerror("Error de Umbral PGA", pga_error)
            return

        # Generar el JSON junto con el Excel
        _, json_error_msg, _, _ = generate_and_save_ida_summary(
            self.threshold_vars, self.ida_data_x, self.ida_data_y, pga_thresholds_for_drift=pga_thresholds_for_drift_calc
        )
        if json_error_msg:
            messagebox.showwarning("Advertencia JSON", f"No se pudo generar el archivo JSON de estadísticas al exportar a Excel:\n{json_error_msg}")
        
        # Exportar a Excel
        success, message = export_ida_data_to_xlsx(file_path, self.ida_data_x, self.ida_data_y, thresholds_to_plot, pga_thresholds_for_drift=pga_thresholds_for_drift_calc)

        if success:
            if messagebox.askyesno("Exportación Exitosa", f"{message}\n\n¿Desea abrir el archivo ahora?"):
                os.startfile(file_path)
        else:
            messagebox.showerror("Error de Exportación", message)