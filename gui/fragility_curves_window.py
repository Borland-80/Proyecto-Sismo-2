import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import os
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import norm as normal_distribution
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
import pandas as pd


# Importa la lógica de graficación (aún por implementar)
from analysis.fragility_curve_plotter import plot_fragility_curves

# --- Estilos (copiados de main_window.py para consistencia) ---
COLOR_FONDO = "#f0f0f0"
COLOR_ACCENT_LIGHT = "#B0D0D3"
COLOR_SECONDARY = "#B0D0D3"
COLOR_ACCENT_MAIN = "#EDB648"
COLOR_ACCENT_PEACH = "#EAE0CC"
COLOR_TEXTO = "#333333"
FONT_BOTON = ("Helvetica", 11, "bold")

class FragilityCurvesWindow(tk.Toplevel):
    """
    Ventana para la visualización y análisis de Curvas de Fragilidad.
    """
    def __init__(self, master=None, ida_window_ref=None):
        super().__init__(master)
        self.title("Generador de Curvas de Fragilidad")
        self.geometry("1250x800")
        self.configure(bg=COLOR_FONDO)
        self.transient(master)
        self.grab_set()
        self.resizable(True, True)

        self.stats_file_path = tk.StringVar()
        self.stats_data = None
        self.summary_df = None
        self.detailed_df = None
        self.fig = None
        self.current_canvas_pga = None
        self.current_canvas_drift = None
        self.fig_pga, self.fig_drift = None, None
        self.summary_df_pga, self.detailed_df_pga, self.summary_df_drift, self.detailed_df_drift = None, None, None, None

        # Variables para el análisis de Target
        self.target_pga_var = tk.StringVar(value="0.3")
        self.target_drift_var = tk.StringVar(value="0.01")
        self.show_target_var = tk.BooleanVar(value=False)

        # Variables para los pesos (WI)
        self.weights_vars = {
            "Minor": tk.StringVar(value="1"),
            "Moderate": tk.StringVar(value="2"),
            "Severe": tk.StringVar(value="3"),
            "Catastrophic": tk.StringVar(value="4")
        }
        self.json_path_to_load = self._get_default_json_path()
        self._create_styles()
        self._create_widgets()
        self._load_default_stats()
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

        # Estos bindings son globales, pero la lógica interna ahora es segura.
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        canvas.bind_all("<Button-4>", _on_linux_scroll)
        canvas.bind_all("<Button-5>", _on_linux_scroll)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # --- Contenido dentro del frame scrolleable ---
        content_frame = ttk.Frame(scrollable_frame, style="Main.TFrame", padding=20)
        content_frame.pack(fill="both", expand=True)

        title_label = ttk.Label(content_frame, text="Generador de Curvas de Fragilidad", style="Title.TLabel")
        title_label.pack(pady=(0, 15))

        # --- Sección de Entrada ---
        input_frame = ttk.LabelFrame(content_frame, text="1. Carga de Datos de Fragilidad (Automática)", padding=10)
        input_frame.pack(fill="x", pady=10)

        path_label = ttk.Label(input_frame, text="Archivo de Estadísticas IDA:", style="Path.TLabel", font=("Helvetica", 10, "bold"))
        path_label.pack(side="left", padx=(0, 5))

        path_entry = ttk.Entry(input_frame, textvariable=self.stats_file_path, state="readonly", width=50)
        path_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

        reload_button = ttk.Button(input_frame, text="🔄 Recargar Datos", command=self._load_default_stats)
        reload_button.pack(side="left")

        # --- Tabla para mostrar datos del JSON ---
        table_frame = ttk.LabelFrame(content_frame, text="2. Datos de Entrada", padding=10)
        table_frame.pack(fill="x", pady=10)

        cols = ("impact", "state", "mean_pga", "std_pga", "beta_pga", "mean_drift", "std_drift", "beta_drift")
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings", height=4)
        self.tree.heading("impact", text="Grados de Impacto")
        self.tree.heading("state", text="Estado de Daño")
        self.tree.heading("mean_pga", text="Media PGA [g]")
        self.tree.heading("std_pga", text="Std Dev PGA [g]")
        self.tree.heading("beta_pga", text="β PGA")
        self.tree.heading("mean_drift", text="Media Drift")
        self.tree.heading("std_drift", text="Std Dev Drift")
        self.tree.heading("beta_drift", text="β Drift")
        for col in cols:
            self.tree.column(col, width=120, anchor='center')

        self.tree.pack(fill="x", expand=True)

        # --- Frame para análisis de Target ---
        target_frame = ttk.LabelFrame(content_frame, text="3. Análisis de Objetivo (Target)", padding=15)
        target_frame.pack(fill="x", pady=10)

        target_pga_label = ttk.Label(target_frame, text="PGA (g) Objetivo:")
        target_pga_label.grid(row=0, column=0, padx=5, pady=5, sticky="w")
        target_pga_entry = ttk.Entry(target_frame, textvariable=self.target_pga_var, width=10)
        target_pga_entry.grid(row=0, column=1, padx=5, pady=5, sticky="w")

        target_drift_label = ttk.Label(target_frame, text="Drift Objetivo:")
        target_drift_label.grid(row=0, column=2, padx=20, pady=5, sticky="w")
        target_drift_entry = ttk.Entry(target_frame, textvariable=self.target_drift_var, width=10)
        target_drift_entry.grid(row=0, column=3, padx=5, pady=5, sticky="w")

        show_target_check = ttk.Checkbutton(target_frame, text="Mostrar análisis de objetivo en los gráficos", variable=self.show_target_var)
        show_target_check.grid(row=1, column=0, columnspan=4, padx=5, pady=10, sticky="w")

        # --- Frame para Pesos (WI) ---
        weights_frame = ttk.LabelFrame(content_frame, text="4. Pesos de Estados de Daño (WI)", padding=15)
        weights_frame.pack(fill="x", pady=10)
        for i, (state, var) in enumerate(self.weights_vars.items()):
            ttk.Label(weights_frame, text=f"{state}:").grid(row=0, column=i*2, padx=(5, 2), pady=5, sticky="w")
            ttk.Entry(weights_frame, textvariable=var, width=8).grid(row=0, column=i*2+1, padx=(0, 20), pady=5, sticky="w")

        # --- Frame para botones de acción ---
        action_frame = ttk.LabelFrame(content_frame, text="5. Acciones", padding=15)
        action_frame.pack(fill="x", pady=15)
        action_frame.columnconfigure((0, 1, 2), weight=1)

        self.plot_button = ttk.Button(action_frame, text="📊 Generar Curvas de Fragilidad", command=self._generate_fragility_curves, style="Accent.TButton")
        self.plot_button.grid(row=0, column=0, padx=5, sticky="ew")
        
        self.export_button = ttk.Button(action_frame, text="💾 Exportar a Excel", command=self._export_to_excel)
        self.export_button.grid(row=0, column=1, padx=5, sticky="ew")

        self.view_external_button = ttk.Button(action_frame, text="🖥️ Ver en Ventana", command=self._view_in_external_window)
        self.view_external_button.grid(row=0, column=2, padx=5, sticky="ew")

        # --- Área de Gráficos ---
        self.plot_notebook = ttk.Notebook(content_frame)
        self.plot_notebook.pack(fill="both", expand=True, pady=(10, 0))

        self.frame_plot_pga = ttk.Frame(self.plot_notebook, style="Main.TFrame")
        self.frame_plot_drift = ttk.Frame(self.plot_notebook, style="Main.TFrame")

        self.plot_notebook.add(self.frame_plot_pga, text="Fragilidad por PGA")
        self.plot_notebook.add(self.frame_plot_drift, text="Fragilidad por Drift")

        # --- Área de Evaluación de Daño Esperado (PGA) ---
        self.damage_eval_frame_pga = self._create_damage_evaluation_widgets(content_frame, "PGA")
        self.damage_eval_frame_pga.pack(fill="x", pady=15, expand=True)
        self.damage_eval_frame_pga.pack_forget() # Ocultar al inicio

        # --- Área de Evaluación de Daño Esperado (Drift) ---
        self.damage_eval_frame_drift = self._create_damage_evaluation_widgets(content_frame, "Drift")
        self.damage_eval_frame_drift.pack(fill="x", pady=15, expand=True)
        self.damage_eval_frame_drift.pack_forget() # Ocultar al inicio

    def _create_damage_evaluation_widgets(self, parent_frame, im_type):
        """Crea y devuelve un frame con todos los widgets para la evaluación de daño."""
        eval_frame = ttk.LabelFrame(parent_frame, text=f"Evaluación de Daño Esperado ({im_type})", padding=15)
        
        eval_cols = ("damage_state", "wi", "p_im", "wi_p")
        tree = ttk.Treeview(eval_frame, columns=eval_cols, show="headings", height=5)
        tree.heading("damage_state", text="Damage State")
        tree.heading("wi", text="WI")
        tree.heading("p_im", text="P(IM)")
        tree.heading("wi_p", text="WI * P(IM)")
        for col in eval_cols:
            tree.column(col, width=150, anchor='center')
        tree.pack(fill="x", expand=True)

        total_damage_label = ttk.Label(eval_frame, text="Total Damage: N/A", font=("Helvetica", 12, "bold"))
        total_damage_label.pack(pady=(10, 5), anchor='w')

        damage_state_label = ttk.Label(eval_frame, text="DAMAGE STATE: N/A", font=("Helvetica", 12, "bold"))
        damage_state_label.pack(pady=5, anchor='w')

        # Guardar referencias a los widgets para poder actualizarlos después
        eval_frame.widgets = {'tree': tree, 'total_label': total_damage_label, 'state_label': damage_state_label}
        return eval_frame

    def _update_button_states(self):
        """Habilita o deshabilita botones según el estado de los datos."""
        state_load = "normal" if self.stats_data else "disabled"
        state_plot = "normal" if self.fig_pga else "disabled"
        
        self.plot_button.config(state=state_load)
        self.export_button.config(state=state_plot)
        self.view_external_button.config(state=state_plot)

    def _get_default_json_path(self):
        """Determina la ruta del archivo JSON por defecto en la raíz del proyecto."""
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(project_root, "ida_summary_stats.json")

    def _load_default_stats(self):
        """Carga el archivo JSON por defecto."""
        if not os.path.exists(self.json_path_to_load):
            messagebox.showwarning(
                "Archivo no Encontrado",
                f"No se encontró el archivo de estadísticas por defecto:\n{self.json_path_to_load}\n\n"
                "Por favor, genere primero las Curvas IDA para crear este archivo."
            )
            return
        self._load_stats_from_path(self.json_path_to_load)

    def _load_stats_from_path(self, file_path):
        """Carga y procesa un archivo JSON desde una ruta específica."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                self.stats_data = json.load(f)
            
            self.stats_file_path.set(file_path)

            # Limpiar tabla y rellenar
            for i in self.tree.get_children():
                self.tree.delete(i)
            for item in self.stats_data:
                self.tree.insert("", "end", values=(
                    item.get("impact_grade", ""),
                    item.get("damage_state", ""),
                    f"{item.get('mean_pga_g'):.4f}" if item.get('mean_pga_g') is not None else "N/A",
                    f"{item.get('std_dev_pga_g'):.4f}" if item.get('std_dev_pga_g') is not None else "N/A",
                    f"{item.get('beta_pga'):.4f}" if item.get('beta_pga') is not None else "N/A",
                    f"{item.get('mean_drift'):.4f}" if item.get('mean_drift') is not None else "N/A",
                    f"{item.get('std_dev_drift'):.4f}" if item.get('std_dev_drift') is not None else "N/A",
                    f"{item.get('beta_drift'):.4f}" if item.get('beta_drift') is not None else "N/A",
                ))
            
            self._update_button_states()

        except Exception as e:
            messagebox.showerror("Error al Cargar JSON", f"No se pudo leer o procesar el archivo:\n{file_path}\n\nError: {e}")
            self.stats_data = None
            self._update_button_states()

    def _generate_fragility_curves(self):
        if not self.stats_data:
            messagebox.showwarning("Sin Datos", "Por favor, carga un archivo JSON de estadísticas primero.")
            return

        if self.current_canvas_pga: self.current_canvas_pga.get_tk_widget().destroy()
        if self.current_canvas_drift: self.current_canvas_drift.get_tk_widget().destroy()

        # Limpiar tabla de evaluación y ocultar frame
        self._clear_damage_evaluation()

        # Obtener valores de target
        show_target = self.show_target_var.get()
        try:
            target_pga = float(self.target_pga_var.get()) if self.target_pga_var.get() else None
            target_drift = float(self.target_drift_var.get()) if self.target_drift_var.get() else None
        except ValueError:
            messagebox.showerror("Valor Inválido", "Los valores de objetivo deben ser numéricos.")
            return

        # --- Generar curva para PGA ---
        self.fig_pga, self.summary_df_pga, self.detailed_df_pga, error_msg_pga = plot_fragility_curves(
            self.stats_data, 
            intensity_measure='pga',
            target_value=target_pga,
            show_target=show_target
        )

        if error_msg_pga:
            messagebox.showerror("Error en Gráfico PGA", error_msg_pga)
        elif self.fig_pga:
            self.current_canvas_pga = FigureCanvasTkAgg(self.fig_pga, master=self.frame_plot_pga)
            self.current_canvas_pga.draw()
            toolbar = NavigationToolbar2Tk(self.current_canvas_pga, self.frame_plot_pga)
            toolbar.update()
            self.current_canvas_pga.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # --- Generar curva para Drift ---
        self.fig_drift, self.summary_df_drift, self.detailed_df_drift, error_msg_drift = plot_fragility_curves(
            self.stats_data, 
            intensity_measure='drift',
            target_value=target_drift,
            show_target=show_target
        )

        if error_msg_drift:
            messagebox.showerror("Error en Gráfico Drift", error_msg_drift)
        elif self.fig_drift:
            self.current_canvas_drift = FigureCanvasTkAgg(self.fig_drift, master=self.frame_plot_drift)
            self.current_canvas_drift.draw()
            toolbar = NavigationToolbar2Tk(self.current_canvas_drift, self.frame_plot_drift)
            toolbar.update()
            self.current_canvas_drift.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        
        self._update_button_states()

        # Si se mostró el target, calcular y mostrar la evaluación de daño
        # El cálculo y la visualización de la tabla de evaluación se realizan siempre que haya un target,
        # independientemente de si se visualiza en el gráfico o no.
        self._calculate_and_display_damage_evaluation(
            is_pga=True, summary_df=self.summary_df_pga, target_value=target_pga,
            eval_widgets=self.damage_eval_frame_pga.widgets, eval_frame=self.damage_eval_frame_pga
        )
        self._calculate_and_display_damage_evaluation(
            is_pga=False, summary_df=self.summary_df_drift, target_value=target_drift,
            eval_widgets=self.damage_eval_frame_drift.widgets, eval_frame=self.damage_eval_frame_drift
        )

    def _clear_damage_evaluation(self):
        """Limpia la tabla y los labels de evaluación de daño."""
        for frame in [self.damage_eval_frame_pga, self.damage_eval_frame_drift]:
            widgets = frame.widgets
            for i in widgets['tree'].get_children():
                widgets['tree'].delete(i)
            widgets['total_label'].config(text="Total Damage: N/A")
            widgets['state_label'].config(text="DAMAGE STATE: N/A", foreground=COLOR_TEXTO)
            frame.pack_forget()

    def _calculate_and_display_damage_evaluation(self, is_pga, summary_df, target_value, eval_widgets, eval_frame):
        """Calcula y muestra los resultados en la sección de Evaluación de Daño."""
        im_key_mean = f'mean_pga_g' if is_pga else f'mean_drift'

        if summary_df is None or target_value is None or target_value <= 0:
            return

        # Extraer los widgets específicos para esta evaluación
        eval_tree = eval_widgets['tree']
        total_damage_label = eval_widgets['total_label']
        damage_state_label = eval_widgets['state_label']

        # Limpiar tabla antes de llenarla
        for i in eval_tree.get_children():
            eval_tree.delete(i)

        # 1. Obtener probabilidades de EXCEDENCIA en el target
        target_probs = {}
        for item in summary_df.to_dict('records'):
            mu = item.get(im_key_mean)
            beta = item.get('beta')
            if mu and beta and mu > 0:
                p_value = (np.log(target_value) - np.log(mu)) / beta
                prob = normal_distribution.cdf(p_value)
                target_probs[item['damage_state'].lower()] = prob

        # 2. Obtener pesos (WI)
        try:
            weights = {state: float(var.get()) for state, var in self.weights_vars.items()}
        except ValueError:
            messagebox.showerror("Error de Peso", "Los valores de los pesos (WI) deben ser numéricos.")
            return

        # 3. Calcular P(IM) - LÓGICA CORREGIDA
        # Las probabilidades están en orden: Minor < Moderate < Severe < Catastrophic
        # P(IM) = Diferencia entre excedencias consecutivas
        
        damage_order = ['minor', 'moderate', 'severe', 'catastrophic']
        eval_data = []

        # P(No Damage) = 1 - P(Minor excedido)
        prob_minor_exceed = target_probs.get('minor', 0)
        prob_no_damage = 1.0 - prob_minor_exceed
        eval_data.append({"state": "No Damage", "wi": 0, "p_im": prob_no_damage, "wi_p": 0})

        # P(IM) de los estados de daño
        # P(Minor) = P(Minor excedido) - P(Moderate excedido)
        # P(Moderate) = P(Moderate excedido) - P(Severe excedido)
        # P(Severe) = P(Severe excedido) - P(Catastrophic excedido)
        # P(Catastrophic) = P(Catastrophic excedido) - 0
        
        for i, state in enumerate(damage_order):
            prob_exceed_current = target_probs.get(state, 0)
            
            if i + 1 < len(damage_order):
                next_state = damage_order[i + 1]
                prob_exceed_next = target_probs.get(next_state, 0)
                prob_in_state = prob_exceed_current - prob_exceed_next
            else:
                # Para Catastrophic, es simplemente la probabilidad de excedencia
                prob_in_state = prob_exceed_current

            wi = weights.get(state.capitalize(), 0)
            eval_data.append({
                "state": state.capitalize(), 
                "wi": wi, 
                "p_im": prob_in_state, 
                "wi_p": wi * prob_in_state
            })

        # 4. Llenar la tabla
        for row in eval_data:
            eval_tree.insert("", "end", values=(
                row["state"], 
                f'{row["wi"]:.2f}', 
                f'{row["p_im"]:.4f}', 
                f'{row["wi_p"]:.4f}'
            ))

        # 5. Calcular y mostrar totales
        total_damage = sum(row['wi_p'] for row in eval_data)
        total_damage_label.config(text=f"Total Damage: {total_damage:.4f}")

        # 6. Determinar el estado de daño esperado (máximo WI * P)
        # Excluimos "No Damage" para encontrar el estado más significativo
        damage_states_only = [d for d in eval_data if d['state'] != 'No Damage']
        most_likely_state_data = max(damage_states_only, key=lambda x: x['wi_p'], default=None)

        if most_likely_state_data and most_likely_state_data['wi_p'] > 0:
            state_name = most_likely_state_data['state']
            state_wi = most_likely_state_data['wi']
            
            colors = {
                'Minor': 'green', 
                'Moderate': '#b38600',  # Amarillo oscuro para legibilidad
                'Severe': 'orange', 
                'Catastrophic': 'red'
            }
            text_color = colors.get(state_name, COLOR_TEXTO)

            damage_state_label.config(
                text=f"DAMAGE STATE: {state_wi:.0f} → {state_name}",
                foreground=text_color
            )
        else:
            damage_state_label.config(
                text="DAMAGE STATE: 0 → No Damage", 
                foreground='darkgreen'
            )

        # 7. Mostrar el frame de evaluación
        eval_frame.pack(fill="x", pady=15, expand=True)


    def _export_to_excel(self):
        has_pga_data = self.summary_df_pga is not None and self.detailed_df_pga is not None
        has_drift_data = self.summary_df_drift is not None and self.detailed_df_drift is not None

        if not has_pga_data and not has_drift_data:
            messagebox.showwarning("Sin Datos", "Primero debes generar las curvas de fragilidad para poder exportar.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Archivos Excel", "*.xlsx")],
            title="Guardar datos de Curvas de Fragilidad"
        )
        if not file_path:
            return

        try:
            # Crear un DataFrame para la evaluación de daño
            def create_damage_eval_df(eval_widgets, total_damage_text, damage_state_text):
                tree = eval_widgets['tree']
                data = []
                for item_id in tree.get_children():
                    values = tree.item(item_id, 'values')
                    data.append(values)
                
                df = pd.DataFrame(data, columns=["Damage State", "WI", "P(IM)", "WI * P(IM)"])
                
                # Añadir las filas de resumen
                summary_data = {
                    "Damage State": ["", total_damage_text, damage_state_text],
                    "WI": ["", "", ""],
                    "P(IM)": ["", "", ""],
                    "WI * P(IM)": ["", "", ""]
                }
                summary_df = pd.DataFrame(summary_data)
                return pd.concat([df, summary_df], ignore_index=True)

            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                if has_pga_data:
                    # --- Hoja 1: Datos de Fragilidad PGA ---
                    sheet_name_pga_data = 'Fragilidad PGA - Datos'
                    pga_summary_cols = {
                        "impact_grade": "Grados de Impacto",
                        "damage_state": "Estado de Daño",
                        "mean_pga_g": "Media PGA [g]",
                        "std_dev_pga_g": "Desviacion Estandar PGA [g]",
                        "beta": "Beta de PGA \"β\""
                    }
                    # Seleccionar y renombrar solo las columnas de PGA
                    summary_export_pga = self.summary_df_pga[pga_summary_cols.keys()].rename(columns=pga_summary_cols)
                    summary_export_pga.to_excel(writer, sheet_name=sheet_name_pga_data, index=False, startrow=3, startcol=0)
                    self.detailed_df_pga.to_excel(writer, sheet_name=sheet_name_pga_data, index=False, startrow=10, startcol=1)

                    # --- Hoja 2: Evaluación de Daño PGA ---
                    if self.damage_eval_frame_pga.winfo_ismapped():
                        sheet_name_pga_eval = 'Fragilidad PGA - Evaluacion'
                        eval_df_pga = create_damage_eval_df(
                            self.damage_eval_frame_pga.widgets,
                            self.damage_eval_frame_pga.widgets['total_label'].cget('text'),
                            self.damage_eval_frame_pga.widgets['state_label'].cget('text')
                        )
                        eval_df_pga.to_excel(writer, sheet_name=sheet_name_pga_eval, index=False)

                if has_drift_data:
                    # --- Hoja 3: Datos de Fragilidad Drift ---
                    sheet_name_drift_data = 'Fragilidad Drift - Datos'
                    drift_summary_cols = {
                        "impact_grade": "Grados de Impacto",
                        "damage_state": "Estado de Daño",
                        "mean_drift": "Media Drift",
                        "std_dev_drift": "Desviacion Estandar Drift",
                        "beta": "Beta de Drift \"β\""
                    }
                    # Seleccionar y renombrar solo las columnas de Drift
                    summary_export_drift = self.summary_df_drift[drift_summary_cols.keys()].rename(columns=drift_summary_cols)
                    summary_export_drift.to_excel(writer, sheet_name=sheet_name_drift_data, index=False, startrow=3, startcol=0)
                    self.detailed_df_drift.to_excel(writer, sheet_name=sheet_name_drift_data, index=False, startrow=10, startcol=1)

                    # --- Hoja 4: Evaluación de Daño Drift ---
                    if self.damage_eval_frame_drift.winfo_ismapped():
                        sheet_name_drift_eval = 'Fragilidad Drift - Evaluacion'
                        eval_df_drift = create_damage_eval_df(
                            self.damage_eval_frame_drift.widgets,
                            self.damage_eval_frame_drift.widgets['total_label'].cget('text'),
                            self.damage_eval_frame_drift.widgets['state_label'].cget('text')
                        )
                        eval_df_drift.to_excel(writer, sheet_name=sheet_name_drift_eval, index=False)
            
            if messagebox.askyesno("Éxito", f"Datos exportados exitosamente a:\n{file_path}\n\n¿Desea abrir el archivo?"):
                os.startfile(file_path)
        except Exception as e:
            messagebox.showerror("Error de Exportación", f"No se pudo guardar el archivo.\nError: {e}")

    def _view_in_external_window(self):
        if not self.fig_pga and not self.fig_drift:
            messagebox.showwarning("Sin Gráfico", "Primero debes generar las curvas de fragilidad.")
            return
        
        try:
            if self.fig_pga:
                self._clone_and_show_figure(self.fig_pga, 'FRAGILITY CURVES (PGA)')
            if self.fig_drift:
                self._clone_and_show_figure(self.fig_drift, 'FRAGILITY CURVES (Drift)')
            
            plt.show()
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo mostrar el gráfico en una ventana externa: {e}")

    def _clone_and_show_figure(self, original_fig, title):
        """Clona una figura de matplotlib y la prepara para mostrarla."""
        new_fig, new_ax = plt.subplots(figsize=original_fig.get_size_inches())
        new_fig.canvas.manager.set_window_title(title)

        # 1. Copiar todas las líneas
        for line in original_fig.axes[0].get_lines():
            new_ax.plot(
                line.get_xdata(), line.get_ydata(),
                label=line.get_label(),
                color=line.get_color(),
                linestyle=line.get_linestyle(),
                linewidth=line.get_linewidth(),
                marker=line.get_marker(),
                markersize=line.get_markersize(),
                markeredgecolor=line.get_markeredgecolor(),
                markeredgewidth=line.get_markeredgewidth(),
                zorder=line.get_zorder()
            )

        # 2. Copiar anotaciones de texto (valores de probabilidades)
        for text in original_fig.axes[0].texts:
            new_ax.text(
                x=text.get_position()[0], 
                y=text.get_position()[1], 
                s=text.get_text(),
                fontsize=text.get_fontsize(),
                color=text.get_color(),
                weight=text.get_weight(),
                ha=text.get_ha(),
                va=text.get_va(),
                bbox=None,  # Sin fondo
                zorder=text.get_zorder()
            )

        # Copiar propiedades del eje
        original_ax = original_fig.axes[0]
        new_ax.set_title(original_ax.get_title(), fontsize=16, weight='bold')
        new_ax.set_xlabel(original_ax.get_xlabel(), fontsize=12)
        new_ax.set_ylabel(original_ax.get_ylabel(), fontsize=12)
        new_ax.grid(True, which="both", linestyle='--', linewidth=0.5, zorder=0)
        new_ax.set_xlim(original_ax.get_xlim())
        new_ax.set_ylim(original_ax.get_ylim())
        new_ax.legend(title="Curves", fontsize='small', loc='lower right')
        new_fig.tight_layout()