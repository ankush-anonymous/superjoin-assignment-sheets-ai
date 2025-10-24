# src/parser/gsheet_parser.py
import gspread
from google.oauth2.service_account import Credentials
import pandas as pd
from typing import List, Dict, Any
import re
from semantic.semantic_enricher import SemanticEnricher  # import your enricher

class GSheetParser:
    def __init__(self, service_account_file: str, sheet_url: str, header_rows: int = 1, enrich: bool = True):
        """
        Initialize Google Sheets parser
        :param header_rows: number of rows to treat as headers for multi-row header paths
        :param enrich: whether to enrich metadata with semantic concepts and formula text
        """
        self.service_account_file = service_account_file
        self.sheet_url = sheet_url
        self.header_rows = header_rows
        self.enrich = enrich
        self.client = None
        self.spreadsheet = None
        self.sheets_data = {}  # sheet_name -> DataFrame of values
        self.sheets_formulas = {}  # sheet_name -> DataFrame of formulas

    def connect(self):
        SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
        creds = Credentials.from_service_account_file(self.service_account_file, scopes=SCOPES)
        self.client = gspread.authorize(creds)
        self.spreadsheet = self.client.open_by_url(self.sheet_url)
        return self.spreadsheet

    def parse_all_sheets(self):
        """Parse all sheets into dataframes for values and formulas"""
        for ws in self.spreadsheet.worksheets():
            values = ws.get_all_values()
            formulas = ws.get_all_values()  # placeholder
            try:
                formulas = ws.get_formulas()
            except Exception:
                pass  # fallback

            df_values = pd.DataFrame(values)
            df_formulas = pd.DataFrame(formulas)

            self.sheets_data[ws.title] = df_values
            self.sheets_formulas[ws.title] = df_formulas

        return self.sheets_data

    def infer_data_type(self, value: str):
        """Detect if a cell value is number, percentage, currency, date, or text"""
        if value is None or value == "":
            return "empty"
        value = str(value).strip()
        if re.match(r"^\d+(\.\d+)?$", value):
            return "number"
        elif "%" in value:
            return "percentage"
        elif re.match(r"^\$?\d+(,\d{3})*(\.\d+)?$", value):
            return "currency"
        try:
            pd.to_datetime(value)
            return "date"
        except Exception:
            pass
        return "text"

    def extract_metadata(self) -> List[Dict[str, Any]]:
        """Extract cell-level metadata including headers, formulas, dependencies, and semantic enrichment"""
        all_metadata = []

        for sheet_name, df_values in self.sheets_data.items():
            df_formulas = self.sheets_formulas.get(sheet_name, pd.DataFrame())
            n_rows, n_cols = df_values.shape

            for r in range(n_rows):
                for c in range(n_cols):
                    value = df_values.iat[r, c]
                    formula = None
                    if not df_formulas.empty:
                        formula = df_formulas.iat[r, c] if df_formulas.iat[r, c] != "" else None

                    # Multi-row header path
                    header_path = [df_values.iat[hr, c] for hr in range(min(self.header_rows, n_rows))]

                    # Track formula dependencies
                    dependencies = []
                    if formula:
                        deps = re.findall(r"\$?[A-Z]+\$?\d+", formula)
                        dependencies = deps

                    semantic_region = "header" if r < self.header_rows else "table_body"

                    cell_meta = {
                        "sheet": sheet_name,
                        "cell": f"{chr(65+c)}{r+1}",
                        "row_idx": r,
                        "col_idx": c,
                        "value": value,
                        "formula": formula,
                        "header_path": header_path,
                        "data_type": self.infer_data_type(value),
                        "dependencies": dependencies,
                        "semantic_region": semantic_region
                    }
                    all_metadata.append(cell_meta)

        # Optional semantic enrichment
        if self.enrich and all_metadata:
            print("Enriching metadata with semantic concepts and formula text...")
            enricher = SemanticEnricher(all_metadata)
            all_metadata = enricher.enrich()

        return all_metadata
