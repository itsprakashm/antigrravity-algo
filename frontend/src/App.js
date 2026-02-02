import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Link, useLocation } from 'react-router-dom';
import axios from 'axios';
import { io } from 'socket.io-client';
import {
    TrendingUp, TrendingDown, Target, Activity, AlertTriangle, LogOut,
    CheckCircle, XCircle, Settings, User, FileText, BarChart3, Calendar, Download
} from 'lucide-react';
import Analytics from './Analytics';
import ProfessionalHeader from './ProfessionalHeader';
import SignalStream from './SignalStream';
import Reports from './Reports';
import ErrorBoundary from './ErrorBoundary';
import Login from './Login';
import './professional.css';

// Environment-based configuration
const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:5000';
const WS_URL = process.env.REACT_APP_WS_URL || API_URL;

function App() {
    // Authentication State - ASSUME LOGGED IN (Handled by BAT file)
    const [isLoggedIn, setIsLoggedIn] = useState(true);
    const [isLoggingIn, setIsLoggingIn] = useState(false);

    // ... existing state ... 

    // NO Login Screen Render Block - Always show Dashboard
    // If backend isn't ready, systemHealth or globalError will show it.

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
    const [lastHeartbeat, setLastHeartbeat] = useState(Date.now());
    const [globalError, setGlobalError] = useState(null);

    // Loading States (NEW)
    const [loading, setLoading] = useState({
        positions: true,
        marketData: true,
        signals: true,
        pcr: true,
        vix: true,
        initial: true
    });

    // Online/Offline State (NEW)
    const [isOnline, setIsOnline] = useState(navigator.onLine);

    // WebSocket Connection with Security & Reconnection
    useEffect(() => {
        const authToken = localStorage.getItem('authToken');

        const newSocket = io(WS_URL, {
            auth: authToken ? { token: authToken } : {},
            reconnection: true,
            reconnectionDelay: 1000,
            reconnectionDelayMax: 5000,
            reconnectionAttempts: 10,
            timeout: 20000,
            transports: ['websocket', 'polling'] // Fallback to polling if WebSocket fails
        });

        setSocket(newSocket);

        newSocket.on('connect', () => {
            console.log('✅ WebSocket Connected');
            setSystemHealth(prev => ({ ...prev, backend_connected: true, ws_connected: true }));
            setGlobalError(null);
        });

        newSocket.on('disconnect', (reason) => {
            console.warn('⚠️ WebSocket Disconnected:', reason);
            setSystemHealth(prev => ({ ...prev, backend_connected: false, ws_connected: false }));
            if (reason === 'io server disconnect') {
                // Server disconnected us manually (likely restart or auth fail)
                // Wait 2s before trying to reconnect to avoid spam layout
                setTimeout(() => {
                    newSocket.connect();
                }, 2000);
            }
            setGlobalError("Real-time connection lost. Reconnecting...");
        });

        newSocket.on('reconnect_attempt', (attemptNumber) => {
            console.log(`🔄 Reconnection Attempt ${attemptNumber}...`);
        });

        newSocket.on('reconnect', (attemptNumber) => {
            console.log(`✅ Reconnected after ${attemptNumber} attempts`);
            setGlobalError(null);
        });

        newSocket.on('reconnect_failed', () => {
            console.error('❌ Reconnection failed after maximum attempts');
            setGlobalError("Cannot reconnect to server. Please refresh the page.");
        });

        newSocket.on('price_update', (data) => {
            setPrices(prev => ({ ...prev, [data.symbol]: data.price }));
            setLastHeartbeat(Date.now());
        });

        newSocket.on('server_heartbeat', (data) => {
            setLastHeartbeat(Date.now());
        });

        newSocket.on('connect_error', (err) => {
            console.error("WS Connection Error:", err);
            setSystemHealth(prev => ({ ...prev, backend_connected: false }));
            setGlobalError("Cannot connect to trading engine.");
        });

        return () => {
            newSocket.off('connect');
            newSocket.off('disconnect');
            newSocket.off('price_update');
            newSocket.off('connect_error');
            newSocket.off('reconnect');
            newSocket.close();
        };
    }, []);

    // Offline/Online Detection (NEW)
    useEffect(() => {
        const handleOffline = () => {
            setIsOnline(false);
            setGlobalError("No internet connection. Please check your network.");
        };

        const handleOnline = () => {
            setIsOnline(true);
            setGlobalError(null);
        };

        window.addEventListener('offline', handleOffline);
        window.addEventListener('online', handleOnline);

        return () => {
            window.removeEventListener('offline', handleOffline);
            window.removeEventListener('online', handleOnline);
        };
    }, []);

    // Health Check & Polling
    useEffect(() => {
        const fetchHealth = async () => {
            try {
                const res = await axios.get(`${API_URL}/health`);
                setSystemHealth(prev => ({
                    ...prev,
                    mode: res.data.mode,
                    ws_connected: res.data.ws_connected
                }));
                if (globalError === "Cannot connect to trading engine.") setGlobalError(null);
            } catch (e) {
                setSystemHealth(prev => ({ ...prev, backend_connected: false }));
            }
        };
        fetchHealth();
        const interval = setInterval(fetchHealth, 5000);
        return () => clearInterval(interval);
    }, [globalError]);

    // Fetch User Profile
    useEffect(() => {
        const fetchProfile = async () => {
            try {
                const res = await axios.get(`${API_URL}/user-profile`);
                if (res.data.success) setUserProfile(res.data.user);
            } catch (e) {
                console.error("Profile Fetch Error", e);
            }
        };
        fetchProfile();
    }, []);

    // Fetch Positions (Reduced frequency: 2s → 10s)
    useEffect(() => {
        const fetchPositions = async () => {
            if (!isOnline) return; // Skip if offline

            try {
                const res = await axios.get(`${API_URL}/positions`);
                if (res.data.positions) {
                    setPositions(res.data.positions);
                    setLoading(prev => ({ ...prev, positions: false }));
                }
            } catch (e) {
                console.error("Positions Sync Error", e);
                setLoading(prev => ({ ...prev, positions: false }));
            }
        };
        fetchPositions();
        const interval = setInterval(fetchPositions, 10000); // REDUCED: 2s → 10s
        return () => clearInterval(interval);
    }, [isOnline]);

    // Fetch Risk Metrics (Reduced frequency: 10s → 30s)
    useEffect(() => {
        const fetchMetrics = async () => {
            if (!isOnline) return;

            try {
                setLoading(prev => ({ ...prev, pcr: true, vix: true }));

                const [vixRes, niftyPcrRes, bnPcrRes] = await Promise.allSettled([
                    axios.get(`${API_URL}/health/vix`),
                    axios.get(`${API_URL}/health/pcr?underlying=NIFTY`),
                    axios.get(`${API_URL}/health/pcr?underlying=BANKNIFTY`)
                ]);

                if (vixRes.status === 'fulfilled' && vixRes.value.data.status === 'OK') {
                    setVixData(vixRes.value.data);
                }

                if (niftyPcrRes.status === 'fulfilled' && niftyPcrRes.value.data.status === 'OK') {
                    setPcrData(prev => ({ ...prev, NIFTY: niftyPcrRes.value.data }));
                }

                if (bnPcrRes.status === 'fulfilled' && bnPcrRes.value.data.status === 'OK') {
                    setPcrData(prev => ({ ...prev, BANKNIFTY: bnPcrRes.value.data }));
                }

                setLoading(prev => ({ ...prev, pcr: false, vix: false }));

            } catch (e) {
                console.warn("Metrics fetch warning", e);
                setLoading(prev => ({ ...prev, pcr: false, vix: false }));
            }
        };
        fetchMetrics();
        const interval = setInterval(fetchMetrics, 30000); // REDUCED: 10s → 30s
        return () => clearInterval(interval);
    }, [isOnline]);

    // Fetch Latest Signals from Database (NEW)
    useEffect(() => {
        const fetchLatestSignals = async () => {
            if (!isOnline) return;

            try {
                const res = await axios.get(`${API_URL}/api/latest-signals`);
                if (res.data.status === 'OK' && res.data.signals) {
                    // Transform database signals to match SignalStream format
                    const transformedSignals = {};

                    Object.entries(res.data.signals).forEach(([symbol, signal]) => {
                        transformedSignals[symbol] = {
                            verdict: {
                                action: signal.action,
                                confidence: signal.confidence,
                                score: signal.score,
                                primary_reason: `Ignition Score: ${signal.ignition_score || 0}/100`,
                                passed_conditions: []
                            },
                            current_price: 0, // Not needed for signal display
                            timestamp: signal.timestamp
                        };
                    });

                    setSignalAnalysis(prev => ({
                        NIFTY: transformedSignals.NIFTY || prev.NIFTY,
                        BANKNIFTY: transformedSignals.BANKNIFTY || prev.BANKNIFTY
                    }));

                    setLoading(prev => ({ ...prev, signals: false }));
                }
            } catch (e) {
                console.warn("Latest signals fetch warning", e);
                setLoading(prev => ({ ...prev, signals: false }));
            }
        };

        fetchLatestSignals();
        const interval = setInterval(fetchLatestSignals, 5000); // Fetch every 5 seconds
        return () => clearInterval(interval);
    }, [isOnline]);

    // Fetch Market Analysis
    useEffect(() => {
        const fetchMarketAnalysis = async () => {
            try {
                const [niftyRes, bnRes] = await Promise.allSettled([
                    axios.get(`${API_URL}/market-analysis/NIFTY`),
                    axios.get(`${API_URL}/market-analysis/BANKNIFTY`)
                ]);

                if (niftyRes.status === 'fulfilled' && niftyRes.value.data.status === 'OK') {
                    setMarketData(prev => ({ ...prev, NIFTY: { ...prev.NIFTY, ...niftyRes.value.data } }));
                }
                if (bnRes.status === 'fulfilled' && bnRes.value.data.status === 'OK') {
                    setMarketData(prev => ({ ...prev, BANKNIFTY: { ...prev.BANKNIFTY, ...bnRes.value.data } }));
                }
            } catch (e) { console.error('Market analysis error:', e); }
        };

        fetchMarketAnalysis();
        const interval = setInterval(fetchMarketAnalysis, 20000);
        return () => clearInterval(interval);
    }, []);

    // Fetch Signal Analysis (The Core Probabilistic Feed)
    useEffect(() => {
        const fetchSignalAnalysis = async () => {
            try {
                const [niftyRes, bnRes] = await Promise.allSettled([
                    axios.get(`${API_URL}/signal-analysis/NIFTY`),
                    axios.get(`${API_URL}/signal-analysis/BANKNIFTY`)
                ]);

                if (niftyRes.status === 'fulfilled' && niftyRes.value.data.status === 'OK') {
                    setSignalAnalysis(prev => ({ ...prev, NIFTY: niftyRes.value.data }));
                }
                if (bnRes.status === 'fulfilled' && bnRes.value.data.status === 'OK') {
                    setSignalAnalysis(prev => ({ ...prev, BANKNIFTY: bnRes.value.data }));
                }
            } catch (e) {
                console.error('Signal analysis critical error:', e);
            }
        };

        fetchSignalAnalysis();
        const interval = setInterval(fetchSignalAnalysis, 15000); // Increased to 15s to match backend delays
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

    const handleLogin = async () => {
        setIsLoggingIn(true);
        try {
            const response = await axios.post(`${API_URL}/login`);
            if (response.data.success) {
                setIsLoggedIn(true);
                setGlobalError(null);
                // Fetch user profile after successful login
                const profileRes = await axios.get(`${API_URL}/user-profile`);
                if (profileRes.data.success) setUserProfile(profileRes.data.user);
            } else {
                setGlobalError(response.data.message || 'Login failed');
            }
        } catch (error) {
            console.error('Login error:', error);
            setGlobalError(error.response?.data?.message || 'Login failed. Please try again.');
        } finally {
            setIsLoggingIn(false);
        }
    };

    const handleLogout = async () => {
        if (window.confirm('Are you sure you want to logout?')) {
            try {
                // Call backend /logout to delete token file
                await axios.post(`${API_URL}/logout`);

                // Clear frontend state
                setIsLoggedIn(false);
                setUserProfile(null);
                setPrices({});
                setPositions([]);

                // Disconnect socket
                if (socket) {
                    socket.disconnect();
                    setSocket(null);
                }

                console.log('✅ Logged out successfully');
            } catch (error) {
                console.error('Logout error:', error);
                // Still logout frontend even if backend call fails
                setIsLoggedIn(false);
                setUserProfile(null);
            }
        }
    };

    const handleDownloadTokens = async () => {
        if (!window.confirm('Download latest instrument tokens? This may take a moment.')) return;
        try {
            const res = await axios.post(`${API_URL}/download-tokens`);
            if (res.data.success) {
                alert('Tokens updated successfully!');
            } else {
                alert('Failed to update tokens: ' + res.data.message);
            }
        } catch (e) {
            alert('Error updating tokens');
            console.error(e);
        }
    };

    // Show Dashboard directly
    // The Login component block is removed
    /*
    if (!isLoggedIn) {
       // ... Login component removed ...
    }
    */

    // Show Dashboard only after login
    return (
        <Router>
            <div className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-slate-950 text-slate-100 font-sans selection:bg-blue-500/30">
                {globalError && (
                    <div className="bg-red-600 text-white text-center py-2 text-xs font-bold uppercase tracking-widest animate-pulse">
                        ⚠️ {globalError}
                    </div>
                )}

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
                            onDownloadTokens={handleDownloadTokens}
                            lastHeartbeat={lastHeartbeat}
                        />
                    } />
                    <Route path="/reports" element={
                        <ReportsPage
                            systemHealth={systemHealth}
                            userProfile={userProfile}
                            onLogout={handleLogout}
                            onDownloadTokens={handleDownloadTokens}
                            lastHeartbeat={lastHeartbeat}
                        />
                    } />
                    <Route path="/analytics" element={<Analytics />} />
                </Routes>
            </div>
        </Router>
    );
}

function Dashboard({ prices, marketData, positions, vixData, pcrData, signalAnalysis, systemHealth, userProfile, onModeChange, onLogout, lastHeartbeat, onDownloadTokens }) {
    return (
        <div className="h-screen flex flex-col overflow-hidden">
            {/* Professional Header */}
            <ProfessionalHeader
                systemHealth={systemHealth}
                userProfile={userProfile}
                onModeChange={onModeChange}
                onLogout={onLogout}
                onDownloadTokens={onDownloadTokens}
                vixData={vixData}
                pcrData={pcrData}
                lastHeartbeat={lastHeartbeat}
            />

            {/* Main Content */}
            <div className="flex-1 grid grid-cols-1 lg:grid-cols-2 gap-4 p-4 overflow-hidden">
                {/* Left: NIFTY */}
                <div className="flex flex-col gap-4 overflow-y-auto pr-1 custom-scrollbar">
                    <InstrumentPanel
                        symbol="NIFTY"
                        data={marketData.NIFTY}
                        prices={prices}
                        signalAnalysis={signalAnalysis.NIFTY}
                    />
                </div>

                {/* Right: BANKNIFTY */}
                <div className="flex flex-col gap-4 overflow-y-auto pr-1 custom-scrollbar">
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

function InstrumentPanel({ symbol, data, prices, signalAnalysis }) {
    // Graceful Destructuring
    const atmStrike = data?.atm_strike || 0;
    const ceKey = `${symbol}_${atmStrike}_CE`;
    const peKey = `${symbol}_${atmStrike}_PE`;
    const cePrice = prices[ceKey] || 0;
    const pePrice = prices[peKey] || 0;

    // Future Price Handling
    const futuresKey = `${symbol}_FUT`;
    const realtimeFutPrice = prices[futuresKey];
    const futuresPrice = realtimeFutPrice || data?.fut || 0;
    const trend = data?.trend || 'NEUTRAL';

    const TrendIcon = trend === 'BULLISH' ? TrendingUp : trend === 'BEARISH' ? TrendingDown : Target;
    const trendColor = trend === 'BULLISH' ? 'text-green-400' : trend === 'BEARISH' ? 'text-red-400' : 'text-yellow-400';

    return (
        <div className="space-y-4">
            {/* Header Card */}
            <div className="bg-gradient-to-r from-slate-800 to-slate-900 border border-slate-700 rounded-xl p-4 shadow-lg shadow-black/20">
                <div className="flex items-center justify-between">
                    <div className="flex items-center gap-3">
                        <h2 className="text-3xl font-black tracking-tight">{symbol}</h2>
                        <div className={`flex items-center gap-2 px-3 py-1 rounded-lg ${trend === 'BULLISH' ? 'bg-green-500/20 border border-green-500/50' :
                            trend === 'BEARISH' ? 'bg-red-500/20 border border-red-500/50' :
                                'bg-yellow-500/20 border border-yellow-500/50'
                            }`}>
                            <TrendIcon className={trendColor} size={18} />
                            <span className={`text-sm font-bold ${trendColor}`}>{trend}</span>
                        </div>
                    </div>
                    <div className="text-right">
                        <div className="text-[10px] text-slate-500 font-bold uppercase tracking-wider">LTP Futures</div>
                        <div className="text-3xl font-mono font-black text-blue-400 tabular-nums">
                            {futuresPrice > 0 ? futuresPrice.toFixed(2) : '---'}
                        </div>
                    </div>
                </div>
            </div>

            {/* Signal Stream - The Core Decision Engine UI */}
            <SignalStream signal={signalAnalysis} symbol={symbol} />

            {/* ATM Options */}
            <div className="bg-slate-900/50 border border-slate-700 rounded-xl p-4">
                <div className="flex justify-between items-center mb-3">
                    <div className="text-sm font-bold text-slate-400">ATM STRIKE: {atmStrike}</div>
                    {/* Visual indicator for option chain status */}
                    <Activity size={12} className={cePrice > 0 ? "text-green-500 animate-pulse" : "text-slate-600"} />
                </div>
                <div className="grid grid-cols-2 gap-4">
                    <OptionCard type="CALL" strike={atmStrike} premium={cePrice} trend={trend} />
                    <OptionCard type="PUT" strike={atmStrike} premium={pePrice} trend={trend} />
                </div>
            </div>

            {/* Key Levels */}
            {data?.pivots && (
                <div className="bg-slate-900/50 border border-slate-700 rounded-xl p-4">
                    <div className="text-[10px] font-bold text-slate-500 uppercase mb-3">Intraday Levels</div>
                    <div className="grid grid-cols-5 gap-2">
                        <LevelCard label="R2" value={data.pivots.r2} type="resistance" />
                        <LevelCard label="R1" value={data.pivots.r1} type="resistance" />
                        <LevelCard label="PP" value={data.pivots.pp} type="pivot" />
                        <LevelCard label="S1" value={data.pivots.s1} type="support" />
                        <LevelCard label="S2" value={data.pivots.s2} type="support" />
                    </div>
                </div>
            )}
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
                {value ? value.toFixed(0) : '-'}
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

    // Target defaults for display
    const target = premium > 0 ? (premium * 1.5) : 0;

    return (
        <div className={`bg-gradient-to-br ${bgGradient} border ${borderColor} rounded-xl p-4 relative ${isRecommended ? 'ring-2 ring-yellow-500/30 shadow-lg shadow-yellow-500/10' : ''
            }`}>
            {isRecommended && (
                <div className="absolute -top-2 right-2 bg-yellow-500 text-black text-[8px] font-black px-2 py-0.5 rounded-full shadow-sm">
                    FOCUSED
                </div>
            )}
            <div className="flex items-start justify-between mb-3">
                <div>
                    <div className={`text-xs font-bold ${textColor}`}>{type}</div>
                    <div className="text-2xl font-black text-white tracking-tight">{strike}</div>
                </div>
                <Icon className={textColor} size={24} />
            </div>
            <div className="space-y-2">
                <div className="flex justify-between items-center">
                    <span className="text-xs text-slate-500 font-bold">LTP</span>
                    <span className={`text-2xl font-mono font-black animate-pulse ${premium > 0 ? 'text-white' : 'text-slate-600'}`}>
                        {premium > 0 ? premium.toFixed(2) : '---'}
                    </span>
                </div>
            </div>
        </div>
    );
}

function ActivePositionsBar({ positions, prices }) {
    if (!positions || positions.length === 0) {
        return (
            <div className="bg-slate-900 border-t border-slate-800 px-6 py-3 text-center text-xs font-bold text-slate-600 uppercase tracking-widest">
                No Active Positions
            </div>
        );
    }

    return (
        <div className="bg-slate-900 border-t border-slate-700 px-6 py-3 shadow-inner shadow-black/50">
            <div className="flex items-center gap-4 overflow-x-auto custom-scrollbar pb-1">
                {positions.map(pos => {
                    const ltp = prices[pos.trading_symbol] || pos.ltp || 0;
                    const pnl = ltp > 0 ? (ltp - pos.entry_price) * pos.qty : 0;
                    const pnlPct = pos.entry_price > 0 ? ((ltp - pos.entry_price) / pos.entry_price * 100) : 0;

                    return (
                        <div key={pos.id} className="flex flex-shrink-0 items-center gap-4 px-4 py-2 bg-slate-800 rounded-lg border border-slate-700 shadow-sm">
                            <div>
                                <div className="text-[10px] text-slate-500 font-bold uppercase">Symbol</div>
                                <div className="font-mono font-bold text-white text-xs">{pos.trading_symbol}</div>
                            </div>
                            <div className="h-6 w-px bg-slate-700"></div>
                            <div>
                                <div className="text-[10px] text-slate-500 font-bold uppercase">Entry</div>
                                <div className="font-mono text-slate-300 text-xs">₹{pos.entry_price}</div>
                            </div>
                            <div className="h-6 w-px bg-slate-700"></div>
                            <div>
                                <div className="text-[10px] text-slate-500 font-bold uppercase">Live</div>
                                <div className="font-mono text-blue-400 font-bold text-xs">
                                    {ltp > 0 ? `₹${ltp.toFixed(2)}` : '...'}
                                </div>
                            </div>
                            <div className="h-6 w-px bg-slate-700"></div>
                            <div>
                                <div className="text-[10px] text-slate-500 font-bold uppercase">P&L</div>
                                <div className={`font-mono font-black text-sm ${pnl >= 0 ? 'text-green-400' : 'text-red-400'}`}>
                                    {pnl >= 0 ? '+' : ''}₹{pnl.toFixed(2)}
                                </div>
                            </div>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

function ReportsPage({ systemHealth, userProfile, onLogout, lastHeartbeat, onDownloadTokens }) {
    return (
        <div className="h-screen flex flex-col overflow-hidden">
            <ProfessionalHeader
                systemHealth={systemHealth}
                userProfile={userProfile}
                onModeChange={() => { }}
                onLogout={onLogout}
                onDownloadTokens={onDownloadTokens}
                vixData={null}
                pcrData={{ NIFTY: null, BANKNIFTY: null }}
                lastHeartbeat={lastHeartbeat}
            />
            {/* Use the dedicated Reports component */}
            <div className="flex-1 p-6 overflow-y-auto">
                <div className="max-w-7xl mx-auto">
                    <Reports />
                </div>
            </div>
        </div>
    );
}

// Wrap App with ErrorBoundary for production safety
function AppWithErrorBoundary() {
    return (
        <ErrorBoundary>
            <App />
        </ErrorBoundary>
    );
}

export default AppWithErrorBoundary;
