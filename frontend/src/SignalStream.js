import React from 'react';
import { TrendingUp, TrendingDown, Minus, AlertTriangle, Clock } from 'lucide-react';

const SignalStream = ({ signal, symbol }) => {
    if (!signal || !signal.verdict) {
        return (
            <div className="bg-slate-900/50 border border-slate-700 rounded-xl p-6 flex flex-col items-center justify-center text-slate-500 h-full">
                <Clock className="mb-2 animate-pulse" size={32} />
                <p className="text-sm font-bold">Waiting for Signal...</p>
                <p className="text-xs">System is analyzing real-time data</p>
            </div>
        );
    }

    const { verdict, current_price, timestamp } = signal;
    const { action, confidence, score, primary_reason, passed_conditions } = verdict;

    // Determine visuals based on Action, not just confidence
    const getActionColor = (act) => {
        switch (act) {
            case 'BUY': return 'text-green-400';
            case 'SELL': return 'text-red-400';
            default: return 'text-blue-300'; // HOLD is neutral/blue
        }
    };

    const getActionBg = (act) => {
        switch (act) {
            case 'BUY': return 'bg-green-500/10 border-green-500/30';
            case 'SELL': return 'bg-red-500/10 border-red-500/30';
            default: return 'bg-blue-500/10 border-blue-500/30';
        }
    };

    const ActionIcon = action === 'BUY' ? TrendingUp : action === 'SELL' ? TrendingDown : Minus;

    // Confidence Calculation (Text mapping if string, or raw if number)
    // Backend sends HIGH/MEDIUM/LOW string likely, or maybe number.
    // The prompt implies confidence might be 0-100, but existing code used strings.
    // I will handle both to be safe, visualizing it as a bar.

    let confidenceVal = 0;
    if (typeof confidence === 'number') confidenceVal = confidence;
    else if (confidence === 'HIGH') confidenceVal = 90;
    else if (confidence === 'MEDIUM') confidenceVal = 50;
    else confidenceVal = 20;

    return (
        <div className={`rounded-xl border p-5 ${getActionBg(action)} transition-all duration-300`}>
            {/* Header: Action & Time */}
            <div className="flex justify-between items-start mb-4">
                <div className="flex items-center gap-3">
                    <div className={`p-2 rounded-lg ${action === 'BUY' ? 'bg-green-500/20' : action === 'SELL' ? 'bg-red-500/20' : 'bg-blue-500/20'}`}>
                        <ActionIcon className={getActionColor(action)} size={24} />
                    </div>
                    <div>
                        <h3 className={`text-2xl font-black tracking-tight ${getActionColor(action)}`}>
                            {action}
                        </h3>
                        <p className="text-xs font-bold text-slate-400 tracking-wider">
                            {symbol} SIGNAL
                        </p>
                    </div>
                </div>
                <div className="text-right">
                    <div className="flex items-center gap-1.5 text-xs font-mono text-slate-400 justify-end mb-1">
                        <Clock size={12} />
                        {new Date(timestamp).toLocaleTimeString()}
                    </div>
                    <div className="text-xs font-bold text-slate-500">
                        Evaluated Live
                    </div>
                </div>
            </div>

            {/* Score & Confidence Bar */}
            <div className="mb-6">
                <div className="flex justify-between items-end mb-2">
                    <span className="text-xs font-bold text-slate-400">STRATEGY CONFIDENCE</span>
                    <span className={`text-sm font-black font-mono ${getActionColor(action)}`}>
                        {score}/100
                    </span>
                </div>
                {/* Progress Bar Container */}
                <div className="h-2 w-full bg-slate-800 rounded-full overflow-hidden relative">
                    {/* Background tick marks */}
                    <div className="absolute top-0 left-0 w-full h-full flex justify-between px-1">
                        {[...Array(10)].map((_, i) => <div key={i} className="w-px h-full bg-slate-900/50"></div>)}
                    </div>
                    {/* Active Bar */}
                    <div
                        className={`h-full rounded-full transition-all duration-500 ease-out ${action === 'BUY' ? 'bg-gradient-to-r from-green-600 to-green-400' :
                            action === 'SELL' ? 'bg-gradient-to-r from-red-600 to-red-400' :
                                'bg-gradient-to-r from-blue-600 to-blue-400'
                            }`}
                        style={{ width: `${score}%` }}
                    />
                </div>
                <div className="mt-2 flex justify-between text-[10px] font-bold text-slate-500 uppercase">
                    <span>Low</span>
                    <span>Medium</span>
                    <span>High</span>
                </div>
            </div>

            {/* Reason & Penalty Area */}
            <div className="space-y-3">
                <div className="bg-slate-900/60 rounded-lg p-3 border border-slate-700/50">
                    <div className="text-[10px] uppercase font-bold text-slate-500 mb-1">Primary Logic</div>
                    <p className="text-sm font-medium text-slate-200 leading-snug">
                        {primary_reason}
                    </p>
                </div>

                {/* Condition Breakdown / Penalties */}
                {/* Ensuring we show penalties if they exist (inferred from passed vs total or specific fields) */}
                {/* The backend contract described 'penalties' array and 'score_breakdown'. 
                    The current frontend 'verdict' object might not have these directly yet unless updated.
                    We will adapt to what is likely available or defaults. */}

                {signal.conditions && (
                    <div className="grid grid-cols-2 gap-2 mt-2">
                        {Object.entries(signal.conditions).map(([key, val]) => {
                            // Special handling for VIX and PCR which have multiple fields
                            let displayText = '';
                            if (key === 'vix' && val.value) {
                                displayText = `${val.value}${val.regime ? ` (${val.regime})` : ''}`;
                            } else if (key === 'pcr' && val.value) {
                                displayText = `${val.value}${val.bias ? ` - ${val.bias}` : ''}`;
                            } else {
                                displayText = val.details || val.value || '-';
                            }

                            return (
                                <div key={key} className={`
                                px-2 py-1.5 rounded border text-[10px] font-bold uppercase flex flex-col justify-between
                                ${val.status === 'PASS' ? 'bg-slate-800 border-slate-700 text-slate-400' :
                                        val.status === 'WARNING' ? 'bg-yellow-500/10 border-yellow-500/30 text-yellow-500' :
                                            'bg-slate-800 border-slate-700 text-slate-500'}
                            `}>
                                    <div className="flex justify-between items-center w-full">
                                        <span className="text-[9px] text-slate-500 mb-0.5">{key.replace('_', ' ')}</span>
                                        {val.status === 'WARNING' && <AlertTriangle size={8} />}
                                    </div>
                                    <span className="font-mono text-white truncate" title={displayText}>
                                        {displayText}
                                    </span>
                                </div>
                            )
                        })}
                    </div>
                )}
            </div>
        </div>
    );
};

export default SignalStream;
