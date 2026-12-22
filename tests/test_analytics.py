import pandas as pd
from src.analytics import pct_return, percentile_score

def test_pct_return():
    s = pd.Series([100, 110, 121])
    result = pct_return(s, 1)
    assert round(result.iloc[-1], 2) == 10.00

def test_percentile_score():
    s = pd.Series([10, 20, 30])
    score = percentile_score(s)
    assert score.iloc[0] < score.iloc[1] < score.iloc[2]

def test_reverse_percentile_score():
    s = pd.Series([1, 2, 3])
    score = percentile_score(s, reverse=True)
    assert score.iloc[0] > score.iloc[2]
