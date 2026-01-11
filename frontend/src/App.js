import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom';
import axios from 'axios';
import { io } from 'socket.io-client';
import {
    TrendingUp, TrendingDown, Target, Activity, AlertTriangle, LogOut,
    CheckCircle, XCircle, Settings, User, FileText, BarChart3
} from 'lucide-react';

const API_URL = 'http://localhost:5000';

function App() {
    const [socket, setSocket] = useState(null);
    const [prices, setPrices] = useState({});
    const [positions, setPositions] = useState([]);
    const [marketData, setMarketData] = useState({
        NIFTY: { spot: 0, fut: 0, trend: 'NEUTRAL', pivots: null, atm_strike: 0 },
        BANKNIFTY: { spot: 0, fut: 0, trend: 'NEUTRAL', pivots: null, atm_strike: 0 }
    });
    const [vixData, setVixData] = useState(null);
    const [pcrData, setPcrData] = useState({ NIFTY: null, BANKNIFTY: null });
    const [signalAnalysis, setSignalAnalysis] = useState({ NIFTY: null, BANKNIFTY: null });
    const [systemHealth, setSystemHealth] = useState({ mode: 'PAPER', ws_connected: false, backend_connected: false });
    const [userProfile, setUserProfile] = useState(null);

    // WebSocket Connection
    useEffect(() => {
        const newSocket = io(API_URL);
        setSocket(newSocket);

        newSocket.on('connect', () => {
            console.log('✅ WebSocket Connected');
            setSystemHealth(prev => ({ ...prev, backend_connected: true }));
        });

        newSocket.on('disconnect', () => {
            setSystemHealth(prev => ({ ...prev, backend_connected: false }));
        });

        newSocket.on('price_update', (data) => {
            setPrices(prev => ({ ...prev, [data.symbol]: data.price }));
        });

        return () => newSocket.close();
    }, []);

    // Fetch System Health
    useEffect(() => {
        const fetchHealth = async () => {
            try {
                const res = await axios.get(`${API_URL}/health`);
                setSystemHealth(prev => ({
                    ...prev,
                    mode: res.data.mode,
                    ws_connected: res.data.ws_connected
                }));
            } catch (e) {
                setSystemHealth(prev => ({ ...prev, backend_connected: false }));
            }
        };
        fetchHealth();
        const interval = setInterval(fetchHealth, 5000);
        return () => clearInterval(interval);
    }, []);

    // Fetch User Profile
    useEffect(() => {
        const fetchProfile = async () => {
            try {
                const res = await axios.get(`${API_URL}/user-profile`);
                if (res.data.success) setUserProfile(res.data.user);
            } catch (e) { /* silent */ }
        };
        fetchProfile();
    }, []);

    // Fetch Positions
    useEffect(() => {
        const fetchPositions = async () => {
            try {
                const res = await axios.get(`${API_URL}/positions`);
                if (res.data.positions) setPositions(res.data.positions);
            } catch (e) { /* silent */ }
        };
        fetchPositions();
        const interval = setInterval(fetchPositions, 3000);
        return () => clearInterval(interval);
    }, []);

    // Fetch Risk Metrics
    useEffect(() => {
        const fetchMetrics = async () => {
            try {
                const [vixRes, niftyPcrRes, bnPcrRes] = await Promise.all([
                    axios.get(`${API_URL}/health/vix`),
                    axios.get(`${API_URL}/health/pcr?underlying=NIFTY`),
                    axios.get(`${API_URL}/health/pcr?underlying=BANKNIFTY`)
                ]);

                if (vixRes.data.status === 'OK') setVixData(vixRes.data);
                if (niftyPcrRes.data.status === 'OK') setPcrData(prev => ({ ...prev, NIFTY: niftyPcrRes.data }));
                if (bnPcrRes.data.status === 'OK') setPcrData(prev => ({ ...prev, BANKNIFTY: bnPcrRes.data }));
            } catch (e) { /* silent */ }
        };
        fetchMetrics();
        const interval = setInterval(fetchMetrics, 30000);
        return () => clearInterval(interval);
    }, []);

    // Fetch Market Analysis
    useEffect(() => {
        const fetchMarketAnalysis = async () => {
            try {
                const [niftyRes, bnRes] = await Promise.all([
                    axios.get(`${API_URL}/market-analysis/NIFTY`),
                    axios.get(`${API_URL}/market-analysis/BANKNIFTY`)
                ]);

                if (niftyRes.data.status === 'OK') {
                    setMarketData(prev => ({
                        ...prev,
                        NIFTY: {
                            fut: niftyRes.data.fut_price,
                            spot: niftyRes.data.spot_price,
                            trend: niftyRes.data.trend,
                            pivots: niftyRes.data.support_resistance,
                            atm_strike: niftyRes.data.atm_strike
                        }
                    }));
                }

                if (bnRes.data.status === 'OK') {
                    setMarketData(prev => ({
                        ...prev,
                        BANKNIFTY: {
                            fut: bnRes.data.fut_price,
                            spot: bnRes.data.spot_price,
                            trend: bnRes.data.trend,
                            pivots: bnRes.data.support_resistance,
                            atm_strike: bnRes.data.atm_strike
                        }
                    }));
                }
            } catch (e) { console.error('Market analysis error:', e); }
        };

        fetchMarketAnalysis();
        const interval = setInterval(fetchMarketAnalysis, 10000);
        return () => clearInterval(interval);
    }, []);

    // Fetch Signal Analysis
    useEffect(() => {
        const fetchSignalAnalysis = async () => {
            try {
                const [niftyRes, bnRes] = await Promise.all([
                    axios.get(`${API_URL}/signal-analysis/NIFTY`),
                    axios.get(`${API_URL}/signal-analysis/BANKNIFTY`)
                ]);

                if (niftyRes.data.status === 'OK') setSignalAnalysis(prev => ({ ...prev, NIFTY: niftyRes.data }));
                if (bnRes.data.status === 'OK') setSignalAnalysis(prev => ({ ...prev, BANKNIFTY: bnRes.data }));
            } catch (e) { console.error('Signal analysis error:', e); }
        };

        fetchSignalAnalysis();
        const interval = setInterval(fetchSignalAnalysis, 15000);
        return () => clearInterval(interval);
    }, []);

    const handleModeChange = async (newMode) => {
        try {
            await axios.post(`${API_URL}/set-mode`, { mode: newMode });
            setSystemHealth(prev => ({ ...prev, mode: newMode }));
        } catch (e) {
            alert('Failed to change mode');
        }
    };

    const handleLogout = () => {
        if (window.confirm('Are you sure you want to logout?')) {
            setUserProfile(null);
            // Optionally redirect or clear state
        }
    };

    return (
        <Router>
            <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 text-slate-100">
                <Routes>
                    <Route path="/" element={
                        <Dashboard
                            prices={prices}
                            marketData={marketData}
                            positions={positions}
                            vixData={vixData}
                            pcrData={pcrData}
                            signalAnalysis={signalAnalysis}
                            systemHealth={systemHealth}
                            userProfile={userProfile}
                            onModeChange={handleModeChange}
                            onLogout={handleLogout}
                        />
                    } />
                    <Route path="/reports" element={
                        <ReportsPage
                            systemHealth={systemHealth}
                            userProfile={userProfile}
                            onLogout={handleLogout}
                        />
                    } />
                </Routes>
            </div>
        </Router>
    );
}

function Dashboard({ prices, marketData, positions, vixData, pcrData, signalAnalysis, systemHealth, userProfile, onModeChange, onLogout }) {
    return (
        <div className="h-screen flex flex-col overflow-hidden">
            {/* Header with All Controls */}
            <Header
                systemHealth={systemHealth}
                userProfile={userProfile}
                onModeChange={onModeChange}
                onLogout={onLogout}
                vixData={vixData}
                pcrData={pcrData}
            />

            {/* Main Content */}
            <div className="flex-1 grid grid-cols-2 gap-4 p-4 overflow-hidden">
                {/* Left: NIFTY */}
                <div className="flex flex-col gap-4 overflow-y-auto">
                    <InstrumentPanel
                        symbol="NIFTY"
                        data={marketData.NIFTY}
                        prices={prices}
                        signalAnalysis={signalAnalysis.NIFTY}
                    />
                </div>

                {/* Right: BANKNIFTY */}
                <div className="flex flex-col gap-4 overflow-y-auto">
                    <InstrumentPanel
                        symbol="BANKNIFTY"
                        data={marketData.BANKNIFTY}
                        prices={prices}
                        signalAnalysis={signalAnalysis.BANKNIFTY}
                    />
                </div>
            </div>

            {/* Bottom: Active Positions */}
            <ActivePositionsBar positions={positions} prices={prices} />
        </div>
    );
}

function Header({ systemHealth, userProfile, onModeChange, onLogout, vixData, pcrData }) {
    const location = useLocation();

    return (
        <div className="bg-slate-900 border-b border-slate-700 px-6 py-3">
            <div className="flex items-center justify-between">
                {/* Left: Branding & Navigation */}
                <div className="flex items-center gap-6">
                    <div className="flex items-center gap-3">
                        <Activity className="text-blue-400" size={24} />
                        <h1 className="text-xl font-black bg-gradient-to-r from-blue-400 to-cyan-400 bg-clip-text text-transparent">
                            F&O TRADING TERMINAL
                        </h1>
                    </div>

                    {/* Navigation Menu */}
                    <nav className="flex items-center gap-2">
                        <Link
                            to="/"
                            className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-all ${location.pathname === '/'
                                ? 'bg-blue-500/20 border border-blue-500/50 text-blue-400'
                                : 'text-slate-400 hover:text-white hover:bg-slate-800'
                                }`}
                        >
                            <BarChart3 size={16} />
                            <span className="text-sm font-bold">Dashboard</span>
                        </Link>
                        <Link
                            to="/reports"
                            className={`flex items-center gap-2 px-4 py-2 rounded-lg transition-all ${location.pathname === '/reports'
                                ? 'bg-blue-500/20 border border-blue-500/50 text-blue-400'
                                : 'text-slate-400 hover:text-white hover:bg-slate-800'
                                }`}
                        >
                            <FileText size={16} />
                            <span className="text-sm font-bold">Reports</span>
                        </Link>
                    </nav>
                </div>

                {/* Center: System Status & Risk Metrics */}
                <div className="flex items-center gap-4">
                    {/* API Health */}
                    <div className="flex items-center gap-2 px-3 py-1.5 bg-slate-800 rounded-lg border border-slate-700">
                        {systemHealth.backend_connected ? (
                            <CheckCircle className="text-green-400" size={16} />
                        ) : (
                            <XCircle className="text-red-400" size={16} />
                        )}
                        <span className="text-xs font-bold text-slate-300">
                            API {systemHealth.backend_connected ? 'Online' : 'Offline'}
                        </span>
                    </div>

                    {/* WebSocket Health */}
                    <div className="flex items-center gap-2 px-3 py-1.5 bg-slate-800 rounded-lg border border-slate-700">
                        {systemHealth.ws_connected ? (
                            <CheckCircle className="text-green-400" size={16} />
                        ) : (
                            <XCircle className="text-red-400" size={16} />
                        )}
                        <span className="text-xs font-bold text-slate-300">
                            Markets {systemHealth.ws_connected ? 'Live' : 'Offline'}
                        </span>
                    </div>

                    {/* VIX */}
                    {vixData && (
                        <div className="px-3 py-1.5 bg-slate-800 rounded-lg border border-slate-700">
                            <span className="text-[10px] text-slate-500 font-bold">VIX</span>
                            <span className={`ml-2 font-mono font-bold ${vixData.regime === 'HIGH' ? 'text-red-400' :
                                vixData.regime === 'ELEVATED' ? 'text-orange-400' : 'text-green-400'
                                }`}>
                                {vixData.vix.toFixed(2)}
                            </span>
                        </div>
                    )}

                    {/* NIFTY PCR */}
                    {pcrData.NIFTY && (
                        <div className="px-3 py-1.5 bg-slate-800 rounded-lg border border-slate-700">
                            <span className="text-[10px] text-slate-500 font-bold">NFT PCR</span>
                            <span className={`ml-2 font-mono font-bold ${pcrData.NIFTY.bias === 'BULLISH' ? 'text-green-400' : 'text-red-400'
                                }`}>
                                {pcrData.NIFTY.pcr.toFixed(2)}
                            </span>
                        </div>
                    )}
                </div>

                {/* Right: Mode & User Controls */}
                <div className="flex items-center gap-3">
                    {/* Mode Selector */}
                    <div className="flex items-center gap-2 bg-slate-800 rounded-lg border border-slate-700 p-1">
                        <button
                            onClick={() => onModeChange('PAPER')}
                            className={`px-3 py-1 rounded text-xs font-bold transition-all ${systemHealth.mode === 'PAPER'
                                ? 'bg-blue-500 text-white'
                                : 'text-slate-400 hover:text-white'
                                }`}
                        >
                            PAPER
                        </button>
                        <button
                            onClick={() => onModeChange('LIVE')}
                            className={`px-3 py-1 rounded text-xs font-bold transition-all ${systemHealth.mode === 'LIVE'
                                ? 'bg-red-500 text-white'
                                : 'text-slate-400 hover:text-white'
                                }`}
                        >
                            LIVE
                        </button>
                    </div>

                    {/* User Info */}
                    {userProfile && (
                        <div className="flex items-center gap-2 px-3 py-1.5 bg-slate-800 rounded-lg border border-slate-700">
                            <User size={14} className="text-slate-400" />
                            <span className="text-xs font-bold text-slate-300">
                                {userProfile.name || userProfile.clientcode || 'User'}
                            </span>
                        </div>
                    )}

                    {/* Logout */}
                    <button
                        onClick={onLogout}
                        className="flex items-center gap-2 px-3 py-1.5 bg-red-500/20 border border-red-500/50 rounded-lg hover:bg-red-500/30 transition-all"
                    >
                        <LogOut size={14} className="text-red-400" />
                        <span className="text-xs font-bold text-red-400">Logout</span>
                    </button>
                </div>
            </div>
        </div>
    );
}

function InstrumentPanel({ symbol, data, prices, signalAnalysis }) {
    const atmStrike = data.atm_strike || 0;
    const ceKey = `${symbol}_${atmStrike}_CE`;
    const peKey = `${symbol}_${atmStrike}_PE`;
    const cePrice = prices[ceKey] || 0;
    const pePrice = prices[peKey] || 0;

    const TrendIcon = data.trend === 'BULLISH' ? TrendingUp : data.trend === 'BEARISH' ? TrendingDown : Target;
    const trendColor = data.trend === 'BULLISH' ? 'text-green-400' : data.trend === 'BEARISH' ? 'text-red-400' : 'text-yellow-400';

    return (
        <div className="space-y-4">
            {/* Header */}
            <div className="bg-gradient-to-r from-slate-800 to-slate-900 border border-slate-700 rounded-xl p-4">
                <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                        <h2 className="text-3xl font-black">{symbol}</h2>
                        <div className={`flex items-center gap-2 px-3 py-1 rounded-lg ${data.trend === 'BULLISH' ? 'bg-green-500/20 border border-green-500/50' :
                            data.trend === 'BEARISH' ? 'bg-red-500/20 border border-red-500/50' :
                                'bg-yellow-500/20 border border-yellow-500/50'
                            }`}>
                            <TrendIcon className={trendColor} size={18} />
                            <span className={`text-sm font-bold ${trendColor}`}>{data.trend}</span>
                        </div>
                    </div>
                    <div className="text-right">
                        <div className="text-xs text-slate-500 font-bold">FUTURES</div>
                        <div className="text-3xl font-mono font-black text-blue-400">
                            {data.fut > 0 ? data.fut.toFixed(2) : '---'}
                        </div>
                    </div>
                </div>
            </div>

            {/* Support & Resistance */}
            {data.pivots && (
                <div className="bg-slate-900/50 border border-slate-700 rounded-xl p-4">
                    <div className="text-sm font-bold text-slate-400 mb-3">SUPPORT & RESISTANCE</div>
                    <div className="grid grid-cols-5 gap-2">
                        <LevelCard label="R2" value={data.pivots.r2} type="resistance" />
                        <LevelCard label="R1" value={data.pivots.r1} type="resistance" />
                        <LevelCard label="PP" value={data.pivots.pp} type="pivot" />
                        <LevelCard label="S1" value={data.pivots.s1} type="support" />
                        <LevelCard label="S2" value={data.pivots.s2} type="support" />
                    </div>
                </div>
            )}

            {/* ATM Options */}
            <div className="bg-slate-900/50 border border-slate-700 rounded-xl p-4">
                <div className="text-sm font-bold text-slate-400 mb-3">ATM STRIKE: {atmStrike}</div>
                <div className="grid grid-cols-2 gap-4">
                    <OptionCard type="CALL" strike={atmStrike} premium={cePrice} trend={data.trend} />
                    <OptionCard type="PUT" strike={atmStrike} premium={pePrice} trend={data.trend} />
                </div>
            </div>

            {/* Signal Analysis */}
            {signalAnalysis && signalAnalysis.status === 'OK' && (
                <SignalAnalysisPanel analysis={signalAnalysis} />
            )}
        </div>
    );
}

function SignalAnalysisPanel({ analysis }) {
    const { conditions, verdict } = analysis;

    return (
        <div className="bg-slate-900/50 border border-slate-700 rounded-xl p-4">
            <div className="text-sm font-bold text-slate-400 mb-3">TRADING LOGIC ANALYSIS</div>

            {/* Conditions */}
            <div className="space-y-2 mb-4">
                {Object.entries(conditions).map(([key, cond]) => (
                    <div key={key} className="flex items-center justify-between py-2 px-3 bg-slate-800/50 rounded-lg">
                        <div className="flex items-center gap-2">
                            <span className={`font-bold ${cond.status === 'PASS' ? 'text-green-400' : 'text-red-400'}`}>
                                {cond.status === 'PASS' ? '✓' : '✗'}
                            </span>
                            <span className="text-xs text-slate-400 font-bold uppercase">
                                {key.replace(/_/g, ' ')}
                            </span>
                        </div>
                        <div className="flex items-center gap-2 text-xs">
                            <div className="text-right">
                                <div className="text-[10px] text-slate-600">Current</div>
                                <div className={`font-mono font-bold ${cond.status === 'PASS' ? 'text-green-400' : 'text-red-400'}`}>
                                    {typeof cond.current === 'number' ? cond.current.toFixed(2) : cond.current}
                                </div>
                            </div>
                            <span className="text-slate-600">→</span>
                            <div className="text-right">
                                <div className="text-[10px] text-slate-600">Required</div>
                                <div className="text-slate-400">{cond.required}</div>
                            </div>
                        </div>
                    </div>
                ))}
            </div>

            {/* Verdict */}
            <div className={`border rounded-xl p-4 ${verdict.action === 'BUY' ? 'bg-green-500/10 border-green-500/50' :
                verdict.action === 'SELL' ? 'bg-red-500/10 border-red-500/50' :
                    'bg-yellow-500/10 border-yellow-500/50'
                }`}>
                <div className="flex items-start justify-between mb-2">
                    <div>
                        <div className="text-xs font-bold text-slate-400">VERDICT</div>
                        <div className={`text-2xl font-black ${verdict.action === 'BUY' ? 'text-green-400' :
                            verdict.action === 'SELL' ? 'text-red-400' :
                                'text-yellow-400'
                            }`}>
                            {verdict.action}
                        </div>
                    </div>
                    <div className="text-right">
                        <div className="text-xs font-bold text-slate-400">CONFIDENCE</div>
                        <div className={`font-bold ${verdict.confidence === 'HIGH' ? 'text-green-400' :
                            verdict.confidence === 'MEDIUM' ? 'text-yellow-400' :
                                'text-red-400'
                            }`}>
                            {verdict.confidence}
                        </div>
                    </div>
                </div>
                <div className="text-sm text-slate-300 mb-2">{verdict.reason}</div>
                <div className="text-xs text-slate-500">
                    Passed: {verdict.passed_conditions}/{verdict.total_conditions}
                </div>
            </div>
        </div>
    );
}

function LevelCard({ label, value, type }) {
    const bgColor = type === 'resistance' ? 'bg-red-500/10 border-red-500/30' :
        type === 'support' ? 'bg-green-500/10 border-green-500/30' :
            'bg-blue-500/10 border-blue-500/30';
    const textColor = type === 'resistance' ? 'text-red-400' :
        type === 'support' ? 'text-green-400' : 'text-blue-400';

    return (
        <div className={`${bgColor} border rounded-lg p-2 text-center`}>
            <div className="text-[10px] font-bold text-slate-500">{label}</div>
            <div className={`text-sm font-mono font-bold ${textColor}`}>
                {value.toFixed(0)}
            </div>
        </div>
    );
}

function OptionCard({ type, strike, premium, trend }) {
    const isRecommended = (type === 'CALL' && trend === 'BULLISH') || (type === 'PUT' && trend === 'BEARISH');
    const bgGradient = type === 'CALL' ? 'from-green-500/5 to-green-500/0' : 'from-red-500/5 to-red-500/0';
    const borderColor = type === 'CALL' ? 'border-green-500/30' : 'border-red-500/30';
    const textColor = type === 'CALL' ? 'text-green-400' : 'text-red-400';
    const Icon = type === 'CALL' ? TrendingUp : TrendingDown;
    const target = premium > 0 ? premium * 2 : 0;

    return (
        <div className={`bg-gradient-to-br ${bgGradient} border ${borderColor} rounded-xl p-4 relative ${isRecommended ? 'ring-2 ring-yellow-500/50' : ''
            }`}>
            {isRecommended && (
                <div className="absolute -top-2 right-2 bg-yellow-500 text-black text-[8px] font-black px-2 py-0.5 rounded-full">
                    RECOMMENDED
                </div>
            )}
            <div className="flex items-start justify-between mb-3">
                <div>
                    <div className={`text-xs font-bold ${textColor}`}>{type}</div>
                    <div className="text-2xl font-black text-white">{strike}</div>
                </div>
                <Icon className={textColor} size={24} />
            </div>
            <div className="space-y-2">
                <div className="flex justify-between items-center">
                    <span className="text-xs text-slate-500 font-bold">PREMIUM</span>
                    <span className="text-2xl font-mono font-black text-white animate-pulse">
                        ₹{premium > 0 ? premium.toFixed(2) : '---'}
                    </span>
                </div>
                <div className="h-px bg-slate-700"></div>
                <div className="flex justify-between items-center">
                    <span className="text-xs text-slate-500 font-bold">TARGET</span>
                    <span className={`text-lg font-mono font-bold ${textColor}`}>
                        ₹{target > 0 ? target.toFixed(2) : '---'}
                    </span>
                </div>
            </div>
        </div>
    );
}

function ActivePositionsBar({ positions, prices }) {
    if (positions.length === 0) {
        return (
            <div className="bg-slate-900 border-t border-slate-700 px-6 py-3 text-center text-slate-500">
                No Active Positions
            </div>
        );
    }

    return (
        <div className="bg-slate-900 border-t border-slate-700 px-6 py-3">
            <div className="flex items-center gap-4 overflow-x-auto">
                {positions.map(pos => {
                    const ltp = prices[pos.trading_symbol] || pos.ltp || 0;
                    const pnl = ltp > 0 ? (ltp - pos.entry_price) * pos.qty : 0;
                    const pnlPct = pos.entry_price > 0 ? ((ltp - pos.entry_price) / pos.entry_price * 100) : 0;

                    return (
                        <div key={pos.id} className="flex items-center gap-4 px-4 py-2 bg-slate-800/50 rounded-lg border border-slate-700">
                            <div>
                                <div className="text-xs text-slate-500 font-bold">POSITION</div>
                                <div className="font-mono font-bold text-white">{pos.trading_symbol}</div>
                            </div>
                            <div className="h-8 w-px bg-slate-700"></div>
                            <div>
                                <div className="text-xs text-slate-500 font-bold">ENTRY</div>
                                <div className="font-mono text-slate-300">₹{pos.entry_price}</div>
                            </div>
                            <div className="h-8 w-px bg-slate-700"></div>
                            <div>
                                <div className="text-xs text-slate-500 font-bold">LTP</div>
                                <div className="font-mono text-blue-400 font-bold animate-pulse">₹{ltp.toFixed(2)}</div>
                            </div>
                            <div className="h-8 w-px bg-slate-700"></div>
                            <div>
                                <div className="text-xs text-slate-500 font-bold">P&L</div>
                                <div className={`font-mono font-black ${pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                    {pnl >= 0 ? '+' : ''}₹{pnl.toFixed(2)} ({pnlPct.toFixed(1)}%)
                                </div>
                            </div>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

function ReportCard({ report, onDownload }) {
    const [expanded, setExpanded] = useState(false);
    const [trades, setTrades] = useState([]);
    const [loadingTrades, setLoadingTrades] = useState(false);

    const fetchTrades = async () => {
        if (trades.length > 0) {
            setExpanded(!expanded);
            return;
        }

        setLoadingTrades(true);
        try {
            const res = await axios.get(`${API_URL}/trades?date=${report.date}`);
            if (res.data.trades) {
                setTrades(res.data.trades);
                setExpanded(true);
            }
        } catch (e) {
            console.error('Failed to fetch trades:', e);
        } finally {
            setLoadingTrades(false);
        }
    };

    return (
        <div className="bg-slate-900/50 border border-slate-700 rounded-xl overflow-hidden">
            {/* Summary Header */}
            <div className="p-6">
                <div className="flex items-start justify-between mb-4">
                    <div>
                        <h3 className="text-2xl font-black text-white mb-1">{report.date}</h3>
                        <p className="text-sm text-slate-500">{report.trades} trades</p>
                    </div>
                    <div className={`px-4 py-2 rounded-lg text-lg font-bold ${report.pnl >= 0
                        ? 'bg-green-500/20 text-green-400'
                        : 'bg-red-500/20 text-red-400'
                        }`}>
                        {report.pnl >= 0 ? '+' : ''}₹{report.pnl.toFixed(2)}
                    </div>
                </div>

                {/* Metrics Grid */}
                <div className="grid grid-cols-3 gap-4 mb-4">
                    <div className="bg-slate-800/50 rounded-lg p-3">
                        <div className="text-xs text-slate-500 font-bold mb-1">WIN RATE</div>
                        <div className="text-xl font-bold text-blue-400">{report.winRate}%</div>
                    </div>
                    <div className="bg-slate-800/50 rounded-lg p-3">
                        <div className="text-xs text-slate-500 font-bold mb-1">MAX PROFIT</div>
                        <div className="text-xl font-bold text-green-400">₹{report.maxProfit}</div>
                    </div>
                    <div className="bg-slate-800/50 rounded-lg p-3">
                        <div className="text-xs text-slate-500 font-bold mb-1">MAX LOSS</div>
                        <div className="text-xl font-bold text-red-400">₹{report.maxLoss}</div>
                    </div>
                </div>

                {/* Action Buttons */}
                <div className="flex gap-2">
                    <button
                        onClick={fetchTrades}
                        className="flex-1 bg-slate-800 border border-slate-600 text-white py-2 rounded-lg hover:bg-slate-700 transition-all font-bold text-sm flex items-center justify-center gap-2"
                    >
                        {loadingTrades ? 'Loading...' : expanded ? '▼ Hide Trades' : '▶ View Trades'}
                    </button>
                    <button
                        onClick={() => onDownload(report.date)}
                        className="flex-1 bg-blue-500/20 border border-blue-500/50 text-blue-400 py-2 rounded-lg hover:bg-blue-500/30 transition-all font-bold text-sm"
                    >
                        Download CSV
                    </button>
                </div>
            </div>

            {/* Expandable Trades Table */}
            {expanded && trades.length > 0 && (
                <div className="border-t border-slate-700 bg-slate-950/50">
                    <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                            <thead className="bg-slate-900 text-slate-400 font-bold uppercase text-xs">
                                <tr>
                                    <th className="px-4 py-3 text-left">Date</th>
                                    <th className="px-4 py-3 text-left">Time</th>
                                    <th className="px-4 py-3 text-left">Symbol</th>
                                    <th className="px-4 py-3 text-left">Side</th>
                                    <th className="px-4 py-3 text-right">Entry</th>
                                    <th className="px-4 py-3 text-right">Exit</th>
                                    <th className="px-4 py-3 text-right">P&L</th>
                                    <th className="px-4 py-3 text-center">Status</th>
                                    <th className="px-4 py-3 text-left">Reason</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-800">
                                {trades.map((trade, idx) => (
                                    <tr key={idx} className="hover:bg-slate-800/30 transition-colors">
                                        <td className="px-4 py-3 font-mono text-xs text-slate-400">
                                            {trade.date || report.date}
                                        </td>
                                        <td className="px-4 py-3 font-mono text-xs text-slate-400">
                                            {trade.time ? new Date(trade.time).toLocaleTimeString() : '-'}
                                        </td>
                                        <td className="px-4 py-3 font-medium text-white">{trade.symbol}</td>
                                        <td className="px-4 py-3">
                                            <span className={`px-2 py-1 rounded text-xs font-bold ${trade.side === 'BUY' ? 'bg-blue-500/20 text-blue-400' : 'bg-orange-500/20 text-orange-400'
                                                }`}>
                                                {trade.side}
                                            </span>
                                        </td>
                                        <td className="px-4 py-3 text-right font-mono text-slate-300">
                                            ₹{trade.entry ? trade.entry.toFixed(2) : '-'}
                                        </td>
                                        <td className="px-4 py-3 text-right font-mono text-slate-300">
                                            ₹{trade.exit ? trade.exit.toFixed(2) : '-'}
                                        </td>
                                        <td className={`px-4 py-3 text-right font-mono font-bold ${trade.pnl >= 0 ? 'text-green-400' : 'text-red-400'
                                            }`}>
                                            {trade.pnl ? `₹${trade.pnl.toFixed(2)}` : '-'}
                                        </td>
                                        <td className="px-4 py-3 text-center">
                                            <span className={`px-2 py-1 rounded text-xs font-bold ${trade.status === 'CLOSED' ? 'bg-slate-700 text-slate-300' : 'bg-blue-900/40 text-blue-400'
                                                }`}>
                                                {trade.status}
                                            </span>
                                        </td>
                                        <td className="px-4 py-3 text-xs text-slate-400">{trade.reason || '-'}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </div>
            )}
        </div>
    );
}

function ReportsPage({ systemHealth, userProfile, onLogout }) {
    const [reports, setReports] = useState([]);
    const [loading, setLoading] = useState(false);
    const [startDate, setStartDate] = useState('');
    const [endDate, setEndDate] = useState('');

    useEffect(() => {
        fetchReports();
    }, []);

    const fetchReports = async () => {
        setLoading(true);
        try {
            let url = `${API_URL}/reports`;

            // Add date filters if provided
            const params = new URLSearchParams();
            if (startDate) params.append('start_date', startDate);
            if (endDate) params.append('end_date', endDate);

            if (params.toString()) {
                url += `?${params.toString()}`;
            }

            const res = await axios.get(url);
            if (res.data.reports) {
                setReports(res.data.reports);
            }
        } catch (e) {
            console.error('Failed to fetch reports:', e);
        } finally {
            setLoading(false);
        }
    };

    const downloadReport = async (date) => {
        try {
            const res = await axios.get(`${API_URL}/download-report?date=${date}`, {
                responseType: 'blob'
            });
            const url = window.URL.createObjectURL(new Blob([res.data]));
            const link = document.createElement('a');
            link.href = url;
            link.setAttribute('download', `trade_report_${date}.csv`);
            document.body.appendChild(link);
            link.click();
            link.remove();
        } catch (e) {
            alert('Failed to download report');
        }
    };

    const handleFilter = () => {
        fetchReports();
    };

    const handleReset = () => {
        setStartDate('');
        setEndDate('');
        // Fetch all reports (last 30 days default)
        setTimeout(() => fetchReports(), 100);
    };

    return (
        <div className="h-screen flex flex-col overflow-hidden">
            {/* Header */}
            <Header
                systemHealth={systemHealth}
                userProfile={userProfile}
                onModeChange={() => { }}
                onLogout={onLogout}
                vixData={null}
                pcrData={{ NIFTY: null, BANKNIFTY: null }}
            />

            {/* Reports Content */}
            <div className="flex-1 p-6 overflow-y-auto">
                <div className="max-w-7xl mx-auto">
                    <div className="mb-6">
                        <h2 className="text-3xl font-black text-white mb-2">Trading Reports</h2>
                        <p className="text-slate-400">View and download historical trading performance</p>
                    </div>

                    {/* Date Range Filter */}
                    <div className="bg-slate-900/50 border border-slate-700 rounded-xl p-4 mb-6">
                        <div className="flex flex-wrap items-end gap-4">
                            <div className="flex-1 min-w-[200px]">
                                <label className="block text-xs font-bold text-slate-400 mb-2">START DATE</label>
                                <input
                                    type="date"
                                    value={startDate}
                                    onChange={(e) => setStartDate(e.target.value)}
                                    className="w-full bg-slate-800 border border-slate-600 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-blue-500 transition-all"
                                />
                            </div>
                            <div className="flex-1 min-w-[200px]">
                                <label className="block text-xs font-bold text-slate-400 mb-2">END DATE</label>
                                <input
                                    type="date"
                                    value={endDate}
                                    onChange={(e) => setEndDate(e.target.value)}
                                    className="w-full bg-slate-800 border border-slate-600 rounded-lg px-4 py-2 text-white focus:outline-none focus:border-blue-500 transition-all"
                                />
                            </div>
                            <div className="flex gap-2">
                                <button
                                    onClick={handleFilter}
                                    className="px-6 py-2 bg-blue-500 hover:bg-blue-600 text-white font-bold rounded-lg transition-all"
                                >
                                    Filter
                                </button>
                                <button
                                    onClick={handleReset}
                                    className="px-6 py-2 bg-slate-700 hover:bg-slate-600 text-white font-bold rounded-lg transition-all"
                                >
                                    Reset
                                </button>
                            </div>
                        </div>
                    </div>

                    {loading ? (
                        <div className="text-center py-12">
                            <div className="text-slate-400">Loading reports...</div>
                        </div>
                    ) : reports.length === 0 ? (
                        <div className="bg-slate-900/50 border border-slate-700 rounded-xl p-12 text-center">
                            <FileText className="mx-auto mb-4 text-slate-600" size={48} />
                            <h3 className="text-xl font-bold text-slate-400 mb-2">No Reports Available</h3>
                            <p className="text-slate-500">Reports will appear here once trading begins</p>
                        </div>
                    ) : (
                        <div className="space-y-4">
                            {reports.map((report, idx) => (
                                <ReportCard
                                    key={idx}
                                    report={report}
                                    onDownload={downloadReport}
                                />
                            ))}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}

export default App;
