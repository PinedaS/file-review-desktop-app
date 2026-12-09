import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk


class FileSelectionApp(ttk.Frame):
    def __init__(self, window: tk.Tk) -> None:
        super().__init__(window, padding=20)
        self.window = window
        self.selected_paths: list[Path] = []
        self.pack(fill='both', expand=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        ttk.Label(self, text='Archivos seleccionados').grid(row=0, column=0, sticky='w')
        self.file_list = tk.Listbox(self, selectmode='extended', exportselection=False)
        self.file_list.grid(row=1, column=0, sticky='nsew', pady=(8, 12))
        scrollbar = ttk.Scrollbar(self, command=self.file_list.yview)
        scrollbar.grid(row=1, column=1, sticky='ns', pady=(8, 12))
        self.file_list.configure(yscrollcommand=scrollbar.set)

        toolbar = ttk.Frame(self)
        toolbar.grid(row=2, column=0, sticky='w')
        ttk.Button(toolbar, text='Añadir archivos…', command=self.add_files).pack(side='left')
        ttk.Button(toolbar, text='Quitar selección', command=self.remove_files).pack(side='left', padx=8)

    def add_files(self) -> None:
        for filename in filedialog.askopenfilenames(parent=self.window):
            path = Path(filename)
            if path not in self.selected_paths:
                self.selected_paths.append(path)
                self.file_list.insert('end', path.name)

    def remove_files(self) -> None:
        for index in reversed(self.file_list.curselection()):
            del self.selected_paths[index]
            self.file_list.delete(index)


def main() -> None:
    window = tk.Tk()
    window.title('Selección de archivos')
    window.geometry('560x360')
    window.minsize(420, 250)
    FileSelectionApp(window)
    window.mainloop()


if __name__ == '__main__':
    main()
