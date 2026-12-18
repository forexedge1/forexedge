#!/usr/bin/env python3
"""
ForexEdge - Motor de Estratégias de Day Trade para Forex
=======================================================
Várias estratégias + Ranking das melhores no momento.
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from typing import List, Dict, Optional
import warnings
warnings.filterwarnings("ignore")

# ==================== CONFIG ====================
PAIRS = [
    "EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X",
    "USDCAD=X", "USDCHF=X", "NZDUSD=X", "EURGBP=X",
    "EURJPY=X", "GBPJPY=X"
]

PAIR_NAMES = {
    "EURUSD=X": "EUR/USD", "GBPUSD=X": "GBP/USD", "USDJPY=X": "USD/JPY",
    "AUDUSD=X": "AUD/USD", "USDCAD=X": "USD/CAD", "USDCHF=X": "USD/CHF",
    "NZDUSD=X": "NZD/USD", "EURGBP=X": "EUR/GBP", "EURJPY=X": "EUR/JPY",
    "GBPJPY=X": "GBP/JPY"
}

INTERVAL = "15m"
PERIOD = "10d"
MIN_SCORE = 3.5


# ==================== INDICADORES ====================
def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    
    df["ema9"]  = df["Close"].ewm(span=9, adjust=False).mean()
    df["ema21"] = df["Close"].ewm(span=21, adjust=False).mean()
    df["ema50"] = df["Close"].ewm(span=50, adjust=False).mean()
    
    delta = df["Close"].diff()
    gain = delta.where(delta > 0,
