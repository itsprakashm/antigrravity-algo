import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
    Activity, BarChart3, FileText, TrendingUp, Settings, LogOut,
    Zap, Shield, Download as DownloadIcon
} from 'lucide-react';
import PulseIndicator from './PulseIndicator';
import './professional.css';

function ProfessionalHeader({ systemHealth, userProfile, onModeChange, onLogout, vixData, pcrData, lastHeartbeat, onDownloadTokens }) {
    const location = useLocation();

    return (
        <header className="pro-header">
            {/* Top Bar - Brand, Navigation, User */}
            <div className="pro-header-top">
                {/* Brand Logo */}
                <div className="brand-logo">
                    <div className="brand-icon">
                        <Activity size={24} color="white" strokeWidth={2.5} />
                    </div>
                    <div className="brand-text">
                        <h1>ALGO TRADING PRO</h1>
                        <p>F&O Terminal v2.0</p>
                    </div>
                </div>

                {/* Navigation Menu */}
                <nav className="nav-menu">
                    <Link
                        to="/"
                        className={`nav-item ${location.pathname === '/' ? 'active' : ''}`}
                    >
                        <BarChart3 size={18} />
                        <span>Dashboard</span>
                    </Link>
                    <Link
                        to="/reports"
                        className={`nav-item ${location.pathname === '/reports' ? 'active' : ''}`}
                    >
                        <FileText size={18} />
                        <span>Reports</span>
                    </Link>
                    <Link
                        to="/analytics"
                        className={`nav-item ${location.pathname === '/analytics' ? 'active' : ''}`}
                    >
                        <TrendingUp size={18} />
                        <span>Analytics</span>
                    </Link>
                </nav>

                {/* User Profile & Actions */}
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                    {/* Download Tokens Button */}
                    <button onClick={onDownloadTokens} className="action-btn secondary" title="Update Instrument Tokens">
                        <DownloadIcon size={14} />
                    </button>

                    {/* User Profile */}
                    {userProfile && (
                        <div className="user-profile">
                            <div className="user-avatar">
                                {userProfile.name ? userProfile.name.charAt(0).toUpperCase() : 'U'}
                            </div>
                            <div className="user-info">
                                <h3>{userProfile.name || 'User'}</h3>
                                <p>{userProfile.clientcode || 'Client'}</p>
                            </div>
                        </div>
                    )}

                    {/* Logout Button */}
                    <button onClick={onLogout} className="action-btn secondary">
                        <LogOut size={14} />
                        <span>Logout</span>
                    </button>

                    {/* Pulse Indicator (System Heartbeat) */}
                    <PulseIndicator lastUpdate={lastHeartbeat || Date.now()} />
                </div>
            </div>

            {/* Bottom Bar - Status, Metrics, Mode */}
            <div className="pro-header-bottom">
                {/* System Status - Simplified */}
                <div className="status-bar">
                    {/* WebSocket Status */}
                    <div className={`status-badge ${systemHealth.ws_connected ? 'online' : 'offline'}`}>
                        <Zap size={14} color={systemHealth.ws_connected ? '#10b981' : '#ef4444'} />
                        <span style={{ color: systemHealth.ws_connected ? '#10b981' : '#ef4444' }}>
                            WS {systemHealth.ws_connected ? 'Connected' : 'Disconnected'}
                        </span>
                    </div>
                    {/* Backend Status */}
                    <div className={`status-badge ${systemHealth.backend_connected ? 'online' : 'offline'}`}>
                        <div className="status-dot" style={{ background: systemHealth.backend_connected ? '#10b981' : '#ef4444' }}></div>
                        <span style={{ color: systemHealth.backend_connected ? '#10b981' : '#ef4444' }}>
                            API {systemHealth.backend_connected ? 'OK' : 'Error'}
                        </span>
                    </div>
                </div>

                {/* Market Metrics */}
                <div className="status-bar">
                    {/* VIX */}
                    {vixData && (
                        <div className="metric-card">
                            <div className="metric-label">India VIX</div>
                            <div className={`metric-value ${vixData.regime === 'HIGH' ? 'danger' :
                                vixData.regime === 'ELEVATED' ? 'warning' : 'success'
                                }`}>
                                {vixData.vix.toFixed(2)}
                            </div>
                        </div>
                    )}

                    {/* NIFTY PCR */}
                    {pcrData?.NIFTY && (
                        <div className="metric-card">
                            <div className="metric-label">NFT PCR</div>
                            <div className={`metric-value ${pcrData.NIFTY.bias === 'BULLISH' ? 'success' :
                                pcrData.NIFTY.bias === 'BEARISH' ? 'danger' : 'primary'
                                }`}>
                                {pcrData.NIFTY.pcr.toFixed(2)}
                            </div>
                        </div>
                    )}

                    {/* BANKNIFTY PCR */}
                    {pcrData?.BANKNIFTY && (
                        <div className="metric-card">
                            <div className="metric-label">BNF PCR</div>
                            <div className={`metric-value ${pcrData.BANKNIFTY.bias === 'BULLISH' ? 'success' :
                                pcrData.BANKNIFTY.bias === 'BEARISH' ? 'danger' : 'primary'
                                }`}>
                                {pcrData.BANKNIFTY.pcr.toFixed(2)}
                            </div>
                        </div>
                    )}
                </div>

                {/* Trading Mode Toggle */}
                <div className="mode-toggle">
                    <button
                        onClick={() => onModeChange('PAPER')}
                        className={`mode-btn ${systemHealth.mode === 'PAPER' ? 'active' : ''}`}
                    >
                        <Shield size={14} />
                        Paper
                    </button>
                    <button
                        onClick={() => onModeChange('LIVE')}
                        className={`mode-btn ${systemHealth.mode === 'LIVE' ? 'active' : ''}`}
                        disabled={systemHealth.force_paper_mode}
                        title={systemHealth.force_paper_mode ? 'LIVE disabled: FORCE_PAPER_MODE is enabled on backend' : 'Switch to LIVE mode'}
                    >
                        <Zap size={14} />
                        Live
                    </button>
                </div>
            </div>
        </header>
    );
}

export default ProfessionalHeader;
