import unittest
from io import BytesIO

from format_536 import MAX_REPORTED_ISSUES, IssueCode, validate_536


def record(sequence: int, kind: bytes, length: int) -> bytes:
    prefix = f'{sequence:08}'.encode() + kind
    return prefix.ljust(length, b'0')


def header(count: int) -> bytes:
    first_record = record(1, b'1', 48)
    return first_record[:25] + f'{count:08}'.encode() + first_record[33:]


def contract_record(sequence: int) -> bytes:
    contract = record(sequence, b'5', 70)
    return contract[:12] + b'01' + contract[14:]


class Format536Tests(unittest.TestCase):
    def test_accepts_each_record_length_and_supported_line_endings(self) -> None:
        records = [
            header(7),
            record(2, b'2', 73),
            record(3, b'3', 43),
            record(4, b'4', 31),
            contract_record(5),
            record(6, b'5', 37),
            record(7, b'6', 9),
        ]
        for ending, final_ending in [(b'\n', b'\n'), (b'\r\n', b'\r\n'), (b'\n', b'')]:
            with self.subTest(ending=ending, final_ending=final_ending):
                source = BytesIO(ending.join(records) + final_ending)
                report = validate_536(source)
                self.assertEqual(report.records_checked, 7)
                self.assertEqual(report.issues, [])

    def test_reports_a_gap_wrong_contract_length_and_wrong_header_total(self) -> None:
        source = BytesIO(
            b'\n'.join([header(6), contract_record(4)[:37], record(3, b'6', 9)])
        )
        report = validate_536(source)
        self.assertEqual(
            [(issue.code, issue.line) for issue in report.issues],
            [
                (IssueCode.SEQUENCE, 2),
                (IssueCode.RECORD_LENGTH, 2),
                (IssueCode.COUNT_MISMATCH, 1),
            ],
        )

    def test_reports_missing_header_and_missing_trailer(self) -> None:
        report = validate_536(BytesIO(record(1, b'2', 73)))
        self.assertEqual(
            [issue.code for issue in report.issues],
            [IssueCode.HEADER_FIRST, IssueCode.TRAILER_LAST],
        )

    def test_reports_an_empty_file(self) -> None:
        report = validate_536(BytesIO())
        self.assertEqual([issue.code for issue in report.issues], [IssueCode.EMPTY])

    def test_treats_an_oversized_line_as_one_record(self) -> None:
        oversized = record(2, b'5', 100_000)
        source = BytesIO(b'\n'.join([header(3), oversized, record(3, b'6', 9)]))
        report = validate_536(source)
        self.assertEqual(report.records_checked, 3)
        self.assertEqual(
            [issue.code for issue in report.issues], [IssueCode.RECORD_LENGTH]
        )

    def test_limits_error_details_but_counts_every_error(self) -> None:
        invalid_count = MAX_REPORTED_ISSUES + 10
        invalid = [record(n, b'9', 9) for n in range(2, invalid_count + 2)]
        count = invalid_count + 2
        source = BytesIO(b'\n'.join([header(count), *invalid, record(count, b'6', 9)]))
        report = validate_536(source)
        self.assertEqual(report.issue_count, invalid_count)
        self.assertEqual(len(report.issues), MAX_REPORTED_ISSUES)
