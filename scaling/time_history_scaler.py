import os
import numpy as np
from tkinter import messagebox

# Importar los lectores de archivos
from data.file_handler import leer_archivo_sismico_internacional, leer_archivo_sismico_nacional

def calcular_espectro_diseno(periodos, Z, U, S, Tp, Tl, R):
    """
    Calcula las aceleraciones del Espectro de Diseño según la norma E.030.
    """
    g = 981  # Aceleración de la gravedad en cm/s^2
    aceleraciones_diseno = []

    for Tj in periodos:
        if Tj < Tp:
            Cj = 2.5
        elif Tp <= Tj < Tl:
            Cj = 2.5 * (Tp / Tj)
        else:  # Tj >= Tl
            Cj = 2.5 * (Tp * Tl) / (Tj ** 2)
        
        sa = ((Z * U * S) / R) * g * Cj
        aceleraciones_diseno.append(sa)
        
    return np.array(aceleraciones_diseno)

def calcular_srss(lista_aceleraciones):
    """
    Calcula la Raíz Cuadrada de la Suma de Cuadrados (SRSS) para una lista de series de aceleraciones.
    """
    if not lista_aceleraciones:
        return np.array([])
    
    # Convertir la lista de listas/arrays a una matriz numpy 2D
    matriz_aceleraciones = np.array(lista_aceleraciones)
    
    # Elevar al cuadrado cada elemento, sumar a lo largo del eje de los archivos (axis=0) y sacar la raíz cuadrada
    srss = np.sqrt(np.sum(matriz_aceleraciones**2, axis=0))
    
    return srss

def escalar_espectros(ruta_espectros, parametros_e030, formato_datos, direccion_internacional):
    """
    Función principal que orquesta todo el proceso de escalado.
    """
    archivos = [os.path.join(ruta_espectros, f) for f in os.listdir(ruta_espectros) if f.lower().endswith(('.txt', '.csv'))]
    if not archivos:
        messagebox.showerror("Sin Archivos", f"No se encontraron archivos .txt o .csv en la carpeta:\n{ruta_espectros}")
        return None

    lista_periodos = []
    lista_aceleraciones_ew = []
    lista_aceleraciones_ns = []
    aceleraciones_originales = {} # Para guardar las aceleraciones por archivo

    # --- 1. Leer todos los archivos ---
    for archivo in archivos:
        if formato_datos == 'nacional':
            periodos, acc_ew, acc_ns = leer_archivo_sismico_nacional(archivo)
            if periodos is not None:
                lista_periodos.append(periodos)
                lista_aceleraciones_ew.append(acc_ew)
                lista_aceleraciones_ns.append(acc_ns)
                # Guardar la componente seleccionada para exportación
                if direccion_internacional == 'EW':
                    aceleraciones_originales[os.path.basename(archivo)] = acc_ew
                elif direccion_internacional == 'NS':
                    aceleraciones_originales[os.path.basename(archivo)] = acc_ns
        elif formato_datos == 'internacional':
            periodos, aceleraciones = leer_archivo_sismico_internacional(archivo)
            if periodos is not None:
                lista_periodos.append(periodos)
                aceleraciones_originales[os.path.basename(archivo)] = aceleraciones
                # Dependiendo de la dirección elegida, se llenan las listas correspondientes
                if direccion_internacional == 'EW':
                    lista_aceleraciones_ew.append(aceleraciones)
                elif direccion_internacional == 'NS':
                    lista_aceleraciones_ns.append(aceleraciones)

    if not lista_periodos:
        messagebox.showerror("Error de Lectura", "No se pudo leer ningún archivo de espectro válido en la carpeta seleccionada.")
        return None

    # Usar los periodos del primer archivo como referencia. Asumimos que todos son iguales.
    periodos_ref = np.array(lista_periodos[0])

    # --- 2. Calcular SRSS ---
    # Seleccionar la lista de aceleraciones correcta para el SRSS según la dirección elegida
    if direccion_internacional == 'EW':
        aceleraciones_para_srss = lista_aceleraciones_ew
    elif direccion_internacional == 'NS':
        aceleraciones_para_srss = lista_aceleraciones_ns
    else:
        messagebox.showerror("Error Lógico", "No se especificó una dirección válida para el cálculo de SRSS.")
        return None

    if not aceleraciones_para_srss:
         messagebox.showerror("Sin Datos", f"No se encontraron datos para la dirección '{direccion_internacional}' en los archivos.")
         return None

    sa_srss = calcular_srss(aceleraciones_para_srss)

    # --- 3. Calcular Espectro de Diseño ---
    sa_diseno = calcular_espectro_diseno(
        periodos=periodos_ref,
        Z=parametros_e030['Z'], U=parametros_e030['U'], S=parametros_e030['S'],
        Tp=parametros_e030['Tp'], Tl=parametros_e030['Tl'], R=parametros_e030['R']
    )

    # --- 4. Determinar Rango de Evaluación y Factor de Escala (FA) ---
    T_fundamental = parametros_e030['T']
    rango_inicial = 0.2 * T_fundamental
    rango_final = 1.5 * T_fundamental

    # Encontrar los índices de los periodos que caen dentro del rango
    indices_rango = np.where((periodos_ref >= rango_inicial) & (periodos_ref <= rango_final))

    if len(indices_rango[0]) == 0:
        messagebox.showwarning("Advertencia de Rango", 
                               f"No se encontraron periodos en el rango de evaluación [{rango_inicial:.2f}s - {rango_final:.2f}s].\n"
                               "El Factor de Escala (FA) no se puede calcular y se establecerá en 1.0.")
        factor_escala = 1.0
    else:
        # Extraer los valores de Sa_Diseno y Sa_SRSS dentro del rango
        sa_diseno_rango = sa_diseno[indices_rango]
        sa_srss_rango = sa_srss[indices_rango]

        # Evitar división por cero
        if np.any(sa_srss_rango <= 1e-9):
            messagebox.showwarning("Advertencia de Ceros", 
                                   "Se encontraron valores de SRSS nulos o muy pequeños en el rango de evaluación.\n"
                                   "Estos puntos se ignorarán para el cálculo del Factor de Escala.")
            # Filtrar ceros para evitar divisiones por cero o resultados infinitos
            non_zero_mask = sa_srss_rango > 1e-9
            sa_diseno_rango = sa_diseno_rango[non_zero_mask]
            sa_srss_rango = sa_srss_rango[non_zero_mask]

        if len(sa_srss_rango) == 0:
             messagebox.showwarning("Advertencia de Rango", 
                               "Después de filtrar ceros, no quedaron puntos válidos en el rango de evaluación.\n"
                               "El Factor de Escala (FA) se establecerá en 1.0.")
             factor_escala = 1.0
        else:
            # Calcular la relación entre el espectro de diseño y el SRSS en el rango.
            ratio = sa_diseno_rango / sa_srss_rango
            
            # Determinar el factor de escala. Debe ser el valor máximo de la relación
            # para asegurar que el espectro escalado envuelva al de diseño.
            # Usamos np.nextafter para garantizar que el espectro escalado esté *estrictamente* por encima.
            factor_escala = np.nextafter(np.max(ratio), np.inf)

    # --- 5. Calcular Espectro Escalado ---
    sa_escalado = sa_srss * factor_escala

    # --- 6. Devolver todos los resultados ---
    resultados = {
        "periodos": periodos_ref,
        "sa_srss": sa_srss,
        "sa_diseno": sa_diseno,
        "sa_escalado": sa_escalado,
        "factor_escala": factor_escala,
        "rango_inicial": rango_inicial,
        "rango_final": rango_final,
        "parametros_e030": parametros_e030,
        "aceleraciones_originales": aceleraciones_originales
    }

    return resultados