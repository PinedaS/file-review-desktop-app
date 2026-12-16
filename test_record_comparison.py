import unittest
from io import BytesIO

from record_comparison import compare_operations

DOCUMENT = b'1000000000001'
OFFICE = b'00000012'
ACCOUNT = b'0000000034'
CONTRACT = OFFICE[-6:] + b'00' + ACCOUNT


def row_631(
    days: bytes,
    unit: bytes = b'1',
    final_delimiter: bool = True,
    account: bytes = ACCOUNT,
    office: bytes = OFFICE,
) -> bytes:
    columns = [b'0'] * 64
    columns[1:4] = [office, account, unit]
    columns[5] = b'15-05-2024'
    columns[11:13] = [DOCUMENT[:1], DOCUMENT[1:]]
    columns[22:24] = [b'00000000000500000', b'00000000000003500']
    columns[33:35] = [b'00000000000490000', b'00000000000002050']
    columns[59] = days
    return b';'.join(columns) + (b';' if final_delimiter else b'')


def section_536(days: int, unit: bytes = b'01', subaccount: bytes = b'001') -> bytes:
    prefix = b'000000005536'
    group = unit + subaccount
    contract = (prefix + b'01' + group + b'+' + CONTRACT).ljust(70)
    cutoff = prefix + b'17' + group + b'+' + f'{days:017}'.encode()
    return b'\n'.join([contract, cutoff])


def file_536(*sections: bytes) -> BytesIO:
    return BytesIO(b'\n'.join([b'000000004' + DOCUMENT, *sections]))


class OperationComparisonTests(unittest.TestCase):
    def test_compares_the_same_credit_separately_by_unit(self) -> None:
        source = BytesIO(
            b'\r\n'.join([row_631(b'00000'), row_631(b'00008', b'2', False)])
        )
        result = compare_operations(
            source, file_536(section_536(28), section_536(8, b'02'))
        )
        self.assertEqual(len(result.operations), 2)
        modified, restructured = result.operations
        self.assertEqual(
            (modified.number, modified.contract), (ACCOUNT.decode(), CONTRACT.decode())
        )
        self.assertEqual(
            (modified.fields[0].value_536, modified.fields[0].value_631), (28, 0)
        )
        self.assertFalse(modified.fields[0].matches)
        self.assertTrue(restructured.fields[0].matches)
        self.assertEqual(result.inconsistent_rows, {0: row_631(b'00000')})

    def test_keeps_repeated_operation_numbers_separate_by_office(self) -> None:
        other_office = b'01000013'
        other_contract = other_office[-6:] + b'00' + ACCOUNT
        source = BytesIO(
            b'\n'.join([row_631(b'00007'), row_631(b'00000', office=other_office)])
        )
        result = compare_operations(
            source,
            file_536(
                section_536(7),
                section_536(8, subaccount=b'002').replace(CONTRACT, other_contract),
            ),
        )

        self.assertEqual(
            [
                (op.number, op.document_number, op.office, op.fields[0].matches)
                for op in result.operations
            ],
            [
                (ACCOUNT.decode(), DOCUMENT[1:].decode(), OFFICE.decode(), True),
                (ACCOUNT.decode(), DOCUMENT[1:].decode(), other_office.decode(), False),
            ],
        )

    def test_compares_prior_balances_and_formalization_for_one_operation(self) -> None:
        extra = b'\n'.join(
            b'000000005536' + column + b'01001' + value
            for column, value in (
                (b'04', b'+00000000004000.00'),
                (b'05', b'+00000000000025.00'),
                (b'06', b'+00000000004900.00'),
                (b'07', b'+00000000000020.50'),
                (b'18', b'+00000000015052024'),
            )
        )
        section = section_536(20) + b'\n' + extra
        result = compare_operations(BytesIO(row_631(b'00000')), file_536(section))
        operation = result.operations[0]
        self.assertEqual(operation.differences, 3)
        self.assertEqual(result.inconsistent_rows, {0: row_631(b'00000')})
        self.assertEqual(
            [(item.rule.output_column, item.matches) for item in operation.fields],
            [(4, False), (5, False), (17, False), (6, True), (7, True)],
        )

        another_account = row_631(b'00000', account=b'0000000035')
        result = compare_operations(
            BytesIO(b'\n'.join([row_631(b'00000'), another_account])), file_536(section)
        )
        self.assertEqual(
            [item.rule.output_column for item in result.operations[0].fields],
            [17, 6, 7],
        )

    def test_compares_child_and_prior_contract_fields(self) -> None:
        def source_row(role, account, values):
            fields = row_631(b'00000', role, account=account).split(b';')
            fields[4] = b'15-05-2024'
            fields[18] = b'2'
            for position, value in values.items():
                fields[position - 1] = str(value).encode()
            return b';'.join(fields)

        child = source_row(
            b'2', ACCOUNT, {11: 3, 37: 100, 38: 20, 39: 5, 50: 200, 51: 30, 52: 90}
        )
        first = source_row(b'1', ACCOUNT, {23: 100, 26: 10, 27: 2, 29: 20, 30: 2})
        second = source_row(
            b'1',
            b'0000000099',
            {23: 200, 26: 30, 27: 4, 29: 5, 30: 4, 41: 6, 31: 7, 32: 125, 33: 36},
        )
        expected = {
            13: 46,
            14: 125,
            15: 230,
            16: 20,
            23: 3,
            24: 2,
            29: 6,
            30: 7,
            31: 125,
            34: 36,
        }
        details = [section_536(0, b'02')]
        for column, value in expected.items():
            raw = f'{value:017}'
            if column in (13, 14, 15, 31):
                raw = f'{value // 100:014}.{value % 100:02}'
            details.append(f'000000005536{column}02001+{raw}'.encode())
        source = BytesIO(b'\n'.join([child, first, second]))
        report = compare_operations(source, file_536(*details))
        rows = report.operations[0].fields
        self.assertEqual(
            {r.rule.output_column: r.value_631 for r in rows}, {17: 0, **expected}
        )
        self.assertTrue(all(r.matches for r in rows))

        report = compare_operations(BytesIO(child), file_536(*details))
        self.assertEqual(
            [r.rule.output_column for r in report.operations[0].fields],
            [17, 14, 15, 23],
        )

    def test_excludes_duplicates_in_either_file(self) -> None:
        source = BytesIO(b'\n'.join([row_631(b'00001'), row_631(b'00002')]))
        result = compare_operations(source, file_536(section_536(7)))
        self.assertEqual(result.ambiguous, 1)
        self.assertEqual(result.operations, [])

        result = compare_operations(
            BytesIO(row_631(b'00001')),
            file_536(section_536(7), section_536(8, subaccount=b'002')),
        )
        self.assertEqual(result.ambiguous, 2)
        self.assertEqual(result.operations, [])

    def test_does_not_treat_an_invalid_631_value_as_zero(self) -> None:
        result = compare_operations(
            BytesIO(row_631(b'     ')), file_536(section_536(28))
        )
        self.assertEqual(result.operations, [])
        self.assertEqual(result.invalid_631, 1)

    def test_counts_missing_pairs_and_incomplete_536_credits(self) -> None:
        no_cutoff = section_536(2, subaccount=b'002').split(b'\n')[0]
        result = compare_operations(
            BytesIO(b''), file_536(section_536(3, b'02'), no_cutoff)
        )
        self.assertEqual(result.unmatched, 1)
        self.assertEqual(result.incomplete_536, 1)
