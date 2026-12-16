import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from generate_631 import GenerationError, generate_631
from test_format_536 import header, record


def _detail(sequence: int, column: bytes, group: bytes, value: bytes) -> bytes:
    row = f'{sequence:08}'.encode() + b'5536' + column + group + b'+' + value
    return row.ljust(70) if column == b'01' else row


class Generate631Tests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.source = Path(temporary.name) / '536.txt'
        self.destination = Path(temporary.name) / '631.txt'

    def test_creates_one_partial_gof_row_per_operation(self) -> None:
        initial = header(11)
        initial = initial[:17] + b'30042024' + initial[25:]
        contract = b'123456000000000123'
        self.source.write_bytes(
            b'\r\n'.join(
                [
                    initial,
                    (b'0000000241000000000123').ljust(31),
                    _detail(3, b'01', b'01001', contract),
                    _detail(4, b'17', b'01001', b'00000000000000008'),
                    _detail(5, b'01', b'02002', contract),
                    _detail(6, b'04', b'02002', b'00000000001234.56'),
                    _detail(7, b'06', b'02002', b'00000000001234.56'),
                    _detail(8, b'17', b'02002', b'00000000000000002'),
                    _detail(9, b'18', b'02002', b'00000000014042024'),
                    _detail(10, b'23', b'02002', b'00000000000000003'),
                    record(11, b'6', 9),
                ]
            )
        )

        self.assertEqual(generate_631(self.source, self.destination), 2)
        modified, restructured = [
            row.removesuffix(b';').split(b';')
            for row in self.destination.read_bytes().splitlines()
        ]
        self.assertEqual(len(modified), 64)
        self.assertEqual(len(restructured), 64)
        self.assertEqual(modified[1:4], [b'00123456', b'0000000123', b'2'])
        self.assertEqual(restructured[3], b'2')
        self.assertEqual(restructured[11:13], [b'1', b'000000000123'])
        self.assertEqual(restructured[45], b'30/04/2024')
        self.assertEqual(restructured[5], b'14-04-2024')
        self.assertEqual(restructured[33], b'00000000000123456')
        self.assertEqual(restructured[59], b'00002')
        self.assertEqual(restructured[10], b'003')
        self.assertEqual(modified[59], b'00008')
        self.assertEqual((modified[18], restructured[18]), (b'1', b'2'))
        self.assertEqual(restructured[22], b'')

    def test_exports_prior_values_without_splitting_provisions(self) -> None:
        values = {
            b'13': b'00000000000001.00',
            b'14': b'00000000000002.00',
            b'15': b'00000000000003.00',
            b'16': b'00000000000000028',
            b'24': b'00000000000000003',
            b'29': b'00000000000000017',
            b'30': b'00000000000000007',
            b'31': b'00000000000017.99',
            b'34': b'00000000000000036',
        }
        total = len(values) + 4
        records = [
            header(total),
            (b'0000000241000000000123').ljust(31),
            _detail(3, b'01', b'01001', b'123456000000000123'),
        ]
        for column, value in values.items():
            records.append(_detail(len(records) + 1, column, b'01001', value))
        records.append(record(total, b'6', 9))
        self.source.write_bytes(b'\n'.join(records))
        self.assertEqual(generate_631(self.source, self.destination), 1)
        row = self.destination.read_bytes().strip().removesuffix(b';').split(b';')
        self.assertEqual(len(row), 64)
        self.assertEqual(row[28:33], [b'00028', b'3', b'7', b'1799', b'00036'])
        self.assertEqual(row[40], b'017')
        for position in (26, 27, 37, 38, 39, 50, 51):
            self.assertEqual(row[position - 1], b'')

    def test_keeps_existing_destination_if_source_is_invalid(self) -> None:
        self.source.write_bytes(b'not-a-536')
        self.destination.write_bytes(b'previous')
        with self.assertRaisesRegex(GenerationError, 'estructura'):
            generate_631(self.source, self.destination)
        self.assertEqual(self.destination.read_bytes(), b'previous')
