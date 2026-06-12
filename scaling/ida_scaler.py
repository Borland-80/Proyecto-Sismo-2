import os
import numpy as np
import pandas as pd
from tkinter import messagebox, simpledialog
# Importar los lectores de archivos y la función para calcular el espectro de diseño
from data.file_handler import leer_archivo_sismico_internacional, leer_archivo_sismico_nacional, leer_acelerograma_nacional_cismid, leer_acelerograma_nacional, leer_acelerograma_internacional_at2
from scaling.time_history_scaler import calcular_espectro_diseno

def escalar_para_ida(ruta_pseudo_aceleraciones, parametros_e030, ruta_repo_aceleraciones, formato_datos, direccion_componente):
    """
    Realiza el escalado para el Análisis Dinámico Incremental (IDA).
    1. Lee las pseudo-aceleraciones (espectros) para calcular los factores de escala.
    2. Cada espectro se escala para que su valor en T fundamental coincida con el del espectro de diseño.
    3. Lee las aceleraciones de repositorio (registros de tiempo) correspondientes.
    4. Aplica los mismos factores de escala a los registros de tiempo.
    """
    # --- 1. LEER PSEUDO-ACELERACIONES (ESPECTROS) ---
    archivos = [
        os.path.join(ruta_pseudo_aceleraciones, f) 
        for f in os.listdir(ruta_pseudo_aceleraciones) 
        if f.lower().endswith(('.txt', '.csv'))
    ]
    if not archivos:
        messagebox.showerror("Sin Archivos", f"No se encontraron archivos de pseudo-aceleraciones (.txt o .csv) en:\n{ruta_pseudo_aceleraciones}")
        return None

    T_fundamental = parametros_e030.get('T')
    if T_fundamental is None:
        messagebox.showerror("Error de Parámetro", "El periodo fundamental 'T' no está definido en los parámetros.")
        return None

    datos_pseudo_aceleraciones = {}
    periodos_ref = None

    for archivo in archivos:
        nombre_base = os.path.basename(archivo)
        try:
            if formato_datos == 'nacional':
                periodos, acc_ew, acc_ns, _ = leer_archivo_sismico_nacional(archivo) # Ignoramos metadata aquí
                if periodos is None: continue
                
                # Seleccionar la componente a usar
                componente_a_usar = acc_ew if direccion_componente == 'EW' else acc_ns
                datos_pseudo_aceleraciones[nombre_base] = {'periodos': np.array(periodos), 'aceleraciones': np.array(componente_a_usar)}

            elif formato_datos == 'internacional':
                periodos, aceleraciones = leer_archivo_sismico_internacional(archivo)
                if periodos is None: continue
                datos_pseudo_aceleraciones[nombre_base] = {'periodos': np.array(periodos), 'aceleraciones': np.array(aceleraciones)}

            if periodos_ref is None and periodos is not None:
                periodos_ref = np.array(periodos)

        except Exception as e:
            messagebox.showwarning("Error de Lectura (Pseudo)", f"No se pudo procesar el archivo de pseudo-aceleración {nombre_base}:\n{e}")

    if not datos_pseudo_aceleraciones:
        messagebox.showerror("Error de Lectura", "No se pudo leer ningún archivo de pseudo-aceleración válido.")
        return None

    # --- 2. CALCULAR ESPECTRO DE DISEÑO ---
    espectro_diseno = calcular_espectro_diseno(
        periodos=periodos_ref,
        Z=parametros_e030['Z'], U=parametros_e030['U'], S=parametros_e030['S'],
        Tp=parametros_e030['Tp'], Tl=parametros_e030['Tl'], R=parametros_e030['R']
    )

    # --- 3. Encontrar el punto de escalado en el Espectro de Diseño ---
    # Encontrar el índice del periodo más cercano al T fundamental
    idx_cercano = (np.abs(periodos_ref - T_fundamental)).argmin()
    periodo_escalado = periodos_ref[idx_cercano]
    sa_objetivo = espectro_diseno[idx_cercano]

    # --- 4. CALCULAR FACTORES DE ESCALA Y ESCALAR PSEUDO-ACELERACIONES ---
    sismos_escalados = {}
    factores_escala = {}

    for nombre, datos in datos_pseudo_aceleraciones.items():
        # Asegurarnos de que el sismo tiene el mismo punto de periodo para la comparación
        if not np.array_equal(datos['periodos'], periodos_ref):
            # Podríamos interpolar si los periodos no coinciden, pero por ahora lo saltamos
            print(f"Advertencia: Los periodos del sismo {nombre} no coinciden con la referencia. Se omite.")
            continue

        sa_sismo_en_T = datos['aceleraciones'][idx_cercano]

        if sa_sismo_en_T < 1e-9: # Evitar división por cero
            factor_escala = 0.0
            print(f"Advertencia: Aceleración nula en el periodo de escalado para {nombre}. Factor de escala será 0.")
        else:
            factor_escala = sa_objetivo / sa_sismo_en_T
        
        factores_escala[nombre] = factor_escala
        sismos_escalados[nombre] = datos['aceleraciones'] * factor_escala

    # --- 5. LEER Y ESCALAR ACELERACIONES DE REPOSITORIO (SI SE PROPORCIONARON) ---
    repo_aceleraciones_escaladas = {}
    repo_aceleraciones_originales = {}
    repo_metadata = {} # Diccionario para guardar dt y npts de cada archivo de repo
    if ruta_repo_aceleraciones and os.path.isdir(ruta_repo_aceleraciones):
        for nombre_pseudo, factor in factores_escala.items():
            # Intentar encontrar el archivo de repositorio correspondiente
            # Asumimos que los nombres son similares (ej. "sismo1.csv" y "sismo1_repo.txt")
            nombre_base_pseudo, _ = os.path.splitext(nombre_pseudo)
            
            archivo_repo_encontrado = None
            for f_repo in os.listdir(ruta_repo_aceleraciones):
                # Para formato internacional, los archivos pueden ser .AT2
                if formato_datos == 'internacional' and f_repo.lower().endswith('.at2'):
                    nombre_base_repo, _ = os.path.splitext(f_repo)
                else:
                    nombre_base_repo, _ = os.path.splitext(f_repo)

                # Una lógica simple de coincidencia de nombres
                if nombre_base_pseudo.lower() in nombre_base_repo.lower() or nombre_base_repo.lower() in nombre_base_pseudo.lower():
                    archivo_repo_encontrado = os.path.join(ruta_repo_aceleraciones, f_repo)
                    break
            
            if not archivo_repo_encontrado:
                print(f"Advertencia: No se encontró archivo de repositorio para '{nombre_pseudo}' en '{ruta_repo_aceleraciones}'.")
                continue

            try:
                # Leer el archivo de repositorio. La lógica debe ser consistente con la lectura de pseudo-aceleraciones.
                aceleraciones_repo = None
                metadata = None

                if formato_datos == 'nacional':
                    # Decidir qué lector usar basándose en si la primera línea del archivo comienza con '#'.
                    is_new_format = False
                    try:
                        with open(archivo_repo_encontrado, 'r', encoding='latin-1') as f:
                            first_line = f.readline()
                            if first_line.strip().startswith('#'):
                                is_new_format = True
                    except Exception as e:
                        print(f"No se pudo abrir o leer la primera línea de {os.path.basename(archivo_repo_encontrado)}: {e}")
                        continue

                    if is_new_format:
                        repo_acc_ew, repo_acc_ns, metadata = leer_acelerograma_nacional_cismid(archivo_repo_encontrado)
                    else:
                        repo_acc_ew, repo_acc_ns, metadata = leer_acelerograma_nacional(archivo_repo_encontrado)

                    if repo_acc_ew is None or repo_acc_ns is None:
                        print(f"Error al leer componentes del archivo de repositorio: {os.path.basename(archivo_repo_encontrado)}")
                        continue
                    
                    repo_metadata[nombre_pseudo] = metadata
                    
                    # Seleccionamos la componente correcta según la dirección elegida por el usuario.
                    aceleraciones_repo = repo_acc_ew if direccion_componente == 'EW' else repo_acc_ns

                else: # internacional
                    # En formato internacional, el archivo ya es la componente correcta.
                    # Usamos el lector específico para el formato AT2 del repositorio.
                    aceleraciones_repo, metadata = leer_acelerograma_internacional_at2(archivo_repo_encontrado)
                    if aceleraciones_repo is None:
                        print(f"Error al leer componentes del archivo de repositorio internacional: {os.path.basename(archivo_repo_encontrado)}")
                        continue
                    
                    # Guardamos los metadatos (dt, npts) extraídos del archivo.
                    repo_metadata[nombre_pseudo] = metadata

                # Aplicamos el factor de escala y guardamos el resultado.
                repo_aceleraciones_originales[nombre_pseudo] = np.array(aceleraciones_repo)
                repo_aceleraciones_escaladas[nombre_pseudo] = repo_aceleraciones_originales[nombre_pseudo] * factor

            except Exception as e:
                print(f"Error al procesar archivo de repositorio '{os.path.basename(archivo_repo_encontrado)}': {e}")


    # --- 6. PREPARAR Y DEVOLVER RESULTADOS ---
    resultados = {
        "periodos": periodos_ref,
        "espectro_diseno": espectro_diseno,
        "pseudo_aceleraciones_originales": {nombre: datos['aceleraciones'] for nombre, datos in datos_pseudo_aceleraciones.items()},
        "sismos_escalados": sismos_escalados,
        "factores_escala": factores_escala,
        "repo_metadata": repo_metadata,
        "repo_aceleraciones_originales": repo_aceleraciones_originales,
        "repo_aceleraciones_escaladas": repo_aceleraciones_escaladas,
        "parametros_e030": parametros_e030,
        "punto_escalado": {
            "periodo": periodo_escalado,
            "sa_objetivo": sa_objetivo
        }
    }
    return resultados

def exportar_datos_txt(ruta_base, datos_escalados, formato, direccion, dt_general, subfolder_prefix, repo_metadata=None):
    """
    Guarda los datos escalados (pseudo-aceleraciones o aceleraciones de repo) en archivos de texto.
    El formato es:
    [Numero_Total_de_Datos]
    [Intervalo_de_Tiempo_en_seg]
    [aceleracion_1]
    [aceleracion_2]
    ...
    """
    # Según la nueva solicitud, no se crearán subcarpetas.
    # Los archivos se guardarán directamente en la carpeta seleccionada por el usuario.
    ruta_salida = ruta_base
    os.makedirs(ruta_salida, exist_ok=True)

    num_archivos_guardados = 0
    try:
        for nombre_origen, datos_escalados_sismo in datos_escalados.items():
            # Construir un nombre de archivo de salida descriptivo
            nombre_base, _ = os.path.splitext(nombre_origen)
            nombre_archivo_salida = f"{nombre_base}_Escalado_{direccion}.txt"
            ruta_archivo_salida = os.path.join(ruta_salida, nombre_archivo_salida)
            
            # Determinar npts y dt. Usar metadatos específicos si existen, si no, usar los generales.
            npts = len(datos_escalados_sismo)
            dt = dt_general

            if repo_metadata and nombre_origen in repo_metadata:
                meta = repo_metadata[nombre_origen]
                if meta.get('npts') is not None:
                    npts = meta['npts']
                if meta.get('dt') is not None:
                    dt = meta['dt']
            
            # Crear el encabezado del archivo
            encabezado = f"{npts}\n{dt}"
            
            # Guardar el archivo de texto con el encabezado y los datos
            np.savetxt(ruta_archivo_salida, datos_escalados_sismo, fmt='%.6f', header=encabezado, comments='')
            
            num_archivos_guardados += 1
            
    except Exception as e:
        messagebox.showerror("Error al Guardar Archivos TXT", f"Ocurrió un error al guardar los archivos para STERA3D:\n{e}")
        return None, 0

    return ruta_salida, num_archivos_guardados