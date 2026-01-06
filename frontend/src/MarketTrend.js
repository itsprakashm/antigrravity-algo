
import React from 'react';
import { TrendingUp, TrendingDown, Minus } from 'lucide-react';

const MarketTrend = ({ prices, signalStatus }) => {
    // signalStatus is now a dictionary { 'NIFTY': {...}, 'BANKNIFTY': {...} }

    // Helper to get trend info for a specific symbol
    const getTrendInfo = (symbol) => {
        const signal = signalStatus?.[symbol];
        const direction = signal?.direction || 'NONE';

        if (direction === 'BUY') return { text: `${symbol} BULLISH`, color: 'text-green-400', icon: TrendingUp };
        if (direction === 'SELL') return { text: `${symbol} BEARISH`, color: 'text-red-400', icon: TrendingDown };
        return { text: `${symbol} WAITING`, color: 'text-slate-500', icon: Minus };
    };

    const niftyTrend = getTrendInfo('NIFTY');
    const bankTrend = getTrendInfo('BANKNIFTY');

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

                {/* NIFTY PRICE */}
                <div className="flex items-center">
                    <span className="text-slate-500 mr-2">NIFTY 50:</span>
                    <span className={Number(prices.NIFTY) > 0 ? 'text-white' : 'text-slate-600'}>
                        {prices.NIFTY ? Number(prices.NIFTY).toFixed(2) : '---'}
                    </span>
                </div>

                {/* NIFTY TREND */}
                <div className={`flex items-center ${niftyTrend.color} font-bold`}>
                    <niftyTrend.icon size={14} className="mr-1" />
                    {niftyTrend.text}
                </div>

                {/* BANKNIFTY PRICE */}
                <div className="flex items-center">
                    <span className="text-slate-500 mr-2">BANK NIFTY:</span>
                    <span className={Number(prices.BANKNIFTY) > 0 ? 'text-white' : 'text-slate-600'}>
                        {prices.BANKNIFTY ? Number(prices.BANKNIFTY).toFixed(2) : '---'}
                    </span>
                </div>

                {/* BANKNIFTY TREND */}
                <div className={`flex items-center ${bankTrend.color} font-bold`}>
                    <bankTrend.icon size={14} className="mr-1" />
                    {bankTrend.text}
                </div>

                {/* Duplicate for seamless loop effect */}
                <div className="flex items-center text-slate-700">|</div>

                <div className="flex items-center">
                    <span className="text-slate-500 mr-2">NIFTY 50:</span>
                    <span className={Number(prices.NIFTY) > 0 ? 'text-white' : 'text-slate-600'}>
                        {prices.NIFTY ? Number(prices.NIFTY).toFixed(2) : '---'}
                    </span>
                </div>

                <div className="flex items-center">
                    <span className="text-slate-500 mr-2">BANK NIFTY:</span>
                    <span className={Number(prices.BANKNIFTY) > 0 ? 'text-white' : 'text-slate-600'}>
                        {prices.BANKNIFTY ? Number(prices.BANKNIFTY).toFixed(2) : '---'}
                    </span>
                </div>
            </div>

            {/* Gradient Fade for text safety */}
            <div className="absolute right-0 top-0 h-full w-16 bg-gradient-to-l from-slate-900 to-transparent pointer-events-none"></div>
        </div>
    );
};

export default MarketTrend;
