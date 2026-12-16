import tkinter as tk
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app import FileSelectionApp, format_value
from record_comparison import Comparison, Field, FieldComparison, Operation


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

    def test_warns_when_inputs_are_reversed_regardless_of_name(self) -> None:
        with TemporaryDirectory() as directory:
            first = Path(directory) / '631.txt'
            second = Path(directory) / '536.txt'
            first.write_bytes(b'000000011'.ljust(48, b'0'))
            second.write_bytes(b';'.join([b'0'] * 64))
            self.choose_file(0, str(first))
            self.choose_file(1, str(second))
            with patch('app.compare_operations') as compare:
                self.app.read_validation(first, second)
                compare.assert_not_called()
                self.app.poll_validation()
                dialog = self.window.grab_current()
                self.assertEqual(dialog.title(), 'Archivos invertidos')
                footer = dialog.winfo_children()[-1]
                buttons = {b['text']: b for b in footer.winfo_children()}
                buttons['Cancelar'].invoke()
                self.assertEqual(self.app.selected_paths, [first, second])
                self.assertIsNone(self.window.grab_current())
                self.app.read_validation(first, second)
                self.app.poll_validation()
                footer = self.window.grab_current().winfo_children()[-1]
                buttons = {b['text']: b for b in footer.winfo_children()}
                with patch.object(self.app, 'validate_selected_file') as retry:
                    buttons['Intercambiar y cruzar'].invoke()
                    retry.assert_called_once_with()
                self.assertEqual(self.app.selected_paths, [second, first])
                self.assertEqual(
                    [v.get() for v in self.app.file_names], [second.name, first.name]
                )
                self.app.read_validation(second, first)
                compare.assert_called_once()

    def test_export_preserves_order_and_protects_both_inputs(self) -> None:
        with TemporaryDirectory() as directory:
            paths = [Path(directory) / name for name in ('631.txt', '536.txt')]
            for index, path in enumerate(paths):
                path.write_bytes(b'original')
                self.choose_file(index, str(path))
            self.assertTrue(self.app.export_button.instate(['disabled']))
            self.app.validation_result.put(
                Comparison(inconsistent_rows={4: b'02;003;', 1: b'01;002'})
            )
            self.app.poll_validation()
            self.assertTrue(self.app.export_button.instate(['!disabled']))
            for path in paths:
                with patch('app.filedialog.asksaveasfilename', return_value=str(path)):
                    self.app.export_button.invoke()
                self.assertEqual(path.read_bytes(), b'original')
            output = Path(directory) / 'out.txt'
            with patch('app.filedialog.asksaveasfilename', return_value=str(output)):
                self.app.export_button.invoke()
            self.assertEqual(output.read_bytes(), b'01;002\r\n02;003;\r\n')
            self.app.clear_file(0)
            self.assertTrue(self.app.export_button.instate(['disabled']))

    def test_starts_empty_with_validation_disabled(self) -> None:
        self.assertEqual(self.app.selected_paths, [None, None])
        self.assertEqual([name.get() for name in self.app.file_names], ['', ''])
        self.assertEqual(self.app.results.get_children(), ())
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

    def test_both_slots_are_required_for_comparison(self) -> None:
        self.choose_file(0, 'first.txt')
        self.assertTrue(self.app.validate_button.instate(['disabled']))

        self.choose_file(1, 'second.txt')
        self.assertTrue(self.app.validate_button.instate(['!disabled']))

        self.app.clear_file(1)
        self.assertTrue(self.app.validate_button.instate(['disabled']))

    def test_generation_tab_has_an_independent_536_picker(self) -> None:
        tabs = self.app.notebook.tabs()
        self.assertEqual(
            [self.app.notebook.tab(tab, 'text') for tab in tabs],
            ['Cruzar 631 y 536', 'Generar archivo 631'],
        )
        generation = self.app.generation_tab
        self.assertTrue(generation.generate_button.instate(['disabled']))
        with patch('app.filedialog.askopenfilename', return_value='one.txt'):
            generation.select_source()
        self.assertEqual(generation.output_name.get(), 'one_631.txt')
        self.assertTrue(generation.generate_button.instate(['!disabled']))
        self.assertEqual(self.app.selected_paths, [None, None])

    def test_displays_both_operations_in_the_same_table(self) -> None:
        self.choose_file(0, 'first.txt')
        self.choose_file(1, 'second.txt')
        self.app.validation_running = True
        self.app.validation_result.put(
            Comparison(
                operations=[
                    Operation(
                        '0000000001',
                        '000000000000000001',
                        '01',
                        '001',
                        (
                            FieldComparison(
                                Field('Mora al corte', 17, 60, 'days'), 8, 2
                            ),
                            FieldComparison(
                                Field('Capital', 6, 34, 'amount'), 123456, 123456
                            ),
                        ),
                        document_number='000000000001',
                        office='00130012',
                    ),
                    Operation(
                        '0000000001',
                        '000013000000000001',
                        '02',
                        '001',
                        (
                            FieldComparison(
                                Field('Mora al corte', 17, 60, 'days'), 0, 0
                            ),
                        ),
                        document_number='000000000002',
                        office='00130013',
                    ),
                ]
            )
        )

        self.app.poll_validation()

        first, second, third = self.app.results.get_children()
        self.assertEqual(
            self.app.results.item(first, 'values'),
            (
                '000000000001',
                '0012',
                '0000000001',
                '✗ Mora al corte',
                '8 días',
                '2 días',
            ),
        )
        self.assertEqual(tuple(self.app.results.item(first, 'tags')), ('difference',))
        self.assertEqual(
            self.app.results.item(second, 'values'),
            (
                '000000000001',
                '0012',
                '0000000001',
                '✓ Capital',
                '1.234,56',
                '1.234,56',
            ),
        )
        self.assertEqual(tuple(self.app.results.item(second, 'tags')), ('match',))
        self.assertEqual(
            self.app.results.item(third, 'values'),
            (
                '000000000002',
                '0013',
                '0000000001',
                '✓ Mora al corte',
                '0 días',
                '0 días',
            ),
        )
        self.assertTrue(self.app.validate_button.instate(['!disabled']))
        self.app.clear_file(0)
        self.assertEqual(self.app.results.get_children(), ())

    def test_filters_each_field_and_resets_empty_results(self) -> None:
        rule = Field('Mora al corte', 17, 60, 'days')
        match = FieldComparison(rule, 3, 3)
        difference = FieldComparison(rule, 8, 2)
        self.app.all_operations = [
            Operation('1', '11', '01', '001', (match,), '123', '01'),
            Operation('2', '22', '01', '002', (match, difference), '456', '02'),
        ]
        table = self.app.results
        selector = self.app.result_filter
        selector.set('Inconsistencias')
        selector.event_generate('<<ComboboxSelected>>')
        self.window.update()
        (row,) = table.get_children()
        self.assertEqual(table.item(row, 'values')[2], '2')
        self.assertTrue(table.tag_has('difference', row))
        self.app.operation_query.set('1')
        self.app.find_operation()
        self.assertIn('no aparece', self.app.status.get())

        selector.current(2)
        self.app.filter_rows()
        self.assertEqual(len(table.get_children()), 2)
        self.assertTrue(all(table.tag_has('match', r) for r in table.get_children()))
        selector.current(0)
        self.app.filter_rows()
        self.assertEqual(len(table.get_children()), 3)

        self.app.all_operations = self.app.all_operations[:1]
        selector.current(1)
        self.app.filter_rows()
        self.assertEqual(table.get_children(), ())
        self.assertTrue(self.app.search_button.instate(['disabled']))
        self.app.clear_results()
        self.assertEqual(selector.current(), 0)

    def test_scroll_and_search_reach_rows_outside_the_initial_view(self) -> None:
        self.choose_file(0, 'first.txt')
        self.choose_file(1, 'second.txt')
        rule = Field('Mora al corte', 17, 60, 'days')
        operations = [
            Operation(
                f'{i:010}',
                f'{i:018}',
                '01',
                '001',
                (FieldComparison(rule, i, i), FieldComparison(rule, i, i)),
                document_number='000000000001',
                office='00130012',
            )
            for i in range(1, 101)
        ]
        self.app.visible_rows = 8
        self.app.validation_running = True
        self.app.validation_result.put(Comparison(operations=operations))
        self.app.poll_validation()

        self.assertEqual(len(self.app.results.get_children()), 8)
        self.assertEqual(self.app.scrollbar.get(), (0.0, 0.04))
        self.app.scroll_results('scroll', '1', 'units')
        self.assertEqual(self.app.top_row, 1)
        self.app.operation_query.set('0000000050')
        self.app.find_operation()
        first = self.app.results.get_children()[0]
        self.assertEqual(self.app.results.item(first, 'values')[2], '0000000050')
        self.assertEqual(self.app.top_row, 98)
        self.app.scroll_results('moveto', '1')
        last = self.app.results.get_children()[-1]
        self.assertEqual(self.app.results.item(last, 'values')[2], '0000000100')
        self.assertEqual(self.app.scrollbar.get()[1], 1.0)

    def test_formats_signed_amounts(self) -> None:
        self.assertEqual(format_value(-123456789, 'amount'), '-1.234.567,89')

    def test_pair_help_appears_on_hover_and_focus(self) -> None:
        self.app.validation_result.put(Comparison(unmatched=7, ambiguous=3))
        self.app.poll_validation()
        self.assertEqual(
            [count.get() for count in self.app.pair_counts],
            ['7 sin pareja', '3 sin pareja única'],
        )
        self.window.deiconify()
        self.window.update()
        first, second = self.app.pair_tooltips
        for tooltip, event, phrase in (
            (first, '<Enter>', 'no encontró una fila correspondiente'),
            (second, '<FocusIn>', 'aparece varias veces'),
        ):
            tooltip.label.event_generate(event)
            self.assertIsNotNone(tooltip.pending)
            self.window.after(350, self.window.quit)
            self.window.mainloop()
            self.assertIsNotNone(tooltip.popup)
            self.assertIn(phrase, tooltip.popup.winfo_children()[0].cget('text'))
            tooltip.label.event_generate('<Leave>')
            self.assertIsNone(tooltip.popup)
        self.app.clear_results()
        self.assertEqual(self.app.pair_summary.winfo_manager(), '')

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
