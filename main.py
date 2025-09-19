#!/usr/bin/env python3
# main.py - Trading Bot Main Application (FIXED - NO EMOJIS)

import asyncio
import time
import os
import sys
import logging
from datetime import datetime
from typing import Dict, Optional
import signal as signal_module

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from api_managers.ccxt_candle_builder import TickerCandleBuilder
from managers.signal_manager import SignalManager, TradingSignal

# SIMPLE LOGGING - NO EMOJIS
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('trading_bot.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class SignalScheduler:
    """Manages signal update scheduling for different timeframes"""
    
    def __init__(self, signal_manager: SignalManager):
        self.signal_manager = signal_manager
        self.schedules = {
            '1d': {'interval': 14400, 'last_update': 0},  # 4 hours
            '4h': {'interval': 3600, 'last_update': 0},   # 1 hour  
            '1h': {'interval': 1800, 'last_update': 0},   # 30 minutes
            '30m': {'interval': 300, 'last_update': 0},   # 5 minutes
            '5m': {'interval': 60, 'last_update': 0},     # 1 minute
            '1m': {'interval': 30, 'last_update': 0}      # 30 seconds
        }
        self.running = True
        
    async def run_signal_updates(self):
        """Run signal updates according to schedule"""
        current_time = time.time()
        
        for timeframe, schedule in self.schedules.items():
            if current_time - schedule['last_update'] >= schedule['interval']:
                try:
                    await self.signal_manager.update_signals(timeframe)
                    schedule['last_update'] = current_time
                    logger.info(f"Updated {timeframe} signals")
                except Exception as e:
                    logger.error(f"Failed to update {timeframe} signals: {e}")
    
    def stop(self):
        """Stop the scheduler"""
        self.running = False

class SimpleTradingBotDisplay:
    def __init__(self):
        self.last_display_time = 0
        self.display_interval = 30  # 30 seconds
        
    def display_signals(self, symbol: str, signals: Dict[str, TradingSignal]):
        """Simplified signal display"""
        current_time = time.time()
        
        if current_time - self.last_display_time < self.display_interval:
            return
            
        try:
            print("\n" + "=" * 60)
            print(f"TRADING SIGNALS - {symbol}")
            print(f"Time: {datetime.now().strftime('%H:%M:%S')}")
            print("=" * 60)
            
            for timeframe in ['1d', '4h', '1h', '30m', '5m', '1m']:
                signal = signals.get(timeframe)
                if signal:
                    status = {'BUY': '[BUY]', 'SELL': '[SELL]', 'WAIT': '[WAIT]'}.get(signal.signal_type, '[???]')
                    print(f"{timeframe:3} | {status} | Confidence: {signal.confidence:.2f}")
                else:
                    print(f"{timeframe:3} | Loading...")
            
            print("=" * 60)
            self.last_display_time = current_time
            
        except Exception as e:
            logger.error(f"Display error: {e}")

class TradingBotApp:
    """Main trading bot application"""
    
    def __init__(self):
        self.candle_builder = None
        self.signal_manager = None
        self.scheduler = None
        self.display = SimpleTradingBotDisplay()
        self.running = False
        self.target_symbol = 'BTC/USDT'
        
    async def initialize(self):
        """Initialize all components"""
        logger.info("Initializing Trading Bot...")
        
        try:
            # Initialize candle builder
            self.candle_builder = TickerCandleBuilder('binance')
            
            # Initialize top trading pairs
            await self.candle_builder.initialize_top_pairs()
            
            # Fetch initial OHLCV data
            await self.candle_builder.fetch_initial_ohlcv()
            
            # Initialize signal manager
            self.signal_manager = SignalManager(self.candle_builder)
            
            # Initialize scheduler
            self.scheduler = SignalScheduler(self.signal_manager)
            
            logger.info("Initialization complete!")
            
            # Ensure target symbol is tracked
            if self.target_symbol not in self.candle_builder.symbols:
                self.candle_builder.symbols.append(self.target_symbol)
            
            return True
            
        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            return False
    
    async def run_candle_updates(self):
        """Continuous candle data updates"""
        while self.running:
            try:
                start_time = time.time()
                await self.candle_builder.fetch_and_update()
                
                # Rate limiting - 15 second intervals
                elapsed = time.time() - start_time
                sleep_time = max(0, 15.0 - elapsed)
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
                    
            except Exception as e:
                logger.error(f"Candle update error: {e}")
                await asyncio.sleep(15)
    
    async def run_signal_updates(self):
        """Continuous signal updates"""
        while self.running:
            try:
                await self.scheduler.run_signal_updates()
                await asyncio.sleep(10)  # Check every 10 seconds
                
            except Exception as e:
                logger.error(f"Signal update error: {e}")
                await asyncio.sleep(10)
    
    async def run_display_updates(self):
        """Continuous display updates"""
        while self.running:
            try:
                # Get signals for target symbol
                signals = self.signal_manager.get_all_signals(self.target_symbol)
                
                # Display signals
                self.display.display_signals(self.target_symbol, signals)
                
                await asyncio.sleep(15)  # Update display every 15 seconds
                
            except Exception as e:
                logger.error(f"Display error: {e}")
                await asyncio.sleep(15)
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum, frame):
            logger.info(f"\nReceived signal {signum}, shutting down...")
            self.running = False
            if self.scheduler:
                self.scheduler.stop()
                
        signal_module.signal(signal_module.SIGINT, signal_handler)
        signal_module.signal(signal_module.SIGTERM, signal_handler)
    
    async def run(self):
        """Main application loop"""
        self.setup_signal_handlers()
        
        try:
            # Initialize components
            if not await self.initialize():
                return
            
            self.running = True
            logger.info("Starting Trading Bot...")
            
            # Run all components concurrently
            await asyncio.gather(
                self.run_candle_updates(),
                self.run_signal_updates(), 
                self.run_display_updates(),
                return_exceptions=True
            )
            
        except KeyboardInterrupt:
            logger.info("\nKeyboard interrupt received")
        except Exception as e:
            logger.error(f"Application error: {e}")
        finally:
            await self.shutdown()
    
    async def shutdown(self):
        """Graceful shutdown"""
        logger.info("Shutting down Trading Bot...")
        self.running = False
        
        if self.scheduler:
            self.scheduler.stop()
        
        logger.info("Trading Bot stopped!")

async def main():
    """Main entry point"""
    print("Trading Bot Starting...")
    app = TradingBotApp()
    await app.run()

if __name__ == "__main__":
    # Set event loop policy for Windows compatibility
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("\nGoodbye!")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)