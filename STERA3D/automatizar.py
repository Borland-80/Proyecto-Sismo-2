import os
import shutil
import re
import subprocess
import sys

# --- 1. Definir todas las rutas ---

# Obtener la ruta del directorio donde se encuentra este script
script_dir = os.path.dirname(os.path.abspath(__file__))

# Ruta a la carpeta de la aplicación STERA 3D
RUTA_APP = os.path.join(script_dir, "App_STERA_3D")

# Ruta al ejecutable de análisis
EXE_RESPONSE = os.path.join(RUTA_APP, "Response.exe")
INPUT_DATA_FILE = os.path.join(RUTA_APP, "input", "inputdata.txt")

# Rutas de entrada y salida de STERA
CARPETA_INPUT = os.path.join(RUTA_APP, "input")
CARPETA_OUTPUT = os.path.join(RUTA_APP, "output")

# Nombres de archivo que STERA espera
INPUT_WAVE_X = os.path.join(CARPETA_INPUT, "inputwave_x.txt")
INPUT_WAVE_Y = os.path.join(CARPETA_INPUT, "inputwave_y.txt")
# INPUT_WAVE_Z = os.path.join(CARPETA_INPUT, "inputwave_z.txt") # No lo usaremos

# Ruta donde están los registros preparados por la GUI.
# Se asume que 'Mis_Registros' está en el mismo directorio que este script.
CARPETA_REGISTROS = os.path.join(script_dir, "Mis_Registros")


# --- Obtener la carpeta de resultados desde los argumentos de la línea de comandos ---
if len(sys.argv) < 5:
    print("Error: Argumentos insuficientes.")
    print("Uso: python automatizar.py \"<ruta_resultados>\" <power_x> <power_y> <power_z>")
    exit()

CARPETA_RESULTADOS = os.path.abspath(sys.argv[1])
try:
    POWER_X = float(sys.argv[2])
    POWER_Y = float(sys.argv[3])
    POWER_Z = float(sys.argv[4])
except ValueError:
    print("Error: Los factores de amplificación (POWER) deben ser números.")
    exit()

# Asegurarse de que la carpeta de resultados finales exista
os.makedirs(CARPETA_RESULTADOS, exist_ok=True)

def modificar_inputdata(power_x, power_y, power_z):
    """
    Modifica el archivo inputdata.txt para establecer los nuevos factores de amplificación.
    """
    try:
        with open(INPUT_DATA_FILE, 'r', encoding='utf-8') as f:
            lineas = f.readlines()

        # Buscar la sección "Dynamic Load Condition" y reemplazar los valores
        # Usamos un regex para encontrar la línea de valores debajo de "x y z"
        regex = re.compile(r"^\s*x\s+y\s+z\s*$", re.IGNORECASE)
        for i, linea in enumerate(lineas):
            if regex.search(linea):
                # La siguiente línea contiene los valores a reemplazar
                lineas[i+1] = f"       {power_x:.3f}       {power_y:.3f}       {power_z:.3f}\n"
                break
        
        with open(INPUT_DATA_FILE, 'w', encoding='utf-8') as f:
            f.writelines(lineas)
        return True
    except Exception as e:
        print(f"Error al modificar inputdata.txt: {e}")
        return False


# --- 2. Obtener la lista de sismos a procesar ---
try:
    lista_sismos = os.listdir(CARPETA_REGISTROS)
    # Filtrar solo directorios
    lista_sismos = [s for s in lista_sismos if os.path.isdir(os.path.join(CARPETA_REGISTROS, s))]
    total_sismos = len(lista_sismos)
    # Imprimir el total para que la GUI lo capture
    print(f"TOTAL_SISMOS:{total_sismos}", flush=True) # Para la barra de progreso
    print(f"Se encontraron {total_sismos} sismos para procesar con POWER (X,Y,Z) = ({POWER_X}, {POWER_Y}, {POWER_Z})")
except FileNotFoundError:
    print(f"Error: No se encontró la carpeta de registros en: {CARPETA_REGISTROS}")
    exit()

# --- Modificar el archivo inputdata.txt ANTES de empezar el bucle ---
if not modificar_inputdata(POWER_X, POWER_Y, POWER_Z):
    exit() # Si no se puede modificar, no tiene sentido continuar


# --- 3. Bucle principal de automatización ---
for i, nombre_sismo in enumerate(lista_sismos):
    print(f"PROGRESS:{i}:{nombre_sismo}", flush=True) # Mensaje para la GUI
    print(f"\n--- Procesando: {nombre_sismo} ---")
    
    ruta_sismo_origen = os.path.join(CARPETA_REGISTROS, nombre_sismo)
    
    # Nombres de tus archivos de aceleración (ajusta esto si tus nombres son diferentes)
    origen_x = os.path.join(ruta_sismo_origen, "accel_x.txt")
    origen_y = os.path.join(ruta_sismo_origen, "accel_y.txt")
    # origen_z = os.path.join(ruta_sismo_origen, "accel_z.txt") # No lo usaremos

    # Verificar si los archivos de origen existen
    if not (os.path.exists(origen_x) and os.path.exists(origen_y)):
        print(f"Advertencia: Faltan archivos X o Y en {ruta_sismo_origen}. Saltando este sismo.")
        continue

    try:
        # --- PASO A: COPIAR ---
        # Copiar tus archivos de aceleración a la carpeta input/ de STERA
        # con los nombres que el programa espera 
        print("Copiando archivos de aceleración...")
        shutil.copyfile(origen_x, INPUT_WAVE_X)
        shutil.copyfile(origen_y, INPUT_WAVE_Y)
        # shutil.copyfile(origen_z, INPUT_WAVE_Z) # No lo usaremos

        # --- PASO B: EJECUTAR ---
        # Ejecutar el análisis [cite: 882, 1729]
        # Usamos 'cwd' (Current Working Directory) para que Response.exe
        # encuentre sus carpetas 'input' y 'output' correctamente.
        print("Ejecutando análisis (Response.exe)... Esto puede tardar.")
        subprocess.run(
            [EXE_RESPONSE], 
            cwd=RUTA_APP, 
            check=True, 
            capture_output=True, # Esconde la salida de consola de Response.exe
            text=True
        )
        print("Análisis completado.")

        # --- PASO C: MOVER/COPIAR RESULTADOS ---
        # El análisis ha terminado. Los resultados están en CARPETA_OUTPUT.
        # Debemos moverlos antes de la siguiente iteración.
        
        # Crear una carpeta de destino única para este sismo
        ruta_destino_resultados = os.path.join(CARPETA_RESULTADOS, nombre_sismo)
        
        # Si ya existían resultados, los borramos para reemplazarlos
        if os.path.exists(ruta_destino_resultados):
            shutil.rmtree(ruta_destino_resultados)
            
        # Copiar toda la carpeta 'output' a la nueva ubicación
        shutil.copytree(CARPETA_OUTPUT, ruta_destino_resultados)
        
        print(f"Resultados guardados en: {ruta_destino_resultados}")

    except FileNotFoundError as e:
        print(f"Error de archivo: {e}. ¿Están tus rutas bien configuradas?")
        print(f"Ruta de app intentada: {RUTA_APP}")
    except shutil.Error as e:
        print(f"Error al copiar archivos: {e}")
    except subprocess.CalledProcessError as e:
        print(f"Error: Response.exe falló.")
        print("Salida:", e.stdout)
        print("Error:", e.stderr)
    except Exception as e:
        print(f"Ocurrió un error inesperado: {e}")

print("\n--- Automatización completada ---")