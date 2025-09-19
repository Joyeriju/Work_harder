# downtrend_pullback_framework.py

from typing import List
from framework_generators.framework_signal import FrameworkSignal
from signal_generators.market_structure_analyzer import MarketStructure
from signal_generators.price_level_analyzer import PriceLevels
from signal_generators.price_action_analyzer import PriceAction
from signal_generators.indicator_analyzer import IndicatorData

class DowntrendPullbackFramework:
    def evaluate_signal(self, market_structure: MarketStructure, price_levels: PriceLevels, 
                        price_action: PriceAction, indicators: IndicatorData, 
                        current_price: float) -> FrameworkSignal:
        conditions = []
        score = 0.0
        
        if market_structure.main_trend != 'downtrend' or market_structure.trend_strength < 0.3:
            return FrameworkSignal(
                framework_type='downtrend_pullback',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='pullback',
                entry_conditions=['insufficient_downtrend'],
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        # Find nearest resistance
        resistances = [lvl for lvl in price_levels.resistance_levels if lvl > current_price]
        if not resistances:
            conditions.append('no_resistance')
            return FrameworkSignal(
                framework_type='downtrend_pullback',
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
        
        if distance_to_res < 0.02:  # Within 2% of resistance
            conditions.append('near_resistance')
            score += 0.3
            
            # Check bearish price action
            bearish_pa = set(price_action.single_candle_patterns + price_action.multi_candle_patterns) & set(['shooting_star', 'bearish_engulfing', 'three_black_crows', 'hanging_man'])
            if bearish_pa:
                conditions.append(f'bearish_pa: {list(bearish_pa)}')
                score += 0.2
                
            # Check overbought indicators
            if indicators.rsi_signal == 'overbought' or indicators.stoch_signal == 'overbought':
                conditions.append('overbought_indicators')
                score += 0.2
                
            # Volume confirmation
            if price_action.volume_confirmation:
                conditions.append('volume_confirmation')
                score += 0.1
                
            # MA resistance
            if price_levels.ema_20 > 0 and current_price < price_levels.ema_20 * 1.01:
                conditions.append('near_ema20')
                score += 0.1
        
        if score >= 0.5:
            signal_type = 'SELL'
            confidence = min(1.0, score)
            
            stop_loss = nearest_resistance * 1.01  # 1% above resistance
            risk = stop_loss - current_price
            
            # Targets: next support or fib levels
            supports = [lvl for lvl in price_levels.support_levels if lvl < current_price]
            target1 = max(supports) if supports else current_price * 0.98
            target2 = price_levels.fibonacci_levels.get('fib_38.2', current_price * 0.97)
            target_levels = [target1, target2]
            
            rr_ratio = (current_price - target1) / risk if risk > 0 else 0.0
        
        return FrameworkSignal(
            framework_type='downtrend_pullback',
            signal_type=signal_type,
            confidence=confidence,
            entry_type='pullback',
            entry_conditions=conditions,
            stop_loss=stop_loss,
            target_levels=target_levels,
            risk_reward_ratio=rr_ratio
        )