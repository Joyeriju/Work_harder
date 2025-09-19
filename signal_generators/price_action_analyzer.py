# price_action_analyzer.py - FIXED DIVISION BY ZERO

from dataclasses import dataclass
from typing import List, Dict, Optional
import numpy as np

from api_managers.ccxt_candle_builder import Candle

@dataclass
class PriceAction:
    single_candle_patterns: List[str]
    multi_candle_patterns: List[str]
    pattern_strength: Dict[str, float]
    volume_confirmation: bool
    momentum_shift: Optional[str]

class PriceActionAnalyzer:
    def __init__(self):
        self.pattern_lookback = 5
        self.volume_threshold = 1.2
        
    def _identify_single_candle_patterns(self, candle: Candle) -> List[str]:
        """Identify single candle patterns - FIXED DIVISION BY ZERO"""
        patterns = []
        open_price = candle.open
        close = candle.close
        high = candle.high
        low = candle.low
        
        body = abs(close - open_price)
        upper_shadow = high - max(open_price, close)
        lower_shadow = min(open_price, close) - low
        total_range = high - low
        
        # FIXED: Handle zero range candles
        if total_range == 0 or body == 0:
            patterns.append('doji')
            return patterns
        
        if body / total_range < 0.05:
            patterns.append('doji')
        
        if lower_shadow / total_range > 0.6 and body / total_range < 0.3 and upper_shadow / body < 0.3:
            patterns.append('hammer' if close > open_price else 'hanging_man')
        
        if upper_shadow / total_range > 0.6 and body / total_range < 0.3 and lower_shadow / body < 0.3:
            patterns.append('shooting_star' if close < open_price else 'inverted_hammer')
        
        return patterns
    
    def _identify_multi_candle_patterns(self, candles: List[Candle]) -> List[str]:
        """Identify multi-candle patterns"""
        patterns = []
        if len(candles) < 2:
            return patterns
        
        # Engulfing
        if len(candles) >= 2:
            c1 = candles[-2]
            c2 = candles[-1]
            if c2.close > c2.open and c1.close < c1.open and c2.close > c1.open and c2.open < c1.close:
                patterns.append('bullish_engulfing')
            elif c2.close < c2.open and c1.close > c1.open and c2.close < c1.open and c2.open > c1.close:
                patterns.append('bearish_engulfing')
        
        # Three soldiers/crows
        if len(candles) >= 3:
            c1, c2, c3 = candles[-3:]
            if all(c.close > c.open for c in [c1, c2, c3]) and c1.close > c1.open * 1.01 and c2.close > c2.open * 1.01 and c3.close > c3.open * 1.01:
                patterns.append('three_white_soldiers')
            elif all(c.close < c.open for c in [c1, c2, c3]) and c1.close < c1.open * 0.99 and c2.close < c2.open * 0.99 and c3.close < c3.open * 0.99:
                patterns.append('three_black_crows')
        
        return patterns
    
    def _calculate_pattern_strength(self, patterns: List[str], candles: List[Candle]) -> Dict[str, float]:
        """Calculate strength based on size and volume"""
        strength = {}
        avg_volume = np.mean([c.volume for c in candles[-10:]]) if len(candles) >= 10 else 1
        for pattern in patterns:
            last_candle = candles[-1]
            range_pct = (last_candle.high - last_candle.low) / last_candle.open if last_candle.open > 0 else 0
            volume_factor = last_candle.volume / avg_volume if avg_volume > 0 else 1
            strength[pattern] = min(1.0, range_pct * 5 * volume_factor)
        return strength
    
    def _check_volume_confirmation(self, candles: List[Candle]) -> bool:
        if len(candles) < 2:
            return False
        avg_volume = np.mean([c.volume for c in candles[:-1]])
        if avg_volume == 0:
            return False
        return candles[-1].volume > avg_volume * self.volume_threshold
    
    def _detect_momentum_shift(self, candles: List[Candle]) -> Optional[str]:
        if len(candles) < 5:
            return None
        recent_closes = [c.close for c in candles[-5:]]
        if all(recent_closes[i] < recent_closes[i+1] for i in range(4)):
            return 'bullish_momentum'
        elif all(recent_closes[i] > recent_closes[i+1] for i in range(4)):
            return 'bearish_momentum'
        return None
    
    def analyze(self, candles: List[Candle], timeframe: str) -> PriceAction:
        if len(candles) < self.pattern_lookback:
            return PriceAction([], [], {}, False, None)
        
        try:
            single_patterns = self._identify_single_candle_patterns(candles[-1])
            multi_patterns = self._identify_multi_candle_patterns(candles[-self.pattern_lookback:])
            all_patterns = single_patterns + multi_patterns
            pattern_strength = self._calculate_pattern_strength(all_patterns, candles)
            volume_confirmation = self._check_volume_confirmation(candles[-self.pattern_lookback:])
            momentum_shift = self._detect_momentum_shift(candles[-self.pattern_lookback:])
            
            return PriceAction(
                single_candle_patterns=single_patterns,
                multi_candle_patterns=multi_patterns,
                pattern_strength=pattern_strength,
                volume_confirmation=volume_confirmation,
                momentum_shift=momentum_shift
            )
        except Exception as e:
            logging.error(f"Price action analysis error: {e}")
            return PriceAction([], [], {}, False, None)
    
    def get_signal_score(self, action: PriceAction) -> float:
        score = 0.0
        
        bullish_patterns = ['hammer', 'bullish_engulfing', 'three_white_soldiers', 'inverted_hammer']
        bearish_patterns = ['shooting_star', 'bearish_engulfing', 'three_black_crows', 'hanging_man']
        
        for pattern in action.single_candle_patterns + action.multi_candle_patterns:
            strength = action.pattern_strength.get(pattern, 0.5)
            if pattern in bullish_patterns:
                score += 0.3 * strength
            elif pattern in bearish_patterns:
                score -= 0.3 * strength
                
        if action.volume_confirmation:
            score *= 1.2
            
        if action.momentum_shift == 'bullish_momentum':
            score += 0.2
        elif action.momentum_shift == 'bearish_momentum':
            score -= 0.2
            
        return max(-1.0, min(1.0, score))