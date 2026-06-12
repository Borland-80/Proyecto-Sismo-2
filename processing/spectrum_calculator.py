import numpy as np
import os
import re
from scipy.signal import butter, sosfiltfilt, detrend, windows

# -----------------------
# Lectura y utilidades
# -----------------------

def read_at2_file(filepath):
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"El archivo no existe: {filepath}")

    header_info = {}
    acceleration_data = []

    with open(filepath, 'r') as f:
        header_lines = [next(f) for _ in range(4)]
        header_info['general_info'] = header_lines[0].strip()
        header_info['event_station_info'] = header_lines[1].strip()
        header_info['data_units_info'] = header_lines[2].strip()

        line4_content = header_lines[3].upper()
        npts_match = re.search(r'NPTS=\s*(\d+)', line4_content)
        dt_match = re.search(r'DT=\s*([\d.]+)\s*SEC', line4_content)

        header_info['npts'] = int(npts_match.group(1)) if npts_match else None
        header_info['dt'] = float(dt_match.group(1)) if dt_match else None

        for line in f:
            values_str = line.strip().split()
            try:
                acceleration_data.extend([float(val) for val in values_str])
            except ValueError:
                if line.strip():
                    print(f"Advertencia: No se pudo convertir un valor en la línea: '{line.strip()}' de {filepath}.")
                continue

    acceleration_array = np.array(acceleration_data)
    if header_info['npts'] is not None and len(acceleration_array) != header_info['npts']:
        print(f"Advertencia: Puntos leídos ({len(acceleration_array)}) != NPTS ({header_info['npts']}) para {filepath}.")

    return header_info, acceleration_array

# -----------------------
# Filtro Butterworth robusto
# -----------------------

def apply_butterworth_bandpass_filter(data, lowcut, highcut, fs, order):
    """
    Validaciones y padlen dinámico para sosfiltfilt.
    lowcut y highcut en Hz. fs en Hz.
    """
    if lowcut is None or highcut is None:
        raise ValueError("lowcut y highcut deben ser proporcionados.")
    if not (0.0 < lowcut < highcut < 0.5 * fs):
        raise ValueError(f"Frecuencias inválidas: lowcut={lowcut}, highcut={highcut}, fs={fs}.")

    nyq = 0.5 * fs
    low = lowcut / nyq
    high = highcut / nyq
    sos = butter(order, [low, high], analog=False, btype='band', output='sos')

    # padlen dinámico: al menos 3*orden por sección; asegurar < len(data)
    suggested_pad = max(3 * order, 150)
    padlen = min(suggested_pad, max(0, len(data) // 3))
    # sosfiltfilt requiere padlen > 0 y menor que len(data)
    if padlen < 1 or padlen >= len(data):
        # Si señal muy corta, aplicar filtro directo con sosfiltfilt sin padding o usar sosfilt
        try:
            return sosfiltfilt(sos, data, padlen=0)
        except Exception:
            # fallback a sosfilt (con desfase) si sosfiltfilt falla
            from scipy.signal import sosfilt
            return sosfilt(sos, data)
    else:
        return sosfiltfilt(sos, data, padlen=padlen)

# -----------------------
# Newmark-β corregido y cálculo SA
# -----------------------

def calculate_sa_spectrum_numpy(accel_data, dt, periods, damping_ratio, pga_anchor=None):
    """
    Newmark-β corregido. Se asume masa m = 1. accel_data es aceleración del suelo
    en unidades consistentes (por ejemplo cm/s^2). periods en segundos.
    Retorna arreglo de SA en las mismas unidades que accel_data.
    """
    gamma = 0.5
    beta = 0.25

    n_steps = len(accel_data)
    response_spectrum_values = []

    p_ground = accel_data.copy()  # aceleración del suelo (positivo según registro)

    if pga_anchor is not None:
        pga = pga_anchor
    else:
        pga = np.max(np.abs(p_ground))

    for T in periods:
        if T < 1e-8:
            response_spectrum_values.append(pga)
            continue

        wn = 2.0 * np.pi / T
        k = wn**2  # con m=1
        c = 2.0 * damping_ratio * wn  # amortiguamiento proporcional (m=1)

        # vectores de respuesta
        u = np.zeros(n_steps)  # desplazamiento relativo
        v = np.zeros(n_steps)  # velocidad relativa
        a_rel = np.zeros(n_steps)  # aceleración relativa

        # condiciones iniciales asumidas cero
        a_rel[0] = 0.0

        # constantes Newmark
        a0 = 1.0 / (beta * dt**2)
        a1 = gamma / (beta * dt)
        a2 = 1.0 / (beta * dt)
        a3 = 1.0 / (2.0 * beta) - 1.0
        a4 = (gamma / beta) - 1.0
        a5 = dt * (1.0 - gamma / (2.0 * beta))

        # rigidez efectiva
        k_eff = k + a0 + a1 * c

        # Fuerza efectiva inicial (con m=1 y convención p = -aground en EoM)
        # Usamos p = -p_ground para la formulación directa en Newmark
        p = -p_ground

        for i in range(n_steps - 1):
            # p_hat con contribuciones de condiciones previas y amortiguamiento
            p_hat = p[i+1] + a0 * u[i] + a2 * v[i] + a3 * a_rel[i] + c * (a1 * u[i] + a4 * v[i] + a5 * a_rel[i])

            # resolver desplazamiento relativo en el paso i+1
            u[i+1] = p_hat / k_eff

            # actualizar velocidad y aceleración relativa usando fórmulas Newmark
            a_rel[i+1] = a0 * (u[i+1] - u[i]) - a2 * v[i] - a3 * a_rel[i]
            v[i+1] = v[i] + dt * ( (1.0 - gamma) * a_rel[i] + gamma * a_rel[i+1] )

        # aceleración absoluta del oscilador: a_total = a_rel + a_ground
        a_total = a_rel + p_ground

        sa_value = np.max(np.abs(a_total))
        response_spectrum_values.append(sa_value)

    return np.array(response_spectrum_values)

# -----------------------
# Función principal actualizada que integra todo
# -----------------------

def calculate_and_save_spectrum(
    input_folder,
    output_folder,
    periods_to_calculate,
    damping_ratio,
    lowcut_freq,
    highcut_freq,
    filter_order,
    progress_queue=None,
    cancel_event=None,
    pause_event=None
):
    if not os.path.exists(input_folder):
        error_msg = f"Error: La carpeta de entrada '{input_folder}' no existe."
        print(error_msg)
        if progress_queue: progress_queue.put({'status': 'error', 'message': error_msg})
        return

    os.makedirs(output_folder, exist_ok=True)
    errors = []
    at2_files = [f for f in os.listdir(input_folder) if f.lower().endswith('.at2')]

    if not at2_files:
        error_msg = f"No se encontraron archivos .AT2 en la carpeta '{input_folder}'."
        print(error_msg)
        if progress_queue: progress_queue.put({'status': 'error', 'message': error_msg})
        return

    for i, at2_filename in enumerate(at2_files):
        if cancel_event and cancel_event.is_set():
            if progress_queue: # Notificar a la GUI que el proceso fue cancelado
                progress_queue.put({'status': 'cancelled'})
            print("Proceso cancelado por el usuario.")
            return

        if pause_event:
            pause_event.wait()

        input_filepath = os.path.join(input_folder, at2_filename)
        output_filename = os.path.splitext(at2_filename)[0] + '.csv'
        output_filepath = os.path.join(output_folder, output_filename)

        if progress_queue:
            progress_queue.put({'status': 'progress', 'current': i, 'total': len(at2_files), 'filename': at2_filename})

        try:
            header, accel_data_g = read_at2_file(input_filepath)
            if header.get('dt') is None:
                error_msg = f"Saltando {at2_filename}: DT no determinado."
                print(error_msg)
                errors.append(error_msg)
                continue
            if len(accel_data_g) == 0:
                errors.append(f"Saltando {at2_filename}: Datos vacíos.")
                continue

            accel_data_cms2 = accel_data_g * 981.0
            detrended_accel = detrend(accel_data_cms2, type='linear')
            pga_anchor_value = np.max(np.abs(detrended_accel))

            num_samples = len(detrended_accel)
            taper_percentage = 0.05
            taper_window = windows.tukey(num_samples, alpha=taper_percentage)
            tapered_accel = detrended_accel * taper_window

            fs = 1.0 / header['dt']

            filtered_accel_data = apply_butterworth_bandpass_filter(
                data=tapered_accel,
                lowcut=lowcut_freq,
                highcut=highcut_freq,
                fs=fs,
                order=filter_order
            )

            response_spectrum = calculate_sa_spectrum_numpy(
                filtered_accel_data,
                header['dt'],
                periods_to_calculate,
                damping_ratio,
                pga_anchor=pga_anchor_value
            )

            event_station_date_info = header.get('event_station_info', '')
            first_line = f"Sa,{at2_filename},{event_station_date_info}"
            second_line = f"1,{len(periods_to_calculate)}"
            third_line = f"Period(s),{header.get('npts', '')}"

            with open(output_filepath, 'w') as f_out:
                f_out.write(first_line + '\n')
                f_out.write(second_line + '\n')
                f_out.write(third_line + '\n')
                for idx in range(len(periods_to_calculate)):
                    f_out.write(f"{periods_to_calculate[idx]:.4f},{response_spectrum[idx]:.4E}\n")

            print(f"Espectro calculado y guardado para {at2_filename} en {output_filepath}")

        except Exception as e:
            error_msg = f"Error procesando {at2_filename}: {e}"
            print(error_msg)
            errors.append(error_msg)

    # --- Notificación de finalización a la GUI ---
    if progress_queue:
        progress_queue.put({
            'status': 'done', 'total': len(at2_files), 'errors': errors, 'output_folder': output_folder
        })
    print("Proceso de cálculo de espectros finalizado.")
# -----------------------
# Prueba simple de validación
# -----------------------

def _test_newmark_on_sine():
    """
    Prueba básica: excitación del suelo como aceleración sinusoidal ag(t) = A * sin(omega_g * t).
    Para un período de excitación largo compararemos comportamiento cualitativo.
    Esta prueba comprueba que la rutina se ejecuta y produce SA finito y no NaN.
    """
    dt = 0.01
    t = np.arange(0, 20, dt)
    A = 100.0  # cm/s^2
    f_g = 0.5  # Hz
    ag = A * np.sin(2 * np.pi * f_g * t)

    periods = np.array([0.02, 0.1, 0.5, 1.0, 2.0])
    zeta = 0.05

    sa = calculate_sa_spectrum_numpy(ag, dt, periods, zeta)

    print("Prueba sinusoide SA:", sa)
    assert not np.any(np.isnan(sa)), "Salida contiene NaN"
    assert np.all(np.isfinite(sa)), "Salida contiene valores infinitos"
    assert np.all(sa >= 0.0), "SA negativa encontrada"

if __name__ == "__main__":
    _test_newmark_on_sine()