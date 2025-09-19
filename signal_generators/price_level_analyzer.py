# price_level_analyzer.py

from dataclasses import dataclass
from typing import List, Dict
import numpy as np

from api_managers.ccxt_candle_builder import Candle

@dataclass
class PriceLevels:
    support_levels: List[float]
    resistance_levels: List[float]
    ema_20: float
    ema_50: float
    ema_200: float
    sma_20: float
    sma_50: float
    sma_200: float
    fibonacci_levels: Dict[str, float]
    level_strength: Dict[float, float]

class PriceLevelAnalyzer:
    def __init__(self):
        self.min_touches = 2
        self.level_threshold = 0.005
        
    def _calculate_ema(self, prices: List[float], period: int) -> float:
        if len(prices) < period:
            return 0.0
        alpha = 2 / (period + 1)
        ema = np.mean(prices[-period:])
        for p in prices[-period + 1:]:
            ema = alpha * p + (1 - alpha) * ema
        return ema
    
    def _calculate_sma(self, prices: List[float], period: int) -> float:
        if len(prices) < period:
            return 0.0
        return np.mean(prices[-period:])
    
    def _find_support_resistance(self, candles: List[Candle]) -> tuple[List[float], List[float]]:
        """Find support and resistance levels based on price touches"""
        highs = [c.high for c in candles]
        lows = [c.low for c in candles]
        
        potential_levels = set()
        for i in range(1, len(candles) - 1):
            if lows[i] < lows[i-1] and lows[i] < lows[i+1]:
                potential_levels.add(lows[i])
            if highs[i] > highs[i-1] and highs[i] > highs[i+1]:
                potential_levels.add(highs[i])
        
        levels = sorted(list(potential_levels))
        clustered_levels = []
        current_cluster = []
        for lvl in levels:
            if not current_cluster or abs(lvl - current_cluster[-1]) / lvl < self.level_threshold:
                current_cluster.append(lvl)
            else:
                clustered_levels.append(np.mean(current_cluster))
                current_cluster = [lvl]
        if current_cluster:
            clustered_levels.append(np.mean(current_cluster))
        
        support = []
        resistance = []
        for lvl in clustered_levels:
            touches_low = sum(1 for l in lows if abs(l - lvl) / lvl < self.level_threshold)
            touches_high = sum(1 for h in highs if abs(h - lvl) / lvl < self.level_threshold)
            if touches_low + touches_high >= self.min_touches:
                if touches_low > touches_high:
                    support.append(lvl)
                else:
                    resistance.append(lvl)
        
        return sorted(support), sorted(resistance)
    
    def _calculate_fibonacci_levels(self, candles: List[Candle]) -> Dict[str, float]:
        if len(candles) < 2:
            return {}
        high = max(c.high for c in candles)
        low = min(c.low for c in candles)
        diff = high - low
        return {
            'fib_0.0': low,
            'fib_23.6': low + 0.236 * diff,
            'fib_38.2': low + 0.382 * diff,
            'fib_50.0': low + 0.5 * diff,
            'fib_61.8': low + 0.618 * diff,
            'fib_78.6': low + 0.786 * diff,
            'fib_100.0': high
        }
    
    def _calculate_level_strength(self, candles: List[Candle], levels: List[float]) -> Dict[float, float]:
        highs = np.array([c.high for c in candles])
        lows = np.array([c.low for c in candles])
        volumes = np.array([c.volume for c in candles])
        avg_volume = np.mean(volumes)
        
        strength = {}
        for lvl in levels:
            touches = 0
            volume_at_touches = 0
            for i in range(len(candles)):
                if abs(highs[i] - lvl) / lvl < self.level_threshold or abs(lows[i] - lvl) / lvl < self.level_threshold:
                    touches += 1
                    volume_at_touches += volumes[i]
            if touches > 0:
                strength[lvl] = min(1.0, (touches / self.min_touches) * (volume_at_touches / touches / avg_volume))
        return strength
    
    def analyze(self, candles: List[Candle], timeframe: str) -> PriceLevels:
        closes = [c.close for c in candles]
        support_levels, resistance_levels = self._find_support_resistance(candles)
        ema_20 = self._calculate_ema(closes, 20) if len(closes) >= 20 else 0.0
        ema_50 = self._calculate_ema(closes, 50) if len(closes) >= 50 else 0.0
        ema_200 = self._calculate_ema(closes, 200) if len(closes) >= 200 else 0.0
        sma_20 = self._calculate_sma(closes, 20) if len(closes) >= 20 else 0.0
        sma_50 = self._calculate_sma(closes, 50) if len(closes) >= 50 else 0.0
        sma_200 = self._calculate_sma(closes, 200) if len(closes) >= 200 else 0.0
        fibonacci_levels = self._calculate_fibonacci_levels(candles)
        level_strength = self._calculate_level_strength(candles, support_levels + resistance_levels)
        
        return PriceLevels(
            support_levels=support_levels,
            resistance_levels=resistance_levels,
            ema_20=ema_20,
            ema_50=ema_50,
            ema_200=ema_200,
            sma_20=sma_20,
            sma_50=sma_50,
            sma_200=sma_200,
            fibonacci_levels=fibonacci_levels,
            level_strength=level_strength
        )
    
    def get_signal_score(self, levels: PriceLevels, current_price: float) -> float:
        score = 0.0
        
        ma_scores = []
        if levels.ema_20 > 0:
            ma_scores.append(1 if current_price > levels.ema_20 else -1)
        if levels.ema_50 > 0:
            ma_scores.append(1 if current_price > levels.ema_50 else -1)
        if levels.ema_200 > 0:
            ma_scores.append(1 if current_price > levels.ema_200 else -1)
        if ma_scores:
            score += sum(ma_scores) / len(ma_scores) * 0.3
        
        if levels.ema_20 > levels.ema_50 > levels.ema_200 > 0:
            score += 0.2
        elif levels.ema_20 < levels.ema_50 < levels.ema_200 > 0:
            score -= 0.2
            
        for support in levels.support_levels:
            distance_pct = (current_price - support) / current_price
            if 0 < distance_pct < 0.01:
                strength = levels.level_strength.get(support, 0.5)
                score += 0.3 * strength
                
        for resistance in levels.resistance_levels:
            distance_pct = (resistance - current_price) / current_price
            if 0 < distance_pct < 0.01:
                strength = levels.level_strength.get(resistance, 0.5)
                score -= 0.3 * strength
                
        return max(-1.0, min(1.0, score))