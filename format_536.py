from dataclasses import dataclass, field
from enum import Enum
from typing import BinaryIO

RECORD_LENGTHS = {
    b'1': 48,
    b'2': 73,
    b'3': 43,
    b'4': 31,
    b'5': 37,
    b'6': 9,
}
CONTRACT_RECORD_LENGTH = 70
MAX_LINE_READ = max(RECORD_LENGTHS.values()) + 3
MAX_REPORTED_ISSUES = 25


class IssueCode(Enum):
    EMPTY = 'El archivo está vacío.'
    HEADER_FIRST = 'El primer registro debe ser de tipo 1.'
    EXTRA_HEADER = 'Se encontró otro encabezado de tipo 1.'
    UNKNOWN_TYPE = 'El tipo de registro falta o no es válido.'
    RECORD_LENGTH = 'La longitud en bytes no corresponde al tipo de registro.'
    SEQUENCE = 'El consecutivo debe tener ocho dígitos y coincidir con la línea.'
    HEADER_COUNT = 'El total del encabezado debe tener ocho dígitos.'
    COUNT_MISMATCH = 'El total del encabezado no coincide con los registros leídos.'
    EXTRA_TRAILER = 'Se encontró otro cierre de tipo 6.'
    TRAILER_LAST = 'El último registro debe ser de tipo 6.'


@dataclass(frozen=True)
class ValidationIssue:
    code: IssueCode
    line: int | None = None


@dataclass
class ValidationReport:
    records_checked: int = 0
    issue_count: int = 0
    issues: list[ValidationIssue] = field(default_factory=list)

    def add(self, code: IssueCode, line: int | None = None) -> None:
        self.issue_count += 1
        if len(self.issues) < MAX_REPORTED_ISSUES:
            self.issues.append(ValidationIssue(code, line))


def validate_536(source: BinaryIO) -> ValidationReport:
    report = ValidationReport()
    declared_count = None
    last_type = b''
    seen_trailer = False

    while raw_line := source.readline(MAX_LINE_READ):
        report.records_checked += 1
        line = report.records_checked
        record = raw_line
        if raw_line.endswith(b'\n'):
            record = raw_line[:-1].removesuffix(b'\r')
        elif len(raw_line) == MAX_LINE_READ:
            # Keep scanning malformed lines without loading them into memory.
            while tail := source.readline(65536):
                if tail.endswith(b'\n'):
                    break

        sequence, record_type = record[:8], record[8:9]
        if len(sequence) != 8 or not sequence.isdigit() or int(sequence) != line:
            report.add(IssueCode.SEQUENCE, line)
        if line == 1 and record_type != b'1':
            report.add(IssueCode.HEADER_FIRST, line)

        expected_length = RECORD_LENGTHS.get(record_type)
        if record_type == b'5' and record[12:14] == b'01':
            expected_length = CONTRACT_RECORD_LENGTH
        if expected_length is None:
            report.add(IssueCode.UNKNOWN_TYPE, line)
        elif len(record) != expected_length:
            report.add(IssueCode.RECORD_LENGTH, line)

        if record_type == b'1':
            if line != 1:
                report.add(IssueCode.EXTRA_HEADER, line)
            else:
                total = record[25:33]
                if len(total) == 8 and total.isdigit():
                    declared_count = int(total)
                else:
                    report.add(IssueCode.HEADER_COUNT, line)
        if record_type == b'6':
            if seen_trailer:
                report.add(IssueCode.EXTRA_TRAILER, line)
            seen_trailer = True
        last_type = record_type

    if not report.records_checked:
        report.add(IssueCode.EMPTY)
    else:
        if declared_count is not None and declared_count != report.records_checked:
            report.add(IssueCode.COUNT_MISMATCH, 1)
        if last_type != b'6':
            report.add(IssueCode.TRAILER_LAST, report.records_checked)
    return report
