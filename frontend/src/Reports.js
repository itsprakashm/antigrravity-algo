
import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { FileText, Calendar, Download, TrendingUp, TrendingDown } from 'lucide-react';

const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:5000';

function Reports() {
    const [selectedDate, setSelectedDate] = useState(new Date().toISOString().split('T')[0]);
    const [trades, setTrades] = useState([]);
    const [loading, setLoading] = useState(false);

    useEffect(() => {
        fetchTrades();
    }, [selectedDate]);

    const fetchTrades = async () => {
        setLoading(true);
        try {
            const res = await axios.get(`${API_URL}/trades?date=${selectedDate}`);
            setTrades(res.data.trades || []);
        } catch (e) {
            console.error("Failed to fetch trades", e);
        }
        setLoading(false);
    };

    // Calculate statistics
    const stats = trades.reduce((acc, t) => {
        const pnl = t.pnl || 0;
        acc.totalTrades += 1;
        acc.totalPnl += pnl;

        if (pnl > 0) {
            acc.wins += 1;
            acc.totalProfit += pnl;
            acc.maxProfit = Math.max(acc.maxProfit, pnl);
        } else if (pnl < 0) {
            acc.losses += 1;
            acc.totalLoss += Math.abs(pnl);
            acc.maxLoss = Math.max(acc.maxLoss, Math.abs(pnl));
        }

        return acc;
    }, {
        totalTrades: 0,
        totalPnl: 0,
        wins: 0,
        losses: 0,
        totalProfit: 0,
        totalLoss: 0,
        maxProfit: 0,
        maxLoss: 0
    });

    const winRate = stats.totalTrades > 0 ? (stats.wins / stats.totalTrades) * 100 : 0;
    const avgProfit = stats.wins > 0 ? stats.totalProfit / stats.wins : 0;
    const avgLoss = stats.losses > 0 ? stats.totalLoss / stats.losses : 0;
    const profitFactor = stats.totalLoss > 0 ? stats.totalProfit / stats.totalLoss : 0;

    const exportToCSV = () => {
        if (trades.length === 0) {
            alert('No trades to export');
            return;
        }

        // CSV Headers
        const headers = ['Date', 'Time', 'Symbol', 'Buy At', 'Sell At', 'Reason', 'P&L', 'P&L %'];

        // CSV Rows
        const rows = trades.map(t => {
            const buyTime = t.time ? new Date(t.time).toLocaleTimeString() : '-';
            const sellTime = t.exit_time ? new Date(t.exit_time).toLocaleTimeString() : '-';
            const pnl = t.pnl || 0;
            const pnlPct = t.entry && t.exit ? ((t.exit - t.entry) / t.entry * 100).toFixed(2) : '0';

            return [
                t.date || selectedDate,
                buyTime,
                t.symbol || t.trading_symbol || '-',
                t.entry || '-',
                t.exit || '-',
                t.reason || t.exit_reason || '-',
                pnl.toFixed(2),
                pnlPct + '%'
            ];
        });

        // Combine headers and rows
        const csvContent = [
            headers.join(','),
            ...rows.map(row => row.join(','))
        ].join('\n');

        // Create download
        const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
        const link = document.createElement('a');
        const url = URL.createObjectURL(blob);
        link.setAttribute('href', url);
        link.setAttribute('download', `trade_report_${selectedDate}.csv`);
        link.style.visibility = 'hidden';
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    };

    return (
        <div className="space-y-6">
            {/* Header */}
            <div className="bg-gradient-to-r from-slate-800 to-slate-900 border border-slate-700 rounded-2xl p-6">
                <div className="flex flex-wrap items-center justify-between gap-4">
                    <div className="flex items-center gap-4">
                        <div className="bg-purple-500/20 p-3 rounded-lg border border-purple-500/50">
                            <FileText className="text-purple-400" size={28} />
                        </div>
                        <div>
                            <h2 className="text-2xl font-black text-white">Trade Reports</h2>
                            <p className="text-slate-400 text-sm">Analyze daily trading performance</p>
                        </div>
                    </div>

                    <div className="flex items-center gap-3">
                        {/* Date Selector */}
                        <div className="flex items-center gap-2 bg-slate-900 border border-slate-600 rounded-lg px-4 py-2">
                            <Calendar className="text-slate-500" size={18} />
                            <input
                                type="date"
                                value={selectedDate}
                                onChange={(e) => setSelectedDate(e.target.value)}
                                className="bg-transparent text-white outline-none text-sm font-medium"
                            />
                        </div>

                        {/* Export Button */}
                        <button
                            onClick={exportToCSV}
                            disabled={trades.length === 0}
                            className="flex items-center gap-2 px-4 py-2 bg-green-500/20 border border-green-500/50 rounded-lg hover:bg-green-500/30 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                            <Download size={16} className="text-green-400" />
                            <span className="text-sm font-bold text-green-400">Export CSV</span>
                        </button>
                    </div>
                </div>
            </div>

            {/* Statistics Cards */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <StatCard label="Total Trades" value={stats.totalTrades} color="blue" />
                <StatCard
                    label="Net P&L"
                    value={`₹${stats.totalPnl.toFixed(2)}`}
                    color={stats.totalPnl >= 0 ? 'green' : 'red'}
                />
                <StatCard label="Win Rate" value={`${winRate.toFixed(1)}%`} color="purple" />
                <StatCard
                    label="Profit Factor"
                    value={profitFactor > 0 ? profitFactor.toFixed(2) : '0.00'}
                    color={profitFactor >= 1 ? 'green' : 'red'}
                />
            </div>

            {/* Additional Stats */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="bg-slate-800/50 border border-slate-700 rounded-xl p-4">
                    <div className="flex items-center gap-2 mb-2">
                        <TrendingUp className="text-green-400" size={16} />
                        <span className="text-xs text-slate-500 font-bold uppercase">Wins</span>
                    </div>
                    <div className="text-2xl font-black text-green-400">{stats.wins}</div>
                    <div className="text-xs text-slate-500 mt-1">Avg: ₹{avgProfit.toFixed(2)}</div>
                </div>

                <div className="bg-slate-800/50 border border-slate-700 rounded-xl p-4">
                    <div className="flex items-center gap-2 mb-2">
                        <TrendingDown className="text-red-400" size={16} />
                        <span className="text-xs text-slate-500 font-bold uppercase">Losses</span>
                    </div>
                    <div className="text-2xl font-black text-red-400">{stats.losses}</div>
                    <div className="text-xs text-slate-500 mt-1">Avg: ₹{avgLoss.toFixed(2)}</div>
                </div>

                <div className="bg-slate-800/50 border border-slate-700 rounded-xl p-4">
                    <span className="text-xs text-slate-500 font-bold uppercase">Max Profit</span>
                    <div className="text-2xl font-black text-green-400 mt-1">₹{stats.maxProfit.toFixed(2)}</div>
                </div>

                <div className="bg-slate-800/50 border border-slate-700 rounded-xl p-4">
                    <span className="text-xs text-slate-500 font-bold uppercase">Max Loss</span>
                    <div className="text-2xl font-black text-red-400 mt-1">₹{stats.maxLoss.toFixed(2)}</div>
                </div>
            </div>

            {/* Trades Table */}
            <div className="bg-slate-800/50 border border-slate-700 rounded-xl overflow-hidden">
                <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                        <thead className="bg-slate-900/70 text-slate-400 font-bold uppercase text-xs border-b border-slate-700">
                            <tr>
                                <th className="px-6 py-4">Time</th>
                                <th className="px-6 py-4">Stock Name</th>
                                <th className="px-6 py-4">Buy At</th>
                                <th className="px-6 py-4">Sell At</th>
                                <th className="px-6 py-4">Reason</th>
                                <th className="px-6 py-4">P&L</th>
                                <th className="px-6 py-4">P&L %</th>
                                <th className="px-6 py-4">Status</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-700/50">
                            {loading ? (
                                <tr>
                                    <td colSpan="8" className="px-6 py-12 text-center text-slate-500">
                                        <div className="flex items-center justify-center gap-2">
                                            <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-blue-400"></div>
                                            <span>Loading trades...</span>
                                        </div>
                                    </td>
                                </tr>
                            ) : trades.length === 0 ? (
                                <tr>
                                    <td colSpan="8" className="px-6 py-12 text-center">
                                        <FileText className="mx-auto mb-3 text-slate-600" size={48} />
                                        <div className="text-slate-500 font-bold">No trades found for {selectedDate}</div>
                                        <div className="text-xs text-slate-600 mt-1">Select a different date to view trades</div>
                                    </td>
                                </tr>
                            ) : (
                                trades.map((t, idx) => {
                                    const pnl = t.pnl || 0;
                                    const pnlPct = t.entry && t.exit ? ((t.exit - t.entry) / t.entry * 100) : 0;
                                    const buyTime = t.time ? new Date(t.time).toLocaleTimeString() : '-';

                                    return (
                                        <tr key={t.id || idx} className="hover:bg-slate-700/30 transition text-slate-300">
                                            <td className="px-6 py-4 font-mono text-xs">{buyTime}</td>
                                            <td className="px-6 py-4 font-bold text-white">{t.symbol || t.trading_symbol || '-'}</td>
                                            <td className="px-6 py-4 font-mono">₹{t.entry || '-'}</td>
                                            <td className="px-6 py-4 font-mono">₹{t.exit || '-'}</td>
                                            <td className="px-6 py-4 text-xs">{t.reason || t.exit_reason || '-'}</td>
                                            <td className={`px-6 py-4 font-mono font-bold ${pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                                {pnl >= 0 ? '+' : ''}₹{pnl.toFixed(2)}
                                            </td>
                                            <td className={`px-6 py-4 font-mono font-bold ${pnlPct >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                                {pnlPct >= 0 ? '+' : ''}{pnlPct.toFixed(2)}%
                                            </td>
                                            <td className="px-6 py-4">
                                                <span className={`px-2 py-1 rounded-lg text-xs font-bold ${t.status === 'CLOSED'
                                                    ? 'bg-slate-700 text-slate-300'
                                                    : 'bg-blue-500/20 text-blue-400 border border-blue-500/50'
                                                    }`}>
                                                    {t.status || 'UNKNOWN'}
                                                </span>
                                            </td>
                                        </tr>
                                    );
                                })
                            )}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    );
}

function StatCard({ label, value, color }) {
    const colorClasses = {
        blue: 'text-blue-400 border-blue-500/30',
        green: 'text-green-400 border-green-500/30',
        red: 'text-red-400 border-red-500/30',
        purple: 'text-purple-400 border-purple-500/30'
    };

    return (
        <div className={`bg-slate-800/50 border ${colorClasses[color]} rounded-xl p-4`}>
            <span className="text-xs text-slate-500 font-bold uppercase">{label}</span>
            <div className={`text-2xl font-black ${colorClasses[color].split(' ')[0]} mt-1`}>
                {value}
            </div>
        </div>
    );
}

export default Reports;
