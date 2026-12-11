import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from app import FileSelectionApp
from format_536 import ValidationReport


class FileSelectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.window = tk.Tk()
        self.addCleanup(self.window.destroy)
        self.window.withdraw()
        self.app = FileSelectionApp(self.window)
        self.window.update_idletasks()

    def choose_file(self, slot: int, path: str) -> None:
        with patch('app.filedialog.askopenfilename', return_value=path):
            self.app.select_file(slot)

    def test_starts_empty_with_validation_disabled(self) -> None:
        self.assertEqual(self.app.selected_paths, [None, None])
        self.assertEqual([name.get() for name in self.app.file_names], ['', ''])
        self.assertEqual(self.app.results.get('1.0', 'end-1c'), '')
        self.assertTrue(self.app.validate_button.instate(['disabled']))

    def test_fills_both_slots_and_displays_only_names(self) -> None:
        self.choose_file(0, 'examples/first.txt')
        self.choose_file(1, 'examples/second.txt')

        self.assertEqual(
            self.app.selected_paths,
            [Path('examples/first.txt'), Path('examples/second.txt')],
        )
        self.assertEqual(
            [name.get() for name in self.app.file_names], ['first.txt', 'second.txt']
        )
        self.assertTrue(self.app.validate_button.instate(['!disabled']))

    def test_only_the_536_slot_enables_validation(self) -> None:
        self.choose_file(0, 'first.txt')
        self.assertTrue(self.app.validate_button.instate(['disabled']))

        self.choose_file(1, 'second.txt')
        self.assertTrue(self.app.validate_button.instate(['!disabled']))

        self.app.clear_file(1)
        self.assertTrue(self.app.validate_button.instate(['disabled']))

    def test_shows_results_without_marking_the_631_as_validated(self) -> None:
        self.choose_file(1, 'second.txt')
        self.app.validation_running = True
        self.app.validation_result.put(ValidationReport(records_checked=4))

        self.app.poll_validation()

        self.assertIn('4', self.app.results.get('1.0', 'end-1c'))
        self.assertIn('631', self.app.results.get('1.0', 'end-1c'))
        self.assertTrue(self.app.validate_button.instate(['!disabled']))

    def test_keeps_the_previous_selection_when_the_other_slot_has_the_same_path(
        self,
    ) -> None:
        self.choose_file(0, 'first.txt')
        self.choose_file(1, 'second.txt')
        self.choose_file(1, 'first.txt')

        self.assertEqual(
            self.app.selected_paths, [Path('first.txt'), Path('second.txt')]
        )
        self.assertEqual(self.app.file_names[1].get(), 'second.txt')
        self.assertTrue(self.app.status.get())

    def test_canceling_preserves_the_existing_file(self) -> None:
        self.choose_file(0, 'first.txt')
        self.choose_file(0, '')

        self.assertEqual(self.app.selected_paths, [Path('first.txt'), None])
        self.assertEqual(self.app.file_names[0].get(), 'first.txt')

    def test_clears_only_the_requested_slot(self) -> None:
        self.choose_file(0, 'first.txt')
        self.choose_file(1, 'second.txt')
        self.app.clear_file(0)

        self.assertEqual(self.app.selected_paths, [None, Path('second.txt')])
        self.assertEqual(
            [name.get() for name in self.app.file_names], ['', 'second.txt']
        )

    def test_clearing_an_empty_slot_keeps_the_other_file(self) -> None:
        self.choose_file(1, 'second.txt')
        self.app.clear_file(0)

        self.assertEqual(self.app.selected_paths, [None, Path('second.txt')])
        self.assertEqual(self.app.file_names[1].get(), 'second.txt')
