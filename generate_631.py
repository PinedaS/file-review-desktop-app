from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO

from format_536 import validate_536
from record_comparison import OUTPUT_FIELDS, read_536_sections

GOF_FIELDS = 64
OFFICE_PREFIX = b'00'
# Prior values are reported per contract, even when several loans contributed.
PRIOR_POSITIONS = {16: 29, 24: 30, 29: 41, 30: 31, 31: 32, 34: 33}
FIELD_WIDTHS = {
    7: 2,
    8: 17,
    9: 3,
    10: 3,
    11: 3,
    18: 1,
    21: 2,
    29: 5,
    30: 1,
    31: 1,
    32: 4,
    33: 5,
    34: 17,
    35: 17,
    40: 1,
    41: 3,
    42: 1,
    43: 4,
    44: 5,
    45: 1,
    47: 17,
    48: 17,
    53: 1,
    54: 17,
    55: 17,
    57: 17,
    58: 17,
    59: 17,
    60: 5,
}


class GenerationError(Exception):
    pass


def _format_date(value: bytes, separator: bytes) -> bytes:
    if len(value) != 8 or not value.isdigit():
        return b''
    day, month, year = value[:2], value[2:4], value[4:]
    try:
        date(int(year), int(month), int(day))
    except ValueError:
        return b''
    return separator.join((day, month, year))


def _gof_row(
    document: bytes,
    group: bytes,
    contract: bytes,
    fields: dict[bytes, int | bytes | None],
    cutoff: bytes,
) -> bytes:
    row = [b''] * GOF_FIELDS
    row[1:4] = [OFFICE_PREFIX + contract[:6], contract[-10:], b'2']
    row[18] = group[1:2]
    row[11:13] = [document[:1], document[1:]]
    row[45] = cutoff
    for column, rule in OUTPUT_FIELDS.items():
        position = PRIOR_POSITIONS.get(rule.output_column, rule.input_position)
        if position is None or rule.prior:
            continue
        value = fields.get(column)
        if rule.kind == 'date' and isinstance(value, bytes):
            row[position - 1] = _format_date(value, b'-')
        elif isinstance(value, int) and value >= 0:
            width = FIELD_WIDTHS[position]
            digits = str(value).encode()
            if len(digits) <= width:
                row[position - 1] = digits.zfill(width)
    return b';'.join(row) + b';\r\n'


@contextmanager
def _output_file(destination: Path, sources: list[Path]) -> Iterator[BinaryIO]:
    for source in sources:
        if source.resolve() == destination.resolve() or (
            destination.exists() and source.samefile(destination)
        ):
            raise GenerationError('Elige un archivo distinto a los archivos de origen.')
    if destination.suffix.lower() != '.txt':
        raise GenerationError('Guarda el 631 con la extensión .txt.')
    temporary = None
    try:
        with NamedTemporaryFile(
            mode='wb', dir=destination.parent, suffix='.tmp', delete=False
        ) as output_file:
            temporary = Path(output_file.name)
            yield output_file
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def export_inconsistencies(
    rows: dict[int, bytes], destination: Path, sources: list[Path]
) -> None:
    if not rows:
        raise GenerationError('Sin inconsistencias para descargar.')
    with _output_file(destination, sources) as output:
        for line in sorted(rows):
            output.write(rows[line] + b'\r\n')


def generate_631(source: Path, destination: Path) -> int:
    written = 0
    with source.open('rb') as input_file:
        validation = validate_536(input_file)
        if validation.issue_count:
            raise GenerationError('El archivo no tiene la estructura de un 536.')
        input_file.seek(0)
        cutoff = _format_date(input_file.readline()[17:25], b'/')
        with _output_file(destination, [source]) as output_file:
            for document, group, fields in read_536_sections(input_file):
                contract = fields.get(b'01')
                if not (
                    len(document) == 13
                    and document.isalnum()
                    and len(group) == 5
                    and group[:2] in (b'01', b'02')
                    and group[2:].isdigit()
                    and isinstance(contract, bytes)
                    and len(contract) == 18
                    and contract.isalnum()
                    and contract[6:8] == b'00'
                ):
                    continue
                output_file.write(_gof_row(document, group, contract, fields, cutoff))
                written += 1
            if not written:
                raise GenerationError(
                    'El 536 no contiene operaciones que se puedan generar.'
                )
    return written
