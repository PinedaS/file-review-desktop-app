from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import BinaryIO

from format_536 import CONTRACT_RECORD_LENGTH, RECORD_LENGTHS

CreditKey = tuple[bytes, bytes, bytes]
Value = int | bytes | None


@dataclass(frozen=True, slots=True)
class Field:
    label: str
    output_column: int
    input_position: int | None = None
    kind: str = 'integer'
    restructured_only: bool = False
    prior: bool = False


FIELDS = (
    Field('Saldo previo de capital', 4, 23, 'amount', prior=True),
    Field('Saldo previo de intereses', 5, 24, 'amount', prior=True),
    Field('Mora al corte', 17, 60, 'days'),
    Field('Capital al formalizar', 6, 34, 'amount'),
    Field('Intereses al formalizar', 7, 35, 'amount'),
    Field('Modalidad del crédito', 2, 18),
    Field('Producto', 3, 21, restructured_only=True),
    Field('Capital al corte', 8, 47, 'amount', restructured_only=True),
    Field('Intereses al corte', 9, 48, 'amount', restructured_only=True),
    Field('Pago de capital al corte', 10, 54, 'amount', restructured_only=True),
    Field('Pago de intereses al corte', 11, 55, 'amount', restructured_only=True),
    Field(
        'Intereses causados con efecto en PyG', 12, 59, 'amount', restructured_only=True
    ),
    Field('Fecha de formalización', 18, 6, 'date', restructured_only=True),
    Field('Tipo de garantía', 19, 7, restructured_only=True),
    Field('Valor de la garantía', 20, 8, 'amount', restructured_only=True),
    Field('Número de reestructuraciones', 21, 9),
    Field('Período de gracia de capital', 22, 10, restructured_only=True),
    Field('Calificación al formalizar', 25, 40, restructured_only=True),
    Field('Calificación al corte', 26, 53, restructured_only=True),
    Field('Número de pagos a capital', 27, 57, restructured_only=True),
    Field('Número de pagos a intereses', 28, 58, restructured_only=True),
    Field('Tipo de tasa posterior', 32, 42, restructured_only=True),
    Field('Puntos de tasa posterior', 33, 43, 'amount', restructured_only=True),
    Field('Plazo posterior', 35, 44, restructured_only=True),
    Field('Tipo de reestructuración', 36, 45, restructured_only=True),
)
ADDITIONAL_FIELDS = (
    Field('Provisión previa', 13, kind='amount'),
    Field('Provisión al formalizar', 14, kind='amount'),
    Field('Provisión al corte', 15, kind='amount'),
    Field('Mora previa', 16, kind='days'),
    Field('Gracia de intereses (meses)', 23, 11),
    Field('Calificación previa', 24),
    Field('Altura de vida al formalizar', 29),
    Field('Tipo de tasa previa', 30),
    Field('Puntos de tasa previa', 31, kind='amount'),
    Field('Plazo inicial', 34),
)
DIRECT_FIELDS = {f'{rule.output_column:02}'.encode(): rule for rule in FIELDS}
OUTPUT_FIELDS = {
    **DIRECT_FIELDS,
    **{f'{rule.output_column:02}'.encode(): rule for rule in ADDITIONAL_FIELDS},
}
CHILD_FIELDS = {
    column: rule
    for column, rule in OUTPUT_FIELDS.items()
    if not rule.prior and (rule.input_position is not None or column in (b'14', b'15'))
}


@dataclass(frozen=True, slots=True)
class FieldComparison:
    rule: Field
    value_536: int | bytes
    value_631: int | bytes

    @property
    def matches(self) -> bool:
        return self.value_536 == self.value_631


@dataclass(frozen=True, slots=True)
class Operation:
    number: str
    contract: str
    unit: str
    subaccount: str
    fields: tuple[FieldComparison, ...]
    document_number: str
    office: str

    @property
    def differences(self) -> int:
        return sum(not row.matches for row in self.fields)


@dataclass(frozen=True, slots=True)
class InputCredit:
    line: int
    raw: bytes = field(repr=False)
    office: bytes
    values: tuple[Value, ...]


@dataclass(slots=True)
class Comparison:
    operations: list[Operation] = field(default_factory=list)
    unmatched: int = 0
    ambiguous: int = 0
    incomplete_536: int = 0
    invalid_631: int = 0
    inconsistent_rows: dict[int, bytes] = field(default_factory=dict, repr=False)


def _records(source: BinaryIO, limit: int) -> Iterator[bytes]:
    for chunk in iter(lambda: source.readline(limit + 2), b''):
        if chunk.endswith(b'\n'):
            chunk = chunk[:-1].removesuffix(b'\r')
        elif len(chunk) == limit + 2:
            while tail := source.readline(65536):
                if tail.endswith(b'\n'):
                    break
        yield chunk if len(chunk) <= limit else b''


def _identifier(value: bytes, length: int) -> bool:
    return len(value) == length and value.isalnum()


def _input_value(field: Field, raw: bytes) -> Value:
    if field.kind == 'date':
        compact = raw.replace(b'-', b'').replace(b'/', b'')
        return compact if len(compact) == 8 and compact.isdigit() else None
    if field.kind == 'days' and len(raw) != 5:
        return None
    return int(raw) if len(raw) <= 17 and raw.isdigit() else None


def _output_value(field: Field, raw: bytes) -> Value:
    sign, digits = raw[:1], raw[1:]
    if sign not in (b'+', b'-'):
        return None
    if field.kind == 'date':
        return digits[-8:] if digits.isdigit() else None
    if field.kind == 'amount':
        whole, sep, fraction = digits.partition(b'.')
        if not (sep and whole.isdigit() and len(fraction) == 2 and fraction.isdigit()):
            return None
        digits = whole + fraction
    if not digits.isdigit():
        return None
    return int(sign + digits)


def _child_values(fields: list[bytes]) -> tuple[Value, ...]:
    values: list[Value] = []
    for column, rule in CHILD_FIELDS.items():
        if rule.input_position is not None:
            values.append(_input_value(rule, fields[rule.input_position - 1]))
            continue
        parts = fields[36:39] if column == b'14' else fields[49:51]
        if all(part.isdigit() and len(part) <= 17 for part in parts):
            values.append(sum(map(int, parts)))
        else:
            values.append(None)
    return tuple(values)


def split_631(record: bytes) -> list[bytes]:
    fields = record.split(b';')
    if len(fields) == 65 and not fields[-1].strip():
        fields.pop()
    return fields


def _index_631(
    source: BinaryIO, result: Comparison
) -> dict[CreditKey, list[InputCredit]]:
    credits: dict[CreditKey, list[InputCredit]] = defaultdict(list)
    for line, record in enumerate(_records(source, 8192)):
        fields = split_631(record)
        if fields[3:4] == [b'1']:
            continue
        if len(fields) != 64 or fields[3] != b'2':
            result.invalid_631 += 1
            continue
        office, account = fields[1:3]
        unit = fields[18]
        document_type, document_number = fields[11:13]
        if (
            unit not in (b'1', b'2')
            or not _identifier(office, 8)
            or not _identifier(account, 10)
            or not _identifier(document_type, 1)
            or not _identifier(document_number, 12)
        ):
            result.invalid_631 += 1
            continue
        document, contract = (
            document_type + document_number,
            office[-6:] + b'00' + account,
        )
        values = _child_values(fields)
        if any(value is None for value in values):
            result.invalid_631 += 1
        credits[document, contract, unit].append(
            InputCredit(line, record, office, values)
        )
    return credits


def read_536_sections(
    source: BinaryIO,
) -> Iterator[tuple[bytes, bytes, dict[bytes, Value]]]:
    document = b''
    sections: dict[bytes, dict[bytes, Value]] = {}
    for record in _records(source, max(RECORD_LENGTHS.values())):
        record_type = record[8:9]
        if record_type == b'4':
            for group, fields in sections.items():
                yield document, group, fields
            sections.clear()
            document = record[9:22]
        elif record_type == b'5':
            group, column = record[14:19], record[12:14]
            fields = sections.setdefault(group, {})
            if column == b'01':
                fields[column] = (
                    record[20:38]
                    if column not in fields and len(record) == CONTRACT_RECORD_LENGTH
                    else None
                )
            elif (rule := OUTPUT_FIELDS.get(column)) is not None:
                fields[column] = (
                    _output_value(rule, record[19:])
                    if column not in fields and len(record) == RECORD_LENGTHS[b'5']
                    else None
                )
    for group, fields in sections.items():
        yield document, group, fields


def compare_operations(source_631: BinaryIO, source_536: BinaryIO) -> Comparison:
    result = Comparison()
    credits_631 = _index_631(source_631, result)
    credits_536: dict[CreditKey, list[tuple[bytes, dict[bytes, Value]]]] = defaultdict(
        list
    )
    for document, group, fields in read_536_sections(source_536):
        contract = fields.get(b'01')
        if (
            not isinstance(contract, bytes)
            or not _identifier(document, 13)
            or group[:2] not in (b'01', b'02')
            or len(group) != 5
            or not group[2:].isdigit()
            or not _identifier(contract, 18)
        ):
            result.incomplete_536 += 1
            continue
        credits_536[document, contract, group[1:2]].append((group, fields))

    for (document, contract, unit), entries in credits_536.items():
        candidates = credits_631.get((document, contract, unit), [])
        if len(entries) > 1 or len(candidates) > 1:
            result.ambiguous += len(entries)
            continue
        group, fields = entries[0]
        if not any(fields.get(column) is not None for column in CHILD_FIELDS):
            result.incomplete_536 += 1
            continue
        if not candidates:
            result.unmatched += 1
            continue

        candidate = candidates[0]

        rows = []
        for index, (column, rule) in enumerate(CHILD_FIELDS.items()):
            if rule.restructured_only and unit != b'2':
                continue
            value_536 = fields.get(column)
            value_631 = candidate.values[index]
            if value_536 is not None and value_631 is not None:
                rows.append(FieldComparison(rule, value_536, value_631))
        if rows:
            if any(not row.matches for row in rows):
                result.inconsistent_rows[candidate.line] = candidate.raw
            result.operations.append(
                Operation(
                    contract[-10:].decode(),
                    contract.decode(),
                    group[:2].decode(),
                    group[2:].decode(),
                    tuple(rows),
                    document_number=document[1:].decode(),
                    office=candidate.office.decode(),
                )
            )
    return result
