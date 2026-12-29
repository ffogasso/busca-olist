"""Importação dos pedidos e exportação de valores para conferência."""

import csv
import io
import re
import unicodedata
from datetime import datetime
from zipfile import ZipFile

from openpyxl import load_workbook, Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import column_index_from_string, get_column_letter

from .api import Aviso, normalize


def simple(text):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", normalize(text)).encode("ascii", "ignore").decode()))


def read(path):
    """Lê valores da primeira aba de uma exportação simples."""
    if path.stat().st_size > 25_000_000:
        raise Aviso("Use um relatório mensal de até 25 MB.")
    ext = path.suffix.lower()
    if ext == ".xlsx":
        with ZipFile(path) as z:
            if sum(i.file_size for i in z.infolist()) > 90_000_000:
                raise Aviso("Arquivo muito grande. Exporte somente o mês a consultar.")
        book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            sheet = book.worksheets[0]
            if (sheet.max_column or 0) > 250 or (sheet.max_row or 0) > 50000:
                raise Aviso("Exporte a tabela mensal em CSV. O intervalo do Excel é muito grande.")
            result = list(sheet.iter_rows(values_only=True))
        finally:
            book.close()
    elif ext == ".xls":
        import xlrd
        book = xlrd.open_workbook(str(path), on_demand=True)
        try:
            sheet = book.sheet_by_index(0)
            result = [sheet.row_values(i) for i in range(sheet.nrows)]
        finally:
            book.release_resources()
    elif ext == ".csv":
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
        try:
            dialect = csv.Sniffer().sniff(text[:5000], delimiters=";,\t")
        except csv.Error:
            dialect = "excel"
            if ";" in text:
                return list(csv.reader(io.StringIO(text), delimiter=";"))
        result = list(csv.reader(io.StringIO(text), dialect=dialect))
    else:
        raise Aviso("Selecione um arquivo XLSX, XLS ou CSV.")
    return result


def parse(rows, col="", line=""):
    """Identifica o cabeçalho e indexa nomes sem descartar compras repetidas."""
    aliases = ("nome do cliente", "nome cliente", "cliente", "nome", "nome razao social", "razao social", "cliente nome", "nome do contato", "nome completo")
    if col or line:
        if not re.fullmatch("[A-Za-z]{1,2}", col) or not line.isdigit() or not 1 <= int(line) <= len(rows):
            raise Aviso("Indique a letra da coluna de nomes e o número da linha do cabeçalho.")
        pos, idx = int(line) - 1, column_index_from_string(col.upper()) - 1
    else:
        pos = None
        for i, row in enumerate(rows[:40]):
            labels = [simple(x) for x in row]
            options = [j for j, v in enumerate(labels) if v in aliases]
            if len(options) == 1 and len([x for x in labels if x]) >= 2:
                pos, idx = i, options[0]
                break
        if pos is None:
            raise Aviso("Indique a coluna com os nomes e a linha dos títulos em Ajustes do relatório.")
    header = list(rows[pos])
    while header and header[-1] in ("", None):
        header.pop()
    if not header or idx >= len(header) or len(header) > 100:
        raise Aviso("Confira o cabeçalho do relatório. Use no máximo 100 colunas.")
    result = []
    names = {}
    for source in rows[pos + 1:]:
        if not any(x is not None and x != "" for x in source):
            continue
        if any(x is not None and x != "" for x in source[len(header):]):
            raise Aviso("Existem dados após o último título. Confira a linha do cabeçalho.")
        row = list(source) + [None] * max(0, len(header) - len(source))
        name = " ".join(str(row[idx] or "").split())
        key = normalize(name)
        if (not name or simple(name) in aliases or re.fullmatch(r"(sub ?total|totais|total)( geral| de .*)?", simple(name))
                or len(name) > 140 or not any(c.isalpha() for c in name)):
            key = ""
        if key:
            names.setdefault(key, name)
        result.append((row[:len(header)], key))
    if not names:
        raise Aviso("Nenhum cliente identificado. Confira a coluna e a primeira aba.")
    return header, idx, result, names


def process(parsed, lookup, report, stop):
    """Consulta uma vez por nome distinto e recupera a ordem original."""
    header, idx, rows, names = parsed
    answers = {}
    for i, (key, name) in enumerate(names.items(), 1):
        if stop.is_set():
            raise Aviso("Consulta cancelada.")
        report(f"Processando nome {i} de {len(names)}…")
        answers[key] = lookup(name)
    return [row + list(answers.get(key, ("", "Sem nome ou resumo"))) for row, key in rows]


def write(path, header, result):
    book = Workbook()
    sheet = book.active
    sheet.title = "Pedidos"
    sheet.freeze_panes = "A2"
    sheet.sheet_view.showGridLines = False
    labels = header + ["Telefone sugerido", "Conferência"]
    widths = [len(str(v or "")) for v in labels]
    for i, row in enumerate([labels] + result, 1):
        for j, val in enumerate(row, 1):
            if val is None:
                continue
            cell = sheet.cell(i, j, val)
            if isinstance(val, str):
                cell.data_type = "s"
            if i == 1:
                cell.fill = PatternFill("solid", fgColor="173753" if j <= len(header) else "106E66")
                cell.font = Font(bold=True, color="FFFFFF")
                cell.alignment = Alignment(vertical="center", horizontal="center")
            elif j == len(labels) and not row[-2]:
                cell.fill = PatternFill("solid", fgColor="FFE6C3")
            elif i % 2 == 0:
                cell.fill = PatternFill("solid", fgColor="F0F6FA")
            if i > 1 and j == len(labels) - 1:
                cell.number_format = "@"
            if i > 1 and j <= len(header) and isinstance(val, (float, int)) and any(w in simple(header[j - 1]).split() for w in ["valor", "frete", "total", "preco"]):
                cell.number_format = '"R$" #,##0.00'
            widths[j - 1] = max(widths[j - 1], len(str(val)))
    for i, w in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(i)].width = max(16, min(62, w + 6))
    sheet.row_dimensions[1].height = 25
    sheet.auto_filter.ref = sheet.dimensions
    output = path.parent / (path.stem + "_telefones_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".xlsx")
    data = io.BytesIO()
    book.save(data)
    with output.open("xb") as f:
        f.write(data.getvalue())
    return output
