import os
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import Workbook
import numpy as np

# Importar los manejadores de archivos usando una ruta absoluta desde la raíz
from data.file_handler import leer_archivo_sismico_internacional, leer_csv_peligro_uniforme

def analizar_datos(ruta_intl, ruta_nac, periodos, ax=None, escala="log", estadisticas=None):
    """
    Función principal para analizar datos sísmicos y generar gráficas.
    Args:
        ruta_intl (str): Ruta a los datos sísmicos internacionales.
        ruta_nac (str): Ruta a los datos sísmicos nacionales.
        periodos (list): Lista de periodos de retorno a analizar.
        ax: Objeto Axes de Matplotlib para graficar.
        escala (str): Tipo de escala ("log" o "normal").
        estadisticas (dict): Opciones para graficar estadísticas de los datos internacionales.
    Returns:
        tuple: Una tupla conteniendo (espectros_intl, espectros_pu, datos_estadisticos_calculados)
               para ser usados en la exportación y graficado.
    """
    # Leer archivos internacionales (CSV)
    espectros_intl = []
    for filename in os.listdir(ruta_intl):
        if filename.lower().endswith((".csv", ".txt")):
            path = os.path.join(ruta_intl, filename)
            periodos_intl, aceleraciones_intl = leer_archivo_sismico_internacional(path)
            if periodos_intl and aceleraciones_intl and len(periodos_intl) == len(aceleraciones_intl):
                espectros_intl.append((periodos_intl, aceleraciones_intl, filename))

    # Leer espectros de peligro uniforme
    espectros_pu = {}
    for fname in os.listdir(ruta_nac):
        if fname.lower().endswith(".csv"):
            path = os.path.join(ruta_nac, fname)
            pu = leer_csv_peligro_uniforme(path)
            if pu:
                for periodo, vals in pu.items():
                    if periodo not in espectros_pu:
                        espectros_pu[periodo] = vals

    # Graficar
    mostrar_leyenda_intl = len(espectros_intl) <= 5

    for periodos_intl, aceleraciones_intl, label in espectros_intl:
        ax.plot(
            periodos_intl,
            aceleraciones_intl,
            color="gray",
            alpha=0.5,
            lw=1,
            label=f"Intl: {label}" if mostrar_leyenda_intl else None
        )

    # Inicializar el diccionario para devolver los datos estadísticos
    datos_estadisticos_calculados = {}

    # Calcular y graficar estadísticas si se solicitan
    if estadisticas and any(estadisticas.values()) and espectros_intl:
        # 1. Crear un eje común de periodos interpolando
        todos_los_periodos = set()
        for p, _, _ in espectros_intl:
            todos_los_periodos.update(p)
        periodos_comunes = np.array(sorted(list(todos_los_periodos)))

        # 2. Interpolar cada espectro en el eje común
        aceleraciones_interpoladas = []
        for p_orig, a_orig, _ in espectros_intl:
            # np.interp requiere que los puntos 'xp' (p_orig) estén ordenados
            p_sorted, a_sorted = zip(*sorted(zip(p_orig, a_orig)))
            interp_accel = np.interp(periodos_comunes, p_sorted, a_sorted)
            aceleraciones_interpoladas.append(interp_accel)
        
        matriz_aceleraciones = np.array(aceleraciones_interpoladas)

        # 3. Calcular y graficar las estadísticas solicitadas
        if estadisticas.get('max'):
            max_accel = np.max(matriz_aceleraciones, axis=0)
            ax.plot(periodos_comunes, max_accel, linestyle='--', color='black', lw=1.5, label='Máximo')
            datos_estadisticos_calculados['max'] = (periodos_comunes, max_accel)
        
        if estadisticas.get('mean'):
            mean_accel = np.mean(matriz_aceleraciones, axis=0)
            ax.plot(periodos_comunes, mean_accel, linestyle='--', color='darkviolet', lw=1.5, label='Media')
            datos_estadisticos_calculados['mean'] = (periodos_comunes, mean_accel)

        if estadisticas.get('p84'):
            p84_accel = np.percentile(matriz_aceleraciones, 84, axis=0)
            ax.plot(periodos_comunes, p84_accel, linestyle='--', color='darkcyan', lw=1.5, label='Percentil 84%')
            datos_estadisticos_calculados['p84'] = (periodos_comunes, p84_accel)

        if estadisticas.get('p5'):
            p5_accel = np.percentile(matriz_aceleraciones, 5, axis=0)
            ax.plot(periodos_comunes, p5_accel, linestyle='--', color='saddlebrown', lw=1.5, label='Percentil 5%')
            datos_estadisticos_calculados['p5'] = (periodos_comunes, p5_accel)


    colores_pu = {
        100: "seagreen",
        475: "orange",
        1000: "royalblue",
        2475: "red"
    }
    for periodo in periodos:
        for vals in espectros_pu.values():
            if periodo in vals:
                p, a = vals[periodo]
                ax.plot(p, a, color=colores_pu.get(periodo, "red"), lw=2, label=f"EPU {periodo} años")
                break

    if escala == "log":
        ax.set_xscale("log")
        ax.set_yscale("log")
    ax.set_xlabel("Periodo (s)")
    ax.set_ylabel("Aceleración (cm/s²)")
    ax.set_title(f"Espectro de Respuesta de Aceleraciones a Escala {escala.capitalize()}")
    ax.grid(True, which="both", ls="--", alpha=0.5)
    ax.legend(fontsize=8)

    return espectros_intl, espectros_pu, datos_estadisticos_calculados

def exportar_a_xlsx(ruta_archivo, datos_intl, datos_pu, periodos_seleccionados, datos_estadisticos=None):
    """
    Exporta los datos de espectros y estadísticas a un archivo XLSX con hojas separadas.

    Args:
        ruta_archivo (str): Ruta completa donde se guardará el archivo CSV.
        datos_intl (list): Lista con los datos de espectros internacionales.
        datos_pu (dict): Diccionario con los datos de espectro de peligro uniforme.
        periodos_seleccionados (list): Lista de los periodos de retorno (EPU) a exportar.
        datos_estadisticos (dict, optional): Diccionario con datos estadísticos. Defaults to None.
    """
    try:
        # 1. Crear el libro de trabajo y las hojas principales
        wb = Workbook()
        wb.remove(wb.active)  # Eliminar la hoja por defecto
        ws_epu = wb.create_sheet("EPU")
        ws_intl = wb.create_sheet("Ep Ac Int")

        # --- Hoja 1: Peligro Uniforme (EPU) ---
        df_epu = pd.DataFrame()
        for periodo_retorno in periodos_seleccionados:
            for vals in datos_pu.values():
                if periodo_retorno in vals:
                    periodos, aceleraciones = vals[periodo_retorno]
                    df_temp = pd.DataFrame({
                        'Periodo (s)': periodos,
                        f'Aceleracion_EPU_{periodo_retorno}_(cm/s²)': aceleraciones
                    })
                    if df_epu.empty:
                        df_epu = df_temp
                    else:
                        df_epu = pd.merge(df_epu, df_temp, on='Periodo (s)', how='outer')
                    break
        
        if not df_epu.empty:
            df_epu = df_epu.sort_values(by='Periodo (s)').reset_index(drop=True)
            ws_epu.append(list(df_epu.columns))
            for r in df_epu.itertuples(index=False):
                ws_epu.append(r)

        # --- Hoja 2: Aceleraciones Internacionales ---
        df_intl = pd.DataFrame()
        for periodos_intl, aceleraciones_intl, fname in datos_intl:
            nombre_columna = f'Aceleracion_Intl_{os.path.splitext(fname)[0]}_(cm/s²)'
            df_temp = pd.DataFrame({'Periodo (s)': periodos_intl, nombre_columna: aceleraciones_intl})
            if df_intl.empty:
                df_intl = df_temp
            else:
                df_intl = pd.merge(df_intl, df_temp, on='Periodo (s)', how='outer')

        if not df_intl.empty:
            df_intl = df_intl.sort_values(by='Periodo (s)').reset_index(drop=True)
            ws_intl.append(list(df_intl.columns))
            for r in df_intl.itertuples(index=False):
                ws_intl.append(r)

        # --- Hoja 3: Estadísticas (si existen) ---
        if datos_estadisticos and any(datos_estadisticos.values()):
            ws_stats = wb.create_sheet("Estadísticas")
            df_stats = pd.DataFrame()
            nombres_estadisticas = {
                'max': 'Maximo', 'mean': 'Media', 'p84': 'Percentil_84', 'p5': 'Percentil_5'
            }
            for key, (periodos, aceleraciones) in datos_estadisticos.items():
                nombre_legible = nombres_estadisticas.get(key, key.capitalize())
                nombre_columna = f'Aceleracion_Estadistica_{nombre_legible}_(cm/s²)'
                df_temp = pd.DataFrame({'Periodo (s)': periodos, nombre_columna: aceleraciones})
                df_stats = df_temp if df_stats.empty else pd.merge(df_stats, df_temp, on='Periodo (s)', how='outer')
            
            df_stats = df_stats.sort_values(by='Periodo (s)').reset_index(drop=True)
            ws_stats.append(list(df_stats.columns))
            for r in df_stats.itertuples(index=False):
                ws_stats.append(r)

        # 4. Guardar el archivo
        wb.save(ruta_archivo)
        return True, f"Datos exportados exitosamente a {ruta_archivo}"
    except Exception as e:
        return False, f"Error al exportar a XLSX: {e}"
