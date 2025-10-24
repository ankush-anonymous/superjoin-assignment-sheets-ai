"""
Concept definitions, synonyms, formula mappings, and domain enrichment
for multi-domain semantic search and reasoning.
"""

# -----------------------------
# --- Domain Definitions -----
# -----------------------------
DOMAINS = {
    "Finance": ["Revenue", "Cost", "Profit", "GrossMargin", "NetMargin", "Expenses", "ROI", "EBITDA", "Growth", "Budget", "Forecast"],
    "HR": ["EmployeeCount", "AttritionRate", "HiringRate", "Salary", "PromotionRate"],
    "Inventory": ["StockLevel", "ReorderPoint", "Backorder", "LeadTime"],
    "Marketing": ["Impressions", "Clicks", "CTR", "ConversionRate", "CAC", "LTV", "MarketingSpend", "Efficiency", "MarketingROI"],
    "Sales": ["UnitsSold", "SalesRevenue", "Discount", "ReturnRate"]
}

# -----------------------------
# --- Concept Synonyms -----
# -----------------------------
CONCEPT_SYNONYMS = {
    # Finance
    "Revenue": ["Income", "Sales", "Turnover"],
    "Cost": ["Expenditure", "Expense", "COGS", "Spend"],
    "Profit": ["Earnings", "NetIncome", "Gain", "Profitability"],
    "GrossMargin": ["GrossMargin%", "GrossProfitMargin"],
    "NetMargin": ["NetMargin%", "OperatingMargin", "ProfitMargin"],
    "Growth": ["Increase", "Delta", "Change", "YoY", "CAGR"],
    "ROI": ["ReturnOnInvestment", "Efficiency", "Performance"], 
    "EBITDA": ["EarningsBeforeInterestTaxesDepreciationAmortization"],
    "Budget": ["Planned", "Forecasted", "Target"],
    "Forecast": ["Projection", "Estimate"],

    # HR
    "EmployeeCount": ["Staff", "Headcount", "Employees"],
    "AttritionRate": ["TurnoverRate", "Churn"],
    "HiringRate": ["RecruitmentRate"],

    # Inventory
    "StockLevel": ["Inventory", "QuantityAvailable", "Qty"],
    "ReorderPoint": ["ROP"],

    # Marketing
    "CTR": ["ClickThroughRate"],
    "ConversionRate": ["CR", "CVR"],
    "MarketingSpend": ["AdSpend", "PromotionCost", "MarketingCost"],
    "MarketingROI": ["ROI", "Efficiency", "Performance"],
    "Efficiency": ["ROI", "Productivity"],

    # Sales
    "UnitsSold": ["QuantitySold", "QtySold"],
    "SalesRevenue": ["Revenue", "TotalSales"],

    # Lookup & Conditional formulas
    "Lookup": ["vlookup", "index", "match", "xlookup", "search", "lookup formula"],
    "Conditional": ["if", "sumif", "countif", "ifs", "conditional aggregation"],
    "TimeSeries": ["monthly", "quarterly", "yearly", "trend", "historical"],
    "Benchmark": ["comparison", "industry standard", "ratio", "reference"],

    # Profitability group
    "Profitability": ["Profit", "GrossMargin", "NetMargin", "EBITDA"],

    # Budget vs Actual
    "BudgetVsActual": ["Budget", "Actual", "Target", "Planned"]
}

# -----------------------------
# --- Time Periods -----
# -----------------------------
TIME_PERIOD_SYNONYMS = {
    "Q1": ["First Quarter", "Jan-Mar", "Quarter 1"],
    "Q2": ["Second Quarter", "Apr-Jun", "Quarter 2"],
    "Q3": ["Third Quarter", "Jul-Sep", "Quarter 3"],
    "Q4": ["Fourth Quarter", "Oct-Dec", "Quarter 4"]
}
CONCEPT_SYNONYMS.update(TIME_PERIOD_SYNONYMS)

# -----------------------------
# --- Formula Mapping -----
# -----------------------------
FORMULA_MAPPING = {
    "Revenue": "SUM(SALES)",
    "Cost": "SUM(EXPENSES)",
    "Profit": "Revenue - Cost",
    "GrossMargin": "(Revenue - COGS)/Revenue",
    "NetMargin": "Profit / Revenue",
    "Growth": "(Current - Previous)/Previous * 100",
    "ROI": "(Gain - Investment)/Investment",
    "EBITDA": "Revenue - Expenses + Depreciation + Amortization",
    "AttritionRate": "Departures / AverageEmployees * 100",
    "ConversionRate": "Conversions / Visitors * 100",
    "CTR": "Clicks / Impressions * 100",
    "UnitsSold": "SUM(Units)",
    "Efficiency": "Revenue / MarketingSpend",
    "BudgetVariance": "Actual - Budget"
}

# -----------------------------
# --- Utility Functions -----
# -----------------------------
def get_domain(concept):
    """Return the domain a concept belongs to"""
    for domain, concepts in DOMAINS.items():
        if concept in concepts:
            return domain
        if concept in sum([CONCEPT_SYNONYMS.get(c, []) for c in concepts], []):
            return domain
    return "Unknown"

def get_synonyms(concept):
    """Return list of synonyms for a concept"""
    return CONCEPT_SYNONYMS.get(concept, [])

def get_formula(concept):
    """Return formula string if available for a concept"""
    return FORMULA_MAPPING.get(concept)

def expand_concept_group(concept):
    """Return list of concepts if it is a group like Profitability or BudgetVsActual"""
    return CONCEPT_SYNONYMS.get(concept, [concept])
