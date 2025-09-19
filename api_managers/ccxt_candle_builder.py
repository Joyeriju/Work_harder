import ccxt
import asyncio
import time
import requests
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from collections import defaultdict

@dataclass
class Candle:
    timestamp: int
    open: float
    high: float
    low: float
    close: float
    volume: float
    is_active: bool = False  # NEW: flag for active/incomplete candles

@dataclass
class MarketCapData:
    symbol: str
    market_cap: float
    price: float

@dataclass
class OHLCVResponse:
    symbol: str
    timeframe: str
    candles: List[Candle]
    total_count: int
    has_active_candle: bool

class TickerCandleBuilder:
    def __init__(self, exchange_id: str = 'binance'):
        self.exchange = getattr(ccxt, exchange_id)({
            'enableRateLimit': True,
            'timeout': 10000,
        })
        
        self.symbols: List[str] = []
        self.market_caps: Dict[str, float] = {}
        self.candles = {
            '1m': defaultdict(list),
            '5m': defaultdict(list),
            '30m': defaultdict(list),
            '1h': defaultdict(list),
            '4h': defaultdict(list),
            '1d': defaultdict(list),
        }
        self.current_1m_candles: Dict[str, Dict[int, Candle]] = {}
        self.last_market_cap_update = 0
        self.market_cap_update_interval = 3600
        self.last_prices: Dict[str, float] = {}
        self.last_seen_volume: Dict[str, float] = {}
        
        # Candle limits for each timeframe
        self.candle_limits = {
            '1m': 500,
            '5m': 400,
            '30m': 350,
            '1h': 250,
            '4h': 200,
            '1d': 200
        }

    async def fetch_market_caps_from_coingecko(self) -> Dict[str, MarketCapData]:
        """Fetch market caps from CoinGecko API"""
        try:
            symbol_to_id = {
                'BTC': 'bitcoin', 'ETH': 'ethereum', 'BNB': 'binancecoin',
                'ADA': 'cardano', 'SOL': 'solana', 'DOGE': 'dogecoin',
                'DOT': 'polkadot', 'MATIC': 'polygon', 'AVAX': 'avalanche',
                'LINK': 'chainlink', 'UNI': 'uniswap', 'LTC': 'litecoin',
                'ATOM': 'cosmos', 'XLM': 'stellar', 'ALGO': 'algorand',
                'XRP': 'ripple', 'TRX': 'tron', 'NEAR': 'near'
            }
            
            ids = ','.join(symbol_to_id.values())
            url = f"https://api.coingecko.com/api/v3/simple/price?ids={ids}&vs_currencies=usd&include_market_cap=true"
            
            response = requests.get(url, timeout=5)
            data = response.json()
            
            market_cap_data = {}
            for symbol, coin_id in symbol_to_id.items():
                if coin_id in data:
                    coin_data = data[coin_id]
                    market_cap_data[f"{symbol}/USDT"] = MarketCapData(
                        symbol=f"{symbol}/USDT",
                        market_cap=coin_data.get('usd_market_cap', 0),
                        price=coin_data.get('usd', 0)
                    )
            
            return market_cap_data
            
        except Exception as e:
            logging.info(f"CoinGecko API failed: {e}")
            return {}

    async def estimate_market_cap_from_exchange(self) -> Dict[str, MarketCapData]:
        """Fallback: use exchange volume data"""
        try:
            all_tickers = self.exchange.fetch_tickers()
            
            usdt_pairs = [
                (symbol, ticker) for symbol, ticker in all_tickers.items()
                if '/USDT' in symbol and ticker.get('quoteVolume') and ticker.get('last')
            ]
            
            sorted_pairs = sorted(
                usdt_pairs,
                key=lambda x: x[1].get('quoteVolume', 0),
                reverse=True
            )
            
            market_cap_data = {}
            for symbol, ticker in sorted_pairs[:25]:
                volume_24h = ticker.get('quoteVolume', 0)
                price = ticker.get('last', 0)
                estimated_market_weight = volume_24h * price
                
                market_cap_data[symbol] = MarketCapData(
                    symbol=symbol,
                    market_cap=estimated_market_weight,
                    price=price
                )
            
            return market_cap_data
            
        except Exception as e:
            logging.info(f"Exchange estimation failed: {e}")
            return {}

    async def initialize_top_pairs(self):
        """Get top 20 pairs by market cap"""
        current_time = time.time()
        
        if current_time - self.last_market_cap_update > self.market_cap_update_interval:
            logging.info("Updating market cap data...")
            
            market_cap_data = await self.fetch_market_caps_from_coingecko()
            
            if not market_cap_data:
                market_cap_data = await self.estimate_market_cap_from_exchange()
            
            if market_cap_data:
                sorted_pairs = sorted(
                    market_cap_data.values(),
                    key=lambda x: x.market_cap,
                    reverse=True
                )
                
                self.symbols = [pair.symbol for pair in sorted_pairs[:1]]
                self.market_caps = {pair.symbol: pair.market_cap for pair in sorted_pairs[:1]}
                
                logging.info(f"Top 5 pairs: {', '.join(self.symbols[:5])}")
                self.last_market_cap_update = current_time
            else:
                self.symbols = [
                    'BTC/USDT', 'ETH/USDT', 'BNB/USDT', 'ADA/USDT', 'SOL/USDT',
                    'DOGE/USDT', 'DOT/USDT', 'MATIC/USDT', 'AVAX/USDT', 'LINK/USDT'
                ]
                logging.info("Using fallback pairs")

    async def fetch_initial_ohlcv(self):
        """Fetch initial OHLCV data for all symbols and timeframes"""
        logging.info("Fetching initial OHLCV data...")
        
        timeframes = ['1m', '5m', '30m', '1h', '4h', '1d']
        
        for symbol in self.symbols:
            logging.info(f"Fetching candles for {symbol}...")
            
            for timeframe in timeframes:
                try:
                    limit = self.candle_limits[timeframe]
                    
                    # Fetch historical data for this timeframe
                    ohlcv_data = await asyncio.get_event_loop().run_in_executor(
                        None, self.exchange.fetch_ohlcv, symbol, timeframe, None, limit
                    )
                    
                    # Convert to Candle objects
                    candles = []
                    for ohlcv in ohlcv_data:
                        candle = Candle(
                            timestamp=int(ohlcv[0] / 1000),  # Convert ms to seconds
                            open=float(ohlcv[1]),
                            high=float(ohlcv[2]),
                            low=float(ohlcv[3]),
                            close=float(ohlcv[4]),
                            volume=float(ohlcv[5]),
                            is_active=False
                        )
                        candles.append(candle)
                    
                    # Store candles for this timeframe
                    self.candles[timeframe][symbol] = candles
                    logging.info(f"Loaded {len(candles)} {timeframe} candles for {symbol}")
                    
                    # Rate limiting between requests
                    await asyncio.sleep(0.05)
                    
                except Exception as e:
                    logging.info(f"Failed to fetch {timeframe} OHLCV for {symbol}: {e}")
                    continue
            
            # Longer pause between symbols to avoid rate limits
            await asyncio.sleep(0.2)

    def _update_higher_timeframes_from_1m(self, symbol: str, candle_1m: Candle):
        """Update existing higher timeframes when new 1m candle is added"""
        timeframes = {
            '5m': 300,
            '30m': 1800,
            '1h': 3600,
            '4h': 14400,
            '1d': 86400
        }
        
        for tf, seconds in timeframes.items():
            tf_start = self.get_candle_start_time(candle_1m.timestamp, seconds)
            tf_candles = self.candles[tf][symbol]
            
            # Find existing candle for this timeframe period
            existing = next((c for c in tf_candles if c.timestamp == tf_start), None)
            
            if existing:
                # Update existing candle
                existing.high = max(existing.high, candle_1m.high)
                existing.low = min(existing.low, candle_1m.low)
                existing.close = candle_1m.close
                existing.volume += candle_1m.volume
            else:
                # Create new higher timeframe candle
                new_candle = Candle(
                    timestamp=tf_start,
                    open=candle_1m.open,
                    high=candle_1m.high,
                    low=candle_1m.low,
                    close=candle_1m.close,
                    volume=candle_1m.volume,
                    is_active=False
                )
                tf_candles.append(new_candle)
                
                # Apply timeframe limits
                limit = self.candle_limits[tf]
                if len(tf_candles) > limit:
                    self.candles[tf][symbol] = tf_candles[-limit:]

    def get_candle_start_time(self, timestamp: int, seconds: int) -> int:
        return (timestamp // seconds) * seconds

    def update_ticker_data(self, symbol: str, ticker_data: dict, timestamp: int):
        """Build OHLCV candles from ticker updates"""
        price = ticker_data.get('last') or ticker_data.get('close', 0)
        if price <= 0:
            return

        base_volume = ticker_data.get('baseVolume', 0) or 0.0
        prev_volume = self.last_seen_volume.get(symbol, base_volume)
        interval_volume = max(0.0, base_volume - prev_volume)
        self.last_seen_volume[symbol] = base_volume

        candle_start = self.get_candle_start_time(timestamp, 60)
        
        if symbol not in self.current_1m_candles:
            self.current_1m_candles[symbol] = {}
        
        if candle_start not in self.current_1m_candles[symbol]:
            self.current_1m_candles[symbol][candle_start] = Candle(
                timestamp=candle_start,
                open=price,
                high=price,
                low=price,
                close=price,
                volume=interval_volume,
                is_active=True
            )
        else:
            candle = self.current_1m_candles[symbol][candle_start]
            candle.high = max(candle.high, price)
            candle.low = min(candle.low, price)
            candle.close = price
            candle.volume += interval_volume

        self._finalize_completed_candles(symbol, timestamp)
        # Also finalize higher timeframe candles
        self._finalize_completed_higher_timeframes(symbol, timestamp)

    def _finalize_completed_candles(self, symbol: str, current_timestamp: int):
        """Move completed candles and build higher timeframes"""
        if symbol not in self.current_1m_candles:
            return
        
        for start_time in list(self.current_1m_candles[symbol].keys()):
            if current_timestamp >= start_time + 60:
                completed = self.current_1m_candles[symbol].pop(start_time)
                completed.is_active = False
                self.candles['1m'][symbol].append(completed)
                
                # Apply 1m limit
                limit = self.candle_limits['1m']
                if len(self.candles['1m'][symbol]) > limit:
                    self.candles['1m'][symbol] = self.candles['1m'][symbol][-limit:]
                
                self._update_higher_timeframes_from_1m(symbol, completed)

    # === OHLCV ACCESS METHODS ===
    
    def _get_active_candle(self, symbol: str) -> Optional[Candle]:
        """Get the current active 1m candle for a symbol"""
        if symbol not in self.current_1m_candles or not self.current_1m_candles[symbol]:
            return None
        
        active_candles = self.current_1m_candles[symbol]
        if not active_candles:
            return None
            
        latest_timestamp = max(active_candles.keys())
        return active_candles[latest_timestamp]

    def _finalize_completed_higher_timeframes(self, symbol: str, current_timestamp: int):
        """Finalize completed higher timeframe candles"""
        timeframes = {
            '5m': 300, '30m': 1800, '1h': 3600, 
            '4h': 14400, '1d': 86400
        }
        
        for tf, seconds in timeframes.items():
            tf_candles = self.candles[tf].get(symbol, [])
            for candle in tf_candles:
                # If current time is past this candle's end time, mark as inactive
                candle_end_time = candle.timestamp + seconds
                if current_timestamp >= candle_end_time:
                    candle.is_active = False

    def _get_active_candle_for_timeframe(self, symbol: str, timeframe: str) -> Optional[Candle]:
        """Get the current active candle for any timeframe"""
        if timeframe == '1m':
            return self._get_active_candle(symbol)
        
        # For higher timeframes, check if we have an active 1m candle
        active_1m = self._get_active_candle(symbol)
        if not active_1m:
            return None
        
        # Calculate timeframe seconds
        timeframe_seconds = {
            '5m': 300, '30m': 1800, '1h': 3600, 
            '4h': 14400, '1d': 86400
        }.get(timeframe)
        
        if not timeframe_seconds:
            return None
        
        # Calculate the start time for this timeframe period
        tf_start = self.get_candle_start_time(active_1m.timestamp, timeframe_seconds)
        
        # Check if we have a completed candle for this period
        tf_candles = self.candles[timeframe].get(symbol, [])
        existing_candle = next((c for c in tf_candles if c.timestamp == tf_start), None)
        
        if existing_candle:
            # Update the existing candle with current 1m data
            existing_candle.high = max(existing_candle.high, active_1m.high)
            existing_candle.low = min(existing_candle.low, active_1m.low)
            existing_candle.close = active_1m.close
            existing_candle.is_active = True
            return existing_candle
        else:
            # Create new active candle for this timeframe
            # Need to aggregate all 1m candles in this period
            period_start = tf_start
            period_end = tf_start + timeframe_seconds
            
            # Get all 1m candles in this period (including active one)
            all_1m_candles = self.candles['1m'].get(symbol, [])
            period_candles = [c for c in all_1m_candles if period_start <= c.timestamp < period_end]
            period_candles.append(active_1m)  # Include the active 1m candle
            
            if not period_candles:
                return None
            
            # Aggregate the period candles
            return Candle(
                timestamp=tf_start,
                open=period_candles[0].open,
                high=max(c.high for c in period_candles),
                low=min(c.low for c in period_candles),
                close=period_candles[-1].close,  # Most recent close
                volume=sum(c.volume for c in period_candles),
                is_active=True
            )

    def get_ohlcv(self, symbol: str, timeframe: str = '1m', limit: int = 100, include_active: bool = True) -> OHLCVResponse:
        """Get OHLCV data for a specific symbol and timeframe"""
        if symbol not in self.symbols:
            return OHLCVResponse(symbol, timeframe, [], 0, False)
        
        completed_candles = self.candles[timeframe].get(symbol, [])
        active_candle = None
        has_active = False
        
        if include_active:
            active_candle = self._get_active_candle_for_timeframe(symbol, timeframe)
            has_active = active_candle is not None
        
        # Combine completed and active candles
        all_candles = completed_candles[-limit:]
        if active_candle and include_active:
            # For higher timeframes, make sure we don't duplicate the last candle
            # if it's the same timestamp as the active one
            if (all_candles and all_candles[-1].timestamp == active_candle.timestamp):
                all_candles[-1] = active_candle  # Replace with active version
            else:
                all_candles = all_candles + [active_candle]
        
        return OHLCVResponse(
            symbol=symbol,
            timeframe=timeframe,
            candles=all_candles[-limit:],
            total_count=len(all_candles),
            has_active_candle=has_active
        )

    def get_all_ohlcv(self, timeframe: str = '1m', limit: int = 100, include_active: bool = True) -> Dict[str, OHLCVResponse]:
        """Get OHLCV data for all tracked symbols"""
        results = {}
        for symbol in self.symbols:
            results[symbol] = self.get_ohlcv(symbol, timeframe, limit, include_active)
        return results

    def get_latest_prices(self) -> Dict[str, float]:
        """Get the latest price for all symbols"""
        prices = {}
        for symbol in self.symbols:
            ohlcv = self.get_ohlcv(symbol, '1m', 1, include_active=True)
            if ohlcv.candles:
                prices[symbol] = ohlcv.candles[-1].close
        return prices

    def get_24h_volume(self, symbol: str) -> float:
        """Get 24h volume for a symbol (estimated from recent candles)"""
        ohlcv = self.get_ohlcv(symbol, '1h', 24, include_active=False)
        return sum(c.volume for c in ohlcv.candles)

    def get_market_summary(self) -> Dict[str, Dict]:
        """Get market summary for all symbols"""
        summary = {}
        for symbol in self.symbols:
            ohlcv = self.get_ohlcv(symbol, '1h', 24, include_active=True)
            
            if not ohlcv.candles:
                continue
                
            latest = ohlcv.candles[-1]
            first = ohlcv.candles[0] if len(ohlcv.candles) > 1 else latest
            
            volume_24h = sum(c.volume for c in ohlcv.candles if not c.is_active)
            price_change = ((latest.close - first.open) / first.open * 100) if first.open > 0 else 0
            
            summary[symbol] = {
                'price': latest.close,
                'change_24h_pct': round(price_change, 2),
                'volume_24h': round(volume_24h, 2),
                'high_24h': max(c.high for c in ohlcv.candles),
                'low_24h': min(c.low for c in ohlcv.candles),
                'market_cap': self.market_caps.get(symbol, 0),
                'is_active': latest.is_active
            }
        
        return summary

    def get_candle_range(self, symbol: str, timeframe: str, start_time: int, end_time: int) -> List[Candle]:
        """Get candles within a specific time range"""
        ohlcv = self.get_ohlcv(symbol, timeframe, 1000, include_active=True)
        return [c for c in ohlcv.candles if start_time <= c.timestamp <= end_time]

    # === STREAMING METHODS ===

    async def fetch_and_update(self):
        """Fetch all tickers at once"""
        timestamp = int(time.time())
        
        try:
            logging.info(f"\nFetching tickers at {datetime.fromtimestamp(timestamp).strftime('%H:%M:%S')}")
            
            all_tickers = await asyncio.get_event_loop().run_in_executor(
                None, self.exchange.fetch_tickers
            )
            
            for symbol in self.symbols:
                if symbol in all_tickers:
                    ticker = all_tickers[symbol]
                    self.update_ticker_data(symbol, ticker, timestamp)
            
        except Exception as e:
            logging.info(f"Fetch error: {e}")

    async def start_streaming(self):
        """Start streaming with initial data fetch"""
        # Step 1: Initialize pair symbols
        await self.initialize_top_pairs()
        
        # Step 2: Fetch initial OHLCV data
        await self.fetch_initial_ohlcv()
        
        logging.info("Starting ticker streaming every 10 seconds...")
        
        try:
            while True:
                start_time = time.time()
                
                # Step 3: Update with fresh ticker data
                await self.fetch_and_update()
                
                # Example: Get OHLCV for specific symbol
                # btc_ohlcv = self.get_ohlcv('BTC/USDT', '5m', 10, include_active=True)
                # logging.info(f"BTC/USDT 5m: {len(btc_ohlcv.candles)} candles, active: {btc_ohlcv.has_active_candle}")
                
                candle_response = self.get_ohlcv('BTC/USDT', '30m', 10, include_active=True)
                if candle_response and candle_response.candles:
                    for c in candle_response.candles:
                        logging.info(
                            f"Timestamp {c.timestamp} | "
                            f"O:{c.open:.2f} H:{c.high:.2f} "
                            f"L:{c.low:.2f} C:{c.close:.2f} V:{c.volume:.2f} | "
                            f"Active: {c.is_active}"
                        )
                
                # Check if market cap update is needed
                if time.time() - self.last_market_cap_update > self.market_cap_update_interval:
                    await self.initialize_top_pairs()
                
                elapsed = time.time() - start_time
                sleep_time = max(0, 10.0 - elapsed)
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
                
        except KeyboardInterrupt:
            logging.info("\nStopping...")

async def main():
    builder = TickerCandleBuilder('binance')
    await builder.start_streaming()

if __name__ == "__main__":
    asyncio.run(main())