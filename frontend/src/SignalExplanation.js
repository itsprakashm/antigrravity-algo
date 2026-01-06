
import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Activity, AlertCircle, CheckCircle, XCircle, Clock, ChevronDown, RefreshCw } from 'lucide-react';

const API_URL = 'http://localhost:5000';

function SignalExplanation() {
    const [instrument, setInstrument] = useState('NIFTY');
    const [snapshot, setSnapshot] = useState(null);
    const [loading, setLoading] = useState(true);

    // History Mode State
    const [historyMode, setHistoryMode] = useState(false);
    const [historyData, setHistoryData] = useState([]);
    const [selectedHistoryIndex, setSelectedHistoryIndex] = useState(0);

    const fetchSnapshot = async () => {
        if (historyMode) return;
        try {
            const res = await axios.get(`${API_URL}/signal-explanation?instrument=${instrument}`);
            setSnapshot(res.data);
            setLoading(false);
        } catch (error) {
            console.error("Snapshot Fetch Error:", error);
            setLoading(false);
        }
    };

    const fetchHistory = async () => {
        try {
            setLoading(true);
            const res = await axios.get(`${API_URL}/signal-explanation?instrument=${instrument}&history=true`);
            // Sort by timestamp desc (newest first)
            const sorted = res.data.sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp));
            setHistoryData(sorted);
            if (sorted.length > 0) {
                setSnapshot(sorted[0]);
                setSelectedHistoryIndex(0);
            }
            setLoading(false);
        } catch (e) {
            console.error(e);
            setLoading(false);
        }
    };

    // Initial Fetch & Polling
    useEffect(() => {
        setLoading(true);
        if (historyMode) {
            fetchHistory();
        } else {
            fetchSnapshot();
            const interval = setInterval(fetchSnapshot, 2000);
            return () => clearInterval(interval);
        }
    }, [instrument, historyMode]);

    const handleInstrumentChange = (e) => {
        setInstrument(e.target.value);
    };

    const handleHistoryToggle = () => {
        setHistoryMode(!historyMode);
    };

    const handleHistorySelect = (e) => {
        const idx = parseInt(e.target.value);
        setSelectedHistoryIndex(idx);
        setSnapshot(historyData[idx]);
    };

    if (loading && !snapshot && !historyMode) {
        return (
            <div className="flex flex-col items-center justify-center min-h-[400px] text-slate-500">
                <RefreshCw className="animate-spin mb-4" size={48} />
                <p>Loading Logic Snapshot...</p>
            </div>
        );
    }

    const { marketRegime, finalDecision, rules, timestamp } = snapshot || {};

    // Derived Styles
    const decisionColor = finalDecision?.signal === 'BUY' ? 'text-green-400'
        : finalDecision?.signal === 'SELL' ? 'text-red-400'
            : 'text-slate-500';

    const decisionBg = finalDecision?.signal === 'BUY' ? 'bg-green-900/20 border-green-800'
        : finalDecision?.signal === 'SELL' ? 'bg-red-900/20 border-red-800'
            : 'bg-slate-800/50 border-slate-700';

    return (
        <div className="space-y-6">
            {/* Header / Controls */}
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-slate-800/80 backdrop-blur p-6 rounded-2xl border border-slate-700 shadow-xl">
                <div>
                    <h1 className="text-2xl font-bold text-slate-100 flex items-center">
                        <Activity className="mr-3 text-blue-400" size={28} />
                        Signal Explanation
                        {historyMode && <span className="ml-3 text-xs bg-slate-700 text-slate-300 px-2 py-1 rounded border border-slate-600">HISTORY MODE</span>}
                    </h1>
                    <p className="text-slate-400 text-sm mt-1">
                        {historyMode ? "Reviewing past decision logic logs" : "Live decision logic transparency engine"}
                    </p>
                </div>

                <div className="flex items-center gap-4">
                    {/* History Toggle */}
                    <button
                        onClick={handleHistoryToggle}
                        className={`flex items-center px-4 py-2 rounded-lg text-sm font-bold transition border ${historyMode
                            ? 'bg-blue-600 text-white border-blue-500 hover:bg-blue-700'
                            : 'bg-slate-700 text-slate-300 border-slate-600 hover:bg-slate-600'
                            }`}
                    >
                        {historyMode ? <RefreshCw className="mr-2" size={16} /> : <Clock className="mr-2" size={16} />}
                        {historyMode ? 'Return to Live' : 'View History'}
                    </button>

                    <div className="relative">
                        <select
                            value={instrument}
                            onChange={handleInstrumentChange}
                            className="appearance-none bg-slate-900 border border-slate-600 hover:border-blue-500 text-white pl-4 pr-10 py-3 rounded-xl font-bold tracking-wide focus:outline-none focus:ring-2 focus:ring-blue-500/50 transition shadow-lg w-40"
                        >
                            <option value="NIFTY">NIFTY</option>
                            <option value="BANKNIFTY">BANKNIFTY</option>
                        </select>
                        <ChevronDown className="absolute right-3 top-1/2 transform -translate-y-1/2 text-slate-400 pointer-events-none" size={16} />
                    </div>
                </div>
            </div>

            {/* History Slider / Selector */}
            {historyMode && historyData.length > 0 && (
                <div className="bg-slate-800 p-4 rounded-xl border border-slate-700 shadow-lg flex items-center gap-4">
                    <Clock size={20} className="text-slate-500" />
                    <input
                        type="range"
                        min="0"
                        max={historyData.length - 1}
                        value={selectedHistoryIndex}
                        onChange={handleHistorySelect}
                        className="w-full h-2 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500"
                    />
                    <div className="min-w-[150px] text-right">
                        <span className="text-xs text-slate-500 block">Selected Time</span>
                        <span className="font-mono font-bold text-white">
                            {new Date(historyData[selectedHistoryIndex].timestamp).toLocaleTimeString()}
                        </span>
                    </div>
                </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Left Col: Decision & Regime */}
                <div className="space-y-6">
                    {/* Final Decision Card */}
                    <div className={`p-8 rounded-2xl border ${decisionBg} flex flex-col items-center justify-center text-center shadow-lg transition-all`}>
                        <span className="text-xs uppercase font-bold tracking-widest text-slate-500 mb-2">Final Decision</span>
                        <div className={`text-5xl font-black tracking-tighter ${decisionColor} mb-4`}>
                            {finalDecision?.signal || 'NO TRADE'}
                        </div>

                        <div className={`px-3 py-1 rounded-full text-xs font-bold border ${snapshot?.finalDecision?.allowed ? 'bg-green-900/30 text-green-400 border-green-800' : 'bg-slate-700 text-slate-400 border-slate-600'}`}>
                            {snapshot?.finalDecision?.allowed ? 'EXECUTION ALLOWED' : 'EXECUTION BLOCKED'}
                        </div>

                        <p className="mt-6 text-sm text-slate-300 max-w-[80%] leading-relaxed bg-black/20 p-3 rounded-lg border border-white/5">
                            "{finalDecision?.reason}"
                        </p>
                    </div>

                    {/* Market Regime Card */}
                    <div className="bg-slate-800 p-6 rounded-2xl border border-slate-700 shadow-lg">
                        <span className="text-xs uppercase font-bold tracking-widest text-slate-500">Market Regime</span>
                        <div className="flex items-center justify-between mt-4">
                            <span className={`text-2xl font-bold ${marketRegime === 'TRENDING' ? 'text-green-400'
                                : marketRegime === 'WAITING' ? 'text-slate-400'
                                    : 'text-orange-400'
                                }`}>
                                {marketRegime}
                            </span>
                            {marketRegime === 'TRENDING' ? (
                                <Activity className="text-green-500 animate-pulse" />
                            ) : (
                                <AlertCircle className="text-orange-500" />
                            )}
                        </div>
                        <p className="text-xs text-slate-500 mt-2">
                            {marketRegime === 'TRENDING' ? 'Conditions favorable for logic execution.' : 'Defensive mode active. Strikes filtered.'}
                        </p>
                    </div>
                </div>

                {/* Right Col: Rules Table */}
                <div className="lg:col-span-2 bg-slate-800 rounded-2xl border border-slate-700 shadow-xl overflow-hidden flex flex-col">
                    <div className="p-6 border-b border-slate-700 bg-slate-800/50">
                        <h2 className="text-lg font-bold text-slate-200">Rule Evaluation Matrix</h2>
                        {!historyMode && <span className="text-xs text-green-500 animate-pulse ml-2">● LIVE</span>}
                        {historyMode && <span className="text-xs text-blue-400 ml-2">● HISTORICAL SNAPSHOT</span>}
                    </div>

                    <div className="overflow-auto flex-1">
                        <table className="w-full text-left">
                            <thead className="bg-slate-900/50 text-slate-500 text-xs uppercase font-bold">
                                <tr>
                                    <th className="px-6 py-4">Rule Name</th>
                                    <th className="px-6 py-4">Current Value</th>
                                    <th className="px-6 py-4">Required</th>
                                    <th className="px-6 py-4">Status</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-700/50 text-sm">
                                {rules?.map((rule, idx) => (
                                    <tr key={idx} className="hover:bg-slate-700/30 transition-colors">
                                        <td className="px-6 py-4 font-medium text-slate-300">
                                            {rule.name}
                                        </td>
                                        <td className="px-6 py-4 font-mono text-slate-400">
                                            {rule.currentValue}
                                        </td>
                                        <td className="px-6 py-4 text-slate-500 text-xs">
                                            {rule.required}
                                        </td>
                                        <td className="px-6 py-4">
                                            {rule.status === 'PASS' ? (
                                                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold bg-green-900/30 text-green-400 border border-green-800">
                                                    <CheckCircle size={12} className="mr-1.5" /> PASS
                                                </span>
                                            ) : rule.status === 'FAIL' ? (
                                                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold bg-red-900/30 text-red-400 border border-red-800">
                                                    <XCircle size={12} className="mr-1.5" /> FAIL
                                                </span>
                                            ) : (
                                                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold bg-slate-700 text-slate-400 border border-slate-600">
                                                    N/A
                                                </span>
                                            )}
                                        </td>
                                    </tr>
                                ))}
                                {(!rules || rules.length === 0) && (
                                    <tr>
                                        <td colSpan="4" className="px-6 py-12 text-center text-slate-500">
                                            Waiting for next evaluation cycle...
                                        </td>
                                    </tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>
    );
}

export default SignalExplanation;
