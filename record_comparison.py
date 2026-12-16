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
FORMALIZATION_DATE_INDEX = FIELDS.index(OUTPUT_FIELDS[b'18'])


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


@dataclass(slots=True)
class SourceRows:
    parents: dict[tuple[bytes, bytes], list[dict[int, bytes]]] = field(
        default_factory=lambda: defaultdict(list)
    )
    children: dict[CreditKey, dict[int, bytes] | None] = field(default_factory=dict)

    def add(self, document: bytes, contract: bytes, fields: list[bytes]) -> None:
        indicator = fields[18]
        if indicator not in (b'1', b'2'):
            return
        if fields[3] == b'1':
            positions = (2, 3, 5, 18, 23, 26, 27, 29, 30, 31, 32, 33, 41)
            self.parents[document, indicator].append(
                {i: fields[i - 1] for i in positions}
            )
        else:
            key = document, contract, indicator
            positions = (2, 3, 5, 11, 18, 37, 38, 39, 50, 51)
            self.children[key] = (
                None if key in self.children else {i: fields[i - 1] for i in positions}
            )


def _number(raw: bytes) -> int | None:
    return int(raw) if raw.isdigit() and len(raw) <= 17 else None


def _additional_values(rows: SourceRows, key: CreditKey) -> dict[int, Value]:
    child = rows.children.get(key)
    if not child:
        return {}
    values: dict[int, Value] = {23: _number(child[11])}
    for column, positions in ((14, (37, 38, 39)), (15, (50, 51))):
        parts = [_number(child[i]) for i in positions]
        if None not in parts:
            values[column] = sum(parts)

    document, _, indicator = key
    parents = rows.parents.get((document, indicator))
    if not parents:
        return values
    provisions = [_number(parent[i]) for parent in parents for i in (26, 27)]
    if None not in provisions:
        values[13] = sum(provisions)
    days = [_number(parent[29]) for parent in parents]
    if None not in days:
        values[16] = max(days)

    if not child[5].strip():
        return values
    dated = [parent for parent in parents if parent[5] == child[5]]
    if not dated:
        return values
    same_contract = [p for p in dated if (p[2], p[3]) == (child[2], child[3])]
    ratings = [
        _number(p[30])
        for p in same_contract or [p for p in dated if p[18] == child[18]]
    ]
    if (
        ratings
        and None not in ratings
        and (not same_contract or len(set(ratings)) == 1)
    ):
        values[24] = max(ratings)

    balances = [_number(p[23]) for p in dated]
    if None not in balances:
        largest = max(balances)
        leaders = [p for p, balance in zip(dated, balances) if balance == largest]
        for column, position in ((29, 41), (30, 31), (31, 32), (34, 33)):
            options = {_number(p[position]) for p in leaders}
            if len(options) == 1:
                values[column] = options.pop()
    return values


def _index_631(
    source: BinaryIO, result: Comparison, rows: SourceRows
) -> tuple[dict[CreditKey, list[InputCredit]], dict[bytes, set[bytes]]]:
    credits: dict[CreditKey, list[InputCredit]] = defaultdict(list)
    contracts: dict[bytes, set[bytes]] = defaultdict(set)
    for line, record in enumerate(_records(source, 8192)):
        fields = record.removesuffix(b';').split(b';')
        if len(fields) != 64:
            result.invalid_631 += 1
            continue
        office, account, unit = fields[1:4]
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
        rows.add(document, contract, fields)
        values = tuple(
            _input_value(rule, fields[rule.input_position - 1]) for rule in FIELDS
        )
        if any(value is None for value in values):
            result.invalid_631 += 1
        credits[document, contract, unit].append(
            InputCredit(line, record, office, values)
        )
        contracts[document].add(contract)
    return credits, contracts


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
    source_rows = SourceRows()
    credits_631, contracts_631 = _index_631(source_631, result, source_rows)
    credits_536: dict[CreditKey, list[tuple[bytes, dict[bytes, Value]]]] = defaultdict(
        list
    )
    contracts_536: dict[bytes, set[bytes]] = defaultdict(set)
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
            contracts_536[document].add(b'')
            continue
        credits_536[document, contract, group[1:2]].append((group, fields))
        contracts_536[document].add(contract)

    for (document, contract, unit), entries in credits_536.items():
        candidates = credits_631.get((document, contract, unit), [])
        if len(entries) > 1 or len(candidates) > 1:
            result.ambiguous += len(entries)
            continue
        group, fields = entries[0]
        if not any(fields.get(column) is not None for column in OUTPUT_FIELDS):
            result.incomplete_536 += 1
            continue
        if not candidates:
            result.unmatched += 1
            continue

        candidate = candidates[0]

        # The report can carry debtor-level prior balances for multiple operations.
        prior_rows = credits_631.get((document, contract, b'1'), [])
        prior_values = None
        if (
            contracts_536[document] == contracts_631[document] == {contract}
            and len(prior_rows) == 1
        ):
            prior_row = prior_rows[0]
            date = fields.get(b'18')
            if date is not None and date == prior_row.values[FORMALIZATION_DATE_INDEX]:
                prior_values = prior_row.values

        rows = []
        for index, (column, rule) in enumerate(DIRECT_FIELDS.items()):
            if rule.restructured_only and unit != b'2':
                continue
            sources = prior_values if rule.prior else candidate.values
            value_536 = fields.get(column)
            value_631 = None if sources is None else sources[index]
            if value_536 is not None and value_631 is not None:
                rows.append(FieldComparison(rule, value_536, value_631))
        extra = _additional_values(source_rows, (document, contract, unit))
        for rule in ADDITIONAL_FIELDS:
            value_536 = fields.get(f'{rule.output_column:02}'.encode())
            value_631 = extra.get(rule.output_column)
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
