
import React, { useState } from 'react';
import axios from 'axios';
import { LogIn, Lock } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

const API_URL = 'http://localhost:5000';

function Login({ onLogin, isLoggingIn, error }) {
    // Removed internal state for loading and error, and the handleLogin function
    // as these are now managed by the parent component and passed via props.

    return (
        <div className="min-h-[80vh] flex items-center justify-center">
            <div className="w-full max-w-md bg-slate-800 rounded-2xl border border-slate-700 shadow-2xl p-8">
                <div className="text-center mb-8">
                    <div className="w-16 h-16 bg-blue-600 rounded-full flex items-center justify-center mx-auto mb-4 shadow-lg shadow-blue-500/20">
                        <Lock className="text-white" size={32} />
                    </div>
                    <h2 className="text-2xl font-bold text-white">Angel One Login</h2>
                    <p className="text-slate-400 mt-2">Secure Authentication</p>
                </div>

                {error && (
                    <div className="mb-6 p-4 bg-red-900/30 border border-red-800 rounded-lg text-red-200 text-sm flex items-center">
                        ⚠️ {error}
                    </div>
                )}

                <button
                    onClick={onLogin}
                    disabled={isLoggingIn}
                    className="w-full bg-gradient-to-r from-blue-600 to-blue-700 hover:from-blue-500 hover:to-blue-600 text-white font-bold py-3 px-6 rounded-xl transition-all transform hover:scale-[1.02] shadow-lg shadow-blue-500/20 flex items-center justify-center gap-2 group disabled:opacity-50 disabled:cursor-not-allowed"
                >
                    {isLoggingIn ? (
                        <>
                            <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white"></div>
                            Logging in...
                        </>
                    ) : (
                        <span className="flex items-center">
                            <LogIn className="mr-2" size={20} /> Login with Angel One
                        </span>
                    )}
                </button>

                <p className="mt-6 text-center text-xs text-slate-500">
                    By logging in, you authorize the system to place trades.
                    <br />Instrument Master will be auto-updated.
                </p>
            </div>
        </div>
    );
}

export default Login;
