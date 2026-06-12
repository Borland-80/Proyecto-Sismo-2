import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch
from scipy.stats import norm as normal_distribution

def plot_fragility_curves(stats_data, intensity_measure='pga', target_value=None, show_target=False):
    """
    Calcula y grafica las curvas de fragilidad basadas en las estadísticas (media y desviación estándar)
    de los análisis IDA.
    """
    im_key_mean = f'mean_{intensity_measure}_g' if intensity_measure == 'pga' else f'mean_{intensity_measure}'
    im_key_std = f'std_dev_{intensity_measure}_g' if intensity_measure == 'pga' else f'std_dev_{intensity_measure}'
    im_label = "PGA (g)" if intensity_measure == 'pga' else "Drift"

    try:
        # --- 1. Cálculos ---
        summary_data = []
        
        if intensity_measure == 'pga':
            im_points = np.linspace(0.001, 3.0, 300)
        else: # 'drift'
            im_points = np.linspace(0.0001, 0.1, 300)

        detailed_results = {im_label: np.insert(im_points, 0, 0)}

        for item in stats_data:
            mu = item.get(im_key_mean)
            sigma = item.get(im_key_std)
            damage_state = item['damage_state'].lower()

            if mu is None or sigma is None or mu <= 0 or sigma <= 0:
                continue

            # Calcular Beta (β)
            beta = np.sqrt(np.log(1 + (sigma / mu)**2))

            # Guardar en el resumen
            summary_item = item.copy()
            summary_item['beta'] = beta
            summary_data.append(summary_item)

            # Calcular P y Phi para cada punto de PGA
            p_values = (np.log(im_points) - np.log(mu)) / beta
            phi_values = normal_distribution.cdf(p_values)

            detailed_results[f'P[dsi/sd]_{damage_state}'] = np.insert(p_values, 0, np.nan)
            detailed_results[f'Dist Normal_{damage_state.capitalize()}'] = np.insert(phi_values, 0, 0)

        if not summary_data:
            return None, None, None, f"No hay datos válidos (media, desviación > 0) para la medida de intensidad '{intensity_measure}'."

        summary_df = pd.DataFrame(summary_data)
        detailed_df = pd.DataFrame(detailed_results)

        # --- 2. Graficación ---
        fig, ax = plt.subplots(figsize=(12, 8))

        colors = {
            'minor': 'green',
            'moderate': 'yellow',
            'severe': 'orange',
            'catastrophic': 'red'
        }

        # Almacenar información de target para luego usarla en clonado
        target_intersections = []

        for item in summary_df.to_dict('records'):
            state = item['damage_state']
            ax.plot(
                np.insert(im_points, 0, 0),
                detailed_df[f'Dist Normal_{state.capitalize()}'],
                label=state.capitalize(),
                color=colors.get(state.lower(), 'blue'),
                linewidth=2.5,
                zorder=5
            )

        # --- 3. Análisis de Target ---
        if show_target and target_value is not None and target_value > 0:
            ax.axvline(x=target_value, color='black', linestyle='--', linewidth=1.5, zorder=4)

            # Calcular probabilidades en el punto target
            target_probs = {}
            for item in summary_df.to_dict('records'):
                mu = item.get(im_key_mean)
                beta = item.get('beta')
                damage_state = item['damage_state'].lower()
                
                if mu is not None and beta is not None and mu > 0:
                    p_value = (np.log(target_value) - np.log(mu)) / beta
                    prob = normal_distribution.cdf(p_value)
                    target_probs[damage_state] = prob

            # Ordenar los estados de daño de menor a mayor severidad
            damage_order = ['minor', 'moderate', 'severe', 'catastrophic']
            sorted_states = [s for s in damage_order if s in target_probs]

            # --- Dibujar puntos de intersección ---
            for state in sorted_states:
                prob = target_probs[state]
                color = colors.get(state, 'black')
                
                # Dibuja el punto de intersección
                ax.plot(target_value, prob, 'o', color=color, markersize=10, 
                        markeredgecolor='black', markeredgewidth=1.5, zorder=10)
                
                # Guardar información del punto para clonado
                target_intersections.append({
                    'x': target_value,
                    'y': prob,
                    'color': color,
                    'state': state
                })
                
                # Añade el texto con el valor de la probabilidad
                ax.text(target_value * 1.1, prob, f'{prob:.3f}', 
                        va='center', ha='left', fontsize=9, color='black', weight='normal',
                        bbox=None,  # Sin fondo
                        zorder=11)

            # Ajustar límites de ejes
            current_xlim = ax.get_xlim()
            new_xlim_right = max(current_xlim[1], target_value * 1.4)
            ax.set_xlim(right=new_xlim_right)
            
            current_ylim = ax.get_ylim()
            ax.set_ylim(top=max(current_ylim[1], 1.05))

        # Configuración del gráfico
        ax.set_title("FRAGILITY CURVES", fontsize=16, weight='bold')
        ax.set_xlabel(im_label, fontsize=12)
        ax.set_ylabel("Damage Probability", fontsize=12)
        ax.grid(True, which="both", linestyle='--', linewidth=0.5, zorder=0)
        ax.legend(title="Curves", fontsize='small', loc='lower right')
        
        # Guardar información de intersecciones en la figura
        fig.target_intersections = target_intersections
        fig.target_value = target_value if show_target else None
        fig.intensity_measure = im_label
        
        fig.tight_layout()

        return fig, summary_df, detailed_df, None

    except Exception as e:
        import traceback
        traceback.print_exc()
        return None, None, None, f"Ocurrió un error inesperado: {e}"