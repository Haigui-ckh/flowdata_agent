import { useState } from 'react';
import './App.css';
import mockData from './mock_data.json';

interface ToolCall {
  name: string;
  args: any;
  id: string;
}

interface AgentMessage {
  role: string;
  content: string;
  tool_calls?: ToolCall[];
  tool_call_id?: string;
}

interface AgentResponse {
  status: string;
  plan: string[];
  messages: AgentMessage[];
  final_data: any;
}

function App() {
  const [query, setQuery] = useState('把结束节点删除');
  const [loading, setLoading] = useState(false);
  const [response, setResponse] = useState<AgentResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [graphData, setGraphData] = useState(JSON.stringify(mockData, null, 2));

  const runAgent = async () => {
    setLoading(true);
    setError(null);
    setResponse(null);

    try {
      let parsedGraphData;
      try {
        parsedGraphData = JSON.parse(graphData);
      } catch (e) {
        throw new Error('Invalid JSON in Graph Data');
      }

      const res = await fetch('http://localhost:8000/api/run_agent', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query,
          graph_data: parsedGraphData,
        }),
      });

      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.detail || 'Failed to run agent');
      }

      const data: AgentResponse = await res.json();
      console.log("Agent:", data);
      setResponse(data);
      // Update graph data with final data
      if (data.final_data) {
        setGraphData(JSON.stringify(data.final_data, null, 2));
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container">
      <header>
        <h1>React Flow Agent Tester</h1>
        <p>A testing UI for natural language modifications to React Flow data.</p>
      </header>

      <main className="main-content">
        <div className="left-panel">
          <div className="section">
            <h2>Command Input</h2>
            <textarea
              className="query-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. 把结束节点删除"
              rows={4}
            />
            <button 
              className="run-btn" 
              onClick={runAgent} 
              disabled={loading}
            >
              {loading ? 'Running...' : 'Run Agent'}
            </button>
          </div>

          <div className="section">
            <h2>Current Graph Data (JSON)</h2>
            <textarea
              className="json-editor"
              value={graphData}
              onChange={(e) => setGraphData(e.target.value)}
            />
          </div>
        </div>

        <div className="right-panel">
          <div className="section result-section">
            <h2>Agent Output</h2>
            
            {error && (
              <div className="error-box">
                <strong>Error:</strong> {error}
              </div>
            )}

            {loading && (
              <div className="loading-box">
                <div className="spinner"></div>
                <p>Agent is thinking and executing...</p>
              </div>
            )}

            {response && (
              <div className="response-content">
                <div className="plan-box">
                  <h3>Execution Plan</h3>
                  {response.plan && response.plan.length > 0 ? (
                    <ol>
                      {response.plan.map((step, idx) => (
                        <li key={idx}>{step}</li>
                      ))}
                    </ol>
                  ) : (
                    <p>No explicit plan found.</p>
                  )}
                </div>

                <div className="messages-box">
                  <h3>Agent Trace</h3>
                  {response.messages.map((msg, idx) => (
                    <div key={idx} className={`message role-${msg.role}`}>
                      <div className="message-header">
                        <strong>{msg.role.toUpperCase()}</strong>
                      </div>
                      <div className="message-body">
                        {msg.content && <pre className="content-text">{msg.content}</pre>}
                        
                        {msg.tool_calls && msg.tool_calls.length > 0 && (
                          <div className="tool-calls">
                            <h4>Tool Calls:</h4>
                            {msg.tool_calls.map((tc, tcIdx) => (
                              <div key={tcIdx} className="tool-call">
                                <span className="tool-name">{tc.name}</span>
                                <pre className="tool-args">{JSON.stringify(tc.args, null, 2)}</pre>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
            
            {!response && !loading && !error && (
              <div className="empty-state">
                <p>Enter a command and click Run Agent to see results.</p>
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
