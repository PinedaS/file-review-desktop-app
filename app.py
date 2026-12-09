import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk


class FileSelectionApp(ttk.Frame):
    def __init__(self, window: tk.Tk) -> None:
        super().__init__(window, padding=24)
        self.pack(fill='both', expand=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(4, weight=1)
        self.window = window
        file_labels = ('Archivo 631', 'Archivo 536')
        self.selected_paths: list[Path | None] = [None for _ in file_labels]
        self.file_names = [tk.StringVar() for _ in file_labels]
        self.status = tk.StringVar()

        ttk.Label(
            self, text='Selección de archivos', font=('TkDefaultFont', 18, 'bold')
        ).grid(row=0, column=0, sticky='w', pady=(0, 16))
        for index, label in enumerate(file_labels):
            field = ttk.Frame(self)
            field.grid(row=index + 1, column=0, sticky='ew', pady=(0, 10))
            field.columnconfigure(1, weight=1)
            ttk.Label(field, text=label, width=12).grid(row=0, column=0, sticky='w')
            ttk.Entry(
                field, textvariable=self.file_names[index], state='readonly'
            ).grid(row=0, column=1, sticky='ew', padx=(0, 8))
            ttk.Button(
                field,
                text='Seleccionar…',
                command=lambda slot=index: self.select_file(slot),
            ).grid(row=0, column=2)
            ttk.Button(
                field, text='Quitar', command=lambda slot=index: self.clear_file(slot)
            ).grid(row=0, column=3, padx=(6, 0))

        toolbar = ttk.Frame(self)
        toolbar.grid(row=3, column=0, sticky='ew', pady=(2, 12))
        self.validate_button = ttk.Button(
            toolbar, text='Validar archivos', state='disabled'
        )
        self.validate_button.pack(side='left')
        ttk.Label(toolbar, textvariable=self.status).pack(side='left', padx=12)

        results_panel = ttk.LabelFrame(self, text='Resultados', padding=8)
        results_panel.grid(row=4, column=0, sticky='nsew')
        results_panel.columnconfigure(0, weight=1)
        results_panel.rowconfigure(0, weight=1)
        self.results = tk.Text(results_panel, height=8, wrap='word', state='disabled')
        self.results.grid(row=0, column=0, sticky='nsew')
        scrollbar = ttk.Scrollbar(results_panel, command=self.results.yview)
        scrollbar.grid(row=0, column=1, sticky='ns')
        self.results.configure(yscrollcommand=scrollbar.set)

    def select_file(self, slot: int) -> None:
        filename = filedialog.askopenfilename(parent=self.window)
        if not filename:
            return

        path = Path(filename)
        if any(
            other == path
            for index, other in enumerate(self.selected_paths)
            if index != slot
        ):
            self.status.set('Ese archivo ya está seleccionado.')
            return

        self.selected_paths[slot] = path
        self.file_names[slot].set(path.name)
        self.status.set('')

    def clear_file(self, slot: int) -> None:
        self.selected_paths[slot] = None
        self.file_names[slot].set('')
        self.status.set('')


def main() -> None:
    window = tk.Tk()
    window.title('Selección de archivos')
    window.geometry('720x460')
    window.minsize(565, 340)
    FileSelectionApp(window)
    window.mainloop()


if __name__ == '__main__':
    main()
