# market_structure_analyzer.py

from dataclasses import dataclass
from typing import List, Optional, Tuple
import numpy as np

from api_managers.ccxt_candle_builder import Candle  # Assuming this is imported from the main script or shared

@dataclass
class MarketStructure:
    main_trend: str  # 'uptrend', 'downtrend', 'sideways', 'undefined'
    trend_strength: float  # 0.0 to 1.0
    break_type: Optional[str]  # 'uptrend_break', 'downtrend_break', 'sideways_break_up', 'sideways_break_down'
    sideways_type: Optional[str]  # 'consolidation', 'accumulation', 'distribution'
    key_levels: List[float]  # Important price levels
    trend_duration: int  # Candles in current trend

class MarketStructureAnalyzer:
    def __init__(self):
        self.swing_high_lookback = 10
        self.swing_low_lookback = 10
        self.trend_confirmation_periods = 5
        
    def _find_swing_highs(self, candles: List[Candle]) -> List[Tuple[int, float]]:
        """Find swing highs"""
        swing_highs = []
        highs = np.array([c.high for c in candles])
        for i in range(self.swing_high_lookback, len(highs) - self.swing_high_lookback):
            if highs[i] == max(highs[i - self.swing_high_lookback:i + self.swing_high_lookback + 1]):
                swing_highs.append((i, highs[i]))
        return swing_highs
    
    def _find_swing_lows(self, candles: List[Candle]) -> List[Tuple[int, float]]:
        """Find swing lows"""
        swing_lows = []
        lows = np.array([c.low for c in candles])
        for i in range(self.swing_low_lookback, len(lows) - self.swing_low_lookback):
            if lows[i] == min(lows[i - self.swing_low_lookback:i + self.swing_low_lookback + 1]):
                swing_lows.append((i, lows[i]))
        return swing_lows
    
    def _identify_main_trend(self, swing_highs: List[Tuple[int, float]], swing_lows: List[Tuple[int, float]]) -> str:
        """Identify main trend from swings"""
        if not swing_highs or not swing_lows:
            return 'undefined'
        
        recent_highs = [h[1] for h in swing_highs[-self.trend_confirmation_periods:]]
        recent_lows = [l[1] for l in swing_lows[-self.trend_confirmation_periods:]]
        
        if all(recent_highs[i] < recent_highs[i+1] for i in range(len(recent_highs)-1)) and \
           all(recent_lows[i] < recent_lows[i+1] for i in range(len(recent_lows)-1)):
            return 'uptrend'
        elif all(recent_highs[i] > recent_highs[i+1] for i in range(len(recent_highs)-1)) and \
             all(recent_lows[i] > recent_lows[i+1] for i in range(len(recent_lows)-1)):
            return 'downtrend'
        else:
            return 'sideways'
    
    def _calculate_trend_strength(self, candles: List[Candle], main_trend: str) -> float:
        """Calculate trend strength using ADX-like logic"""
        if len(candles) < 14:
            return 0.0
        
        highs = np.array([c.high for c in candles])
        lows = np.array([c.low for c in candles])
        closes = np.array([c.close for c in candles])
        
        tr = np.maximum(highs[1:] - lows[1:], np.maximum(np.abs(highs[1:] - closes[:-1]), np.abs(lows[1:] - closes[:-1])))
        atr = np.mean(tr[-14:])
        
        if main_trend in ['uptrend', 'downtrend']:
            return min(1.0, atr / np.mean(closes[-14:]) * 100 / 2)  # Normalize to 0-1
        return 0.0
    
    def _detect_trend_breaks(self, candles: List[Candle], swing_highs: List[Tuple[int, float]], swing_lows: List[Tuple[int, float]]) -> Optional[str]:
        """Detect trend breaks"""
        if len(candles) < 2:
            return None
        
        current_close = candles[-1].close
        prev_close = candles[-2].close
        
        if swing_highs:
            last_high = swing_highs[-1][1]
            if current_close > last_high and prev_close <= last_high:
                return 'sideways_break_up' if self._identify_main_trend(swing_highs, swing_lows) == 'sideways' else 'downtrend_break'
        
        if swing_lows:
            last_low = swing_lows[-1][1]
            if current_close < last_low and prev_close >= last_low:
                return 'sideways_break_down' if self._identify_main_trend(swing_highs, swing_lows) == 'sideways' else 'uptrend_break'
        
        return None
    
    def _analyze_sideways_patterns(self, candles: List[Candle], swing_highs: List[Tuple[int, float]], swing_lows: List[Tuple[int, float]]) -> Optional[str]:
        """Analyze sideways patterns"""
        if self._identify_main_trend(swing_highs, swing_lows) != 'sideways':
            return None
        
        highs = [h[1] for h in swing_highs[-5:]]
        lows = [l[1] for l in swing_lows[-5:]]
        
        if highs and lows:
            range_width = (max(highs) - min(lows)) / np.mean([c.close for c in candles[-10:]])
            if range_width < 0.02:  # Tight range
                return 'consolidation'
            elif np.mean(highs[-3:]) > np.mean(highs[:3]):
                return 'accumulation'
            elif np.mean(highs[-3:]) < np.mean(highs[:3]):
                return 'distribution'
        
        return 'consolidation'
    
    def _identify_key_levels(self, swing_highs: List[Tuple[int, float]], swing_lows: List[Tuple[int, float]]) -> List[float]:
        """Identify key price levels"""
        levels = [h[1] for h in swing_highs] + [l[1] for l in swing_lows]
        unique_levels = sorted(set(levels))
        return unique_levels
    
    def _calculate_trend_duration(self, candles: List[Candle], main_trend: str) -> int:
        """Calculate duration of current trend"""
        if main_trend == 'undefined':
            return 0
        
        trend_start = len(candles) - 1
        for i in range(len(candles)-2, -1, -1):
            if self._simple_trend_direction(candles[i:i+self.trend_confirmation_periods]) != main_trend:
                break
            trend_start = i
        return len(candles) - trend_start
    
    def _simple_trend_direction(self, candles_slice: List[Candle]) -> str:
        closes = [c.close for c in candles_slice]
        if closes[0] < closes[-1]:
            return 'uptrend'
        elif closes[0] > closes[-1]:
            return 'downtrend'
        return 'sideways'
    
    def analyze(self, candles: List[Candle], timeframe: str) -> MarketStructure:
        if len(candles) < 50:
            print(f"Insufficient candles ({len(candles)}) for market structure analysis in {timeframe}")
            return MarketStructure(
                main_trend='undefined',
                trend_strength=0.0,
                break_type=None,
                sideways_type=None,
                key_levels=[],
                trend_duration=0
            )
            
        swing_highs = self._find_swing_highs(candles)
        swing_lows = self._find_swing_lows(candles)
        main_trend = self._identify_main_trend(swing_highs, swing_lows)
        trend_strength = self._calculate_trend_strength(candles, main_trend)
        break_type = self._detect_trend_breaks(candles, swing_highs, swing_lows)
        sideways_type = self._analyze_sideways_patterns(candles, swing_highs, swing_lows)
        key_levels = self._identify_key_levels(swing_highs, swing_lows)
        trend_duration = self._calculate_trend_duration(candles, main_trend)
        
        return MarketStructure(
            main_trend=main_trend,
            trend_strength=trend_strength,
            break_type=break_type,
            sideways_type=sideways_type,
            key_levels=key_levels,
            trend_duration=trend_duration
        )
    
    def get_signal_score(self, structure: MarketStructure, current_price: float) -> float:
        score = 0.0
        
        if structure.main_trend == 'uptrend':
            score += 0.3 * structure.trend_strength
        elif structure.main_trend == 'downtrend':
            score -= 0.3 * structure.trend_strength
            
        if structure.break_type == 'sideways_break_up':
            score += 0.4
        elif structure.break_type == 'sideways_break_down':
            score -= 0.4
        elif structure.break_type == 'uptrend_break':
            score -= 0.5
        elif structure.break_type == 'downtrend_break':
            score += 0.5
            
        if structure.key_levels:
            nearest_support = max([lvl for lvl in structure.key_levels if lvl < current_price], default=0)
            nearest_resistance = min([lvl for lvl in structure.key_levels if lvl > current_price], default=float('inf'))
            
            if nearest_support and (current_price - nearest_support) / current_price < 0.02:
                score += 0.2
            if nearest_resistance != float('inf') and (nearest_resistance - current_price) / current_price < 0.02:
                score -= 0.2
                
        return max(-1.0, min(1.0, score))