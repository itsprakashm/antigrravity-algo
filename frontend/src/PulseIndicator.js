import React, { useEffect, useState } from 'react';
import { Activity } from 'lucide-react';

const PulseIndicator = ({ lastUpdate }) => {
    const [freshness, setFreshness] = useState('FRESH'); // FRESH, STALE, DEAD

    useEffect(() => {
        const checkFreshness = () => {
            if (!lastUpdate) {
                setFreshness('DEAD');
                return;
            }

            const diff = Date.now() - new Date(lastUpdate).getTime();
            if (diff < 15000) setFreshness('FRESH'); // < 15s
            else if (diff < 60000) setFreshness('STALE'); // < 60s
            else setFreshness('DEAD'); // > 60s
        };

        const interval = setInterval(checkFreshness, 1000);
        checkFreshness();
        return () => clearInterval(interval);
    }, [lastUpdate]);

    const getColor = () => {
        switch (freshness) {
            case 'FRESH': return 'text-green-400';
            case 'STALE': return 'text-yellow-400';
            case 'DEAD': return 'text-red-500';
            default: return 'text-slate-500';
        }
    };

    const getStatusText = () => {
        switch (freshness) {
            case 'FRESH': return 'LIVE';
            case 'STALE': return 'LAGGING';
            case 'DEAD': return 'OFFLINE';
            default: return '...';
        }
    };

    return (
        <div className="flex items-center gap-1.5 px-2 py-1 bg-slate-900 border border-slate-700 rounded text-xs font-bold font-mono">
            <Activity size={12} className={`${getColor()} ${freshness === 'FRESH' ? 'animate-pulse' : ''}`} />
            <span className={getColor()}>
                {getStatusText()}
            </span>
        </div>
    );
};

export default PulseIndicator;
