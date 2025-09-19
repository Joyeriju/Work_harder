# downtrend_breakdown_framework.py  # Added as per comment in md

from typing import List
from framework_generators.framework_signal import FrameworkSignal
from signal_generators.market_structure_analyzer import MarketStructure
from signal_generators.price_level_analyzer import PriceLevels
from signal_generators.price_action_analyzer import PriceAction
from signal_generators.indicator_analyzer import IndicatorData

class DowntrendBreakdownFramework:
    def evaluate_signal(self, market_structure: MarketStructure, price_levels: PriceLevels, 
                        price_action: PriceAction, indicators: IndicatorData, 
                        current_price: float) -> FrameworkSignal:
        conditions = []
        score = 0.0
        
        if market_structure.main_trend != 'downtrend' or market_structure.trend_strength < 0.3:
            return FrameworkSignal(
                framework_type='downtrend_breakdown',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='breakdown',
                entry_conditions=['insufficient_downtrend'],
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        # Find nearest support
        supports = [lvl for lvl in price_levels.support_levels if lvl < current_price]
        if not supports:
            conditions.append('no_support')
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
        
        nearest_support = max(supports)
        distance_to_sup = (current_price - nearest_support) / current_price
        
        # Initialize default values
        signal_type = 'WAIT'
        confidence = 0.0
        stop_loss = 0.0
        target_levels = []
        rr_ratio = 0.0
        
        if distance_to_sup < 0.005:  # Very close or breaking down
            conditions.append('near_support')
            score += 0.3
            
            # Check breakdown price action
            if market_structure.break_type in ['sideways_break_down', 'uptrend_break']:
                conditions.append(f'break_type: {market_structure.break_type}')
                score += 0.3
                
            # Bearish patterns
            bearish_pa = set(price_action.single_candle_patterns + price_action.multi_candle_patterns) & set(['bearish_engulfing', 'three_black_crows'])
            if bearish_pa:
                conditions.append(f'bearish_pa: {list(bearish_pa)}')
                score += 0.2
                
            # Momentum indicators
            if indicators.macd_signal_type == 'bearish_cross' or indicators.macd_histogram < 0:
                conditions.append('bearish_macd')
                score += 0.2
                
            if price_action.volume_confirmation:
                conditions.append('volume_confirmation')
                score += 0.1
        
        if score >= 0.6:
            signal_type = 'SELL'
            confidence = min(1.0, score)
            
            stop_loss = price_levels.ema_20 if price_levels.ema_20 > 0 else current_price * 1.02
            risk = stop_loss - current_price
            
            # Targets below breakdown
            target1 = nearest_support * 0.98
            target2 = price_levels.fibonacci_levels.get('fib_0.0', current_price * 0.95)
            target_levels = [target1, target2]
            
            rr_ratio = (current_price - target1) / risk if risk > 0 else 0.0
        
        return FrameworkSignal(
            framework_type='downtrend_breakdown',
            signal_type=signal_type,
            confidence=confidence,
            entry_type='breakdown',
            entry_conditions=conditions,
            stop_loss=stop_loss,
            target_levels=target_levels,
            risk_reward_ratio=rr_ratio
        )