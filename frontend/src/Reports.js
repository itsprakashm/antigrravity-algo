
import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { FileText, Calendar, Filter } from 'lucide-react';

const API_URL = 'http://localhost:5000';

function Reports() {
    const [date, setDate] = useState(new Date().toISOString().split('T')[0]);
    const [trades, setTrades] = useState([]);
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        fetchReport();
    }, [date]);

    const fetchReport = async () => {
        setLoading(true);
        try {
            const res = await axios.get(`${API_URL}/trades?date=${date}`);
            setTrades(res.data.trades || []);
        } catch (e) {
            console.error("Report fetch error", e);
        }
        setLoading(false);
    };

    // Calculate daily stats
    const stats = trades.reduce((acc, t) => {
        acc.total += 1;
        acc.pnl += (t.pnl || 0);
        if ((t.pnl || 0) > 0) acc.wins += 1;
        else if ((t.pnl || 0) < 0) acc.losses += 1;
        return acc;
    }, { total: 0, pnl: 0, wins: 0, losses: 0 });

    const winRate = stats.total > 0 ? (stats.wins / stats.total) * 100 : 0;

    return (
        <div className="space-y-6">
            <div className="bg-slate-800 rounded-2xl border border-slate-700 p-6 flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-4">
                    <div className="bg-purple-600 p-3 rounded-lg shadow-lg shadow-purple-500/20">
                        <FileText className="text-white" size={24} />
                    </div>
                    <div>
                        <h2 className="text-xl font-bold text-white">Trade Reports</h2>
                        <p className="text-slate-400 text-sm">Analyze daily performance</p>
                    </div>
                </div>

                <div className="flex items-center gap-3 bg-slate-900 border border-slate-600 rounded-xl px-4 py-2">
                    <Calendar className="text-slate-500" size={18} />
                    <input
                        type="date"
                        value={date}
                        onChange={(e) => setDate(e.target.value)}
                        className="bg-transparent text-white outline-none text-sm font-medium"
                    />
                </div>
            </div>

            {/* Stats Cards */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="bg-slate-800 p-4 rounded-xl border border-slate-700">
                    <span className="text-xs text-slate-500 uppercase">Total Trades</span>
                    <div className="text-2xl font-bold text-white mt-1">{stats.total}</div>
                </div>
                <div className="bg-slate-800 p-4 rounded-xl border border-slate-700">
                    <span className="text-xs text-slate-500 uppercase">Net P&L</span>
                    <div className={`text-2xl font-bold mt-1 ${stats.pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                        ₹{stats.pnl.toFixed(2)}
                    </div>
                </div>
                <div className="bg-slate-800 p-4 rounded-xl border border-slate-700">
                    <span className="text-xs text-slate-500 uppercase">Win Rate</span>
                    <div className="text-2xl font-bold text-blue-400 mt-1">{winRate.toFixed(1)}%</div>
                </div>
                <div className="bg-slate-800 p-4 rounded-xl border border-slate-700">
                    <span className="text-xs text-slate-500 uppercase">Status</span>
                    <div className={`text-sm font-bold mt-2 ${stats.pnl > 0 ? 'text-green-400' : 'text-slate-400'}`}>
                        {stats.pnl > 0 ? 'PROFITABLE' : stats.pnl < 0 ? 'LOSS' : 'NEUTRAL'}
                    </div>
                </div>
            </div>

            {/* Trades Table */}
            <div className="bg-slate-800 rounded-l border border-slate-700 overflow-hidden">
                <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm text-slate-400">
                        <thead className="bg-slate-900/50 text-slate-500 font-medium uppercase text-xs">
                            <tr>
                                <th className="px-6 py-4">Time</th>
                                <th className="px-6 py-4">Symbol</th>
                                <th className="px-6 py-4">Side</th>
                                <th className="px-6 py-4">Entry</th>
                                <th className="px-6 py-4">Exit</th>
                                <th className="px-6 py-4">P&L</th>
                                <th className="px-6 py-4">Status</th>
                                <th className="px-6 py-4">Reason</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-700/50">
                            {loading ? (
                                <tr><td colSpan="8" className="px-6 py-8 text-center">Loading...</td></tr>
                            ) : trades.length === 0 ? (
                                <tr><td colSpan="8" className="px-6 py-8 text-center">No trades found for {date}</td></tr>
                            ) : (
                                trades.map((t) => (
                                    <tr key={t.id} className="hover:bg-slate-700/30 transition">
                                        <td className="px-6 py-4 font-mono text-xs">{new Date(t.time).toLocaleTimeString()}</td>
                                        <td className="px-6 py-4 font-medium text-white">{t.symbol}</td>
                                        <td className={`px-6 py-4 font-bold ${t.side === 'BUY' ? 'text-blue-400' : 'text-orange-400'}`}>{t.side}</td>
                                        <td className="px-6 py-4">{t.entry}</td>
                                        <td className="px-6 py-4">{t.exit || '-'}</td>
                                        <td className={`px-6 py-4 font-bold ${t.pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                            {t.pnl ? `₹${t.pnl.toFixed(2)}` : '-'}
                                        </td>
                                        <td className="px-6 py-4">
                                            <span className={`px-2 py-1 rounded text-xs ${t.status === 'CLOSED' ? 'bg-slate-700' : 'bg-blue-900/40 text-blue-400'}`}>
                                                {t.status}
                                            </span>
                                        </td>
                                        <td className="px-6 py-4 text-xs">{t.reason}</td>
                                    </tr>
                                ))
                            )}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    );
}

export default Reports;
