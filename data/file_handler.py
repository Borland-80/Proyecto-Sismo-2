import os
import numpy as np

def leer_csv_peligro_uniforme(path):
    """
    Lee un archivo csv de peligro uniforme según las pautas.
    Devuelve un dict: {periodo: {100: (p, a), ...}}
    """
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        data = [l.strip().split(",") for l in lines[3:] if l.strip()]
        periodos = [float(row[0]) for row in data]
        aceleraciones = {
            100: [float(row[1]) * 981 for row in data],
            475: [float(row[2]) * 981 for row in data],
            1000: [float(row[3]) * 981 for row in data],
            2475: [float(row[4]) * 981 for row in data],
        }
        result = {}
        for periodo in [100, 475, 1000, 2475]:
            result[periodo] = (periodos, aceleraciones[periodo])
        return {periodos[0]: result}
    except Exception as e:
        print(f"Error leyendo {path}: {e}")
        return None

def leer_csv_internacional(path):
    """
    Lee un archivo CSV internacional con periodos y aceleraciones desde la cuarta línea.
    Cada línea: periodo, aceleración (separados por coma)
    """
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.readlines()
        data = [line.strip().split(",") for line in lines[3:] if line.strip()]
        periodos = [float(row[0]) for row in data]
        aceleraciones = [float(row[1]) for row in data]
        return periodos, aceleraciones
    except Exception as e:
        print(f"Error leyendo {path}: {e}")
        return None, None

def _leer_txt_formato_bloques(path):
    """
    Lector interno para el formato TXT basado en una máquina de estados.
    Busca bloques de periodos y aceleraciones.
    """
    def _es_notacion_cientifica(s):
        """Comprueba si un string es un número en notación científica."""
        s = s.lower()
        return 'e' in s and ('+' in s or '-' in s)

    # --- Estrategia 1: Lectura inteligente basada en formato de número ---
    try:
        todos_los_numeros = []
        with open(path, 'r', encoding='utf-8') as f:
            # Leer todas las líneas y extraer todos los números flotantes posibles
            for line in f:
                # Ignorar las primeras líneas que no contienen datos numéricos relevantes
                if 'Period(s)' in line:
                    break
            for line in f:
                parts = line.strip().split()
                for part in parts:
                    try:
                        # Intentamos convertir a float, pero guardamos el string original
                        float(part)
                        todos_los_numeros.append(part)
                    except ValueError:
                        continue # Ignorar partes no numéricas

        # Encontrar el índice del primer número en notación científica
        primer_indice_aceleracion = -1
        for i, num_str in enumerate(todos_los_numeros):
            if _es_notacion_cientifica(num_str):
                primer_indice_aceleracion = i
                break

        if primer_indice_aceleracion == -1:
            raise ValueError("No se encontraron números en notación científica para las aceleraciones.")

        # Separar periodos y aceleraciones
        periodos_str = todos_los_numeros[:primer_indice_aceleracion]
        aceleraciones_str = todos_los_numeros[primer_indice_aceleracion:]

        # Si el último "periodo" es un entero, es probable que sea el npts, así que lo quitamos.
        if periodos_str and '.' not in periodos_str[-1] and 'e' not in periodos_str[-1].lower():
            periodos_str.pop()

        periodos = [float(p) for p in periodos_str]
        aceleraciones = [float(a) for a in aceleraciones_str]

        if len(periodos) == len(aceleraciones) and periodos:
            return periodos, aceleraciones
        else:
            # Si la lógica falla, lanzamos un error para pasar a la contingencia
            raise ValueError(f"Discrepancia de datos con método inteligente. P: {len(periodos)}, A: {len(aceleraciones)}")

    except Exception as smart_e:
        # Si la estrategia 1 falla, lo registramos y pasamos a la estrategia 2 (la máquina de estados anterior)
        # print(f"Info: Método inteligente falló ({smart_e}), intentando máquina de estados para {path}.")
        pass # Continuar al siguiente bloque try-except

    # --- Estrategia 2: Máquina de estados con conteo de NPTS (lógica anterior) ---
    periodos = []
    aceleraciones = []    
    npts = None
    # Estados: FIND_NPTS, FIND_PERIOD_ANCHOR, READING_PERIODS, READING_ACCELERATIONS
    state = 'FIND_NPTS'

    try:
        with open(path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        for line in lines:
            line = line.strip()
            if not line: continue

            if state == 'FIND_NPTS':
                parts = line.split()
                if len(parts) == 2:
                    try:
                        npts = int(parts[1])
                        state = 'FIND_PERIOD_ANCHOR'
                    except (ValueError, IndexError):
                        continue # No es la línea de NPTS, seguir buscando

            elif state == 'FIND_PERIOD_ANCHOR':
                if 'Period(s)' in line:
                    state = 'READING_PERIODS'

            elif state == 'READING_PERIODS':
                try:
                    numbers = [float(val) for val in line.split()]
                    periodos.extend(numbers)
                    # Si ya hemos leído el número esperado de periodos, cambiamos de estado
                    if npts is not None and len(periodos) >= npts:
                        state = 'READING_ACCELERATIONS'
                except ValueError:
                    # Si encontramos una línea no numérica, también cambiamos de estado
                    state = 'READING_ACCELERATIONS'

            elif state == 'READING_ACCELERATIONS':
                try:
                    numbers = [float(val) for val in line.split()]
                    aceleraciones.extend(numbers)
                except ValueError:
                    # Fin del bloque de aceleraciones o línea no válida.
                    break
        
        # Verificación final. Si falla, intentamos el método de la línea 39.
        if not (periodos and aceleraciones and len(periodos) == len(aceleraciones)):
            raise ValueError("Lectura inicial fallida, intentando método de contingencia.")

        return periodos, aceleraciones

    except Exception as state_machine_e:
        # --- Plan de Contingencia: Lectura por número de línea fijo ---
        # Este bloque se ejecuta si la lógica anterior falla.
        print(f"Advertencia: La lectura automática falló para {path} ({state_machine_e}). Intentando método de contingencia (línea 39).")
        periodos_fb, aceleraciones_fb = [], [] # fb = fallback
        try:
            with open(path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
            
            # Leer periodos desde la línea 4 hasta la 38
            for line in lines[3:38]:
                line = line.strip()
                if not line: continue
                try:
                    numbers = [float(val) for val in line.split()]
                    periodos_fb.extend(numbers)
                except ValueError:
                    # Si hay una línea no numérica en el bloque de periodos, paramos
                    break
            
            # Leer aceleraciones desde la línea 39 en adelante
            for line in lines[38:]:
                line = line.strip()
                if not line: continue
                try:
                    numbers = [float(val) for val in line.split()]
                    aceleraciones_fb.extend(numbers)
                except ValueError:
                    # Si hay una línea no numérica en el bloque de aceleraciones, paramos
                    break

            if len(periodos_fb) == len(aceleraciones_fb) and periodos_fb:
                print(f"Éxito con el método de contingencia para {path}.")
                return periodos_fb, aceleraciones_fb
            else:
                print(f"Error: El método de contingencia también falló para {path}. Periodos: {len(periodos_fb)}, Aceleraciones: {len(aceleraciones_fb)}")
                return None, None

        except Exception as fallback_e:
            print(f"Error crítico: El método de contingencia falló con una excepción: {fallback_e}")
            return None, None

def leer_archivo_sismico_internacional(path):
    """
    Función universal para leer datos sísmicos de archivos .csv o .txt.
    Detecta el formato por la extensión y utiliza el lector apropiado.
    """
    try:
        if path.lower().endswith(".csv"):
            # Usa la lógica existente para archivos CSV
            return leer_csv_internacional(path)
        elif path.lower().endswith(".txt"):
            # Usa la nueva lógica de máquina de estados para archivos TXT
            return _leer_txt_formato_bloques(path)
        else:
            # Ignora otros tipos de archivo
            return None, None
    except Exception as e:
        print(f"Error procesando el archivo {path}: {e}")
        return None, None

def leer_acelerograma_internacional_at2(path):
    """
    Lee un archivo de acelerograma en formato AT2 internacional (ej. PEER), que puede tener extensión .txt o .at2.
    Extrae metadatos (dt, npts) del encabezado y lee las columnas de aceleración.
    Convierte las unidades de 'g' a cm/s^2.
    """
    try:
        with open(path, encoding="latin-1") as f:
            lines = f.readlines()

        metadata = {'dt': None, 'npts': None}
        aceleraciones_g = []

        # Extraer metadatos de la línea 4 (índice 3)
        if len(lines) > 3:
            linea_meta = lines[3].lower()
            parts = linea_meta.replace(',', ' ').split()
            for i, part in enumerate(parts):
                if 'npts=' in part and i + 1 < len(parts):
                    metadata['npts'] = int(parts[i+1])
                elif 'dt=' in part and i + 1 < len(parts):
                    metadata['dt'] = float(parts[i+1])

        # Los datos de aceleración comienzan en la línea 5 (índice 4)
        data_start_index = 4
        for line in lines[data_start_index:]:
            parts = line.strip().split()
            for part in parts:
                try:
                    aceleraciones_g.append(float(part))
                except ValueError:
                    continue # Ignorar si alguna parte no es un número

        # Convertir de g a cm/s^2
        aceleraciones_cm_s2 = np.array(aceleraciones_g) * 981.0

        return aceleraciones_cm_s2, metadata

    except Exception as e:
        print(f"Error leyendo el acelerograma internacional AT2 {path}: {e}")
        return None, None

def leer_acelerograma_nacional_cismid(path):
    """
    Lee un archivo de acelerograma en el nuevo formato "Nacional" del repositorio (CISMID).
    Extrae metadatos (dt, npts) del encabezado y lee las columnas de aceleración.
    """
    try:
        with open(path, encoding="latin-1") as f:
            lines = f.readlines()

        metadata = {'dt': None, 'npts': None}
        aceleraciones_ew = []
        aceleraciones_ns = []
        data_start_index = -1

        # Extraer metadatos y encontrar el inicio de los datos
        for i, line in enumerate(lines):
            line_lower = line.lower()
            if "# sampling frequency (hz):" in line_lower:
                freq_hz = float(line.split(':')[1].strip())
                if freq_hz > 0:
                    metadata['dt'] = 1.0 / freq_hz
            elif "# number data:" in line_lower:
                metadata['npts'] = int(line.split(':')[1].strip())
            elif "# hne hnn hnz" in line_lower:
                data_start_index = i + 1

        if data_start_index == -1:
            raise ValueError("No se encontró el encabezado de datos '# HNE HNN HNZ'.")

        # Leer los datos de aceleración
        for line in lines[data_start_index:]:
            parts = line.strip().split()
            if len(parts) >= 3: # HNE, HNN, HNZ
                try:
                    aceleraciones_ew.append(float(parts[0])) # HNE -> EW
                    aceleraciones_ns.append(float(parts[1])) # HNN -> NS
                except ValueError:
                    continue # Ignorar líneas que no son datos numéricos

        return np.array(aceleraciones_ew), np.array(aceleraciones_ns), metadata

    except Exception as e:
        print(f"Error leyendo el acelerograma nacional (CISMID) {path}: {e}")
        return None, None, None

def leer_acelerograma_nacional(path):
    """
    Lee un archivo de acelerograma en el formato "Nacional" antiguo del repositorio.
    Extrae metadatos (dt, npts) del encabezado y lee las columnas de aceleración.
    El formato de datos es texto plano con columnas, no CSV.
    """
    # Este lector es específico para el "Formato 1" (antiguo)
    # No espera que las líneas comiencen con '#'.
    try:
        with open(path, encoding="latin-1") as f:
            lines = f.readlines()

        metadata = {'dt': None, 'npts': None}
        aceleraciones_ew = []
        aceleraciones_ns = []
        data_start_index = -1

        # Búsqueda de metadatos y del encabezado de datos
        for i, line in enumerate(lines):
            line_upper = line.upper()
            if "SAMPLING FREQUENCY" in line_upper and ':' in line:
                freq_hz = float(line.split(':')[1].strip())
                if freq_hz > 0:
                    metadata['dt'] = 1.0 / freq_hz
            elif "NUMBER OF SAMPLES" in line_upper and ':' in line:
                metadata['npts'] = int(line.split(':')[1].strip())
            # El encabezado del formato antiguo es ' T EW NS UD'.
            elif 'T' in line_upper and 'EW' in line_upper and 'NS' in line_upper and 'UD' in line_upper and ',' not in line:
                data_start_index = i + 1
                break

        if data_start_index == -1:
            print(f"Error en formato antiguo para '{os.path.basename(path)}': No se encontró encabezado de datos 'T EW NS UD'.")
            return None, None, None

        for line in lines[data_start_index:]:
            parts = line.strip().split()
            if len(parts) >= 4: # TIME, EW, NS, UD
                aceleraciones_ew.append(float(parts[1]))
                aceleraciones_ns.append(float(parts[2]))

        return np.array(aceleraciones_ew), np.array(aceleraciones_ns), metadata

    except Exception as e:
        # Este error ahora solo aparecerá si un archivo que *debería* ser formato antiguo tiene un problema.
        print(f"Error crítico leyendo el acelerograma nacional (formato antiguo) {os.path.basename(path)}: {e}")
        return None, None, None

def leer_archivo_sismico_nacional(path):
    """
    Lee un archivo de pseudo-aceleraciones en formato "Nacional", detectando
    automáticamente si usa el formato antiguo (EW, NS) o el nuevo (HNE, HNN).
    """
    try:
        with open(path, encoding="latin-1") as f:
            lines = f.readlines()

        # Buscar la línea de encabezado, que puede estar en diferentes lugares
        header_line_index = -1
        header_line = ""
        for i, line in enumerate(lines[:5]): # Buscar en las primeras 5 líneas
            line_lower = line.lower()
            if 'period(s)' in line_lower and ('ew' in line_lower or 'hne' in line_lower):
                header_line_index = i
                header_line = line_lower
                break

        if header_line_index == -1:
            # Si no se encuentra, se asume que no es un archivo de pseudo-aceleración válido
            return None, None, None, None

        # Determinar los índices de las columnas según el formato
        headers = [h.strip() for h in header_line.split(',')]
        try:
            period_idx = headers.index('period(s)')
            if 'ew' in headers:
                ew_idx = headers.index('ew')
                ns_idx = headers.index('ns')
            elif 'hne' in headers:
                ew_idx = headers.index('hne') # HNE -> EW
                ns_idx = headers.index('hnn') # HNN -> NS
            else:
                return None, None, None, None
        except ValueError:
            # Si falta alguna columna esperada
            return None, None, None, None

        periodos = []
        aceleraciones_ew = []
        aceleraciones_ns = []

        # Los datos comienzan en la línea siguiente al encabezado
        for line in lines[header_line_index + 1:]:
            line = line.strip()
            if not line: continue
            try:
                parts = line.split(',')
                periodos.append(float(parts[period_idx]))
                aceleraciones_ew.append(float(parts[ew_idx]))
                aceleraciones_ns.append(float(parts[ns_idx]))
            except (ValueError, IndexError):
                continue

        return periodos, aceleraciones_ew, aceleraciones_ns, None # Metadata no es relevante para espectros
    except Exception as e:
        print(f"Error leyendo el archivo nacional {path}: {e}")
        return None, None, None, None