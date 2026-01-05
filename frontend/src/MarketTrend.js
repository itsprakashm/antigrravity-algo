
import React from 'react';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';

const MarketTrend = ({ prices, signalStatus }) => {
    // Determine overall trend icon and color based on signal
    const direction = signalStatus?.direction || 'NONE';
    const source = signalStatus?.source || 'AlgoProd Engine';
    
    let TrendIcon = Minus;
    let trendColor = 'text-slate-400';
    let trendText = "WAITING FOR SIGNAL";

    if (direction === 'BUY') {
        TrendIcon = TrendingUp;
        trendColor = 'text-green-400';
        trendText = "BULLISH MOMENTUM DETECTED";
    } else if (direction === 'SELL') {
        TrendIcon = TrendingDown;
        trendColor = 'text-red-400';
        trendText = "BEARISH MOMENTUM DETECTED";
    }

    return (
        <div className="bg-slate-950 border-b border-slate-800 h-8 overflow-hidden flex items-center relative z-40">
            {/* Static Label */}
            <div className="absolute left-0 bg-slate-900 h-full px-3 flex items-center z-10 border-r border-slate-800 shadow-lg">
                <span className="text-[10px] font-bold tracking-widest text-blue-400 uppercase flex items-center">
                    <span className="w-1.5 h-1.5 bg-blue-500 rounded-full mr-2 animate-pulse"></span>
                    Market Pulse
                </span>
            </div>

            {/* Scrolling Content */}
            <div className="animate-marquee flex items-center space-x-12 pl-32 text-xs font-mono font-medium">
                {/* NIFTY Item */}
                <div className="flex items-center">
                    <span className="text-slate-500 mr-2">NIFTY 50:</span>
                    <span className={Number(prices.NIFTY) > 0 ? 'text-white' : 'text-slate-600'}>
                        {prices.NIFTY ? Number(prices.NIFTY).toFixed(2) : '---'}
                    </span>
                </div>

                {/* BANKNIFTY Item */}
                <div className="flex items-center">
                    <span className="text-slate-500 mr-2">BANK NIFTY:</span>
                    <span className={Number(prices.BANKNIFTY) > 0 ? 'text-white' : 'text-slate-600'}>
                        {prices.BANKNIFTY ? Number(prices.BANKNIFTY).toFixed(2) : '---'}
                    </span>
                </div>

                {/* Trend Alert */}
                <div className="flex items-center">
                    <span className="text-slate-500 mr-2">TREND:</span>
                    <div className={`flex items-center ${trendColor} font-bold`}>
                        <TrendIcon size={14} className="mr-1" />
                        {trendText}
                    </div>
                </div>

                {/* System Info */}
                <div className="flex items-center text-slate-500">
                    <span className="mr-2 opacity-50">ENGINE:</span>
                    <span>{source}</span>
                </div>
                
                 {/* Duplicate for seamless loop effect (optional, or just rely on CSS infinite) */}
                 <div className="flex items-center text-slate-700">|</div>

                 <div className="flex items-center">
                    <span className="text-slate-500 mr-2">NIFTY 50:</span>
                    <span className={Number(prices.NIFTY) > 0 ? 'text-white' : 'text-slate-600'}>
                        {prices.NIFTY ? Number(prices.NIFTY).toFixed(2) : '---'}
                    </span>
                </div>
            </div>
            
            {/* Gradient Fade for text safety */}
            <div className="absolute right-0 top-0 h-full w-16 bg-gradient-to-l from-slate-900 to-transparent pointer-events-none"></div>
        </div>
    );
};

export default MarketTrend;
