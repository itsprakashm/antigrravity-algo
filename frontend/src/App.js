
import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link } from 'react-router-dom';
import { Activity, Settings, Database, Play, Pause, RefreshCw, LogIn, Download, Wifi, WifiOff, FileText, Compass, AlertCircle } from 'lucide-react';
import axios from 'axios';
import io from 'socket.io-client';
import Login from './Login';
import Reports from './Reports';
import MarketTrend from './MarketTrend';
import SignalExplanation from './SignalExplanation';

const API_URL = 'http://localhost:5000';

function App() {
    const [status, setStatus] = useState('DISCONNECTED');
    const [mode, setMode] = useState('PAPER');
    const [prices, setPrices] = useState({ NIFTY: 0, BANKNIFTY: 0 });
    const [userProfile, setUserProfile] = useState(null);
    const [socket, setSocket] = useState(null);
    const [isDownloading, setIsDownloading] = useState(false);
    const [socketError, setSocketError] = useState(null);
    const [signalStatus, setSignalStatus] = useState(null);

    useEffect(() => {
        // Initialize Socket.IO connection inside component
        console.log('🔌 Initializing WebSocket connection...');

        // Direct connection to Backend (CORS allowed in app.py)
        const newSocket = io(API_URL, {
            transports: ['websocket'], // Force websocket to avoid polling issues
            upgrade: false,
            reconnection: true,
            reconnectionDelay: 500,
            reconnectionAttempts: 10
        });

        setSocketError(null);
        setSocket(newSocket);

        // WebSocket Listeners - Set up immediately after creation
        newSocket.on('connect', () => {
            console.log('✅ WS Connected - Socket ID:', newSocket.id);
            setStatus('CONNECTED');
            setSocketError(null);
        });

        newSocket.on('disconnect', (reason) => {
            console.log('❌ WS Disconnected - Reason:', reason);
            setStatus('DISCONNECTED');
        });

        newSocket.on('connect_error', (error) => {
            console.error('❌ WS Connection Error:', error);
            setSocketError(error.message);
            setStatus('DISCONNECTED');
        });

        newSocket.on('price_update', (data) => {
            // ... existing price update logic ... (implicit in replacement if I could range larger, but I'll stick to targeted)
            console.log('📊 [WS] Price Update Received:', data);
            if (data && data.symbol && typeof data.price === 'number') {
                console.log(`✅ [WS] Updating ${data.symbol}: ${data.price}`);
                setPrices(prev => {
                    const updated = {
                        ...prev,
                        [data.symbol]: data.price,
                        // Backward compatibility for Header/Marquee
                        ...(data.symbol === 'NIFTY_FUT' ? { NIFTY: data.price } : {}),
                        ...(data.symbol === 'BANKNIFTY_FUT' ? { BANKNIFTY: data.price } : {}),
                        _timestamp: Date.now()
                    };
                    return updated;
                });
            }
        });

        // Cleanup
        return () => {
            if (newSocket) newSocket.close();
        };
    }, []);



    // Effect for Health Check (Polling) - Paused when downloading
    useEffect(() => {
        if (isDownloading) return;

        const interval = setInterval(async () => {
            try {
                const res = await axios.get(`${API_URL}/health`);
                setMode(res.data.mode);
                if (status === 'DISCONNECTED') {
                    setStatus('CONNECTED');
                }
            } catch (e) {
                setStatus('DISCONNECTED');
            }
        }, 5000);

        return () => clearInterval(interval);
    }, [isDownloading, status]);

    // Effect for User Profile - Using polling or initial load
    useEffect(() => {
        const fetchProfile = async () => {
            try {
                const res = await axios.get(`${API_URL}/user-profile`);
                if (res.data.success) {
                    setUserProfile(res.data.user);
                }
            } catch (e) {
                // Not logged in yet
            }
        };
        if (!isDownloading) fetchProfile();
    }, []);

    // Effect for Signal Status (Lifted from Dashboard)
    useEffect(() => {
        const fetchSignal = async () => {
            try {
                const res = await axios.get(`${API_URL}/signal-status`);
                setSignalStatus(res.data);
            } catch (e) {
                // minor error
            }
        };
        fetchSignal();
        const interval = setInterval(fetchSignal, 2000);
        return () => clearInterval(interval);
    }, []);

    const handleDownload = async () => {
        setIsDownloading(true);
        const prevStatus = status;
        setStatus('DOWNLOADING...');

        try {
            const res = await axios.post(`${API_URL}/download-tokens`);
            alert(res.data.message);
        } catch (e) {
            alert("Download Failed");
        } finally {
            setIsDownloading(false);
            setStatus(prevStatus === 'DOWNLOADING...' ? 'CONNECTED' : prevStatus);
        }
    };

    const handleLogout = async () => {
        if (window.confirm("Are you sure you want to logout?")) {
            setUserProfile(null);
            setPrices({ NIFTY: 0, BANKNIFTY: 0 });
            alert("Logged out successfully");
            window.location.reload();
        }
    };

    const handleModeChange = async (e) => {
        const newMode = e.target.value;
        if (newMode === 'LIVE' && !window.confirm("⚠️ WARNING: Switching to LIVE Trading Mode. Real orders will be placed. Continue?")) {
            return;
        }
        try {
            await axios.post(`${API_URL}/set-mode`, { mode: newMode });
            setMode(newMode);
        } catch (err) {
            alert("Failed to change mode");
        }
    };

    return (
        <Router>
            <div className="min-h-screen bg-slate-900 text-slate-100 font-sans selection:bg-blue-500 selection:text-white flex flex-col">

                {/* Market Marquee */}
                <MarketTrend prices={prices} signalStatus={signalStatus} />

                {/* Header */}
                <header className="bg-slate-800 border-b border-slate-700 px-6 py-4 flex justify-between items-center shadow-lg sticky top-0 z-50">
                    <div className="flex items-center space-x-3">
                        <div className="bg-blue-600 p-2 rounded-lg shadow-lg shadow-blue-500/20">
                            <Activity className="text-white" size={24} />
                        </div>
                        <span className="text-2xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-indigo-400">
                            AlgoProd
                        </span>
                    </div>
                    <div className="flex items-center space-x-6">
                        <div className="hidden md:flex items-center space-x-6 text-sm font-mono bg-slate-900/50 px-4 py-2 rounded-lg border border-slate-700">
                            <div className="flex flex-col">
                                <span className="text-xs text-slate-500">NIFTY</span>
                                <span className={`font-bold ${Number(prices.NIFTY) > 0 ? 'text-green-400' : 'text-slate-400'}`}>
                                    {prices.NIFTY ? Number(prices.NIFTY).toFixed(2) : '---'}
                                </span>
                            </div>
                            <div className="w-px h-8 bg-slate-700"></div>
                            <div className="flex flex-col">
                                <span className="text-xs text-slate-500">BANKNIFTY</span>
                                <span className={`font-bold ${Number(prices.BANKNIFTY) > 0 ? 'text-green-400' : 'text-slate-400'}`}>
                                    {prices.BANKNIFTY ? Number(prices.BANKNIFTY).toFixed(2) : '---'}
                                </span>
                            </div>
                        </div>

                        {userProfile && (
                            <div className="hidden md:flex items-center space-x-2 text-sm bg-slate-900/50 px-4 py-2 rounded-lg border border-slate-700">
                                <div className="w-8 h-8 bg-gradient-to-br from-blue-500 to-indigo-600 rounded-full flex items-center justify-center text-white font-bold">
                                    {userProfile.name?.charAt(0) || 'U'}
                                </div>
                                <div className="flex flex-col">
                                    <span className="font-medium text-slate-200">{userProfile.name || 'User'}</span>
                                    <span className="text-xs text-slate-500">{userProfile.clientcode || userProfile.email}</span>
                                </div>
                            </div>
                        )}
                        <div className={`relative px-3 py-1 rounded-full text-xs font-bold tracking-wider border flex items-center space-x-2 transition-colors ${mode === 'LIVE' ? 'bg-red-950 text-red-400 border-red-900 hover:bg-red-900' : 'bg-emerald-950 text-emerald-400 border-emerald-900 hover:bg-emerald-900'
                            }`}>
                            <div className={`w-2 h-2 rounded-full animate-pulse ${mode === 'LIVE' ? 'bg-red-500' : 'bg-emerald-500'}`}></div>
                            <select
                                value={mode}
                                onChange={handleModeChange}
                                className="bg-transparent outline-none appearance-none cursor-pointer uppercase font-bold pr-4 z-10"
                                style={{ color: 'inherit' }}
                            >
                                <option value="PAPER" className="bg-slate-900 text-emerald-400">PAPER MODE</option>
                                <option value="LIVE" className="bg-slate-900 text-red-400">LIVE MODE</option>
                            </select>
                            {/* Chevron for indication visually overlayed or just implicit by cursor */}
                        </div>

                        <div className="flex items-center text-xs text-slate-500">
                            {status === 'CONNECTED' ? <Wifi className="text-green-500" size={16} /> : <WifiOff className="text-red-500" size={16} />}
                        </div>
                    </div>
                </header>

                {/* Action Bar */}
                <div className="container mx-auto mt-8 px-6">
                    <div className="bg-slate-800/50 p-4 rounded-xl border border-slate-700 flex flex-wrap gap-4 items-center justify-between backdrop-blur-sm">
                        <div className="flex items-center gap-4">
                            {!userProfile ? (
                                <Link to="/login" className="flex items-center px-4 py-2 bg-blue-600 hover:bg-blue-700 rounded-lg text-sm font-medium transition shadow-lg shadow-blue-500/20 active:scale-95">
                                    <LogIn size={16} className="mr-2" /> Login
                                </Link>
                            ) : (
                                <div className="flex items-center gap-2">
                                    <span className="text-green-400 text-xs font-bold px-2 py-1 bg-green-900/30 rounded border border-green-800">
                                        ● ONLINE
                                    </span>
                                    <button onClick={handleLogout} className="flex items-center px-3 py-1 bg-red-900/30 hover:bg-red-900/50 text-red-400 rounded-lg text-xs font-bold transition border border-red-800 ml-2">
                                        Logout
                                    </button>
                                </div>
                            )}
                            <button onClick={handleDownload} className="flex items-center px-4 py-2 bg-slate-700 hover:bg-slate-600 rounded-lg text-sm font-medium transition border border-slate-600 active:scale-95">
                                <Download size={16} className="mr-2" /> Scrip Master
                            </button>
                        </div>
                        <div className="flex items-center gap-4">
                            <Link to="/" className="flex items-center px-4 py-2 text-slate-400 hover:text-white hover:bg-slate-700 rounded-lg text-sm font-medium transition">
                                <Activity size={16} className="mr-2" /> Dashboard
                            </Link>
                            <Link to="/signal-explanation" className="flex items-center px-4 py-2 text-slate-400 hover:text-white hover:bg-slate-700 rounded-lg text-sm font-medium transition">
                                <AlertCircle size={16} className="mr-2" /> Why Trade?
                            </Link>
                            <Link to="/reports" className="flex items-center px-4 py-2 text-slate-400 hover:text-white hover:bg-slate-700 rounded-lg text-sm font-medium transition">
                                <FileText size={16} className="mr-2" /> Reports
                            </Link>
                            <Link to="/backtest" className="flex items-center px-4 py-2 text-slate-400 hover:text-white hover:bg-slate-700 rounded-lg text-sm font-medium transition">
                                <Database size={16} className="mr-2" /> Backtest
                            </Link>
                        </div>
                    </div>
                </div>

                {/* Main Content */}
                <div className="container mx-auto p-6">
                    <Routes>
                        <Route path="/" element={<Dashboard prices={prices} signalStatus={signalStatus} />} />
                        <Route path="/login" element={<Login />} />
                        <Route path="/signal-explanation" element={<SignalExplanation />} />
                        <Route path="/reports" element={<Reports />} />
                        <Route path="/backtest" element={<Backtest />} />
                    </Routes>
                </div>
            </div>

            {/* Debug Footer */}
            <div className="fixed bottom-0 w-full bg-black/80 text-green-500 text-[10px] items-center px-2 py-1 flex justify-between font-mono z-50">
                <span>
                    STATUS: {status}
                    {socketError && <span className="text-red-400 font-bold ml-2">ERR: {socketError}</span>}
                    | SOCKET: {socket?.connected ? `✓ ${socket.id}` : '✗ DISCONNECTED'}
                </span>
                <span>NIFTY: {JSON.stringify(prices.NIFTY)} | BANKNIFTY: {JSON.stringify(prices.BANKNIFTY)}</span>
            </div>
        </Router>
    );
}

function Dashboard({ prices, signalStatus }) {
    // signalStatus is now a dictionary { 'NIFTY': {...}, 'BANKNIFTY': {...} }

    // State for Positions
    const [positions, setPositions] = useState([]);
    const [totalPnL, setTotalPnL] = useState(0);

    // Fetch Positions Periodic
    useEffect(() => {
        const fetchPositions = async () => {
            try {
                // In PROD, use actual backend URL or relative path if proxy setup
                const res = await axios.get(`${API_URL}/positions`);
                if (res.status === 200 && res.data.positions) {
                    setPositions(res.data.positions);
                    setTotalPnL(res.data.today_pnl || 0);
                }
            } catch (e) {
                console.error("Positions Fetch Error", e);
            }
        };

        fetchPositions();
        const interval = setInterval(fetchPositions, 5000);
        return () => clearInterval(interval);
    }, []);

    const renderSignalCard = (symbol, signal) => {
        const direction = signal?.direction || 'NONE';
        const timestamp = signal?.timestamp || '--:--:--';
        const source = signal?.source || 'Supertrend + RSI + Volume';
        const targets = signal?.targets || {};
        const recommendation = signal?.recommendation;

        let colorClass = 'text-slate-500';
        let bgClass = 'bg-slate-800/50';
        if (direction === 'BUY') {
            colorClass = 'text-green-400';
            bgClass = 'bg-green-900/20 border-green-900/50';
        } else if (direction === 'SELL') {
            colorClass = 'text-red-400';
            bgClass = 'bg-red-900/20 border-red-900/50';
        }

        return (
            <div key={symbol} className="bg-slate-800 rounded-2xl border border-slate-700 shadow-xl overflow-hidden mb-6 last:mb-0">
                <div className="p-6 border-b border-slate-700 flex justify-between items-center bg-slate-800/80 backdrop-blur">
                    <h2 className="text-lg font-bold flex items-center text-slate-200">
                        <Activity className="mr-2 text-blue-400" size={20} /> {symbol} Signal Feed
                    </h2>
                    <span className="text-xs text-slate-500 flex items-center">
                        <span className={`w-2 h-2 ${direction !== 'NONE' ? 'bg-green-500' : 'bg-slate-500'} rounded-full mr-2 animate-pulse`}></span>
                        {direction !== 'NONE' ? 'Signal Active' : 'Scanning'}
                    </span>
                </div>
                <div className="p-8">
                    <div className={`rounded-xl border border-dashed p-8 flex flex-col items-center justify-center transition-all ${bgClass} ${direction !== 'NONE' ? 'border-solid border-2' : 'border-slate-800'}`}>

                        <div className="w-full flex justify-between items-start mb-2 px-4">
                            <div className="flex flex-col items-start">
                                <span className="text-[10px] uppercase font-bold tracking-widest text-slate-500">Signal Source</span>
                                <span className="text-sm font-medium text-slate-300">{source}</span>
                            </div>
                            <div className="flex flex-col items-end">
                                <span className="text-[10px] uppercase font-bold tracking-widest text-slate-500">Last Check</span>
                                <span className="font-mono text-sm text-slate-400">{timestamp}</span>
                            </div>
                        </div>

                        {/* Trade Recommendation Alert */}
                        {direction !== 'NONE' && recommendation && (
                            <div className="w-full my-4 bg-blue-900/30 border border-blue-500/30 rounded-lg p-4 flex items-center justify-between shadow-lg">
                                <div>
                                    <span className="text-[10px] text-blue-400 uppercase font-bold block mb-1">Trade Recommendation</span>
                                    <span className="text-xl font-mono font-bold text-white tracking-tight">{recommendation.instrument}</span>
                                </div>
                                <div className="text-right">
                                    <span className="text-[10px] text-slate-400 block mb-1">Strike Selection</span>
                                    <span className="text-sm font-mono text-slate-200 bg-slate-700 px-2 py-1 rounded">
                                        {recommendation.strike} {recommendation.type}
                                    </span>
                                </div>
                            </div>
                        )}

                        {/* Target Range Display */}
                        {targets && targets.current > 0 && (
                            <div className="my-6 w-full px-8">
                                <div className="bg-slate-900/40 rounded-lg p-4 border border-slate-700/50 flex justify-between items-center relative overflow-hidden">

                                    {/* Left: Support (S1) */}
                                    <div className="text-center z-10 flex flex-col">
                                        <span className="text-[10px] text-slate-500 uppercase font-bold block mb-1">Support (S1)</span>
                                        <span className="text-xl font-mono font-bold text-red-400">
                                            {targets.s1?.toFixed(0) || '--'}
                                        </span>
                                        <span className="text-[9px] text-slate-600 mt-1">S2: {targets.s2?.toFixed(0)}</span>
                                    </div>

                                    {/* Center: Pivot & Current */}
                                    <div className="flex flex-col items-center z-10">
                                        <span className="text-[9px] text-slate-500 uppercase tracking-widest mb-1">Pivot Point</span>
                                        <span className="text-lg font-mono font-bold text-slate-300 mb-2">{targets.pivot?.toFixed(0)}</span>

                                        <div className="h-1 w-24 bg-slate-700 rounded-full relative">
                                            <div className="absolute top-1/2 left-1/2 transform -translate-x-1/2 -translate-y-1/2 w-3 h-3 bg-blue-500 rounded-full shadow-lg shadow-blue-500/50"></div>
                                        </div>
                                        <span className={`text-xs font-mono font-bold mt-1 transition-colors ${prices[symbol] > 0 ? 'text-blue-300' : 'text-slate-500'}`}>
                                            LTP: {prices[symbol] ? Number(prices[symbol]).toFixed(2) : (targets.current?.toFixed(2) || '---')}
                                        </span>
                                    </div>

                                    {/* Right: Resistance (R1) */}
                                    <div className="text-center z-10 flex flex-col">
                                        <span className="text-[10px] text-slate-500 uppercase font-bold block mb-1">Resist (R1)</span>
                                        <span className="text-xl font-mono font-bold text-green-400">
                                            {targets.r1?.toFixed(0) || '--'}
                                        </span>
                                        <span className="text-[9px] text-slate-600 mt-1">R2: {targets.r2?.toFixed(0)}</span>
                                    </div>
                                </div>
                            </div>
                        )}

                        <div className="my-8 text-center">
                            <span className="text-xs uppercase font-bold tracking-widest text-slate-600 mb-2 block">Current Direction</span>
                            <div className={`text-6xl font-black tracking-tighter ${colorClass}`}>
                                {direction}
                            </div>
                        </div>


                        {signal?.details && (
                            <div className="w-full grid grid-cols-3 gap-4 mt-4 pt-4 border-t border-slate-700/50">
                                <div className="text-center">
                                    <span className="text-[10px] text-slate-500 uppercase">RSI</span>
                                    <div className="font-mono font-bold text-slate-300">
                                        {signal.details.rsi_filter?.rsi?.toFixed(2) || '---'}
                                    </div>
                                    <span className="text-[9px] text-slate-500">
                                        {signal.details.rsi_filter?.rsistatus || 'Neutral'}
                                    </span>
                                </div>
                                <div className="text-center">
                                    <span className="text-[10px] text-slate-500 uppercase">Trend (15m)</span>
                                    <div className={`font-mono font-bold ${signal.details.trend_alignment?.['15m'] === 'BULL' ? 'text-green-400' : 'text-red-400'}`}>
                                        {signal.details.trend_alignment?.['15m'] || '---'}
                                    </div>
                                    <span className="text-[9px] text-slate-500">
                                        Status: {signal.details.trend_alignment?.status}
                                    </span>
                                </div>
                                <div className="text-center">
                                    <span className="text-[10px] text-slate-500 uppercase">Volume</span>
                                    <div className="font-mono font-bold text-slate-300">
                                        {signal.details.volume_expansion?.volume?.toFixed(0) || '---'}
                                    </div>
                                    <span className={`text-[9px] ${signal.details.volume_expansion?.status === 'PASS' ? 'text-green-500' : 'text-orange-500'}`}>
                                        {signal.details.volume_expansion?.status === 'PASS' ? 'High Vol' : 'Low Vol'}
                                    </span>
                                </div>
                            </div>
                        )}

                        {direction === 'NONE' && (
                            <p className="text-sm mt-4 opacity-60 text-slate-500">Waiting for setup alignment...</p>
                        )}
                    </div>
                </div>
            </div>
        );
    };

    const hasSignals = signalStatus && Object.keys(signalStatus).length > 0;

    return (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
            {/* Signals Panel Section */}
            <div className="lg:col-span-2 flex flex-col">
                {hasSignals ? (
                    Object.entries(signalStatus).map(([symbol, signal]) => renderSignalCard(symbol, signal))
                ) : (
                    <div className="bg-slate-800 rounded-2xl border border-slate-700 p-8 text-center text-slate-500">
                        Initializing Signal Feed...
                    </div>
                )}
            </div>

            {/* Middle Col: ATM Monitor (NEW) */}
            <div className="flex flex-col gap-6">
                <div className="bg-slate-800 rounded-2xl border border-slate-700 shadow-xl overflow-hidden">
                    <div className="p-6 border-b border-slate-700 bg-slate-900/50">
                        <h2 className="text-lg font-bold flex items-center text-slate-200">
                            <Activity className="mr-2 text-blue-400" size={20} /> ATM Live Monitor
                        </h2>
                    </div>
                    <div className="p-4 space-y-4">
                        {['NIFTY', 'BANKNIFTY'].map(sym => {
                            // Find ATM keys in prices
                            const atmKeys = Object.keys(prices).filter(k => k.startsWith(sym) && (k.endsWith('_CE') || k.endsWith('_PE')));
                            const futPrice = prices[sym + '_FUT'] || prices[sym] || 0;

                            return (
                                <div key={sym} className="bg-slate-900/50 rounded-xl p-4 border border-slate-700">
                                    <div className="flex justify-between items-center mb-2 border-b border-slate-800 pb-2">
                                        <span className="font-bold text-slate-300">{sym} FUT</span>
                                        <span className="font-mono text-blue-400 font-bold">{futPrice > 0 ? futPrice.toFixed(2) : '---'}</span>
                                    </div>
                                    <div className="grid grid-cols-2 gap-2">
                                        {atmKeys.length > 0 ? atmKeys.sort().map(k => (
                                            <div key={k} className={`p-2 rounded border ${k.includes('CE') ? 'bg-green-900/10 border-green-900/30' : 'bg-red-900/10 border-red-900/30'}`}>
                                                <span className={`text-[10px] font-bold block ${k.includes('CE') ? 'text-green-500' : 'text-red-500'}`}>
                                                    {k.split('_')[2]} ({k.split('_')[1]})
                                                </span>
                                                <span className="font-mono text-sm font-bold text-slate-200">
                                                    {prices[k]?.toFixed(2)}
                                                </span>
                                            </div>
                                        )) : (
                                            <div className="col-span-2 text-center text-xs text-slate-600 italic py-2">
                                                Waiting for ATM ticks...
                                            </div>
                                        )}
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </div>
            </div>

            {/* Right Panel: Trade Guide & Positions */}
            <div className="flex flex-col gap-6 h-fit sticky top-8">

                {/* Live Trade Assistant (GUIDE) */}
                <div className="bg-slate-800 rounded-2xl border border-slate-700 shadow-xl overflow-hidden">
                    <div className="p-6 border-b border-slate-700 bg-gradient-to-r from-slate-800 to-slate-900">
                        <h2 className="text-lg font-bold flex items-center text-slate-200">
                            <Compass className="mr-2 text-yellow-400" size={20} /> Live Trade Guide
                        </h2>
                        <p className="text-xs text-slate-500 mt-1">Real-time setup monitoring</p>
                    </div>
                    <div className="p-4 space-y-4">
                        {signalStatus && Object.entries(signalStatus).map(([symbol, signal]) => {
                            const rec = signal.recommendation;
                            const isBuy = rec?.action === 'BUY';
                            const actionColor = isBuy ? 'text-green-400' : 'text-blue-400';
                            const borderColor = isBuy ? 'border-green-500/50' : 'border-slate-600';
                            const bgColor = isBuy ? 'bg-green-900/10' : 'bg-slate-700/30';

                            return (
                                <div key={symbol} className={`rounded-xl border ${borderColor} ${bgColor} p-4 transition-all relative overflow-hidden`}>
                                    {isBuy && <div className="absolute top-0 right-0 bg-green-500 text-black text-[10px] font-bold px-2 py-0.5 rounded-bl">EXECUTE</div>}

                                    <div className="flex justify-between items-center mb-2">
                                        <span className="font-bold text-slate-200">{symbol}</span>
                                        <span className={`text-xs font-bold px-2 py-0.5 rounded border ${isBuy ? 'bg-green-500/20 border-green-500 text-green-400' : 'bg-slate-600/30 border-slate-500 text-slate-400'}`}>
                                            {rec?.action || 'WAIT'}
                                        </span>
                                    </div>

                                    {rec ? (
                                        <div className="space-y-3">
                                            <div className="flex justify-between items-end">
                                                <div className="flex flex-col">
                                                    <span className="text-[10px] text-slate-500 uppercase">Instrument</span>
                                                    <span className="text-sm font-mono font-medium text-blue-300">{rec.instrument}</span>
                                                </div>
                                            </div>

                                            {/* Tabular Condition View */}
                                            <div className="bg-slate-900/50 rounded-lg p-3">
                                                <table className="w-full text-xs">
                                                    <thead>
                                                        <tr className="text-slate-500 border-b border-slate-700/50">
                                                            <th className="text-left py-1 font-medium">Metric</th>
                                                            <th className="text-right py-1 font-medium">Current</th>
                                                            <th className="text-right py-1 font-medium">Waiting For</th>
                                                        </tr>
                                                    </thead>
                                                    <tbody>
                                                        {/* Trend */}
                                                        <tr className="border-b border-slate-800/50">
                                                            <td className="py-2 text-slate-400">Trend (15m)</td>
                                                            <td className={`py-2 text-right font-bold ${signal.details?.trend_alignment?.['15m'] === 'BULL' ? 'text-green-400' : 'text-red-400'}`}>
                                                                {signal.details?.trend_alignment?.['15m'] || '--'}
                                                            </td>
                                                            <td className="py-2 text-right text-slate-500">BULL</td>
                                                        </tr>
                                                        {/* RSI */}
                                                        <tr className="border-b border-slate-800/50">
                                                            <td className="py-2 text-slate-400">RSI Mom.</td>
                                                            <td className={`py-2 text-right font-bold ${signal.details?.rsi_filter?.rsistatus === 'Bullish' ? 'text-green-400' : 'text-orange-400'}`}>
                                                                {signal.details?.rsi_filter?.rsi?.toFixed(1) || '--'}
                                                            </td>
                                                            <td className="py-2 text-right text-slate-500">&gt; 60</td>
                                                        </tr>
                                                        {/* Volume */}
                                                        <tr className="border-b border-slate-800/50">
                                                            <td className="py-2 text-slate-400">Volume</td>
                                                            <td className={`py-2 text-right font-bold ${signal.details?.volume_expansion?.status === 'PASS' ? 'text-green-400' : 'text-orange-400'}`}>
                                                                {signal.details?.volume_expansion?.status === 'PASS' ? 'High' : 'Low'}
                                                            </td>
                                                            <td className="py-2 text-right text-slate-500">High</td>
                                                        </tr>
                                                    </tbody>
                                                </table>

                                                {/* Hinglish Guidance */}
                                                {rec.guidance && (
                                                    <div className="mt-3 p-2 bg-blue-900/20 border border-blue-800/30 rounded text-xs text-blue-200">
                                                        <span className="font-bold text-blue-400 block mb-1 text-[10px] uppercase tracking-wider">AI Assistant Suggestion</span>
                                                        "{rec.guidance}"
                                                    </div>
                                                )}
                                            </div>

                                            <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-700/50">
                                                <div>
                                                    <span className="text-[10px] text-slate-500 uppercase block">Entry Zone</span>
                                                    <span className="text-xs font-mono text-slate-200">
                                                        {isBuy ? 'AT MARKET (CMP)' : `Wait for Signal`}
                                                    </span>
                                                </div>
                                                <div className="text-right">
                                                    <span className="text-[10px] text-slate-500 uppercase block">Est. Stop Loss</span>
                                                    <span className="text-xs font-mono text-red-400">
                                                        ~ ₹{(rec.signal_price * 0.998).toFixed(0)} (Fut)
                                                    </span>
                                                </div>
                                            </div>
                                        </div>
                                    ) : (
                                        <div className="text-center py-2 text-xs text-slate-500 italic">
                                            Calculating ATM strikes...
                                        </div>
                                    )}
                                </div>
                            );
                        })}
                    </div>
                </div>

                {/* Positions Panel */}
                <div className="bg-slate-800 rounded-2xl border border-slate-700 shadow-xl overflow-hidden flex flex-col">
                    <div className="p-6 border-b border-slate-700">
                        <h2 className="text-lg font-bold flex items-center text-slate-200">
                            <Settings className="mr-2 text-purple-400" size={20} /> Active Positions
                        </h2>
                    </div>
                    <div className="flex-1 overflow-auto max-h-[300px]">
                        <table className="w-full text-left text-sm text-slate-400">
                            <thead className="bg-slate-900/50 text-slate-500 font-medium uppercase text-xs">
                                <tr>
                                    <th className="px-6 py-4">Symbol</th>
                                    <th className="px-6 py-4">Entry</th>
                                    <th className="px-6 py-4 text-right">Target / SL</th>
                                </tr>
                            </thead>
                            <tbody>
                                {positions.length > 0 ? (
                                    positions.map((pos) => {
                                        const liveLtp = prices[pos.trading_symbol] || pos.ltp || 0;
                                        const pnl = liveLtp > 0 ? (liveLtp - pos.entry_price) * pos.qty : 0;
                                        return (
                                            <tr key={pos.id} className="border-b border-slate-700/50 last:border-0 hover:bg-slate-700/30 transition">
                                                <td className="px-6 py-4">
                                                    <span className="block font-bold text-slate-200">{pos.trading_symbol}</span>
                                                    <span className="text-xs text-slate-500">{pos.symbol} • {pos.qty} Qty</span>
                                                </td>
                                                <td className="px-6 py-4 font-mono text-slate-300">
                                                    <div>
                                                        <span className="text-[10px] text-slate-500 block uppercase">Entry</span>
                                                        ₹{pos.entry_price}
                                                    </div>
                                                </td>
                                                <td className="px-6 py-4 text-right font-mono">
                                                    <div className="flex flex-col items-end">
                                                        <span className={`text-sm font-bold ${pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                                            {pnl >= 0 ? '+' : ''}{pnl.toFixed(1)}
                                                        </span>
                                                        <span className="text-[10px] text-slate-500">LTP: {liveLtp > 0 ? liveLtp.toFixed(1) : '---'}</span>
                                                        <span className="text-[10px] text-slate-500">T: {pos.target} | SL: {pos.stop_loss || pos.sl || '0'}</span>
                                                    </div>
                                                </td>
                                            </tr>
                                        );
                                    })
                                ) : (
                                    <tr>
                                        <td colSpan="3" className="px-6 py-12 text-center text-slate-600">
                                            No open positions
                                            <span className="block text-xs mt-2 text-slate-700">Active trades will appear here automatically</span>
                                        </td>
                                    </tr>
                                )}
                            </tbody>
                        </table>
                    </div>
                    <div className="p-4 bg-slate-900/30 border-t border-slate-700">
                        <div className="flex justify-between items-center text-sm">
                            <span className="text-slate-500">Today's Realized P&L</span>
                            <span className={`font-mono font-bold ${totalPnL >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                {totalPnL >= 0 ? '+' : ''}{parseFloat(totalPnL).toFixed(2)}
                            </span>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}

function Backtest() {
    const [loading, setLoading] = useState(false);
    const [results, setResults] = useState(null);
    const [startDate, setStartDate] = useState('2025-12-23');
    const [endDate, setEndDate] = useState('2025-12-27');
    const [symbol, setSymbol] = useState('NIFTY');

    // Preset date ranges
    const setPresetRange = (days) => {
        const end = new Date();
        const start = new Date();
        start.setDate(end.getDate() - days);

        setEndDate(end.toISOString().split('T')[0]);
        setStartDate(start.toISOString().split('T')[0]);
    };

    const runBacktest = async () => {
        setLoading(true);
        setResults(null); // Clear previous results
        try {
            const res = await axios.post(`${API_URL}/backtest`, {
                start_date: startDate,
                end_date: endDate,
                symbol: symbol
            });
            setResults(res.data.trades);
        } catch (e) {
            alert(`Backtest Error: ${e.response?.data?.error || e.message}`);
        }
        setLoading(false);
    };

    const calculateStats = (trades) => {
        if (!trades || trades.length === 0) return { total: 0, pnl: 0, winRate: 0, wins: 0, losses: 0, avgWin: 0, avgLoss: 0 };
        const total = trades.length;
        const pnl = trades.reduce((acc, t) => acc + (t.pnl || 0), 0);
        const wins = trades.filter(t => (t.pnl || 0) > 0).length;
        const losses = trades.filter(t => (t.pnl || 0) < 0).length;

        const winningTrades = trades.filter(t => (t.pnl || 0) > 0);
        const losingTrades = trades.filter(t => (t.pnl || 0) < 0);

        const avgWin = winningTrades.length > 0 ? winningTrades.reduce((acc, t) => acc + t.pnl, 0) / winningTrades.length : 0;
        const avgLoss = losingTrades.length > 0 ? losingTrades.reduce((acc, t) => acc + t.pnl, 0) / losingTrades.length : 0;

        return { total, pnl, winRate: total > 0 ? (wins / total) * 100 : 0, wins, losses, avgWin, avgLoss };
    };

    const stats = calculateStats(results);

    return (
        <div className="bg-slate-800 rounded-2xl border border-slate-700 shadow-xl overflow-hidden">
            <div className="p-6 border-b border-slate-700">
                <h2 className="text-lg font-bold text-slate-200 mb-6 flex items-center">
                    <Database className="mr-2 text-blue-400" size={20} />
                    Backtest Engine
                </h2>

                {/* Controls */}
                <div className="space-y-4">
                    {/* Instrument and Date Range */}
                    <div className="flex flex-wrap items-end gap-4">
                        <div className="flex flex-col gap-2">
                            <label className="text-xs text-slate-500 uppercase font-bold tracking-wider">Instrument</label>
                            <select
                                className="bg-slate-900 border border-slate-600 rounded-lg px-4 py-2.5 text-white focus:ring-2 focus:ring-blue-500 outline-none transition min-w-[150px]"
                                value={symbol}
                                onChange={(e) => setSymbol(e.target.value)}
                                disabled={loading}
                            >
                                <option value="NIFTY">NIFTY</option>
                                <option value="BANKNIFTY">BANK NIFTY</option>
                            </select>
                        </div>

                        <div className="flex flex-col gap-2">
                            <label className="text-xs text-slate-500 uppercase font-bold tracking-wider">Start Date</label>
                            <input
                                type="date"
                                className="bg-slate-900 border border-slate-600 rounded-lg px-4 py-2.5 text-white focus:ring-2 focus:ring-blue-500 outline-none transition"
                                value={startDate}
                                onChange={(e) => setStartDate(e.target.value)}
                                disabled={loading}
                                max={endDate}
                            />
                        </div>

                        <div className="flex flex-col gap-2">
                            <label className="text-xs text-slate-500 uppercase font-bold tracking-wider">End Date</label>
                            <input
                                type="date"
                                className="bg-slate-900 border border-slate-600 rounded-lg px-4 py-2.5 text-white focus:ring-2 focus:ring-blue-500 outline-none transition"
                                value={endDate}
                                onChange={(e) => setEndDate(e.target.value)}
                                disabled={loading}
                                min={startDate}
                                max={new Date().toISOString().split('T')[0]}
                            />
                        </div>

                        <button
                            onClick={runBacktest}
                            disabled={loading}
                            className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed px-6 py-2.5 rounded-lg font-medium transition shadow-lg shadow-blue-500/20 flex items-center"
                        >
                            {loading ? <RefreshCw className="animate-spin mr-2" size={16} /> : <Play className="mr-2" size={16} />}
                            {loading ? 'Running...' : 'Run Backtest'}
                        </button>
                    </div>

                    {/* Preset Ranges */}
                    <div className="flex items-center gap-2 pt-2">
                        <span className="text-xs text-slate-500 uppercase font-bold tracking-wider">Quick Select:</span>
                        <button
                            onClick={() => setPresetRange(7)}
                            disabled={loading}
                            className="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 rounded-md text-xs font-medium transition"
                        >
                            Last 7 Days
                        </button>
                        <button
                            onClick={() => setPresetRange(14)}
                            disabled={loading}
                            className="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 rounded-md text-xs font-medium transition"
                        >
                            Last 14 Days
                        </button>
                        <button
                            onClick={() => setPresetRange(30)}
                            disabled={loading}
                            className="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 rounded-md text-xs font-medium transition"
                        >
                            Last 30 Days
                        </button>
                        <button
                            onClick={() => setPresetRange(90)}
                            disabled={loading}
                            className="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 rounded-md text-xs font-medium transition"
                        >
                            Last 90 Days
                        </button>
                    </div>
                </div>
            </div>

            <div className="p-8 min-h-[400px] bg-slate-900/30">
                {loading ? (
                    <div className="h-full flex flex-col items-center justify-center text-slate-400">
                        <RefreshCw className="animate-spin mb-4" size={48} />
                        <p className="text-lg font-medium">Running backtest...</p>
                        <p className="text-sm mt-2 text-slate-500">Analyzing {symbol} from {startDate} to {endDate}</p>
                    </div>
                ) : !results ? (
                    <div className="h-full flex flex-col items-center justify-center text-slate-600">
                        <Database size={64} className="mb-4 opacity-20" />
                        <p className="text-lg font-medium">Select dates and run backtest</p>
                        <p className="text-sm mt-2 opacity-60">Historical performance analysis using real market data</p>
                    </div>
                ) : (
                    <div className="space-y-6">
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
                                <div className="text-2xl font-bold text-blue-400 mt-1">{stats.winRate.toFixed(1)}%</div>
                                <div className="text-xs text-slate-500 mt-1">{stats.wins}W / {stats.losses}L</div>
                            </div>
                            <div className="bg-slate-800 p-4 rounded-xl border border-slate-700">
                                <span className="text-xs text-slate-500 uppercase">Avg Win/Loss</span>
                                <div className="text-sm font-bold text-green-400 mt-1">₹{stats.avgWin.toFixed(2)}</div>
                                <div className="text-sm font-bold text-red-400">₹{stats.avgLoss.toFixed(2)}</div>
                            </div>
                        </div>

                        {/* Trade Table */}
                        <div className="overflow-auto rounded-xl border border-slate-700">
                            <table className="w-full text-left text-sm text-slate-400">
                                <thead className="bg-slate-800 text-slate-500 font-medium uppercase text-xs">
                                    <tr>
                                        <th className="px-6 py-4">Date/Time</th>
                                        <th className="px-6 py-4">Option Contract</th>
                                        <th className="px-6 py-4">Strike</th>
                                        <th className="px-6 py-4">Type</th>
                                        <th className="px-6 py-4">Side</th>
                                        <th className="px-6 py-4">Entry Price</th>
                                        <th className="px-6 py-4">Exit Price</th>
                                        <th className="px-6 py-4">P&L</th>
                                        <th className="px-6 py-4">Exit Reason</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-slate-800 bg-slate-900/50">
                                    {results.map((t, i) => (
                                        <tr key={i} className="hover:bg-slate-800/50 transition">
                                            <td className="px-6 py-4 whitespace-nowrap">
                                                <div className="flex flex-col">
                                                    <span className="font-medium">{t.date}</span>
                                                    <span className="text-xs opacity-50">{new Date(t.time).toLocaleTimeString()}</span>
                                                </div>
                                            </td>
                                            <td className="px-6 py-4">
                                                <div className="flex flex-col">
                                                    <span className="font-mono font-bold text-white">{t.trading_symbol || 'N/A'}</span>
                                                    <span className="text-xs opacity-60">{t.symbol}</span>
                                                </div>
                                            </td>
                                            <td className="px-6 py-4 font-mono text-slate-300">{t.strike ? t.strike.toFixed(0) : 'N/A'}</td>
                                            <td className="px-6 py-4">
                                                <span className={`px-2 py-1 rounded text-xs font-bold ${t.option_type === 'CE' ? 'bg-green-900/30 text-green-400 border border-green-800' : 'bg-red-900/30 text-red-400 border border-red-800'}`}>
                                                    {t.option_type || 'N/A'}
                                                </span>
                                            </td>
                                            <td className={`px-6 py-4 font-bold ${t.side === 'BUY' ? 'text-blue-400' : 'text-orange-400'}`}>{t.side}</td>
                                            <td className="px-6 py-4 font-mono text-slate-300">₹{t.entry.toFixed(2)}</td>
                                            <td className="px-6 py-4 font-mono text-slate-300">₹{t.exit.toFixed(2)}</td>
                                            <td className="px-6 py-4 font-mono font-bold">
                                                <span className={t.pnl >= 0 ? 'text-green-400' : 'text-red-400'}>
                                                    {t.pnl >= 0 ? '+' : ''}₹{t.pnl.toFixed(2)}
                                                </span>
                                            </td>
                                            <td className="px-6 py-4 text-xs text-slate-500">{t.reason}</td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

export default App;
