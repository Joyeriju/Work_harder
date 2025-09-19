# indicator_analyzer.py

from dataclasses import dataclass
from typing import List
import numpy as np

from api_managers.ccxt_candle_builder import Candle

@dataclass
class IndicatorData:
    rsi: float
    rsi_signal: str
    macd_line: float
    macd_signal: float
    macd_histogram: float
    macd_signal_type: str
    volume_ratio: float
    volume_signal: str
    bb_position: float
    bb_squeeze: bool
    stoch_k: float
    stoch_d: float
    stoch_signal: str

class IndicatorAnalyzer:
    def __init__(self):
        self.rsi_period = 14
        self.macd_fast = 12
        self.macd_slow = 26
        self.macd_signal = 9
        self.bb_period = 20
        self.bb_std = 2
        self.volume_period = 20
        self.stoch_period = 14
        self.stoch_smooth_k = 3
        self.stoch_smooth_d = 3
        
    def _calculate_rsi(self, closes: List[float], period: int) -> float:
        if len(closes) < period + 1:
            return 50.0
        deltas = np.diff(closes)
        gains = np.mean([d if d > 0 else 0 for d in deltas[-period:]])
        losses = abs(np.mean([d if d < 0 else 0 for d in deltas[-period:]]))
        rs = gains / losses if losses != 0 else 0
        if np.isnan(rs) or np.isinf(rs): rs = 0
        return 100 - (100 / (1 + rs))
    
    def _interpret_rsi(self, rsi: float) -> str:
        if rsi < 30:
            return 'oversold'
        elif rsi > 70:
            return 'overbought'
        return 'neutral'
    
    def _calculate_macd(self, closes: List[float]) -> tuple[float, float, float]:
        if len(closes) < self.macd_slow:
            return 0.0, 0.0, 0.0
        
        ema_fast = self._ema(np.array(closes), self.macd_fast)
        ema_slow = self._ema(np.array(closes), self.macd_slow)
        macd_line = ema_fast[-1] - ema_slow[-1]
        macd_signal = self._ema(np.array([ema_fast[i] - ema_slow[i] for i in range(-self.macd_signal, 0)]), self.macd_signal)[-1]
        macd_hist = macd_line - macd_signal
        return macd_line, macd_signal, macd_hist
    
    def _ema(self, data: np.ndarray, period: int) -> np.ndarray:
        ema = np.zeros_like(data)
        ema[0] = data[0]
        alpha = 2 / (period + 1)
        for i in range(1, len(data)):
            ema[i] = alpha * data[i] + (1 - alpha) * ema[i-1]
        return ema
    
    def _interpret_macd(self, macd_line: float, macd_signal: float, macd_hist: float) -> str:
        if macd_line > macd_signal and macd_hist > 0:
            return 'bullish_cross'
        elif macd_line < macd_signal and macd_hist < 0:
            return 'bearish_cross'
        return 'neutral'
    
    def _calculate_volume_ratio(self, volumes: List[float], period: int) -> float:
        if len(volumes) < period + 1:
            return 1.0
        avg_volume = np.mean(volumes[-period -1 :-1])
        return volumes[-1] / avg_volume if avg_volume > 0 else 1.0
    
    def _interpret_volume(self, ratio: float) -> str:
        if ratio > 1.5:
            return 'high'
        elif ratio < 0.5:
            return 'low'
        return 'normal'
    
    def _calculate_bollinger_bands(self, closes: List[float]) -> tuple[float, bool]:
        if len(closes) < self.bb_period:
            return 0.5, False
        
        sma = np.mean(closes[-self.bb_period:])
        std = np.std(closes[-self.bb_period:])
        upper = sma + self.bb_std * std
        lower = sma - self.bb_std * std
        position = (closes[-1] - lower) / (upper - lower) if upper != lower else 0.5
        squeeze = (upper - lower) / sma < 0.03  # 3% width
        return position, squeeze
    
    def _calculate_stochastic(self, highs: List[float], lows: List[float], closes: List[float]) -> tuple[float, float]:
        if len(closes) < self.stoch_period:
            return 50.0, 50.0
        
        # Main %K for the latest period
        recent_high = np.max(highs[-self.stoch_period:])
        recent_low = np.min(lows[-self.stoch_period:])
        k = 100 * (closes[-1] - recent_low) / (recent_high - recent_low) if recent_high != recent_low else 50.0
        
        # Smoothed %K: average of last smooth_k %Ks, each over its rolling window
        ks = []
        for i in range(self.stoch_smooth_k):
            # For i=0: latest period (-self.stoch_period: None)
            # For i=1: previous (-self.stoch_period-1: -1)
            # etc.
            start = -(self.stoch_period + i)
            end = -i if i > 0 else None
            period_highs = highs[start:end]
            period_lows = lows[start:end]
            if len(period_highs) == 0 or len(period_lows) == 0:
                ks.append(50.0)  # Fallback for empty slices (edge case)
                continue
            period_high = np.max(period_highs)
            period_low = np.min(period_lows)
            close_val = closes[-(i + 1)]
            period_k = 100 * (close_val - period_low) / (period_high - period_low) if period_high != period_low else 50.0
            ks.append(period_k)
        smooth_k = np.mean(ks)
        
        # Smoothed %D: average of last smooth_d smoothed %Ks
        ds = []
        for i in range(self.stoch_smooth_d):
            inner_ks = []
            for j in range(self.stoch_smooth_k):
                start = -(self.stoch_period + i + j)
                end = -(i + j) if (i + j) > 0 else None
                period_highs = highs[start:end]
                period_lows = lows[start:end]
                if len(period_highs) == 0 or len(period_lows) == 0:
                    inner_ks.append(50.0)
                    continue
                period_high = np.max(period_highs)
                period_low = np.min(period_lows)
                close_val = closes[-(i + j + 1)]
                inner_k = 100 * (close_val - period_low) / (period_high - period_low) if period_high != period_low else 50.0
                inner_ks.append(inner_k)
            ds.append(np.mean(inner_ks))
        smooth_d = np.mean(ds)
        
        return smooth_k, smooth_d
    
    def _interpret_stochastic(self, k: float, d: float) -> str:
        if k < 20 and d < 20:
            return 'oversold'
        elif k > 80 and d > 80:
            return 'overbought'
        return 'neutral'
    
    def analyze(self, candles: List[Candle], timeframe: str) -> IndicatorData:
        closes = [c.close for c in candles]
        volumes = [c.volume for c in candles]
        highs = [c.high for c in candles]
        lows = [c.low for c in candles]
        
        rsi = self._calculate_rsi(closes, self.rsi_period)
        rsi_signal = self._interpret_rsi(rsi)
        
        macd_line, macd_signal_line, macd_hist = self._calculate_macd(closes)
        macd_signal_type = self._interpret_macd(macd_line, macd_signal_line, macd_hist)
        
        volume_ratio = self._calculate_volume_ratio(volumes, self.volume_period)
        volume_signal = self._interpret_volume(volume_ratio)
        
        bb_position, bb_squeeze = self._calculate_bollinger_bands(closes)
        
        stoch_k, stoch_d = self._calculate_stochastic(highs, lows, closes)
        stoch_signal = self._interpret_stochastic(stoch_k, stoch_d)
        
        return IndicatorData(
            rsi=rsi,
            rsi_signal=rsi_signal,
            macd_line=macd_line,
            macd_signal=macd_signal_line,
            macd_histogram=macd_hist,
            macd_signal_type=macd_signal_type,
            volume_ratio=volume_ratio,
            volume_signal=volume_signal,
            bb_position=bb_position,
            bb_squeeze=bb_squeeze,
            stoch_k=stoch_k,
            stoch_d=stoch_d,
            stoch_signal=stoch_signal
        )
    
    def get_signal_score(self, indicators: IndicatorData) -> float:
        score = 0.0
        
        if indicators.rsi_signal == 'oversold':
            score += 0.3
        elif indicators.rsi_signal == 'overbought':
            score -= 0.3
            
        if indicators.macd_signal_type == 'bullish_cross':
            score += 0.4
        elif indicators.macd_signal_type == 'bearish_cross':
            score -= 0.4
        elif indicators.macd_histogram > 0:
            score += 0.1
        else:
            score -= 0.1
            
        if indicators.volume_signal == 'high':
            if score > 0:
                score *= 1.1
            elif score < 0:
                score *= 1.1  # Amplify magnitude
            
        if indicators.bb_position < 0.2:
            score += 0.2
        elif indicators.bb_position > 0.8:
            score -= 0.2
            
        if indicators.stoch_signal == 'oversold':
            score += 0.2
        elif indicators.stoch_signal == 'overbought':
            score -= 0.2
            
        return max(-1.0, min(1.0, score))