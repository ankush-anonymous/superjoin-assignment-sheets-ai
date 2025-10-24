# src/parser/excel_parser.py
from openpyxl import load_workbook
import pandas as pd
from typing import Dict, Any

class ExcelParser:
    def __init__(self, file_path: str, read_values_only: bool = False):
        """
        read_values_only=False preserves formula strings; True returns computed values only.
        """
        self.file_path = file_path
        self.read_values_only = read_values_only
        self.workbook = None
        self.sheets = {}  # sheet_name -> openpyxl.worksheet
        self.dataframes = {}  # sheet_name -> pandas.DataFrame (values)

    def load(self):
        self.workbook = load_workbook(filename=self.file_path, data_only=self.read_values_only)
        for name in self.workbook.sheetnames:
            ws = self.workbook[name]
            self.sheets[name] = ws
            # convert to dataframe (preserve blank cells)
            values = [[cell.value for cell in row] for row in ws.iter_rows()]
            df = pd.DataFrame(values)
            self.dataframes[name] = df
        return self.sheets, self.dataframes

    def iter_cells(self, sheet_name: str):
        """Yield (cell, row_idx_zero_based, col_idx_zero_based)"""
        ws = self.sheets[sheet_name]
        for r_idx, row in enumerate(ws.iter_rows()):
            for c_idx, cell in enumerate(row):
                yield cell, r_idx, c_idx

    def get_sheet_names(self):
        return list(self.sheets.keys())
