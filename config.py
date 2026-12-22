SECTORS = [
    "Banking",
    "Development Bank",
    "Finance",
    "Hotels & Tourism",
    "Hydropower",
    "Investment",
    "Life Insurance",
    "Manufacturing & Processing",
    "Microfinance",
    "Mutual Fund",
    "Non-Life Insurance",
    "Others",
    "Trading",
]

# Sector-specific fundamentals. These are suggested fields, not universal
# pass/fail rules. Use sector peers and historical comparisons.
FUNDAMENTAL_FIELDS = {
    "Banking": ["eps", "roe", "npl", "nim", "car", "pb"],
    "Development Bank": ["eps", "roe", "npl", "nim", "car", "pb"],
    "Finance": ["eps", "roe", "npl", "pb", "cost_of_funds"],
    "Hotels & Tourism": ["revenue_growth", "eps", "roe", "debt_equity", "occupancy"],
    "Hydropower": ["eps", "revenue_growth", "roe", "debt_equity", "generation_growth"],
    "Investment": ["nav", "nav_return", "discount_premium", "roe"],
    "Life Insurance": ["premium_growth", "eps", "roe", "solvency"],
    "Manufacturing & Processing": ["revenue_growth", "eps", "roe", "debt_equity", "operating_margin"],
    "Microfinance": ["eps", "roe", "npl", "recovery_rate", "cost_of_funds"],
    "Mutual Fund": ["nav", "nav_return", "discount_premium", "expense_ratio"],
    "Non-Life Insurance": ["premium_growth", "eps", "roe", "claims_ratio", "solvency"],
    "Others": ["revenue_growth", "eps", "roe", "debt_equity"],
    "Trading": ["revenue_growth", "eps", "roe", "inventory_turnover", "operating_margin"],
}

# Higher values are generally better for these generic metrics.
# Lower-is-better metrics are reversed by the scoring engine.
LOWER_IS_BETTER = {
    "npl", "debt_equity", "cost_of_funds", "claims_ratio",
    "discount_premium", "expense_ratio"
}

DB_PATH = "data/nepse_sector_intelligence.db"
