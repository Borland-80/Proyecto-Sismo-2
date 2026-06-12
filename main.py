
import tkinter as tk
from gui.main_window import AnalizadorSismicoApp

def main():
    """
    Punto de entrada principal para la aplicación de análisis sísmico.
    """
    root = tk.Tk()
    app = AnalizadorSismicoApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()