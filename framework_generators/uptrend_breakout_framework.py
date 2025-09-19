# uptrend_breakout_framework.py

from typing import List
from framework_generators.framework_signal import FrameworkSignal
from signal_generators.market_structure_analyzer import MarketStructure
from signal_generators.price_level_analyzer import PriceLevels
from signal_generators.price_action_analyzer import PriceAction
from signal_generators.indicator_analyzer import IndicatorData

class UptrendBreakoutFramework:
    def evaluate_signal(self, market_structure: MarketStructure, price_levels: PriceLevels, 
                        price_action: PriceAction, indicators: IndicatorData, 
                        current_price: float) -> FrameworkSignal:
        conditions = []
        score = 0.0
        
        if market_structure.main_trend != 'uptrend' or market_structure.trend_strength < 0.3:
            return FrameworkSignal(
                framework_type='uptrend_breakout',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='breakout',
                entry_conditions=['insufficient_uptrend'],
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        # Find nearest resistance
        resistances = [lvl for lvl in price_levels.resistance_levels if lvl > current_price]
        if not resistances:
            conditions.append('no_resistance')
            return FrameworkSignal(
                framework_type='downtrend_breakdown',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='breakdown',
                entry_conditions=conditions,
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        nearest_resistance = min(resistances)
        distance_to_res = (nearest_resistance - current_price) / current_price
                
        # Initialize default values
        signal_type = 'WAIT'
        confidence = 0.0
        stop_loss = 0.0
        target_levels = []
        rr_ratio = 0.0
        
        if distance_to_res < 0.005:  # Very close or breaking
            conditions.append('near_resistance')
            score += 0.3
            
            # Check breakout price action
            if market_structure.break_type in ['sideways_break_up', 'downtrend_break']:
                conditions.append(f'break_type: {market_structure.break_type}')
                score += 0.3
                
            # Bullish patterns
            bullish_pa = set(price_action.single_candle_patterns + price_action.multi_candle_patterns) & set(['bullish_engulfing', 'three_white_soldiers'])
            if bullish_pa:
                conditions.append(f'bullish_pa: {list(bullish_pa)}')
                score += 0.2
                
            # Momentum indicators
            if indicators.macd_signal_type == 'bullish_cross' or indicators.macd_histogram > 0:
                conditions.append('bullish_macd')
                score += 0.2
                
            if price_action.volume_confirmation:
                conditions.append('volume_confirmation')
                score += 0.1
        
        if score >= 0.6:
            signal_type = 'BUY'
            confidence = min(1.0, score)
            
            stop_loss = price_levels.ema_20 if price_levels.ema_20 > 0 else current_price * 0.98
            risk = current_price - stop_loss
            
            # Targets above breakout
            target1 = nearest_resistance * 1.02
            target2 = price_levels.fibonacci_levels.get('fib_100.0', current_price * 1.05)
            target_levels = [target1, target2]
            
            rr_ratio = (target1 - current_price) / risk if risk > 0 else 0.0
    
        return FrameworkSignal(
            framework_type='uptrend_breakout',
            signal_type=signal_type,
            confidence=confidence,
            entry_type='breakout',
            entry_conditions=conditions,
            stop_loss=stop_loss,
            target_levels=target_levels,
            risk_reward_ratio=rr_ratio
        )