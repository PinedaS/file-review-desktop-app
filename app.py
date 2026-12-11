import tkinter as tk
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import filedialog, ttk

from format_536 import ValidationReport, validate_536

FORMAT_536_SLOT = 1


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
        self.file_buttons: list[ttk.Button] = []
        self.validation_running = False
        self.validation_result: SimpleQueue[ValidationReport | None] = SimpleQueue()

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
            select_button = ttk.Button(
                field,
                text='Seleccionar…',
                command=lambda slot=index: self.select_file(slot),
            )
            select_button.grid(row=0, column=2)
            clear_button = ttk.Button(
                field, text='Quitar', command=lambda slot=index: self.clear_file(slot)
            )
            clear_button.grid(row=0, column=3, padx=(6, 0))
            self.file_buttons.extend((select_button, clear_button))

        toolbar = ttk.Frame(self)
        toolbar.grid(row=3, column=0, sticky='ew', pady=(2, 12))
        self.validate_button = ttk.Button(
            toolbar,
            text='Validar 536',
            state='disabled',
            command=self.validate_selected_file,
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
        self.selection_changed(slot)

    def clear_file(self, slot: int) -> None:
        self.selected_paths[slot] = None
        self.file_names[slot].set('')
        self.selection_changed(slot)

    def selection_changed(self, slot: int) -> None:
        self.status.set('')
        if slot == FORMAT_536_SLOT:
            self.show_results('')
        self.update_controls()

    def update_controls(self) -> None:
        for button in self.file_buttons:
            button.configure(state='disabled' if self.validation_running else 'normal')
        ready = (
            not self.validation_running
            and self.selected_paths[FORMAT_536_SLOT] is not None
        )
        self.validate_button.configure(state='normal' if ready else 'disabled')

    def validate_selected_file(self) -> None:
        path = self.selected_paths[FORMAT_536_SLOT]
        if path is None or self.validation_running:
            return

        self.validation_running = True
        self.update_controls()
        self.status.set('Validando estructura del 536…')
        self.show_results('')
        Thread(target=self.read_validation, args=(path,), daemon=True).start()
        self.after(50, self.poll_validation)

    def read_validation(self, path: Path) -> None:
        try:
            with path.open('rb') as source:
                report = validate_536(source)
        except OSError:
            self.validation_result.put(None)
        else:
            self.validation_result.put(report)

    def poll_validation(self) -> None:
        try:
            report = self.validation_result.get_nowait()
        except Empty:
            self.after(50, self.poll_validation)
            return

        self.validation_running = False
        self.update_controls()
        if report is None:
            self.status.set('No se pudo leer el archivo.')
            self.show_results(
                'Comprueba que el archivo siga disponible y vuelve a intentar.'
            )
            return

        lines = [f'Registros revisados: {report.records_checked}']
        if report.issue_count:
            self.status.set('Se encontraron errores de estructura.')
            lines.append(f'Errores de estructura: {report.issue_count}')
            for issue in report.issues:
                location = f'Línea {issue.line}: ' if issue.line is not None else ''
                lines.append(location + issue.code.value)
            if report.issue_count > len(report.issues):
                lines.append(f'Se muestran los primeros {len(report.issues)} errores.')
        else:
            self.status.set('Estructura del 536 correcta.')
        lines.append('El cruce con el 631 está pendiente.')
        self.show_results('\n'.join(lines))

    def show_results(self, text: str) -> None:
        self.results.configure(state='normal')
        self.results.delete('1.0', 'end')
        self.results.insert('1.0', text)
        self.results.configure(state='disabled')


def main() -> None:
    window = tk.Tk()
    window.title('Selección de archivos')
    window.geometry('720x460')
    window.minsize(565, 340)
    FileSelectionApp(window)
    window.mainloop()


if __name__ == '__main__':
    main()
