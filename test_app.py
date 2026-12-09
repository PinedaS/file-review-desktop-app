import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from app import FileSelectionApp


class FileSelectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.window = tk.Tk()
        self.addCleanup(self.window.destroy)
        self.window.withdraw()
        self.app = FileSelectionApp(self.window)
        self.window.update_idletasks()

    def choose_files(self, *paths: str) -> None:
        with patch('app.filedialog.askopenfilenames', return_value=paths):
            self.app.add_files()

    def test_starts_with_no_files(self) -> None:
        self.assertEqual(self.app.selected_paths, [])
        self.assertEqual(self.app.file_list.size(), 0)

    def test_adds_files_in_order_and_displays_only_names(self) -> None:
        self.choose_files('examples/first.txt', 'examples/second.txt')

        self.assertEqual(
            self.app.selected_paths,
            [Path('examples/first.txt'), Path('examples/second.txt')],
        )
        self.assertEqual(self.app.file_list.get(0, 'end'), ('first.txt', 'second.txt'))

    def test_ignores_duplicate_paths_in_and_across_selections(self) -> None:
        self.choose_files('first.txt', 'first.txt')
        self.choose_files('first.txt', 'second.txt')

        self.assertEqual(self.app.selected_paths, [Path('first.txt'), Path('second.txt')])
        self.assertEqual(self.app.file_list.get(0, 'end'), ('first.txt', 'second.txt'))

    def test_canceling_preserves_existing_files(self) -> None:
        self.choose_files('first.txt')
        self.choose_files()

        self.assertEqual(self.app.selected_paths, [Path('first.txt')])
        self.assertEqual(self.app.file_list.get(0, 'end'), ('first.txt',))

    def test_removes_non_adjacent_selections_from_list_and_state(self) -> None:
        self.choose_files('first.txt', 'second.txt', 'third.txt')
        self.app.file_list.selection_set(0)
        self.app.file_list.selection_set(2)
        self.app.remove_files()

        self.assertEqual(self.app.selected_paths, [Path('second.txt')])
        self.assertEqual(self.app.file_list.get(0, 'end'), ('second.txt',))

    def test_removing_with_no_selection_keeps_files(self) -> None:
        self.choose_files('first.txt')
        self.app.remove_files()

        self.assertEqual(self.app.selected_paths, [Path('first.txt')])
        self.assertEqual(self.app.file_list.get(0, 'end'), ('first.txt',))
