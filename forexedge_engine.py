#!/usr/bin/env python3
"""
ForexEdge - Motor de Estratégias de Day Trade para Forex
"""

import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from typing import List, Dict, Optional
import warnings
warnings.filterwarnings("ignore")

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


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["ema9"] = df["Close"].ewm(span=9, adjust=False).mean()
    df["ema21"] = df["Close"].ewm(span=21, adjust=False).mean()
    df["ema50"] = df["Close"].ewm(span=50, adjust=False).mean()
    
    delta = df["Close"].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
    rs = gain / loss
    df["rsi"] = 100 - (100 / (1 + rs))
    
    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()
    df["macd"] = ema12 - ema26
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df["macd"] - df["macd_signal"]
    
    df["bb_mid"] = df["Close"].rolling(20).mean()
    df["bb_std"] = df["Close"].rolling(20).std()
    df["bb_upper"] = df["bb_mid"] + 2 * df["bb_std"]
    df["bb_lower"] = df["bb_mid"] - 2 * df["bb_std"]
    df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / df["bb_mid"] * 100
    
    high_low = df["High"] - df["Low"]
    high_close = np.abs(df["High"] - df["Close"].shift())
    low_close = np.abs(df["Low"] - df["Close"].shift())
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df["atr"] = tr.rolling(14).mean()
    df["atr_pct"] = (df["atr"] / df["Close"]) * 100
    
    low14 = df["Low"].rolling(14).min()
    high14 = df["High"].rolling(14).max()
    df["stoch_k"] = 100 * (df["Close"] - low14) / (high14 - low14)
    df["stoch_d"] = df["stoch_k"].rolling(3).mean()
    
    return df


def get_swing_levels(df: pd.DataFrame, lookback: int = 20):
    recent = df.tail(lookback)
    return recent["Low"].min(), recent["High"].max()


def strategy_ema_rsi(df: pd.DataFrame) -> Optional[Dict]:
    if len(df) < 50:
        return None
    last, prev = df.iloc[-1], df.iloc[-2]
    score = 0
    reasons = []
    direction = None
    
    if last["ema9"] > last["ema21"] > last["ema50"]:
        score += 2
        reasons.append("Tendência de alta (EMA 9>21>50)")
        direction = "LONG"
    elif last["ema9"] < last["ema21"] < last["ema50"]:
        score += 2
        reasons.append("Tendência de baixa (EMA 9<21<50)")
        direction = "SHORT"
    
    if direction is None:
        return None
    
    if direction == "LONG" and 35 <= last["rsi"] <= 55:
        score += 1.5
        reasons.append(f"RSI saudável para compra ({last['rsi']:.1f})")
    elif direction == "SHORT" and 45 <= last["rsi"] <= 65:
        score += 1.5
        reasons.append(f"RSI saudável para venda ({last['rsi']:.1f})")
    elif direction == "LONG" and last["rsi"] < 30:
        score += 1
        reasons.append(f"RSI oversold ({last['rsi']:.1f})")
    elif direction == "SHORT" and last["rsi"] > 70:
        score += 1
        reasons.append(f"RSI overbought ({last['rsi']:.1f})")
    
    if direction == "LONG" and prev["ema9"] <= prev["ema21"] and last["ema9"] > last["ema21"]:
        score += 1.5
        reasons.append("Cruzamento de alta recente")
    elif direction == "SHORT" and prev["ema9"] >= prev["ema21"] and last["ema9"] < last["ema21"]:
        score += 1.5
        reasons.append("Cruzamento de baixa recente")
    
    if score < MIN_SCORE:
        return None
    
    atr = last["atr"]
    price = last["Close"]
    
    if direction == "LONG":
        sl = price - atr * 1.2
        tp = price + atr * 2.0
    else:
        sl = price + atr * 1.2
        tp = price - atr * 2.0
    
    return {
        "strategy": "EMA + RSI",
        "direction": direction,
        "score": round(score, 1),
        "price": round(price, 5),
        "sl": round(sl, 5),
        "tp": round(tp, 5),
        "reasons": reasons,
        "rsi": round(last["rsi"], 1),
        "atr": round(atr, 5)
    }


def strategy_macd_sr(df: pd.DataFrame) -> Optional[Dict]:
    if len(df) < 50:
        return None
    last, prev = df.iloc[-1], df.iloc[-2]
    support, resistance = get_swing_levels(df)
    atr = last["atr"]
    price = last["Close"]
    
    score = 0
    reasons = []
    direction = None
    
    dist_sup = (price - support) / atr if atr > 0 else 99
    dist_res = (resistance - price) / atr if atr > 0 else 99
    
    macd_bull = last["macd_hist"] > 0 and last["macd_hist"] > prev["macd_hist"]
    macd_bear = last["macd_hist"] < 0 and last["macd_hist"] < prev["macd_hist"]
    
    if macd_bull and dist_sup < 1.2:
        direction = "LONG"
        score += 2.5
        reasons.append("MACD positivo + perto do suporte")
    elif macd_bear and dist_res < 1.2:
        direction = "SHORT"
        score += 2.5
        reasons.append("MACD negativo + perto da resistência")
    
    if direction is None:
        return None
    
    if direction == "LONG" and last["macd"] > last["macd_signal"]:
        score += 1
        reasons.append("MACD acima da linha de sinal")
    elif direction == "SHORT" and last["macd"] < last["macd_signal"]:
        score += 1
        reasons.append("MACD abaixo da linha de sinal")
    
    if 0.04 < last["atr_pct"] < 0.6:
        score += 0.5
        reasons.append("Volatilidade adequada")
    
    if score < MIN_SCORE:
        return None
    
    if direction == "LONG":
        sl = support - atr * 0.3
        tp = price + atr * 2.2
    else:
        sl = resistance + atr * 0.3
        tp = price - atr * 2.2
    
    return {
        "strategy": "MACD + S/R",
        "direction": direction,
        "score": round(score, 1),
        "price": round(price, 5),
        "sl": round(sl, 5),
        "tp": round(tp, 5),
        "reasons": reasons,
        "rsi": round(last["rsi"], 1),
        "atr": round(atr, 5)
    }


def strategy_bollinger(df: pd.DataFrame) -> Optional[Dict]:
    if len(df) < 30:
        return None
    last = df.iloc[-1]
    price = last["Close"]
    atr = last["atr"]
    
    score = 0
    reasons = []
    direction = None
    
    if price <= last["bb_lower"] and last["rsi"] < 35:
        direction = "LONG"
        score += 2.5
        reasons.append("Preço na banda inferior + RSI baixo")
    elif price >= last["bb_upper"] and last["rsi"] > 65:
        direction = "SHORT"
        score += 2.5
        reasons.append("Preço na banda superior + RSI alto")
    
    if last["bb_width"] < df["bb_width"].tail(50).quantile(0.25):
        if price > last["bb_mid"] and last["ema9"] > last["ema21"]:
            if direction is None:
                direction = "LONG"
            score += 1.5
            reasons.append("Squeeze + breakout de alta")
        elif price < last["bb_mid"] and last["ema9"] < last["ema21"]:
            if direction is None:
                direction = "SHORT"
            score += 1.5
            reasons.append("Squeeze + breakout de baixa")
    
    if direction is None or score < MIN_SCORE:
        return None
    
    if direction == "LONG":
        sl = price - atr * 1.3
        tp = price + atr * 2.0
    else:
        sl = price + atr * 1.3
        tp = price - atr * 2.0
    
    return {
        "strategy": "Bollinger",
        "direction": direction,
        "score": round(score, 1),
        "price": round(price, 5),
        "sl": round(sl, 5),
        "tp": round(tp, 5),
        "reasons": reasons,
        "rsi": round(last["rsi"], 1),
        "atr": round(atr, 5)
    }


def strategy_stoch_momentum(df: pd.DataFrame) -> Optional[Dict]:
    if len(df) < 30:
        return None
    last, prev = df.iloc[-1], df.iloc[-2]
    price = last["Close"]
    atr = last["atr"]
    
    score = 0
    reasons = []
    direction = None
    
    if prev["stoch_k"] < prev["stoch_d"] and last["stoch_k"] > last["stoch_d"] and last["stoch_k"] < 30:
        direction = "LONG"
        score += 2
        reasons.append("Stochastic cruzando para cima em oversold")
    elif prev["stoch_k"] > prev["stoch_d"] and last["stoch_k"] < last["stoch_d"] and last["stoch_k"] > 70:
        direction = "SHORT"
        score += 2
        reasons.append("Stochastic cruzando para baixo em overbought")
    
    if direction is None:
        return None
    
    if direction == "LONG" and last["ema9"] > last["ema21"]:
        score += 1.5
        reasons.append("Tendência de alta confirmada")
    elif direction == "SHORT" and last["ema9"] < last["ema21"]:
        score += 1.5
        reasons.append("Tendência de baixa confirmada")
    
    if last["macd_hist"] > 0 and direction == "LONG":
        score += 1
        reasons.append("MACD alinhado")
    elif last["macd_hist"] < 0 and direction == "SHORT":
        score += 1
        reasons.append("MACD alinhado")
    
    if score < MIN_SCORE:
        return None
    
    if direction == "LONG":
        sl = price - atr * 1.2
        tp = price + atr * 2.1
    else:
        sl = price + atr * 1.2
        tp = price - atr * 2.1
    
    return {
        "strategy": "Stochastic + Momentum",
        "direction": direction,
        "score": round(score, 1),
        "price": round(price, 5),
        "sl": round(sl, 5),
        "tp": round(tp, 5),
        "reasons": reasons,
        "rsi": round(last["rsi"], 1),
        "atr": round(atr, 5)
    }


def analyze_pair(symbol: str) -> List[Dict]:
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=PERIOD, interval=INTERVAL, auto_adjust=True)
        
        if df.empty or len(df) < 60:
            return []
        
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
