import tkinter as tk
from bisect import bisect_right
from dataclasses import replace
from itertools import accumulate
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from tkinter import filedialog, ttk
from tkinter.font import nametofont

from generate_631 import GenerationError, export_inconsistencies, generate_631
from record_comparison import Comparison, Operation, compare_operations

FORMAT_631_SLOT = 0
FORMAT_536_SLOT = 1
PAIR_HELP = (
    (
        'El 536 contiene la operación, pero el validador no encontró '
        'una fila correspondiente en el 631.'
    ),
    (
        'La misma clave aparece varias veces en uno o ambos archivos. '
        'El validador no puede elegir una sola pareja.'
    ),
)


class CounterTooltip:
    def __init__(self, label: ttk.Label, text: str) -> None:
        self.label = label
        self.text = text
        self.window = label.winfo_toplevel()
        self.pending: str | None = None
        self.popup: tk.Toplevel | None = None
        for sequence in ('<Enter>', '<FocusIn>'):
            label.bind(sequence, self.schedule)
        for sequence in ('<Leave>', '<FocusOut>', '<Unmap>', '<Destroy>'):
            label.bind(sequence, self.hide)
        self.window.bind('<Escape>', self.hide, add='+')

    def schedule(self, _event: tk.Event) -> None:
        if self.pending is None and self.popup is None:
            self.pending = self.label.after(250, self.show)

    def show(self) -> None:
        self.pending = None
        if not self.label.winfo_ismapped():
            return
        popup = tk.Toplevel(self.window, takefocus=False)
        self.popup = popup
        popup.withdraw()
        popup.overrideredirect(True)
        popup.transient(self.window)
        tk.Label(
            popup,
            text=self.text,
            justify='left',
            wraplength=305,
            padx=8,
            pady=5,
            background='#fffff8',
            foreground='#242424',
            relief='solid',
            borderwidth=1,
        ).pack()
        popup.update_idletasks()
        left = self.window.winfo_rootx()
        right = left + self.window.winfo_width()
        x = max(left, min(self.label.winfo_rootx(), right - popup.winfo_reqwidth()))
        y = self.label.winfo_rooty() + self.label.winfo_height() + 3
        if (
            y + popup.winfo_reqheight()
            > self.window.winfo_rooty() + self.window.winfo_height()
        ):
            y = self.label.winfo_rooty() - popup.winfo_reqheight() - 3
        popup.geometry(f'+{x}+{y}')
        popup.deiconify()

    def hide(self, _event: tk.Event | None = None) -> None:
        if self.pending is not None:
            self.label.after_cancel(self.pending)
            self.pending = None
        if self.popup is not None:
            self.popup.destroy()
            self.popup = None


class GenerationTab(ttk.Frame):
    def __init__(self, notebook: ttk.Notebook, window: tk.Tk) -> None:
        super().__init__(notebook, padding=16)
        self.window = window
        self.columnconfigure(1, weight=1)
        self.source: Path | None = None
        self.source_name = tk.StringVar()
        self.output_name = tk.StringVar()
        self.status = tk.StringVar()
        self.result: SimpleQueue[int | str] = SimpleQueue()

        ttk.Label(
            self, text='Generar archivo 631', font=('TkDefaultFont', 18, 'bold')
        ).grid(row=0, column=0, columnspan=3, sticky='w', pady=(0, 16))
        for row, label, value in (
            (1, 'Archivo 536', self.source_name),
            (2, 'Salida', self.output_name),
        ):
            ttk.Label(self, text=label, width=12).grid(row=row, column=0, sticky='w')
            ttk.Entry(self, textvariable=value, state='readonly').grid(
                row=row, column=1, sticky='ew', padx=(0, 8), pady=(0, 10)
            )
        self.select_button = ttk.Button(
            self, text='Seleccionar…', command=self.select_source
        )
        self.select_button.grid(row=1, column=2, sticky='n', padx=(0, 2))
        self.generate_button = ttk.Button(
            self, text='Generar 631', command=self.save, state='disabled'
        )
        self.generate_button.grid(row=3, column=0, columnspan=3, sticky='w')
        ttk.Label(self, textvariable=self.status, wraplength=585).grid(
            row=4, column=0, columnspan=3, sticky='w', pady=(8, 0)
        )

    def select_source(self) -> None:
        filename = filedialog.askopenfilename(
            parent=self.window,
            title='Seleccionar el 536',
            filetypes=[('Archivo TXT', '*.txt')],
        )
        if filename:
            self.source = Path(filename)
            self.source_name.set(self.source.name)
            self.output_name.set(f'{self.source.stem}_631.txt')
            self.status.set('')
            self.generate_button.configure(state='normal')

    def save(self) -> None:
        if self.source is None:
            return
        filename = filedialog.asksaveasfilename(
            parent=self.window,
            title='Guardar el 631',
            defaultextension='.txt',
            filetypes=[('Archivo TXT', '*.txt')],
            initialfile=self.output_name.get(),
        )
        if not filename:
            return
        output = Path(filename)
        self.output_name.set(output.name)
        self.status.set('Generando el 631…')
        self.select_button.configure(state='disabled')
        self.generate_button.configure(state='disabled')
        Thread(target=self.write_file, args=(self.source, output), daemon=False).start()
        self.after(75, self.poll_result)

    def write_file(self, source: Path, output: Path) -> None:
        try:
            self.result.put(generate_631(source, output))
        except GenerationError as error:
            self.result.put(str(error))
        except OSError:
            self.result.put('No se pudo leer el 536 o guardar el 631 en esa carpeta.')

    def poll_result(self) -> None:
        try:
            result = self.result.get_nowait()
        except Empty:
            self.after(75, self.poll_result)
            return
        self.select_button.configure(state='normal')
        self.generate_button.configure(state='normal')
        if isinstance(result, int):
            self.status.set(f'631 parcial guardado · {result:,} registros.')
        else:
            self.status.set(result)


class FileSelectionApp(ttk.Frame):
    def __init__(self, window: tk.Tk) -> None:
        super().__init__(window, padding=24)
        self.pack(fill='both', expand=True)
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill='both', expand=True)
        comparison_tab = ttk.Frame(self.notebook, padding=16)
        comparison_tab.columnconfigure(0, weight=1)
        comparison_tab.rowconfigure(4, weight=1)
        self.notebook.add(comparison_tab, text='Cruzar 631 y 536')
        self.generation_tab = GenerationTab(self.notebook, window)
        self.notebook.add(self.generation_tab, text='Generar archivo 631')
        self.window = window
        file_labels = ('Archivo 631', 'Archivo 536')
        self.selected_paths: list[Path | None] = [None for _ in file_labels]
        self.file_names = [tk.StringVar() for _ in file_labels]
        self.status = tk.StringVar()
        self.file_buttons: list[ttk.Button] = []
        self.validation_running = False
        self.validation_result: SimpleQueue[Comparison | str | None] = SimpleQueue()
        self.all_operations: list[Operation] = []
        self.operations: list[Operation] = []
        self.row_offsets = [0]
        self.top_row = 0
        self.visible_rows = 8
        self.wheel_delta = 0
        self.operation_query = tk.StringVar()
        self.summary = tk.StringVar()
        self.pair_counts = [tk.StringVar() for _ in PAIR_HELP]
        self.pair_tooltips: list[CounterTooltip] = []

        ttk.Label(
            comparison_tab,
            text='Selección de archivos',
            font=('TkDefaultFont', 18, 'bold'),
        ).grid(row=0, column=0, sticky='w', pady=(0, 16))
        for index, label in enumerate(file_labels):
            field = ttk.Frame(comparison_tab)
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

        toolbar = ttk.Frame(comparison_tab)
        toolbar.grid(row=3, column=0, sticky='ew', pady=(2, 12))
        self.validate_button = ttk.Button(
            toolbar,
            text='Cruzar 631 y 536',
            state='disabled',
            command=self.validate_selected_file,
        )
        self.validate_button.pack(side='left')
        ttk.Label(toolbar, textvariable=self.status).pack(side='left', padx=12)

        results_panel = ttk.LabelFrame(comparison_tab, text='Resultados', padding=8)
        results_panel.grid(row=4, column=0, sticky='nsew')
        results_panel.columnconfigure(0, weight=1)
        results_panel.rowconfigure(2, weight=1)
        summary_panel = ttk.Frame(results_panel)
        summary_panel.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 4))
        self.export_button = ttk.Button(
            summary_panel,
            text='Descargar inconsistencias (631)',
            command=self.save_inconsistencies,
        )
        self.export_button.pack(side='right')
        ttk.Label(summary_panel, textvariable=self.summary, wraplength=585).pack(
            anchor='w'
        )
        self.pair_summary = ttk.Frame(summary_panel)
        self.counter_font = nametofont('TkDefaultFont', root=window).copy()
        self.counter_font.configure(underline=True)
        ttk.Style(window).map('CounterHelp.TLabel', background=[('focus', '#dceaff')])
        for count, message in zip(self.pair_counts, PAIR_HELP, strict=True):
            label = ttk.Label(
                self.pair_summary,
                textvariable=count,
                takefocus=True,
                font=self.counter_font,
                style='CounterHelp.TLabel',
            )
            label.pack(side='left', padx=(0, 14))
            self.pair_tooltips.append(CounterTooltip(label, message))
        navigation = ttk.Frame(results_panel)
        navigation.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(0, 4))
        ttk.Label(navigation, text='Contrato').pack(side='left', padx=(0, 5))
        self.operation_entry = ttk.Entry(
            navigation, textvariable=self.operation_query, width=20
        )
        self.operation_entry.pack(side='left')
        self.operation_entry.bind('<Return>', lambda _: self.find_operation())
        self.search_button = ttk.Button(
            navigation, text='Buscar', command=self.find_operation
        )
        self.search_button.pack(side='left', padx=5)
        ttk.Label(navigation, text='Mostrar').pack(side='left', padx=(12, 5))
        self.result_filter = ttk.Combobox(
            navigation, values=('Todos', 'Inconsistencias', 'Coincidencias'), width=19
        )
        self.result_filter.pack(side='left')
        self.result_filter.bind('<<ComboboxSelected>>', lambda _: self.filter_rows())
        self.row_height = max(
            20, nametofont('TkDefaultFont', root=window).metrics('linespace') + 4
        )
        ttk.Style(window).configure('Comparison.Treeview', rowheight=self.row_height)
        self.results = ttk.Treeview(
            results_panel,
            columns=(
                'document',
                'office',
                'operation',
                'field',
                'value_536',
                'value_631',
            ),
            style='Comparison.Treeview',
            show='headings',
            selectmode='none',
            height=8,
        )
        for column, text, width, minwidth, anchor in (
            ('document', 'Identificación', 118, 101, 'w'),
            ('office', 'Oficina', 85, 73, 'w'),
            ('operation', 'Contrato', 103, 90, 'w'),
            ('field', 'Campo comparado', 245, 152, 'w'),
            ('value_536', 'Valor en el 536', 137, 105, 'e'),
            ('value_631', 'Valor en el 631', 137, 105, 'e'),
        ):
            self.results.heading(column, text=text)
            self.results.column(
                column,
                width=width,
                minwidth=minwidth,
                anchor=anchor,
            )
        self.results.tag_configure('match', background='#a4efa5', foreground='#122b13')
        self.results.tag_configure(
            'difference', background='#ffaaa5', foreground='#41100c'
        )
        self.results.grid(row=2, column=0, sticky='nsew')
        self.scrollbar = ttk.Scrollbar(results_panel, command=self.scroll_results)
        self.scrollbar.grid(row=2, column=1, sticky='ns')
        self.results.bind('<Configure>', self.resize_results)
        self.results.bind('<MouseWheel>', self.scroll_wheel)
        for sequence, count, unit in (
            ('<Button-4>', -3, 'units'),
            ('<Button-5>', 3, 'units'),
            ('<Up>', -1, 'units'),
            ('<Down>', 1, 'units'),
            ('<Prior>', -1, 'pages'),
            ('<Next>', 1, 'pages'),
        ):
            self.results.bind(
                sequence,
                lambda _, n=count, u=unit: self.scroll_results('scroll', str(n), u),
            )
        self.results.bind('<Home>', lambda _: self.scroll_results('moveto', '0'))
        self.results.bind('<End>', lambda _: self.scroll_results('moveto', '1'))
        self.clear_results()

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
        self.selection_changed()

    def clear_file(self, slot: int) -> None:
        self.selected_paths[slot] = None
        self.file_names[slot].set('')
        self.selection_changed()

    def selection_changed(self) -> None:
        self.status.set('')
        self.clear_results()
        self.update_controls()

    def update_controls(self) -> None:
        for button in self.file_buttons:
            button.configure(state='disabled' if self.validation_running else 'normal')
        ready = not self.validation_running and all(self.selected_paths)
        self.validate_button.configure(state='normal' if ready else 'disabled')

    def validate_selected_file(self) -> None:
        path_631 = self.selected_paths[FORMAT_631_SLOT]
        path_536 = self.selected_paths[FORMAT_536_SLOT]
        if path_631 is None or path_536 is None or self.validation_running:
            return

        self.validation_running = True
        self.update_controls()
        self.status.set('Comparando operaciones…')
        self.clear_results()
        Thread(
            target=self.read_validation, args=(path_631, path_536), daemon=True
        ).start()
        self.after(50, self.poll_validation)

    def read_validation(self, path_631: Path, path_536: Path) -> None:
        try:
            with path_631.open('rb') as source_631, path_536.open('rb') as source_536:
                header = source_631.peek(48)[:48]
                sample = source_536.peek(8192).split(b'\n', 1)[0].rstrip(b'\r')
                if (
                    header[:8].isdigit()
                    and header[8:9] == b'1'
                    and b';' not in header
                    and len(sample.removesuffix(b';').split(b';')) == 64
                ):
                    self.validation_result.put(None)
                    return
                report = compare_operations(source_631, source_536)
        except OSError:
            self.validation_result.put(
                'Comprueba que ambos archivos estén disponibles.'
            )
        else:
            self.validation_result.put(report)

    def show_swap_dialog(self) -> None:
        dialog = tk.Toplevel(self.window, bg='white')
        dialog.withdraw()
        dialog.title('Archivos invertidos')
        dialog.transient(self.window)
        dialog.resizable(False, False)
        body = tk.Frame(dialog, bg='white', padx=22, pady=20)
        body.pack(fill='both', expand=True)
        icon = tk.Canvas(body, width=44, height=44, bg='white', highlightthickness=0)
        icon.grid(row=0, column=0, rowspan=2, padx=(0, 16), sticky='n')
        icon.create_polygon(22, 2, 43, 40, 1, 40, fill='#ffcc49', outline='#b67800')
        icon.create_text(
            22, 26, text='!', font=('Segoe UI', 17, 'bold'), fill='#493300'
        )

        def label(row, text, bold=False, column=1, span=2, padding=0):
            size = 14 if row == 0 else 10
            tk.Label(
                body,
                text=text,
                bg='white',
                fg='#1b2532',
                justify='left',
                font=('Segoe UI', size, 'bold' if bold else 'normal'),
                wraplength=320 if column == 2 else 440,
            ).grid(
                row=row, column=column, columnspan=span, sticky='w', pady=(padding, 0)
            )

        label(0, 'Los archivos están invertidos', bold=True)
        label(1, 'Seleccionaste el 536 en el lugar del 631 y viceversa.', padding=5)
        for index, title in enumerate(('Archivo 631', 'Archivo 536')):
            padding = 12 if index == 0 else 0
            label(index + 2, title, bold=True, span=1, padding=padding)
            label(
                index + 2,
                self.file_names[index].get(),
                column=2,
                span=1,
                padding=padding,
            )
        label(4, '¿Quieres intercambiarlos y continuar con el cruce?', padding=14)

        def swap():
            dialog.destroy()
            self.selected_paths.reverse()
            for name, path in zip(self.file_names, self.selected_paths):
                name.set(path.name)
            self.validate_selected_file()

        footer = tk.Frame(dialog, bg='#f3f4f6', padx=20, pady=12)
        footer.pack(fill='x')
        confirm = tk.Button(
            footer,
            text='Intercambiar y cruzar',
            command=swap,
            bg='#0067c0',
            fg='white',
            activebackground='#00539b',
            activeforeground='white',
            relief='flat',
            padx=16,
            pady=5,
        )
        confirm.pack(side='right')
        tk.Button(
            footer,
            text='Cancelar',
            command=dialog.destroy,
            bg='white',
            relief='flat',
            padx=16,
            pady=5,
        ).pack(side='right', padx=10)
        dialog.bind('<Escape>', lambda _: dialog.destroy())
        for button in footer.winfo_children():
            button.bind('<Return>', lambda event: event.widget.invoke())
        dialog.update_idletasks()
        x = (
            self.window.winfo_rootx()
            + (self.window.winfo_width() - dialog.winfo_reqwidth()) // 2
        )
        y = (
            self.window.winfo_rooty()
            + (self.window.winfo_height() - dialog.winfo_reqheight()) // 2
        )
        dialog.geometry(f'+{x}+{y}')
        dialog.deiconify()
        dialog.grab_set()
        confirm.focus_set()

    def poll_validation(self) -> None:
        try:
            report = self.validation_result.get_nowait()
        except Empty:
            self.after(50, self.poll_validation)
            return

        self.validation_running = False
        self.update_controls()
        if report is None:
            self.status.set('Revisa el orden de los archivos.')
            self.show_swap_dialog()
            return
        if isinstance(report, str):
            self.status.set('No se pudo completar el cruce.')
            self.summary.set(report)
            return

        self.inconsistent_rows = report.inconsistent_rows
        if self.inconsistent_rows:
            self.export_button.configure(state='normal')
        self.all_operations = sorted(
            report.operations, key=lambda item: not item.differences
        )
        differences = sum(bool(item.differences) for item in self.all_operations)
        self.status.set(
            'Cruce completado.'
            if self.all_operations
            else 'Sin operaciones comparables.'
        )
        self.summary.set(
            f'{len(self.all_operations):,} comparadas · {differences:,} con inconsistencias'
        )
        self.pair_counts[0].set(f'{report.unmatched:,} sin pareja')
        self.pair_counts[1].set(f'{report.ambiguous:,} sin pareja única')
        self.pair_summary.pack(anchor='w', pady=(2, 0))
        if report.incomplete_536 or report.invalid_631:
            self.summary.set(
                self.summary.get()
                + f'\nDatos incompletos: {report.incomplete_536:,} en el 536, '
                f'{report.invalid_631:,} en el 631'
            )
        if self.all_operations:
            self.result_filter.configure(state='readonly')
            self.filter_rows()

    def save_inconsistencies(self) -> None:
        if not self.inconsistent_rows:
            return
        filename = filedialog.asksaveasfilename(
            parent=self.window,
            title='Guardar inconsistencias del 631',
            initialfile='Inconsistencias_631.txt',
            defaultextension='.txt',
            filetypes=[('Archivo TXT', '*.txt')],
        )
        if not filename:
            return
        try:
            sources = [path for path in self.selected_paths if path is not None]
            export_inconsistencies(self.inconsistent_rows, Path(filename), sources)
        except GenerationError as error:
            self.status.set(str(error))
        except OSError:
            self.status.set('No se pudo guardar el archivo de inconsistencias.')
        else:
            self.status.set(
                f'631 guardado · {len(self.inconsistent_rows):,} registros.'
            )

    def filter_rows(self) -> None:
        selection = self.result_filter.current()
        self.operations = self.all_operations
        if selection:
            show_matches = selection == 2
            self.operations = []
            for operation in self.all_operations:
                fields = tuple(
                    row for row in operation.fields if row.matches == show_matches
                )
                if fields:
                    self.operations.append(replace(operation, fields=fields))

        self.row_offsets = list(
            accumulate((len(item.fields) for item in self.operations), initial=0)
        )
        self.top_row = self.wheel_delta = 0
        state = 'normal' if self.operations else 'disabled'
        self.operation_entry.configure(state=state)
        self.search_button.configure(state=state)
        if self.operations:
            self.status.set('Cruce completado.')
            self.show_rows(0)
        else:
            self.results.delete(*self.results.get_children())
            self.scrollbar.set(0, 1)
            self.status.set('Sin registros para este filtro.')

    def clear_results(self) -> None:
        self.inconsistent_rows = {}
        self.export_button.configure(state='disabled')
        self.result_filter.current(0)
        self.result_filter.configure(state='disabled')
        self.all_operations = []
        self.operations = []
        self.row_offsets = [0]
        self.top_row = self.wheel_delta = 0
        self.results.delete(*self.results.get_children())
        self.summary.set('')
        for tooltip in self.pair_tooltips:
            tooltip.hide()
        self.pair_summary.pack_forget()
        self.operation_query.set('')
        self.scrollbar.set(0, 1)
        for control in (self.operation_entry, self.search_button):
            control.configure(state='disabled')

    def find_operation(self) -> None:
        query = self.operation_query.get().strip()
        matches = [
            self.row_offsets[position]
            for position, operation in enumerate(self.operations)
            if query in (operation.number, operation.contract)
        ]
        if not matches:
            self.status.set('El contrato no aparece en los resultados visibles.')
            return
        self.status.set('Cruce completado.')
        self.show_rows(next((row for row in matches if row > self.top_row), matches[0]))

    def resize_results(self, event: tk.Event) -> None:
        header = max(
            (
                y + 1
                for y in range(min(event.height, 2 * self.row_height))
                if self.results.identify_region(15, y) == 'heading'
            ),
            default=self.row_height + 2,
        )
        self.visible_rows = max(1, (event.height - header - 2) // self.row_height)
        self.show_rows(self.top_row)

    def scroll_wheel(self, event: tk.Event) -> str:
        self.wheel_delta += event.delta
        steps = int(self.wheel_delta / 120)
        self.wheel_delta -= steps * 120
        if steps:
            self.show_rows(self.top_row - steps * 3)
        return 'break'

    def scroll_results(self, action: str, amount: str, units: str = '') -> str:
        if action == 'moveto':
            self.show_rows(round(float(amount) * self.row_offsets[-1]))
        else:
            step = self.visible_rows - 1 if units == 'pages' else 1
            self.show_rows(self.top_row + int(amount) * max(1, step))
        return 'break'

    def show_rows(self, start: int) -> None:
        total = self.row_offsets[-1]
        if not total:
            return
        self.top_row = max(0, min(start, total - self.visible_rows))
        stop = min(total, self.top_row + self.visible_rows)
        first = bisect_right(self.row_offsets, self.top_row) - 1
        self.results.delete(*self.results.get_children())
        # Only load visible rows into Tk. Offsets locate any row in the full report.
        for index in range(first, len(self.operations)):
            operation = self.operations[index]
            offset = self.row_offsets[index]
            for row in operation.fields[max(0, self.top_row - offset) : stop - offset]:
                symbol = '✓' if row.matches else '✗'
                self.results.insert(
                    '',
                    'end',
                    values=(
                        operation.document_number,
                        operation.office[-4:],
                        operation.number,
                        f'{symbol} {row.rule.label}',
                        format_value(row.value_536, row.rule.kind),
                        format_value(row.value_631, row.rule.kind),
                    ),
                    tags=('match' if row.matches else 'difference',),
                )
            if self.row_offsets[index + 1] >= stop:
                break
        self.results.yview_moveto(0)
        self.scrollbar.set(self.top_row / total, stop / total)


def format_value(value: int | bytes, kind: str) -> str:
    if isinstance(value, bytes):
        return b'/'.join((value[:2], value[2:4], value[4:])).decode()
    if kind == 'amount':
        whole, fraction = divmod(abs(value), 100)
        sign = '-' if value < 0 else ''
        formatted_whole = f'{whole:,}'.replace(',', '.')
        return f'{sign}{formatted_whole},{fraction:02}'
    if kind == 'days':
        return f'{value} días'
    return str(value)


def main() -> None:
    window = tk.Tk()
    window.title('Validador 631 y 536')
    window.geometry('900x580')
    window.minsize(720, 475)
    FileSelectionApp(window)
    window.mainloop()


if __name__ == '__main__':
    main()
