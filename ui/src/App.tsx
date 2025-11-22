import React, { useState, useEffect } from 'react';
import './App.css';

interface SystemStatus {
  state: string;
  timestamp: string;
}

function App() {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // In a full implementation, would connect to gRPC API
    // For now, just display placeholder
    setStatus({
      state: 'READY',
      timestamp: new Date().toISOString(),
    });
  }, []);

  return (
    <div className="App">
      <header className="App-header">
        <h1>CDWL Operator Console</h1>
        {error && <div className="error">{error}</div>}
        {status && (
          <div className="status">
            <p>System State: <strong>{status.state}</strong></p>
            <p>Last Update: {new Date(status.timestamp).toLocaleString()}</p>
          </div>
        )}
        <div className="panels">
          <div className="panel">
            <h2>System Overview</h2>
            <p>System status and health monitoring</p>
          </div>
          <div className="panel">
            <h2>Run Control</h2>
            <p>Start/stop data acquisition runs</p>
          </div>
          <div className="panel">
            <h2>Scan Geometry</h2>
            <p>Scan plan configuration and progress</p>
          </div>
          <div className="panel">
            <h2>Live Data</h2>
            <p>Real-time LOS velocity and wind profiles</p>
          </div>
        </div>
      </header>
    </div>
  );
}

export default App;

