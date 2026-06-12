import os
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
import re
from scipy.interpolate import interp1d, make_interp_spline

def read_max_structure_csv(file_path):
    """
    Lee un archivo max_structure.csv, parseando la notación científica y
    ignorando la fila de resumen 'total'.
    Devuelve un pandas DataFrame con los datos relevantes de los pisos.
    """
    try:
        # Leer la primera línea para obtener los encabezados
        with open(file_path, 'r') as f:
            header_line = f.readline().strip()
        
        # Limpiar y dividir los encabezados
        headers = [h.strip() for h in header_line.split(',') if h.strip()]

        # Leer el archivo CSV usando pandas, saltando el encabezado y sin asignar uno nuevo.
        # Esto evita problemas con comas finales que crean columnas extra.
        df = pd.read_csv(
            file_path,
            sep=r'\s*,\s*',  # Separador: una coma rodeada de cero o más espacios
            header=None,      # No leer el encabezado desde el archivo
            skiprows=1,       # Saltar la fila del encabezado que ya leímos
            engine='python',  # Necesario para usar sep con regex
            comment='t'  # Ignora líneas que empiezan con 't' (para 'total')
        )

        # Descartar la última columna si está completamente vacía (causada por la coma final)
        if df.iloc[:, -1].isnull().all():
            df = df.iloc[:, :-1]

        # Asignar los nombres de columna correctos
        df.columns = headers[:len(df.columns)]

        # Convertir columnas relevantes a float (pandas maneja notación científica)
        numeric_cols = ['F', 'h(cm)', 'sdx(cm)', 'sdy(cm)', 'drx', 'dry', 'sfx(kN)', 'sfy(kN)',
                        'dx(cm)', 'dy(cm)', 'rz(rad)', 'vx(cm/s)', 'vy(cm/s)',
                        'ax(gal)', 'ay(gal)', 'D.I(F)', 'D.I(F+W)',]
        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # Eliminar cualquier fila que se haya convertido completamente en NaN después de la coerción
        df = df.dropna(how='all')

        return df
    except Exception as e:
        print(f"Error al leer {file_path}: {e}")
        return None

def extract_ida_point(df_max_structure):
    """
    Para cada dirección (X e Y), encuentra el máximo drift (drx o dry) y la
    máxima aceleración (ax o ay) en toda la estructura.
    """
    if df_max_structure is None or df_max_structure.empty:
        return pd.NA, pd.NA, pd.NA, pd.NA
    
    # Para la dirección X, encuentra el máximo 'drx' y el máximo 'ax(gal)' en sus respectivas columnas.
    point_drx = df_max_structure['drx'].max() if 'drx' in df_max_structure.columns else pd.NA
    point_ax = df_max_structure['ax(gal)'].max() if 'ax(gal)' in df_max_structure.columns else pd.NA
    
    # Para la dirección Y, encuentra el máximo 'dry' y el máximo 'ay(gal)' en sus respectivas columnas.
    point_dry = df_max_structure['dry'].max() if 'dry' in df_max_structure.columns else pd.NA
    point_ay = df_max_structure['ay(gal)'].max() if 'ay(gal)' in df_max_structure.columns else pd.NA
    
    return point_drx, point_dry, point_ax, point_ay

def plot_ida_curves(results_base_folder, interpolation_kind='cubic', thresholds_to_plot=None, pga_thresholds_to_plot=None, show_points=True, show_pga_thresholds=False, direction='both'):
    """
    Recopila datos de los archivos max_structure.csv de diferentes análisis POWER
    y grafica las curvas IDA para las direcciones X e Y.
    
    Args:
        results_base_folder (str): Ruta a la carpeta de resultados.
        interpolation_kind (str): Tipo de interpolación ('linear', 'quadratic', 'cubic').
        thresholds_to_plot (dict, optional): Diccionario con umbrales de DRIFT a graficar.
        pga_thresholds_to_plot (dict, optional): Diccionario con umbrales de PGA a graficar.
        show_points (bool): Si es True, grafica los puntos de datos individuales.
        show_pga_thresholds (bool): Si es True, grafica los umbrales de PGA.
        direction (str): 'x', 'y', o 'both' para determinar qué curvas graficar.
    """
    ida_data_x = {} # {nombre_sismo: [(max_drx, max_ax), ...]}
    ida_data_y = {} # {nombre_sismo: [(max_dry, max_ay), ...]}

    if not os.path.isdir(results_base_folder):
        return None, None, None, None, None, "La carpeta de resultados base no existe."

    # Buscar carpetas de análisis (ej. ADNL_POWER_1p5_1p5_1p0)
    power_folders = [d for d in os.listdir(results_base_folder) if os.path.isdir(os.path.join(results_base_folder, d)) and d.startswith("ADNL_POWER_")]
    
    if not power_folders:
        return None, None, None, None, None, "No se encontraron carpetas de análisis (ADNL_POWER_...) en la ruta especificada."

    # Ordenar las carpetas de POWER para asegurar un orden consistente en la gráfica
    power_folders.sort()

    for power_folder_name in power_folders:
        current_power_path = os.path.join(results_base_folder, power_folder_name)
        
        # Cada carpeta de POWER contiene subcarpetas para cada sismo
        earthquake_folders = [d for d in os.listdir(current_power_path) if os.path.isdir(os.path.join(current_power_path, d))]

        for sismo_name in earthquake_folders:
            max_structure_path = os.path.join(current_power_path, sismo_name, "max_structure.csv")
            
            if os.path.exists(max_structure_path):
                df = read_max_structure_csv(max_structure_path)
                if df is not None and not df.empty:
                    max_drx, max_dry, max_ax, max_ay = extract_ida_point(df)
                    
                    if sismo_name not in ida_data_x:
                        ida_data_x[sismo_name] = []
                        ida_data_y[sismo_name] = []
                    
                    ida_data_x[sismo_name].append((max_drx, max_ax))
                    ida_data_y[sismo_name].append((max_dry, max_ay))
            else:
                print(f"Advertencia: No se encontró max_structure.csv en {os.path.join(current_power_path, sismo_name)}")

    if not ida_data_x:
        return None, None, None, None, None, "No se encontraron datos válidos de max_structure.csv para generar curvas IDA."


    # Añadir el punto de origen (0,0) a cada sismo para que la curva empiece desde ahí
    for sismo_name in ida_data_x:
        ida_data_x[sismo_name].append((0, 0))
    for sismo_name in ida_data_y:
        ida_data_y[sismo_name].append((0, 0))

    # --- Graficación (se crean las figuras aquí) ---
    fig_x, ax_x = plt.subplots(figsize=(10, 7))
    fig_y, ax_y = plt.subplots(figsize=(10, 7))
    fig_global, ax_global = plt.subplots(figsize=(10, 7))

    # Decidir si mostrar la leyenda basado en el número de sismos
    show_legend = len(ida_data_x) <= 5

    # --- Graficar curvas IDA para la dirección X ---
    for i, (sismo_name, points) in enumerate(ida_data_x.items()):
        # Filtrar puntos nulos y ordenar por drift
        valid_points = sorted([p for p in points if p[0] is not None and p[1] is not None and pd.notna(p[0]) and pd.notna(p[1])], key=lambda p: p[0])
        if len(valid_points) < 2: continue # No se puede interpolar con menos de 2 puntos

        drx_values = [p[0] for p in valid_points]
        ax_values_g = [p[1] / 981.0 for p in valid_points] # Convertir a g

        # Crear un eje de drift suave y denso SOLO para el rango de esta curva
        smooth_drx_local = np.linspace(min(drx_values), max(drx_values), 150)

        # --- Lógica de Interpolación con Degradación Segura ---
        # Determina el mejor tipo de interpolación posible basado en la elección del usuario y los puntos disponibles.
        kind = interpolation_kind
        if kind == 'cubic' and len(valid_points) < 4:
            kind = 'quadratic' # Degradar a cuadrática si no hay suficientes puntos para cúbica
        if kind == 'quadratic' and len(valid_points) < 3:
            kind = 'linear' # Degradar a lineal si no hay suficientes para cuadrática
        
        # La interpolación lineal solo necesita 2 puntos, lo cual ya está verificado arriba.
        try:
            interp_func = interp1d(drx_values, ax_values_g, kind=kind, bounds_error=False, fill_value=np.nan)
        except ValueError: # Fallback por si algo inesperado ocurre
            print(f"Advertencia: No se pudo interpolar para {sismo_name} en X. Saltando.")
            continue
        
        # Graficar la curva suavizada y los puntos de datos reales
        line, = ax_x.plot(smooth_drx_local, interp_func(smooth_drx_local), linestyle='-', label=f'Sismo X: {sismo_name}')
        if show_points:
            ax_x.scatter(drx_values, ax_values_g, color=line.get_color(), s=20, zorder=5) # s=tamaño, zorder=capa
        
        # Graficar en el plot global
        color = plt.cm.get_cmap('tab20')(i / len(ida_data_x))
        ax_global.plot(smooth_drx_local, interp_func(smooth_drx_local), linestyle='-', label=f'Sismo X: {sismo_name}', color=color)
        if show_points:
            ax_global.scatter(drx_values, ax_values_g, color=color, s=20, zorder=5)

    # Dibujar umbrales de daño si se proporcionaron
    if thresholds_to_plot:
        colors_drift = plt.cm.viridis(np.linspace(0.3, 0.9, len(thresholds_to_plot)))
        for i, (label, value) in enumerate(thresholds_to_plot.items()):
            ax_x.axvline(x=value, color=colors_drift[i], linestyle='--', linewidth=1.5, label=f'Umbral Drift: {label}')

    # Dibujar umbrales de PGA si se proporcionaron y están habilitados
    if pga_thresholds_to_plot and show_pga_thresholds:
        colors_pga = plt.cm.plasma(np.linspace(0.2, 0.8, len(pga_thresholds_to_plot)))
        for i, (label, value) in enumerate(pga_thresholds_to_plot.items()):
            if pd.notna(value):
                ax_x.axhline(y=value, color=colors_pga[i], linestyle=':', linewidth=1.5, label=f'Umbral PGA: {label}')


    ax_x.set_xlabel("Máximo Drift de Entrepiso (drx)")
    ax_x.set_ylabel("Aceleración Espectral Pico (PGA, g)")
    ax_x.set_title("Curvas IDA (PGA vs Drift) - Dirección X")
    ax_x.grid(True, which="both", ls="--", alpha=0.7)
    if show_legend:
        ax_x.legend(fontsize=8)
    fig_x.tight_layout()

    # Graficar curvas IDA para la dirección Y
    for i, (sismo_name, points) in enumerate(ida_data_y.items()):
        # Filtrar puntos nulos y ordenar por drift
        valid_points = sorted([p for p in points if p[0] is not None and p[1] is not None and pd.notna(p[0]) and pd.notna(p[1])], key=lambda p: p[0])
        if len(valid_points) < 2: continue

        dry_values = [p[0] for p in valid_points]
        ay_values_g = [p[1] / 981.0 for p in valid_points] # Convertir a g

        # Crear un eje de drift suave y denso SOLO para el rango de esta curva
        smooth_dry_local = np.linspace(min(dry_values), max(dry_values), 150)

        # --- Lógica de Interpolación con Degradación Segura ---
        kind = interpolation_kind
        if kind == 'cubic' and len(valid_points) < 4:
            kind = 'quadratic'
        if kind == 'quadratic' and len(valid_points) < 3:
            kind = 'linear'
        
        try:
            interp_func = interp1d(dry_values, ay_values_g, kind=kind, bounds_error=False, fill_value=np.nan)
        except ValueError:
            print(f"Advertencia: No se pudo interpolar para {sismo_name} en Y. Saltando.")
            continue
        
        line, = ax_y.plot(smooth_dry_local, interp_func(smooth_dry_local), linestyle='-', label=f'Sismo Y: {sismo_name}')
        if show_points:
            ax_y.scatter(dry_values, ay_values_g, color=line.get_color(), s=20, zorder=5)

        # Graficar en el plot global
        color = plt.cm.get_cmap('tab20')(i / len(ida_data_y) + 0.05) # Offset color
        ax_global.plot(smooth_dry_local, interp_func(smooth_dry_local), linestyle='--', label=f'Sismo Y: {sismo_name}', color=color)
        if show_points:
            ax_global.scatter(dry_values, ay_values_g, color=color, s=20, zorder=5, marker='x')

    # Dibujar umbrales de daño si se proporcionaron
    if thresholds_to_plot:
        colors_drift = plt.cm.viridis(np.linspace(0.3, 0.9, len(thresholds_to_plot)))
        for i, (label, value) in enumerate(thresholds_to_plot.items()):
            ax_y.axvline(x=value, color=colors_drift[i], linestyle='--', linewidth=1.5, label=f'Umbral Drift: {label}')

    # Dibujar umbrales de PGA si se proporcionaron y están habilitados
    if pga_thresholds_to_plot and show_pga_thresholds:
        colors_pga = plt.cm.plasma(np.linspace(0.2, 0.8, len(pga_thresholds_to_plot)))
        for i, (label, value) in enumerate(pga_thresholds_to_plot.items()):
            if pd.notna(value):
                ax_y.axhline(y=value, color=colors_pga[i], linestyle=':', linewidth=1.5, label=f'Umbral PGA: {label}')
                
    ax_y.set_xlabel("Máximo Drift de Entrepiso (dry)")
    ax_y.set_ylabel("Aceleración Espectral Pico (PGA, g)")
    ax_y.set_title("Curvas IDA (PGA vs Drift) - Dirección Y")
    ax_y.grid(True, which="both", ls="--", alpha=0.7)
    if show_legend:
        ax_y.legend(fontsize=8)
    fig_y.tight_layout()
    
    # --- Configuración del gráfico Global ---
    # Dibujar umbrales de daño (DRIFT) si se proporcionaron
    if thresholds_to_plot:
        colors_drift = plt.cm.viridis(np.linspace(0.3, 0.9, len(thresholds_to_plot)))
        for i, (label, value) in enumerate(thresholds_to_plot.items()):
            ax_global.axvline(x=value, color=colors_drift[i], linestyle='--', linewidth=1.5, label=f'Umbral Drift: {label}')

    # Dibujar umbrales de PGA si se proporcionaron y están habilitados
    if pga_thresholds_to_plot and show_pga_thresholds:
        colors_pga = plt.cm.plasma(np.linspace(0.2, 0.8, len(pga_thresholds_to_plot)))
        for i, (label, value) in enumerate(pga_thresholds_to_plot.items()):
            if pd.notna(value):
                ax_global.axhline(y=value, color=colors_pga[i], linestyle=':', linewidth=1.5, label=f'Umbral PGA: {label}')

    ax_global.set_xlabel("Máximo Drift de Entrepiso")
    ax_global.set_ylabel("Aceleración Espectral Pico (PGA, g)")
    ax_global.set_title("Curvas IDA Globales (PGA vs Drift)")
    ax_global.grid(True, which="both", ls="--", alpha=0.7)
    if show_legend:
        ax_global.legend(fontsize=8)
    fig_global.tight_layout()

    return fig_x, fig_y, fig_global, ida_data_x, ida_data_y, None # Returns figures, data, and no error message

def export_ida_data_to_xlsx(file_path, ida_data_x, ida_data_y, thresholds, pga_thresholds_for_drift=None):
    """
    Exporta los datos de las curvas IDA a un archivo Excel con dos hojas.
    """
    # --- Nueva sección para la tabla de resumen de umbrales ---
    # thresholds ahora es un argumento
    summary_data = []

    # Función para interpolar PGA en un umbral de drift dado
    def get_pga_at_threshold(points, threshold_drift):
        # Ordenar puntos por drift (eje x)
        valid_points = sorted([p for p in points if p[0] is not None and p[1] is not None and pd.notna(p[0]) and pd.notna(p[1])], key=lambda p: p[0])
        if len(valid_points) < 2: return np.nan

        drifts = np.array([p[0] for p in valid_points])
        pgas_g = np.array([p[1] / 981.0 for p in valid_points])

        # Encontrar los dos puntos entre los que se encuentra el umbral
        if threshold_drift < drifts[0] or threshold_drift > drifts[-1]:
            return np.nan # No extrapolar

        # np.searchsorted encuentra el índice donde se insertaría el valor para mantener el orden
        idx = np.searchsorted(drifts, threshold_drift)
        if idx == 0 or idx == len(drifts): return np.nan # Fuera de rango

        # Puntos para la interpolación lineal manual
        x1, x2 = drifts[idx-1], drifts[idx]
        y1, y2 = pgas_g[idx-1], pgas_g[idx]

        # Fórmula de interpolación lineal
        return y1 + (threshold_drift - x1) * (y2 - y1) / (x2 - x1)

    # Función para interpolar Drift en un PGA dado.
    def get_drift_at_threshold(points, threshold_pga):
        # Ordenar por PGA para una interpolación correcta
        valid_points = sorted([p for p in points if p[0] is not None and p[1] is not None and pd.notna(p[0]) and pd.notna(p[1])], key=lambda p: p[1])
        if len(valid_points) < 2: return np.nan

        drifts = np.array([p[0] for p in valid_points])
        pgas_g = np.array([p[1] / 981.0 for p in valid_points])

        if threshold_pga < pgas_g[0] or threshold_pga > pgas_g[-1]:
            return np.nan # No extrapolar

        idx = np.searchsorted(pgas_g, threshold_pga)
        if idx == 0 or idx == len(pgas_g): return np.nan

        x1, x2 = pgas_g[idx-1], pgas_g[idx]
        y1, y2 = drifts[idx-1], drifts[idx]

        return y1 + (threshold_pga - x1) * (y2 - y1) / (x2 - x1)

    # Procesar datos de dirección X
    for sismo, points in ida_data_x.items():
        row = {"SISMOS": sismo, "DIRECCION": "X"}
        for label, value in thresholds.items():
            pga = get_pga_at_threshold(points, value)
            row[f"PGA(g) {label}"] = pga
        summary_data.append(row)

    # Procesar datos de dirección Y
    for sismo, points in ida_data_y.items():
        row = {"SISMOS": sismo, "DIRECCION": "Y"}
        for label, value in thresholds.items():
            pga = get_pga_at_threshold(points, value)
            row[f"PGA(g) {label}"] = pga
        summary_data.append(row)

    df_summary_pga = pd.DataFrame(summary_data)

    # Calcular Media y Desviación Estándar si hay datos
    if not df_summary_pga.empty:
        pga_cols = [col for col in df_summary_pga.columns if col.startswith("PGA(g)")]
        media_pga = df_summary_pga[pga_cols].mean().to_dict()
        media_pga.update({"SISMOS": "", "DIRECCION": "MEDIA"})
        desv_est_pga = df_summary_pga[pga_cols].std().to_dict()
        desv_est_pga.update({"SISMOS": "", "DIRECCION": "Desv Estandar"})
        df_summary_pga = pd.concat([df_summary_pga, pd.DataFrame([media_pga, desv_est_pga])], ignore_index=True)

    try:
        with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
            # --- Hoja de Dirección X ---
            df_x = pd.DataFrame()
            for sismo, points in sorted(ida_data_x.items()):
                points.sort(key=lambda p: p[0]) # Ordenar por drift
                drx_values = [p[0] for p in points]
                ax_gal_values = [p[1] for p in points]
                ax_g_values = [val / 981.0 if val is not None else None for val in ax_gal_values]
                
                temp_df = pd.DataFrame({
                    f'drx_{sismo}': drx_values,
                    f'ax(gal)_{sismo}': ax_gal_values,
                    f'PGA_x(g)_{sismo}': ax_g_values
                })
                df_x = pd.concat([df_x, temp_df], axis=1)
            df_x.to_excel(writer, sheet_name='Dirección X', index=False)

            # --- Hoja de Dirección Y ---
            df_y = pd.DataFrame()
            for sismo, points in sorted(ida_data_y.items()):
                points.sort(key=lambda p: p[0]) # Ordenar por drift
                dry_values = [p[0] for p in points]
                ay_gal_values = [p[1] for p in points]
                ay_g_values = [val / 981.0 if val is not None else None for val in ay_gal_values]
                
                temp_df = pd.DataFrame({
                    f'dry_{sismo}': dry_values,
                    f'ay(gal)_{sismo}': ay_gal_values,
                    f'PGA_y(g)_{sismo}': ay_g_values
                })
                df_y = pd.concat([df_y, temp_df], axis=1)
            df_y.to_excel(writer, sheet_name='Dirección Y', index=False)

            # --- Nueva Hoja: Resumen de Umbrales ---
            if not df_summary_pga.empty:
                df_summary_pga.to_excel(writer, sheet_name='Resumen Umbrales PGA', index=False)

            # --- Cuarta Hoja: Resumen de Drifts ---
            # Se replica la lógica del JSON para asegurar consistencia.
            # Se usa el df_summary_pga SIN las filas de MEDIA y DESV EST para calcular la media de PGA.
            df_pga_sin_resumen = pd.DataFrame(summary_data)
            if not df_pga_sin_resumen.empty:                
                # 1. Determinar qué umbrales de PGA usar para el cálculo de drift.
                # Si no se proporcionan umbrales personalizados, se calculan las medias.
                if pga_thresholds_for_drift is None or not any(pga_thresholds_for_drift.values()):
                    pga_cols = [col for col in df_pga_sin_resumen.columns if col.startswith("PGA(g)")]
                    pga_thresholds_to_use = df_pga_sin_resumen[pga_cols].mean().to_dict()
                else: # Usar los umbrales personalizados proporcionados
                    pga_cols = [f"PGA(g) {lbl}" for lbl in pga_thresholds_for_drift.keys()]
                    pga_thresholds_to_use = {pga_col: val for pga_col, val in zip(pga_cols, pga_thresholds_for_drift.values())}


                # 2. Para cada media de PGA, interpolar el drift en cada curva IDA
                drift_individual_rows = []
                for sismo, points in ida_data_x.items():
                    row = {"SISMOS": sismo, "DIRECCION": "X"}
                    for pga_col_label, mean_pga_value in pga_thresholds_to_use.items():
                        drift_col_label = f"Drift en {pga_col_label.replace('PGA(g)', 'Media PGA')}" # ej: "Drift en Media PGA Umbral 1"
                        row[drift_col_label] = get_drift_at_threshold(points, mean_pga_value) if pd.notna(mean_pga_value) else np.nan
                    drift_individual_rows.append(row)
                
                for sismo, points in ida_data_y.items():
                    row = {"SISMOS": sismo, "DIRECCION": "Y"}
                    for pga_col_label, mean_pga_value in pga_thresholds_to_use.items():
                        drift_col_label = f"Drift en {pga_col_label.replace('PGA(g)', 'Media PGA')}" # ej: "Drift en Media PGA Umbral 1"
                        row[drift_col_label] = get_drift_at_threshold(points, mean_pga_value) if pd.notna(mean_pga_value) else np.nan
                    drift_individual_rows.append(row)

                df_summary_drift = pd.DataFrame(drift_individual_rows)

                # 3. Calcular Media y Desviación Estándar y añadirlas al final
                if not df_summary_drift.empty:
                    drift_cols = [col for col in df_summary_drift.columns if col.startswith("Drift en")]
                    media_drift = df_summary_drift[drift_cols].mean().to_dict()
                    media_drift.update({"SISMOS": "", "DIRECCION": "MEDIA"})
                    desv_est_drift = df_summary_drift[drift_cols].std(ddof=1).to_dict() # Usar ddof=1 para desviación estándar muestral
                    desv_est_drift.update({"SISMOS": "", "DIRECCION": "Desv Estandar"})
                    df_summary_drift = pd.concat([df_summary_drift, pd.DataFrame([media_drift, desv_est_drift])], ignore_index=True)
                
                df_summary_drift.to_excel(writer, sheet_name='Resumen Drifts', index=False)

        return True, "Datos exportados exitosamente."
    except Exception as e:
        return False, f"Ocurrió un error al exportar a Excel: {e}"

def generate_and_save_ida_summary(threshold_dict_vars, ida_data_x, ida_data_y, pga_thresholds_for_drift=None, calculate_only_pga=False):
    """
    Calcula las estadísticas de resumen de IDA (media, std) y las guarda en un archivo JSON.
    """
    thresholds, error = parse_thresholds_from_dict_of_vars(threshold_dict_vars)
    if error:
        return None, error, None, None

    summary_data = []

    def get_pga_at_threshold(points, threshold_drift):
        valid_points = sorted([p for p in points if p[0] is not None and p[1] is not None and pd.notna(p[0]) and pd.notna(p[1])], key=lambda p: p[0])
        if len(valid_points) < 2: return np.nan
        drifts = np.array([p[0] for p in valid_points])
        pgas_g = np.array([p[1] / 981.0 for p in valid_points])
        if threshold_drift < drifts[0] or threshold_drift > drifts[-1]: return np.nan
        idx = np.searchsorted(drifts, threshold_drift)
        if idx == 0 or idx == len(drifts): return np.nan
        x1, x2 = drifts[idx-1], drifts[idx]
        y1, y2 = pgas_g[idx-1], pgas_g[idx]
        return y1 + (threshold_drift - x1) * (y2 - y1) / (x2 - x1)

    def get_drift_at_threshold(points, threshold_pga):
        valid_points = sorted([p for p in points if p[0] is not None and p[1] is not None and pd.notna(p[0]) and pd.notna(p[1])], key=lambda p: p[1])
        if len(valid_points) < 2: return np.nan
        drifts = np.array([p[0] for p in valid_points])
        pgas_g = np.array([p[1] / 981.0 for p in valid_points])
        if threshold_pga < pgas_g[0] or threshold_pga > pgas_g[-1]: return np.nan
        idx = np.searchsorted(pgas_g, threshold_pga)
        if idx == 0 or idx == len(pgas_g): return np.nan
        x1, x2 = pgas_g[idx-1], pgas_g[idx]
        y1, y2 = drifts[idx-1], drifts[idx]
        return y1 + (threshold_pga - x1) * (y2 - y1) / (x2 - x1)

    for sismo, points in ida_data_x.items():
        row = {"SISMOS": sismo, "DIRECCION": "X"}
        for label, value in thresholds.items(): 
            row[f"PGA(g) {label}"] = get_pga_at_threshold(points, value)
        summary_data.append(row)

    for sismo, points in ida_data_y.items():
        row = {"SISMOS": sismo, "DIRECCION": "Y"}
        for label, value in thresholds.items(): 
            row[f"PGA(g) {label}"] = get_pga_at_threshold(points, value)
        summary_data.append(row)

    df_summary = pd.DataFrame(summary_data)

    if not df_summary.empty:
        pga_cols = [col for col in df_summary.columns if col.startswith("PGA(g)")]
        media_pga_stats = df_summary[pga_cols].mean().to_dict()
        std_dev_stats = df_summary[pga_cols].std().to_dict()

        # Si solo se necesita el cálculo de PGA, retornamos un diccionario
        if calculate_only_pga:
            pga_stats_dict = {
                'mean_pga_g': media_pga_stats,
                'std_dev_pga_g': std_dev_stats
            }
            return None, None, pga_stats_dict, None

        # --- Calcular estadísticas de Drift ---
        if pga_thresholds_for_drift is None or not any(pga_thresholds_for_drift.values()):
            pga_thresholds_to_use = media_pga_stats
        else:
            pga_thresholds_to_use = {pga_col: val for pga_col, val in zip(pga_cols, pga_thresholds_for_drift.values())}

        drift_summary_data = []
        for pga_col_label, pga_threshold_value in pga_thresholds_to_use.items():
            if pd.isna(pga_threshold_value):
                continue
            
            drift_values_at_mean_pga = []
            for sismo, points in ida_data_x.items():
                drift = get_drift_at_threshold(points, pga_threshold_value)
                if not pd.isna(drift):
                    drift_values_at_mean_pga.append(drift)
            for sismo, points in ida_data_y.items():
                drift = get_drift_at_threshold(points, pga_threshold_value)
                if not pd.isna(drift):
                    drift_values_at_mean_pga.append(drift)
            
            if drift_values_at_mean_pga:
                drift_summary_data.append({
                    "impact_grade": pga_col_label,
                    "mean_drift": np.mean(drift_values_at_mean_pga),
                    "std_dev_drift": np.std(drift_values_at_mean_pga, ddof=1)
                })
        
        df_drift_stats = pd.DataFrame(drift_summary_data).set_index("impact_grade")

        damage_state_names = ["Minor", "Moderate", "Severe", "Catastrophic"]
        damage_states_map = {
            pga_col: damage_state_names[i] if i < len(damage_state_names) else f"Unknown_{i+1}"
            for i, pga_col in enumerate(pga_cols)
        }

        fragility_data = []
        for key in pga_cols:
            mu_pga = media_pga_stats.get(key)
            sigma_pga = std_dev_stats.get(key)
            beta_pga = np.sqrt(np.log(1 + (sigma_pga / mu_pga)**2)) if mu_pga and sigma_pga and mu_pga > 0 else None

            mu_drift = df_drift_stats.loc[key, 'mean_drift'] if key in df_drift_stats.index else None
            sigma_drift = df_drift_stats.loc[key, 'std_dev_drift'] if key in df_drift_stats.index else None
            beta_drift = np.sqrt(np.log(1 + (sigma_drift / mu_drift)**2)) if mu_drift and sigma_drift and mu_drift > 0 else None

            fragility_data.append({
                "impact_grade": key,
                "damage_state": damage_states_map.get(key, "Unknown"),
                "mean_pga_g": mu_pga,
                "std_dev_pga_g": sigma_pga,
                "beta_pga": beta_pga,
                "mean_drift": mu_drift,
                "std_dev_drift": sigma_drift,
                "beta_drift": beta_drift
            })
        
        try:
            import json
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            json_path = os.path.join(project_root, "ida_summary_stats.json")
            
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(fragility_data, f, ensure_ascii=False, indent=4)
            
            return json_path, None, media_pga_stats, df_drift_stats
        except Exception as e:
            return None, f"No se pudo guardar el archivo JSON de estadísticas. Error: {e}", None, None
    
    return None, "No se encontraron datos válidos para generar el resumen de estadísticas IDA.", None, None

def parse_thresholds_from_dict_of_vars(threshold_vars, allow_empty=False):
    """
    Convierte un diccionario de {label: (tk.StringVar, default_expr)} a {label: float_value}.
    Evalúa las expresiones matemáticas.
    """
    thresholds_to_plot = {}
    for label, var_tuple in threshold_vars.items():
        # Manejar tanto tuplas (var, default) como StringVar directos
        if isinstance(var_tuple, tuple):
            var = var_tuple[0]
        else:
            var = var_tuple
            
        expr = var.get() if hasattr(var, 'get') else str(var)
        
        if not expr and allow_empty:
            thresholds_to_plot[label] = np.nan
            continue
        
        if not expr:
            return None, f"El umbral '{label}' está vacío y no es permitido."
            
        try:
            # Usar eval es un riesgo de seguridad si la entrada no es confiable,
            # pero para este caso de uso (cálculos simples) es aceptable.
            value = eval(expr, {"__builtins__": {}}, {})
            thresholds_to_plot[label] = value
        except Exception as e:
            return None, f"Error al evaluar la expresión para el umbral '{label}': '{expr}'.\nError: {e}"
    
    return thresholds_to_plot, None