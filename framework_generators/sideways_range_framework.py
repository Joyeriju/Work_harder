# framework_generators/sideways_range_framework.py - FIXED

from typing import List
from framework_generators.framework_signal import FrameworkSignal
from signal_generators.market_structure_analyzer import MarketStructure
from signal_generators.price_level_analyzer import PriceLevels
from signal_generators.price_action_analyzer import PriceAction
from signal_generators.indicator_analyzer import IndicatorData

class SidewaysRangeFramework:
    def evaluate_signal(self, market_structure: MarketStructure, price_levels: PriceLevels, 
                        price_action: PriceAction, indicators: IndicatorData, 
                        current_price: float) -> FrameworkSignal:
        conditions = []
        score = 0.0
        
        if market_structure.main_trend != 'sideways':
            return FrameworkSignal(
                framework_type='sideways_range',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='range',
                entry_conditions=['not_sideways'],
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        # Find range bounds
        supports = price_levels.support_levels
        resistances = price_levels.resistance_levels
        if not supports or not resistances:
            return FrameworkSignal(
                framework_type='sideways_range',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='range',
                entry_conditions=['no_range_bounds'],
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        lower_bound = max(supports)
        upper_bound = min(resistances)
        
        # Avoid division by zero
        if upper_bound <= lower_bound:
            return FrameworkSignal(
                framework_type='sideways_range',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='range',
                entry_conditions=['invalid_range'],
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        position_in_range = (current_price - lower_bound) / (upper_bound - lower_bound)
        
        # Initialize default values
        signal_type = 'WAIT'
        confidence = 0.0
        stop_loss = 0.0
        target_levels = []
        rr_ratio = 0.0
        is_buy = False
        
        if position_in_range < 0.2:  # Near support - potential buy
            conditions.append('near_support')
            score += 0.3
            is_buy = True
        elif position_in_range > 0.8:  # Near resistance - potential sell
            conditions.append('near_resistance')
            score += 0.3
            is_buy = False
        else:
            conditions.append('mid_range')
            return FrameworkSignal(
                framework_type='sideways_range',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='range',
                entry_conditions=conditions,
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        # Check price action
        if is_buy:
            bullish_pa = set(price_action.single_candle_patterns + price_action.multi_candle_patterns) & set(['hammer', 'bullish_engulfing'])
            if bullish_pa:
                conditions.append('bullish_pa')
                score += 0.2
        else:
            bearish_pa = set(price_action.single_candle_patterns + price_action.multi_candle_patterns) & set(['shooting_star', 'bearish_engulfing'])
            if bearish_pa:
                conditions.append('bearish_pa')
                score += 0.2
        
        # Indicators
        if indicators.bb_squeeze:
            conditions.append('bb_squeeze')
            score += 0.1
        
        if (is_buy and indicators.rsi_signal == 'oversold') or (not is_buy and indicators.rsi_signal == 'overbought'):
            conditions.append('favorable_rsi')
            score += 0.2
        
        if score >= 0.5:
            signal_type = 'BUY' if is_buy else 'SELL'
            confidence = min(1.0, score)
            
            if is_buy:
                stop_loss = lower_bound * 0.99
                target_levels = [upper_bound * 0.99]
            else:
                stop_loss = upper_bound * 1.01
                target_levels = [lower_bound * 1.01]
            
            risk = abs(current_price - stop_loss)
            reward = abs(target_levels[0] - current_price)
            rr_ratio = reward / risk if risk > 0 else 0.0
        
        return FrameworkSignal(
            framework_type='sideways_range',
            signal_type=signal_type,
            confidence=confidence,
            entry_type='range',
            entry_conditions=conditions,
            stop_loss=stop_loss,
            target_levels=target_levels,
            risk_reward_ratio=rr_ratio
        )