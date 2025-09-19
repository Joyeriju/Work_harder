# consolidation_breakout_framework.py
import logging
from typing import List
from framework_generators.framework_signal import FrameworkSignal
from signal_generators.market_structure_analyzer import MarketStructure
from signal_generators.price_level_analyzer import PriceLevels
from signal_generators.price_action_analyzer import PriceAction
from signal_generators.indicator_analyzer import IndicatorData

class ConsolidationBreakoutFramework:
    def evaluate_signal(self, market_structure: MarketStructure, price_levels: PriceLevels, 
                        price_action: PriceAction, indicators: IndicatorData, 
                        current_price: float) -> FrameworkSignal:
        conditions = []
        score = 0.0
        
        if market_structure.sideways_type != 'consolidation':
            return FrameworkSignal(
                framework_type='consolidation_breakout',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='breakout',
                entry_conditions=['not_consolidation'],
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        # Detect breakout direction
        is_up = False
        if market_structure.break_type == 'sideways_break_up':
            is_up = True
            conditions.append('break_up')
            score += 0.3
        elif market_structure.break_type == 'sideways_break_down':
            is_up = False
            conditions.append('break_down')
            score += 0.3
        else:
            conditions.append('no_break')
            return FrameworkSignal(
                framework_type='consolidation_breakout',
                signal_type='WAIT',
                confidence=0.0,
                entry_type='breakout',
                entry_conditions=conditions,
                stop_loss=0.0,
                target_levels=[],
                risk_reward_ratio=0.0
            )
        
        # Confirm with volume
        if price_action.volume_confirmation:
            conditions.append('volume_confirmation')
            score += 0.2
        
        # Indicators
        if indicators.bb_squeeze:
            conditions.append('bb_squeeze')
            score += 0.2
        
        if (is_up and indicators.macd_signal_type == 'bullish_cross') or (not is_up and indicators.macd_signal_type == 'bearish_cross'):
            conditions.append('macd_cross')
            score += 0.2
        
        # Initialize default values
        signal_type = 'WAIT'
        confidence = 0.0
        stop_loss = 0.0
        target_levels = []
        rr_ratio = 0.0
        
        if score >= 0.6:
            signal_type = 'BUY' if is_up else 'SELL'
            confidence = min(1.0, score)
            
            # Find consolidation range
            high = max(price_levels.resistance_levels) if price_levels.resistance_levels else current_price * 1.01
            low = min(price_levels.support_levels) if price_levels.support_levels else current_price * 0.99
            logging.info(f"Consolidation range: high={high}, low={low}, current_price={current_price}")
            
            if is_up:
                stop_loss = low
                target1 = current_price + (high - low)  # Measured move
                target2 = target1 * 1.02
            else:
                stop_loss = high
                target1 = current_price - (high - low)
                target2 = target1 * 0.98
            
            target_levels = [target1, target2]
            risk = abs(current_price - stop_loss)
            reward = abs(target1 - current_price)
            logging.info(f"Risk={risk}, Reward={reward}")
            
            # Check for zero risk or tight range
            if high == low or risk == 0 or current_price == stop_loss:
                conditions.append('invalid_range_or_risk')
                logging.info(f"Invalid range or risk: high={high}, low={low}, current_price={current_price}, stop_loss={stop_loss}")
                return FrameworkSignal(
                    framework_type='consolidation_breakout',
                    signal_type='WAIT',
                    confidence=0.0,
                    entry_type='breakout',
                    entry_conditions=conditions,
                    stop_loss=0.0,
                    target_levels=[],
                    risk_reward_ratio=0.0
                )
            
            rr_ratio = reward / risk if risk > 0 else 0.0
        
        return FrameworkSignal(
            framework_type='consolidation_breakout',
            signal_type=signal_type,
            confidence=confidence,
            entry_type='breakout',
            entry_conditions=conditions,
            stop_loss=stop_loss,
            target_levels=target_levels,
            risk_reward_ratio=rr_ratio
        )