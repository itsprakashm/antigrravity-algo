import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Calendar, TrendingUp, TrendingDown, Activity, DollarSign, Target, AlertCircle, Download, BarChart3, PieChart, Clock } from 'lucide-react';
import ProfessionalHeader from './ProfessionalHeader';

const API_URL = 'http://localhost:5000';

function Analytics() {
    const [dateRange, setDateRange] = useState({
        start: new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString().split('T')[0],
        end: new Date().toISOString().split('T')[0]
    });

    const [analytics, setAnalytics] = useState(null);
    const [loading, setLoading] = useState(false);
    const [activeTab, setActiveTab] = useState('overview');

    // Mock system health and user profile for header
    const [systemHealth] = useState({ mode: 'PAPER', ws_connected: true, backend_connected: true });
    const [userProfile] = useState(null);

    useEffect(() => {
        fetchAnalytics();
    }, [dateRange]);

    const fetchAnalytics = async () => {
        setLoading(true);
        try {
            const res = await axios.get(`${API_URL}/analytics`, {
                params: dateRange
            });
            setAnalytics(res.data);
        } catch (e) {
            console.error('Analytics fetch failed:', e);
        }
        setLoading(false);
    };

    const exportToCSV = (data, filename) => {
        const csv = convertToCSV(data);
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        a.click();
    };

    const convertToCSV = (data) => {
        if (!data || data.length === 0) return '';
        const headers = Object.keys(data[0]).join(',');
        const rows = data.map(row => Object.values(row).join(',')).join('\n');
        return `${headers}\n${rows}`;
    };

    if (loading && !analytics) {
        return (
            <div className="flex items-center justify-center h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950">
                <div className="text-center">
                    <div className="animate-spin rounded-full h-16 w-16 border-b-2 border-blue-500 mx-auto mb-4"></div>
                    <p className="text-slate-400">Loading analytics...</p>
                </div>
            </div>
        );
    }

    return (
        <div className="h-screen flex flex-col overflow-hidden bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950">
            {/* Professional Header */}
            <ProfessionalHeader
                systemHealth={systemHealth}
                userProfile={userProfile}
                onModeChange={() => { }}
                onLogout={() => window.location.href = '/'}
                vixData={null}
                pcrData={null}
            />

            {/* Main Content */}
            <div className="flex-1 overflow-y-auto p-6">
                {/* Page Title */}
                <div className="mb-6">
                    <h1 className="text-4xl font-black text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-purple-600 mb-2">
                        Advanced Analytics
                    </h1>
                    <p className="text-slate-400">Deep insights into your trading performance</p>
                </div>

                {/* Date Range Selector */}
                <div className="bg-slate-900/50 border border-slate-700 rounded-2xl p-6 mb-6">
                    <div className="flex flex-wrap items-center justify-between gap-4">
                        <div className="flex items-center gap-4">
                            <div className="flex items-center gap-2">
                                <Calendar className="text-slate-500" size={20} />
                                <span className="text-sm font-bold text-slate-400">Date Range:</span>
                            </div>
                            <input
                                type="date"
                                value={dateRange.start}
                                onChange={(e) => setDateRange({ ...dateRange, start: e.target.value })}
                                className="bg-slate-800 text-white px-4 py-2 rounded-lg border border-slate-600 focus:border-blue-500 outline-none"
                            />
                            <span className="text-slate-500">to</span>
                            <input
                                type="date"
                                value={dateRange.end}
                                onChange={(e) => setDateRange({ ...dateRange, end: e.target.value })}
                                className="bg-slate-800 text-white px-4 py-2 rounded-lg border border-slate-600 focus:border-blue-500 outline-none"
                            />
                        </div>

                        <button
                            onClick={() => exportToCSV(analytics?.trades || [], `analytics_${dateRange.start}_${dateRange.end}.csv`)}
                            className="flex items-center gap-2 px-4 py-2 bg-green-500/20 border border-green-500/50 rounded-lg hover:bg-green-500/30 transition-all"
                        >
                            <Download size={16} className="text-green-400" />
                            <span className="text-sm font-bold text-green-400">Export Data</span>
                        </button>
                    </div>
                </div>

                {/* Tabs */}
                <div className="flex gap-2 mb-6 overflow-x-auto">
                    {['overview', 'trades', 'signals', 'missed', 'performance'].map(tab => (
                        <button
                            key={tab}
                            onClick={() => setActiveTab(tab)}
                            className={`px-6 py-3 rounded-lg font-bold text-sm transition-all whitespace-nowrap ${activeTab === tab
                                ? 'bg-blue-500 text-white'
                                : 'bg-slate-800 text-slate-400 hover:bg-slate-700'
                                }`}
                        >
                            {tab.charAt(0).toUpperCase() + tab.slice(1)}
                        </button>
                    ))}
                </div>

                {/* Tab Content */}
                {activeTab === 'overview' && <OverviewTab analytics={analytics} />}
                {activeTab === 'trades' && <TradesTab analytics={analytics} />}
                {activeTab === 'signals' && <SignalsTab analytics={analytics} />}
                {activeTab === 'missed' && <MissedOpportunitiesTab analytics={analytics} />}
                {activeTab === 'performance' && <PerformanceTab analytics={analytics} />}
            </div>
        </div>
    );
}

// Overview Tab Component
function OverviewTab({ analytics }) {
    if (!analytics?.analysis) {
        return <div className="text-center text-slate-400 py-12">No data available</div>;
    }

    const data = analytics.analysis;
    const winRate = data.total_trades > 0 ? (data.winning_trades / data.total_trades * 100) : 0;
    const profitFactor = data.gross_loss > 0 ? (data.gross_profit / data.gross_loss) : 0;

    return (
        <div className="space-y-6">
            {/* Key Metrics */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
                <MetricCard
                    icon={<Activity className="text-blue-400" size={24} />}
                    label="Total Trades"
                    value={data.total_trades || 0}
                    color="blue"
                />
                <MetricCard
                    icon={<DollarSign className="text-green-400" size={24} />}
                    label="Net P&L"
                    value={`₹${(data.net_pnl || 0).toFixed(2)}`}
                    color={data.net_pnl >= 0 ? 'green' : 'red'}
                    trend={data.net_pnl >= 0 ? 'up' : 'down'}
                />
                <MetricCard
                    icon={<Target className="text-purple-400" size={24} />}
                    label="Win Rate"
                    value={`${winRate.toFixed(1)}%`}
                    color="purple"
                />
                <MetricCard
                    icon={<TrendingUp className="text-yellow-400" size={24} />}
                    label="Profit Factor"
                    value={profitFactor.toFixed(2)}
                    color="yellow"
                />
            </div>

            {/* Win/Loss Breakdown */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <StatCard
                    title="Winning Trades"
                    value={data.winning_trades || 0}
                    subtitle={`Avg: ₹${(data.avg_win || 0).toFixed(2)}`}
                    color="green"
                />
                <StatCard
                    title="Losing Trades"
                    value={data.losing_trades || 0}
                    subtitle={`Avg: ₹${(data.avg_loss || 0).toFixed(2)}`}
                    color="red"
                />
                <StatCard
                    title="Breakeven"
                    value={data.breakeven_trades || 0}
                    subtitle="No profit/loss"
                    color="gray"
                />
            </div>

            {/* Extremes */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="bg-gradient-to-br from-green-500/10 to-green-600/5 border border-green-500/30 rounded-2xl p-6">
                    <div className="flex items-center justify-between mb-4">
                        <h3 className="text-lg font-bold text-green-400">Largest Win</h3>
                        <TrendingUp className="text-green-400" size={24} />
                    </div>
                    <p className="text-3xl font-black text-white">₹{(data.largest_win || 0).toFixed(2)}</p>
                </div>

                <div className="bg-gradient-to-br from-red-500/10 to-red-600/5 border border-red-500/30 rounded-2xl p-6">
                    <div className="flex items-center justify-between mb-4">
                        <h3 className="text-lg font-bold text-red-400">Largest Loss</h3>
                        <TrendingDown className="text-red-400" size={24} />
                    </div>
                    <p className="text-3xl font-black text-white">₹{(data.largest_loss || 0).toFixed(2)}</p>
                </div>
            </div>
        </div>
    );
}

// Trades Tab Component
function TradesTab({ analytics }) {
    // This would fetch detailed trades from MySQL
    return (
        <div className="bg-slate-900/50 border border-slate-700 rounded-2xl p-6">
            <h2 className="text-2xl font-bold text-white mb-4">Trade History</h2>
            <p className="text-slate-400">Detailed trade history will be displayed here from MySQL database</p>
            {/* Add trade table here */}
        </div>
    );
}

// Signals Tab Component
function SignalsTab({ analytics }) {
    if (!analytics?.signal_effectiveness) {
        return <div className="text-center text-slate-400 py-12">No signal data available</div>;
    }

    return (
        <div className="space-y-6">
            <div className="bg-slate-900/50 border border-slate-700 rounded-2xl p-6">
                <h2 className="text-2xl font-bold text-white mb-6">Signal Effectiveness</h2>

                <div className="overflow-x-auto">
                    <table className="w-full">
                        <thead>
                            <tr className="border-b border-slate-700">
                                <th className="text-left py-3 px-4 text-sm font-bold text-slate-400">Signal Type</th>
                                <th className="text-left py-3 px-4 text-sm font-bold text-slate-400">Confidence</th>
                                <th className="text-right py-3 px-4 text-sm font-bold text-slate-400">Total Signals</th>
                                <th className="text-right py-3 px-4 text-sm font-bold text-slate-400">Trades Taken</th>
                                <th className="text-right py-3 px-4 text-sm font-bold text-slate-400">Avg Score</th>
                                <th className="text-right py-3 px-4 text-sm font-bold text-slate-400">Success Rate</th>
                            </tr>
                        </thead>
                        <tbody>
                            {analytics.signal_effectiveness.map((signal, idx) => (
                                <tr key={idx} className="border-b border-slate-800 hover:bg-slate-800/50">
                                    <td className="py-3 px-4">
                                        <span className={`px-3 py-1 rounded-full text-xs font-bold ${signal.signal_type === 'BUY' ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'
                                            }`}>
                                            {signal.signal_type}
                                        </span>
                                    </td>
                                    <td className="py-3 px-4 text-sm text-white">{signal.confidence}</td>
                                    <td className="py-3 px-4 text-right text-sm text-white">{signal.total}</td>
                                    <td className="py-3 px-4 text-right text-sm text-white">{signal.taken}</td>
                                    <td className="py-3 px-4 text-right text-sm text-white">{signal.avg_score?.toFixed(1) || 'N/A'}</td>
                                    <td className="py-3 px-4 text-right">
                                        <span className="text-sm font-bold text-blue-400">
                                            {signal.total > 0 ? ((signal.taken / signal.total) * 100).toFixed(1) : 0}%
                                        </span>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    );
}

// Missed Opportunities Tab
function MissedOpportunitiesTab({ analytics }) {
    if (!analytics?.missed_opportunities) {
        return <div className="text-center text-slate-400 py-12">No missed opportunities data</div>;
    }

    return (
        <div className="space-y-6">
            <div className="bg-slate-900/50 border border-slate-700 rounded-2xl p-6">
                <div className="flex items-center justify-between mb-6">
                    <h2 className="text-2xl font-bold text-white">Missed Opportunities</h2>
                    <AlertCircle className="text-yellow-400" size={24} />
                </div>

                <div className="space-y-4">
                    {analytics.missed_opportunities.map((opp, idx) => (
                        <div key={idx} className="bg-slate-800/50 border border-slate-700 rounded-xl p-4 hover:border-yellow-500/50 transition-all">
                            <div className="flex items-start justify-between mb-2">
                                <div>
                                    <h3 className="text-lg font-bold text-white">{opp.symbol}</h3>
                                    <p className="text-sm text-slate-400">{new Date(opp.timestamp).toLocaleString()}</p>
                                </div>
                                <span className={`px-3 py-1 rounded-full text-xs font-bold ${opp.signal_type === 'BUY' ? 'bg-green-500/20 text-green-400' : 'bg-red-500/20 text-red-400'
                                    }`}>
                                    {opp.signal_type}
                                </span>
                            </div>

                            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-4">
                                <div>
                                    <p className="text-xs text-slate-500">Entry Price</p>
                                    <p className="text-sm font-bold text-white">₹{opp.entry_price?.toFixed(2)}</p>
                                </div>
                                <div>
                                    <p className="text-xs text-slate-500">Potential Exit</p>
                                    <p className="text-sm font-bold text-white">₹{opp.potential_exit_price?.toFixed(2)}</p>
                                </div>
                                <div>
                                    <p className="text-xs text-slate-500">Potential P&L</p>
                                    <p className={`text-sm font-bold ${opp.potential_pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                        ₹{opp.potential_pnl?.toFixed(2)}
                                    </p>
                                </div>
                                <div>
                                    <p className="text-xs text-slate-500">Entry Score</p>
                                    <p className="text-sm font-bold text-blue-400">{opp.entry_score || 'N/A'}</p>
                                </div>
                            </div>

                            <div className="mt-4 pt-4 border-t border-slate-700">
                                <p className="text-xs text-slate-500 mb-1">Reason:</p>
                                <p className="text-sm text-slate-300">{opp.reason}</p>
                                {opp.blocking_condition && (
                                    <p className="text-xs text-yellow-400 mt-2">Blocked by: {opp.blocking_condition}</p>
                                )}
                            </div>
                        </div>
                    ))}
                </div>
            </div>
        </div>
    );
}

// Performance Tab
function PerformanceTab({ analytics }) {
    return (
        <div className="space-y-6">
            <div className="bg-slate-900/50 border border-slate-700 rounded-2xl p-6">
                <h2 className="text-2xl font-bold text-white mb-4">Performance Metrics</h2>
                <p className="text-slate-400">Advanced performance charts and metrics will be displayed here</p>
                {/* Add charts here using a charting library like recharts */}
            </div>
        </div>
    );
}

// Reusable Components
function MetricCard({ icon, label, value, color, trend }) {
    const colorClasses = {
        blue: 'from-blue-500/10 to-blue-600/5 border-blue-500/30',
        green: 'from-green-500/10 to-green-600/5 border-green-500/30',
        red: 'from-red-500/10 to-red-600/5 border-red-500/30',
        purple: 'from-purple-500/10 to-purple-600/5 border-purple-500/30',
        yellow: 'from-yellow-500/10 to-yellow-600/5 border-yellow-500/30'
    };

    return (
        <div className={`bg-gradient-to-br ${colorClasses[color]} border rounded-2xl p-6`}>
            <div className="flex items-center justify-between mb-4">
                {icon}
                {trend && (
                    trend === 'up' ? <TrendingUp className="text-green-400" size={20} /> : <TrendingDown className="text-red-400" size={20} />
                )}
            </div>
            <p className="text-sm text-slate-400 mb-1">{label}</p>
            <p className="text-2xl font-black text-white">{value}</p>
        </div>
    );
}

function StatCard({ title, value, subtitle, color }) {
    const colorClasses = {
        green: 'border-green-500/30 bg-green-500/5',
        red: 'border-red-500/30 bg-red-500/5',
        gray: 'border-slate-600/30 bg-slate-800/30'
    };

    return (
        <div className={`border ${colorClasses[color]} rounded-xl p-6`}>
            <h3 className="text-sm font-bold text-slate-400 mb-2">{title}</h3>
            <p className="text-3xl font-black text-white mb-1">{value}</p>
            <p className="text-xs text-slate-500">{subtitle}</p>
        </div>
    );
}

export default Analytics;
