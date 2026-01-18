import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

class ErrorBoundary extends React.Component {
    constructor(props) {
        super(props);
        this.state = {
            hasError: false,
            error: null,
            errorInfo: null
        };
    }

    static getDerivedStateFromError(error) {
        return { hasError: true };
    }

    componentDidCatch(error, errorInfo) {
        console.error('React Error Boundary Caught:', error, errorInfo);

        this.setState({
            error,
            errorInfo
        });

        // Send to logging service in production
        if (process.env.REACT_APP_ENV === 'production') {
            // TODO: Send to Sentry, LogRocket, etc.
            console.error('Production error:', {
                error: error.toString(),
                componentStack: errorInfo.componentStack
            });
        }
    }

    handleReset = () => {
        this.setState({ hasError: false, error: null, errorInfo: null });
        window.location.reload();
    };

    render() {
        if (this.state.hasError) {
            return (
                <div className="min-h-screen bg-slate-950 flex items-center justify-center p-6">
                    <div className="max-w-2xl w-full bg-slate-900 border border-red-500/50 rounded-2xl p-8">
                        {/* Error Icon */}
                        <div className="flex justify-center mb-6">
                            <div className="bg-red-500/20 p-6 rounded-full border border-red-500/50">
                                <AlertTriangle className="text-red-400" size={48} />
                            </div>
                        </div>

                        {/* Title */}
                        <h1 className="text-3xl font-black text-white text-center mb-4">
                            Something Went Wrong
                        </h1>

                        {/* Description */}
                        <p className="text-slate-400 text-center mb-8">
                            The application encountered an unexpected error.
                            Our team has been notified.
                        </p>

                        {/* Error Details (Development Only) */}
                        {process.env.REACT_APP_ENV === 'development' && this.state.error && (
                            <div className="bg-slate-950 border border-slate-700 rounded-lg p-4 mb-6 overflow-auto max-h-64">
                                <p className="text-red-400 font-mono text-sm mb-2">
                                    <strong>Error:</strong> {this.state.error.toString()}
                                </p>
                                {this.state.errorInfo && (
                                    <pre className="text-slate-500 text-xs mt-2 overflow-auto">
                                        {this.state.errorInfo.componentStack}
                                    </pre>
                                )}
                            </div>
                        )}

                        {/* Actions */}
                        <div className="flex gap-4 justify-center">
                            <button
                                onClick={this.handleReset}
                                className="flex items-center gap-2 px-6 py-3 bg-blue-500 hover:bg-blue-600 text-white font-bold rounded-lg transition-all"
                            >
                                <RefreshCw size={18} />
                                Reload Application
                            </button>

                            <button
                                onClick={() => window.location.href = '/'}
                                className="px-6 py-3 bg-slate-700 hover:bg-slate-600 text-white font-bold rounded-lg transition-all"
                            >
                                Go Home
                            </button>
                        </div>

                        {/* Support Info */}
                        <p className="text-slate-500 text-sm text-center mt-6">
                            If this problem persists, please contact support.
                        </p>
                    </div>
                </div>
            );
        }

        return this.props.children;
    }
}

export default ErrorBoundary;
