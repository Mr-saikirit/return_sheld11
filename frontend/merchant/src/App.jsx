import React, { useState, useEffect } from 'react';
import { Routes, Route, Link, useLocation, useParams, useNavigate } from 'react-router-dom';
import './index.css';

const API_BASE = import.meta.env.VITE_API_URL || (
  import.meta.env.DEV ? `http://${window.location.hostname}:8000/api/v1` : ''
);
const MERCHANT_BASE_PATH = import.meta.env.PROD ? '/merchant' : '';

async function merchantApiCall(endpoint, options = {}) {
  if (!API_BASE) {
    throw new Error('VITE_API_URL must be configured for production.');
  }

  const token = localStorage.getItem('rs_merchant_token');
  const headers = { ...options.headers };

  if (token && !headers['Authorization']) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  // If the server returns 401, the stored token has expired or is invalid.
  // Clear it and redirect to /login so the user can re-authenticate.
  if (res.status === 401) {
    localStorage.removeItem('rs_merchant_token');
    localStorage.removeItem('rs_merchant_user');
    window.location.href = `${MERCHANT_BASE_PATH}/login`;
    return;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    let errorMsg = data.detail || data.message || 'Merchant API request failed';
    if (Array.isArray(errorMsg)) {
      errorMsg = errorMsg.map((e) => e.msg || (typeof e === 'object' ? JSON.stringify(e) : String(e))).join(', ');
    } else if (typeof errorMsg === 'object' && errorMsg !== null) {
      errorMsg = JSON.stringify(errorMsg);
    }
    throw new Error(String(errorMsg));
  }
  return data;
}

function AuthenticatedEvidenceImage({ file }) {
  const [imageUrl, setImageUrl] = useState('');
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    let objectUrl = '';
    const token = localStorage.getItem('rs_merchant_token');

    if (!API_BASE || !token) {
      setFailed(true);
      return () => {};
    }

    fetch(`${API_BASE}/evidence/${file.id}/file`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((response) => {
        if (response.status === 401) {
          localStorage.removeItem('rs_merchant_token');
          localStorage.removeItem('rs_merchant_user');
          window.location.href = `${MERCHANT_BASE_PATH}/login`;
          throw new Error('Merchant authentication expired.');
        }
        if (!response.ok) {
          throw new Error('Unable to load evidence image.');
        }
        return response.blob();
      })
      .then((blob) => {
        if (!cancelled) {
          objectUrl = URL.createObjectURL(blob);
          setImageUrl(objectUrl);
        }
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [file.id]);

  if (!imageUrl) {
    return (
      <div style={{ padding: '1.5rem', color: 'var(--text-muted)', textAlign: 'center' }}>
        {failed ? 'Evidence image unavailable' : 'Loading evidence image...'}
      </div>
    );
  }

  return (
    <img
      src={imageUrl}
      alt={file.file_name}
      style={{ width: '100%', maxHeight: '200px', objectFit: 'cover', display: 'block' }}
    />
  );
}

function Sidebar({ isAdmin }) {
  const location = useLocation();
  const isActive = (path) => location.pathname === path;

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <span>🛡️</span> Return Shield
      </div>
      <nav style={{ flex: 1 }}>
        <Link to="/" className={`nav-item ${isActive('/') || isActive('/analytics') ? 'active' : ''}`}>
          <span>📊</span> Analytics & Insights
        </Link>
        <Link to="/returns" className={`nav-item ${location.pathname.startsWith('/returns') ? 'active' : ''}`}>
          <span>⚠️</span> Return Claims Queue
        </Link>
        <Link to="/customers" className={`nav-item ${isActive('/customers') ? 'active' : ''}`}>
          <span>👥</span> Customer Profiles
        </Link>
        {isAdmin && (
          <Link to="/accounts" className={`nav-item ${isActive('/accounts') ? 'active' : ''}`}>
            <span>🧑‍💼</span> Merchant Accounts
          </Link>
        )}
        <a href="/" className="nav-item">
          <span>🛍️</span> Customer Store
        </a>
      </nav>
      <div style={{ borderTop: '1px solid var(--border-color)', paddingTop: '1rem' }}>
        <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Merchant Portal</div>
        <div style={{ fontWeight: 600, fontSize: '0.9rem', marginTop: '0.2rem' }}>Electronics Hub Operations</div>
      </div>
    </aside>
  );
}

function DateFilterBar({ timeRange, setTimeRange }) {
  const ranges = [
    { label: '7 Days', value: '7d' },
    { label: '30 Days', value: '30d' },
    { label: '90 Days', value: '90d' },
    { label: 'YTD', value: 'year' },
    { label: 'All Time', value: 'all' },
  ];

  return (
    <div className="date-filter-bar">
      <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)', marginRight: '0.35rem' }}>RANGE:</span>
      {ranges.map((r) => (
        <button
          key={r.value}
          onClick={() => setTimeRange(r.value)}
          className={`date-btn ${timeRange === r.value ? 'active' : ''}`}
        >
          {r.label}
        </button>
      ))}
    </div>
  );
}

function AttentionAlertsPanel({ alerts }) {
  if (!alerts || alerts.length === 0) return null;

  return (
    <div className="alert-panel">
      {alerts.map((alert) => (
        <div key={alert.id} className={`alert-card ${alert.severity}`}>
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '0.75rem' }}>
            <span style={{ fontSize: '1.25rem' }}>
              {alert.severity === 'critical' ? '🚨' : alert.severity === 'warning' ? '⚠️' : 'ℹ️'}
            </span>
            <div>
              <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>{alert.title}</div>
              <div style={{ fontSize: '0.82rem', marginTop: '0.2rem', opacity: 0.9 }}>{alert.description}</div>
              {alert.recommended_action && (
                <div style={{ fontSize: '0.75rem', marginTop: '0.35rem', fontStyle: 'italic', opacity: 0.85 }}>
                  💡 Recommendation: {alert.recommended_action}
                </div>
              )}
            </div>
          </div>
          {alert.action_url && (
            <Link
              to={alert.action_url}
              className="btn btn-outline"
              style={{ padding: '0.35rem 0.75rem', fontSize: '0.75rem', whiteSpace: 'nowrap' }}
            >
              Take Action
            </Link>
          )}
        </div>
      ))}
    </div>
  );
}

function MetricDeltaBadge({ metric, reverseColors = false }) {
  if (!metric || metric.pct_change === null || metric.pct_change === undefined) {
    return <span className="metric-delta neutral">No prior baseline</span>;
  }
  const isUp = metric.pct_change > 0;
  const isZero = metric.pct_change === 0;
  if (isZero) return <span className="metric-delta neutral">0.0% vs prior</span>;

  let colorClass = 'neutral';
  if (reverseColors) {
    colorClass = isUp ? 'negative' : 'positive';
  } else {
    colorClass = isUp ? 'positive' : 'negative';
  }

  const sign = isUp ? '+' : '';
  const arrow = isUp ? '↑' : '↓';

  return (
    <span className={`metric-delta ${colorClass}`}>
      {arrow} {sign}{metric.pct_change.toFixed(1)}% vs prior
    </span>
  );
}

function ReturnTrendsChart({ trends }) {
  if (!trends || trends.length === 0) {
    return (
      <div style={{ padding: '3rem 1rem', textAlign: 'center', color: 'var(--text-muted)' }}>
        No return activity recorded in this period.
      </div>
    );
  }

  const maxVal = Math.max(...trends.map((t) => t.total_returns), 1);
  const chartHeight = 160;
  const chartWidth = 560;
  const barWidth = Math.max(8, Math.min(28, Math.floor((chartWidth - 60) / trends.length) - 6));

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <h3 style={{ fontSize: '1rem', fontWeight: 700 }}>Daily Return Trends & Suspicion Signals</h3>
        <div style={{ display: 'flex', gap: '1rem', fontSize: '0.75rem' }}>
          <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <span style={{ width: 10, height: 10, background: '#6366f1', borderRadius: 2 }} />
            Total Returns
          </span>
          <span style={{ display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <span style={{ width: 10, height: 10, background: '#f59e0b', borderRadius: 2 }} />
            Suspicious (Med/High)
          </span>
        </div>
      </div>
      <div style={{ width: '100%', overflowX: 'auto' }}>
        <svg viewBox={`0 0 ${chartWidth} ${chartHeight + 40}`} style={{ width: '100%', minWidth: '400px', height: 'auto' }}>
          <line x1="40" y1="20" x2={chartWidth - 10} y2="20" stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
          <line x1="40" y1={chartHeight / 2 + 10} x2={chartWidth - 10} y2={chartHeight / 2 + 10} stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
          <line x1="40" y1={chartHeight} x2={chartWidth - 10} y2={chartHeight} stroke="rgba(255,255,255,0.15)" />
          <text x="10" y="25" fill="var(--text-muted)" fontSize="10">{maxVal}</text>
          <text x="10" y={chartHeight} fill="var(--text-muted)" fontSize="10">0</text>

          {trends.map((pt, idx) => {
            const slotWidth = (chartWidth - 60) / trends.length;
            const x = 45 + idx * slotWidth + (slotWidth - barWidth) / 2;
            const totalH = (pt.total_returns / maxVal) * (chartHeight - 30);
            const suspH = (pt.suspicious_returns / maxVal) * (chartHeight - 30);
            const yTotal = chartHeight - totalH;
            const ySus = chartHeight - suspH;
            const label = pt.date.slice(5);

            return (
              <g key={pt.date}>
                <rect
                  x={x}
                  y={yTotal}
                  width={barWidth}
                  height={Math.max(totalH, 2)}
                  fill="#6366f1"
                  rx="3"
                  opacity="0.85"
                >
                  <title>{`${pt.date}: ${pt.total_returns} returns (₹${(pt.refund_amount || 0).toLocaleString('en-IN')})`}</title>
                </rect>
                {pt.suspicious_returns > 0 && (
                  <rect
                    x={x}
                    y={ySus}
                    width={barWidth}
                    height={Math.max(suspH, 2)}
                    fill="#f59e0b"
                    rx="3"
                  >
                    <title>{`${pt.date}: ${pt.suspicious_returns} suspicious (${pt.high_risk_returns} high risk)`}</title>
                  </rect>
                )}
                {(trends.length <= 10 || idx % Math.ceil(trends.length / 8) === 0) && (
                  <text
                    x={x + barWidth / 2}
                    y={chartHeight + 18}
                    fill="var(--text-muted)"
                    fontSize="9"
                    textAnchor="middle"
                  >
                    {label}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}

function RiskDistributionCard({ distribution, avgScore }) {
  const low = distribution?.find((d) => d.tier === 'LOW') || { count: 0, percentage: 0 };
  const med = distribution?.find((d) => d.tier === 'MEDIUM') || { count: 0, percentage: 0 };
  const high = distribution?.find((d) => d.tier === 'HIGH') || { count: 0, percentage: 0 };

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
        <h3 style={{ fontSize: '1rem', fontWeight: 700 }}>Risk Engine Tier Distribution</h3>
        <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
          Avg Score: <strong style={{ color: avgScore >= 60 ? '#f87171' : avgScore >= 30 ? '#fcd34d' : '#86efac' }}>{avgScore !== null && avgScore !== undefined ? avgScore.toFixed(1) : '0.0'} / 100</strong>
        </span>
      </div>

      <div style={{ display: 'flex', height: 12, borderRadius: 6, overflow: 'hidden', marginBottom: '1.5rem', background: 'rgba(255,255,255,0.05)' }}>
        <div style={{ width: `${low.percentage}%`, background: '#10b981' }} title={`Low Risk: ${low.percentage}%`} />
        <div style={{ width: `${med.percentage}%`, background: '#f59e0b' }} title={`Medium Risk: ${med.percentage}%`} />
        <div style={{ width: `${high.percentage}%`, background: '#ef4444' }} title={`High Risk: ${high.percentage}%`} />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '0.75rem' }}>
        <div style={{ padding: '0.75rem', background: 'rgba(16, 185, 129, 0.08)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(16, 185, 129, 0.25)', textAlign: 'center' }}>
          <div style={{ fontSize: '0.75rem', color: '#86efac', fontWeight: 600 }}>LOW RISK</div>
          <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#10b981', marginTop: '0.2rem' }}>{low.count}</div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{low.percentage.toFixed(1)}% of claims</div>
        </div>
        <div style={{ padding: '0.75rem', background: 'rgba(245, 158, 11, 0.08)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(245, 158, 11, 0.25)', textAlign: 'center' }}>
          <div style={{ fontSize: '0.75rem', color: '#fcd34d', fontWeight: 600 }}>MEDIUM RISK</div>
          <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#f59e0b', marginTop: '0.2rem' }}>{med.count}</div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{med.percentage.toFixed(1)}% of claims</div>
        </div>
        <div style={{ padding: '0.75rem', background: 'rgba(239, 68, 68, 0.08)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(239, 68, 68, 0.25)', textAlign: 'center' }}>
          <div style={{ fontSize: '0.75rem', color: '#fca5a5', fontWeight: 600 }}>HIGH RISK</div>
          <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#ef4444', marginTop: '0.2rem' }}>{high.count}</div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{high.percentage.toFixed(1)}% of claims</div>
        </div>
      </div>
    </div>
  );
}

function ReturnReasonsTable({ reasons }) {
  if (!reasons || reasons.length === 0) {
    return <div style={{ color: 'var(--text-muted)', padding: '1rem 0' }}>No return claims in this timeframe.</div>;
  }

  return (
    <div className="table-container" style={{ maxHeight: 280, overflowY: 'auto' }}>
      <table>
        <thead>
          <tr>
            <th>Claimed Reason</th>
            <th style={{ textAlign: 'center' }}>Claims</th>
            <th style={{ textAlign: 'center' }}>Share %</th>
            <th style={{ textAlign: 'center' }}>Suspicious %</th>
            <th style={{ textAlign: 'right' }}>Refund Value</th>
          </tr>
        </thead>
        <tbody>
          {reasons.map((r) => (
            <tr key={r.reason}>
              <td><strong>{r.reason}</strong></td>
              <td style={{ textAlign: 'center' }}>{r.claims_count}</td>
              <td style={{ textAlign: 'center' }}>{(r.percentage_of_total || 0).toFixed(1)}%</td>
              <td style={{ textAlign: 'center' }}>
                <span className={`risk-badge ${r.suspicious_concentration_pct >= 50 ? 'high' : r.suspicious_concentration_pct >= 20 ? 'med' : 'low'}`}>
                  {(r.suspicious_concentration_pct || 0).toFixed(1)}%
                </span>
              </td>
              <td style={{ textAlign: 'right' }}>₹{(r.total_refund_amount || 0).toLocaleString('en-IN')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DecisionAnalyticsCard({ decisions, matrix }) {
  const total_decisions = (decisions?.approved || 0) + (decisions?.rejected || 0) + (decisions?.escalated || 0) + (decisions?.evidence_requested || 0) + (decisions?.pending_review || 0);
  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '0.75rem', marginBottom: '1.5rem' }}>
        <div style={{ padding: '0.75rem', background: 'rgba(255,255,255,0.03)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
          <small style={{ color: 'var(--text-muted)' }}>Total Resolved</small>
          <div style={{ fontSize: '1.25rem', fontWeight: 800 }}>{decisions?.total_returns || 0}</div>
        </div>
        <div style={{ padding: '0.75rem', background: 'rgba(16, 185, 129, 0.05)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(16, 185, 129, 0.2)' }}>
          <small style={{ color: '#86efac' }}>Approved Rate</small>
          <div style={{ fontSize: '1.25rem', fontWeight: 800, color: '#10b981' }}>{decisions?.approval_rate_pct?.toFixed(1) || 0}%</div>
          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>{decisions?.approved || 0} approved</span>
        </div>
        <div style={{ padding: '0.75rem', background: 'rgba(239, 68, 68, 0.05)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(239, 68, 68, 0.2)' }}>
          <small style={{ color: '#fca5a5' }}>Rejection Rate</small>
          <div style={{ fontSize: '1.25rem', fontWeight: 800, color: '#ef4444' }}>{decisions?.rejection_rate_pct?.toFixed(1) || 0}%</div>
          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>{decisions?.rejected || 0} rejected</span>
        </div>
        <div style={{ padding: '0.75rem', background: 'rgba(245, 158, 11, 0.05)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(245, 158, 11, 0.2)' }}>
          <small style={{ color: '#fcd34d' }}>Escalation Rate</small>
          <div style={{ fontSize: '1.25rem', fontWeight: 800, color: '#f59e0b' }}>{decisions?.escalation_rate_pct?.toFixed(1) || 0}%</div>
          <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>{decisions?.escalated || 0} escalated</span>
        </div>
      </div>

      <h4 style={{ fontSize: '0.9rem', fontWeight: 700, marginBottom: '0.75rem' }}>
        Risk Engine vs Human Merchant Decision Matrix
      </h4>
      <div className="table-container">
        <table className="matrix-table">
          <thead>
            <tr>
              <th>Risk Tier</th>
              <th>Total</th>
              <th>Approved</th>
              <th>Rejected</th>
              <th>Escalated</th>
              <th>Evid. Req.</th>
            </tr>
          </thead>
          <tbody>
            {matrix?.rows?.map((row) => (
              <tr key={row.risk_level}>
                <td>
                  <span className={`risk-badge ${row.risk_level.toLowerCase()}`}>
                    {row.risk_level} RISK
                  </span>
                </td>
                <td><strong>{row.total}</strong></td>
                <td style={{ color: row.approved > 0 ? '#10b981' : 'inherit' }}>
                  {row.approved}
                  {row.risk_level === 'HIGH' && row.approved > 0 && (
                    <span title="High risk claims approved after human inspection" style={{ marginLeft: 4, cursor: 'help' }}>⚠️</span>
                  )}
                </td>
                <td style={{ color: row.rejected > 0 ? '#ef4444' : 'inherit' }}>
                  {row.rejected}
                </td>
                <td style={{ color: row.escalated > 0 ? '#f59e0b' : 'inherit' }}>
                  {row.escalated}
                </td>
                <td style={{ color: row.pending_or_review > 0 ? '#38bdf8' : 'inherit' }}>
                  {row.pending_or_review}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: '0.5rem' }}>
        ℹ️ Compares Return Shield automated AI risk evaluations against the merchant's final operational decision.
      </div>
    </div>
  );
}

function ProductRiskTable({ products }) {
  const [search, setSearch] = useState('');

  const filtered = (products || []).filter(
    (p) =>
      p.product_name.toLowerCase().includes(search.toLowerCase()) ||
      (p.sku && p.sku.toLowerCase().includes(search.toLowerCase())) ||
      (p.category && p.category.toLowerCase().includes(search.toLowerCase()))
  );

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <div>
          <h3 style={{ fontSize: '1.1rem', fontWeight: 700 }}>Product Return & Risk Concentrations</h3>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Identify high-return or fraud-vulnerable catalog items</p>
        </div>
        <input
          type="text"
          placeholder="Filter products or SKU..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{
            padding: '0.4rem 0.8rem',
            background: 'var(--bg-secondary)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-sm)',
            color: '#fff',
            fontSize: '0.85rem',
            width: 220,
          }}
        />
      </div>

      {filtered.length === 0 ? (
        <div style={{ padding: '2rem 0', textAlign: 'center', color: 'var(--text-muted)' }}>No products match filter criteria.</div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Product & SKU</th>
                <th>Category</th>
                <th style={{ textAlign: 'center' }}>Delivered</th>
                <th style={{ textAlign: 'center' }}>Returns</th>
                <th style={{ textAlign: 'center' }}>Return Rate</th>
                <th style={{ textAlign: 'center' }}>High Risk</th>
                <th style={{ textAlign: 'center' }}>Suspicious %</th>
                <th style={{ textAlign: 'right' }}>Refund ₹</th>
                <th>Operational Flags</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((p) => (
                <tr key={p.product_id}>
                  <td>
                    <strong>{p.product_name}</strong>
                    <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>{p.sku}</div>
                  </td>
                  <td>{p.category || 'General'}</td>
                  <td style={{ textAlign: 'center' }}>{p.orders_count}</td>
                  <td style={{ textAlign: 'center' }}>{p.returns_count}</td>
                  <td style={{ textAlign: 'center' }}>
                    <span style={{ fontWeight: 600, color: p.return_rate_pct >= 20 ? '#ef4444' : p.return_rate_pct >= 10 ? '#f59e0b' : 'inherit' }}>
                      {(p.return_rate_pct || 0).toFixed(1)}%
                    </span>
                  </td>
                  <td style={{ textAlign: 'center' }}>{p.high_risk_returns}</td>
                  <td style={{ textAlign: 'center' }}>
                    <span className={`risk-badge ${p.suspicious_return_rate_pct >= 40 ? 'high' : p.suspicious_return_rate_pct >= 15 ? 'med' : 'low'}`}>
                      {(p.suspicious_return_rate_pct || 0).toFixed(1)}%
                    </span>
                  </td>
                  <td style={{ textAlign: 'right' }}>₹{(p.total_refund_value || 0).toLocaleString('en-IN')}</td>
                  <td>
                    <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
                      {p.attention_flag ? (
                        <span className="risk-badge high" style={{ fontSize: '0.7rem' }}>⚠️ Attention</span>
                      ) : (
                        <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Normal</span>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function EvidenceSummaryCard({ evidence }) {
  if (!evidence) return null;

  return (
    <div className="chart-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
        <div>
          <h3 style={{ fontSize: '1.1rem', fontWeight: 700 }}>Evidence & Image Intelligence Signals</h3>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>OpenCV visual analysis across customer uploaded proofs</p>
        </div>
        <span className="risk-badge info" style={{ fontSize: '0.75rem' }}>Phase 5 Active</span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '1rem' }}>
        <div style={{ padding: '1rem', background: 'rgba(255,255,255,0.03)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
          <small style={{ color: 'var(--text-muted)' }}>Total Evidence Files</small>
          <div style={{ fontSize: '1.5rem', fontWeight: 800, marginTop: '0.2rem' }}>{evidence.total_evidence_analyzed}</div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Analyzed with OpenCV</span>
        </div>

        <div style={{ padding: '1rem', background: 'rgba(245, 158, 11, 0.05)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(245, 158, 11, 0.2)' }}>
          <small style={{ color: '#fcd34d' }}>Poor Quality / Blurred</small>
          <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#f59e0b', marginTop: '0.2rem' }}>{evidence.poor_quality_count}</div>
          <span style={{ fontSize: '0.75rem', color: '#fcd34d' }}>{(evidence.poor_quality_pct || 0).toFixed(1)}% blur / low contrast</span>
        </div>

        <div style={{ padding: '1rem', background: 'rgba(239, 68, 68, 0.05)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(239, 68, 68, 0.2)' }}>
          <small style={{ color: '#fca5a5' }}>Duplicate Image Reuse</small>
          <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#ef4444', marginTop: '0.2rem' }}>{evidence.duplicate_match_count}</div>
          <span style={{ fontSize: '0.75rem', color: '#fca5a5' }}>{(evidence.duplicate_match_pct || 0).toFixed(1)}% cross-claim duplicate</span>
        </div>

        <div style={{ padding: '1rem', background: 'rgba(255,255,255,0.03)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
          <small style={{ color: 'var(--text-muted)' }}>Catalog Mismatches</small>
          <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#a5b4fc', marginTop: '0.2rem' }}>{evidence.low_similarity_count}</div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Color / shape variance vs product</span>
        </div>

        <div style={{ padding: '1rem', background: 'rgba(255,255,255,0.03)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
          <small style={{ color: 'var(--text-muted)' }}>Damage Detected</small>
          <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#10b981', marginTop: '0.2rem' }}>{evidence.possible_damage_count}</div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Edge / scratch anomaly identified</span>
        </div>

        <div style={{ padding: '1rem', background: 'rgba(255,255,255,0.03)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
          <small style={{ color: 'var(--text-muted)' }}>Avg Consistency Score</small>
          <div style={{ fontSize: '1.5rem', fontWeight: 800, color: '#38bdf8', marginTop: '0.2rem' }}>
            {evidence.avg_consistency_score != null ? `${evidence.avg_consistency_score.toFixed(1)} / 100` : 'N/A'}
          </div>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Aggregate evidence health</span>
        </div>
      </div>
    </div>
  );
}

function CustomerPatternsTable({ customers, sortBy, setSortBy }) {
  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <div>
          <h3 style={{ fontSize: '1.1rem', fontWeight: 700 }}>Customer Return Pattern Intelligence</h3>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Identify accounts exhibiting abnormal return velocity or risk</p>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>SORT:</span>
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            style={{
              padding: '0.35rem 0.6rem',
              background: 'var(--bg-secondary)',
              border: '1px solid var(--border-color)',
              borderRadius: 'var(--radius-sm)',
              color: '#fff',
              fontSize: '0.8rem',
            }}
          >
            <option value="returns">Total Returns</option>
            <option value="return_ratio">Return Ratio %</option>
            <option value="high_risk">High Risk Claims</option>
            <option value="refund_value">Refund Amount</option>
          </select>
        </div>
      </div>

      <div style={{ padding: '0.65rem 1rem', background: 'rgba(239, 68, 68, 0.08)', border: '1px solid rgba(239, 68, 68, 0.25)', borderRadius: 'var(--radius-sm)', color: '#fca5a5', fontSize: '0.75rem', marginBottom: '1rem' }}>
        🔒 <strong>CONFIDENTIAL INTERNAL INTELLIGENCE:</strong> Customer risk metrics and trust scores are strictly restricted to authorized merchant personnel. Never disclose or share risk ratings with customers or third parties.
      </div>

      {(!customers || customers.length === 0) ? (
        <div style={{ padding: '2rem 0', textAlign: 'center', color: 'var(--text-muted)' }}>No customer return records found.</div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Customer Name</th>
                <th>Email</th>
                <th style={{ textAlign: 'center' }}>Delivered</th>
                <th style={{ textAlign: 'center' }}>Returns</th>
                <th style={{ textAlign: 'center' }}>Return Ratio</th>
                <th style={{ textAlign: 'center' }}>Last 30d Claims</th>
                <th style={{ textAlign: 'center' }}>High Risk</th>
                <th style={{ textAlign: 'right' }}>Total Refund ₹</th>
                <th style={{ textAlign: 'center' }}>AI Trust Score</th>
                <th style={{ textAlign: 'center' }}>Profile</th>
              </tr>
            </thead>
            <tbody>
              {customers.map((c) => (
                <tr key={c.user_id}>
                  <td><strong>{c.customer_name}</strong></td>
                  <td style={{ color: 'var(--text-secondary)' }}>{c.customer_email}</td>
                  <td style={{ textAlign: 'center' }}>{c.total_orders}</td>
                  <td style={{ textAlign: 'center' }}>{c.total_returns}</td>
                  <td style={{ textAlign: 'center' }}>
                    <span style={{ fontWeight: 600, color: c.return_ratio_pct >= 40 ? '#ef4444' : c.return_ratio_pct >= 20 ? '#f59e0b' : 'inherit' }}>
                      {(c.return_ratio_pct || 0).toFixed(1)}%
                    </span>
                  </td>
                  <td style={{ textAlign: 'center' }}>{c.recent_returns_30d ?? 0}</td>
                  <td style={{ textAlign: 'center' }}>
                    {(c.high_risk_returns || 0) > 0 ? (
                      <span className="risk-badge high">{c.high_risk_returns}</span>
                    ) : (
                      '0'
                    )}
                  </td>
                  <td style={{ textAlign: 'right' }}>₹{(c.total_refund_value || 0).toLocaleString('en-IN')}</td>
                  <td style={{ textAlign: 'center' }}>
                    <span className={`risk-badge ${(c.trust_score || 0) >= 70 ? 'low' : (c.trust_score || 0) >= 40 ? 'med' : 'high'}`}>
                      {(c.trust_score || 0).toFixed(0)} / 100
                    </span>
                  </td>
                  <td style={{ textAlign: 'center' }}>
                    {c.user_id || c.customer_id || c.id ? (
                      <Link
                        to={`/customers/${c.user_id || c.customer_id || c.id}`}
                        className="btn btn-outline"
                        style={{ padding: '0.3rem 0.65rem', fontSize: '0.75rem', whiteSpace: 'nowrap' }}
                      >
                        👤 View
                      </Link>
                    ) : (
                      <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function FinancialSummaryCard({ financial }) {
  if (!financial) return null;

  return (
    <div className="chart-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
        <div>
          <h3 style={{ fontSize: '1.1rem', fontWeight: 700 }}>Financial Impact & Protected Capital</h3>
          <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Return value breakdown and fraud loss avoidance metrics</p>
        </div>
      </div>

      <div className="metrics-grid">
        <div className="metric-card">
          <small>Total Requested Refunds</small>
          <div className="metric-value">₹{(financial.total_requested_refund || 0).toLocaleString('en-IN')}</div>
          <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Avg: ₹{(financial.avg_refund_amount || 0).toFixed(0)} / claim</span>
        </div>

        <div className="metric-card" style={{ borderColor: 'rgba(16, 185, 129, 0.3)' }}>
          <small style={{ color: '#86efac' }}>Approved Payouts</small>
          <div className="metric-value" style={{ color: '#10b981' }}>₹{(financial.total_approved_refund || 0).toLocaleString('en-IN')}</div>
          <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>Avg: ₹{(financial.avg_refund_amount || 0).toFixed(0)} / claim</span>
        </div>

        <div className="metric-card" style={{ borderColor: 'rgba(59, 130, 246, 0.3)' }}>
          <small style={{ color: '#93c5fd' }}>Protected Capital (Avoided Loss)</small>
          <div className="metric-value" style={{ color: '#38bdf8' }}>₹{(financial.avoided_refund_value || 0).toLocaleString('en-IN')}</div>
          <span style={{ color: '#93c5fd', fontSize: '0.75rem' }}>Saved via rejected claims</span>
        </div>

        <div className="metric-card" style={{ borderColor: 'rgba(239, 68, 68, 0.3)' }}>
          <small style={{ color: '#fca5a5' }}>Suspicious Exposure</small>
          <div className="metric-value" style={{ color: '#ef4444' }}>₹{(financial.suspicious_refund_value || 0).toLocaleString('en-IN')}</div>
          <span style={{ color: '#fca5a5', fontSize: '0.75rem' }}>Pending in Med/High risk</span>
        </div>
      </div>
    </div>
  );
}

function DashboardOverview() {
  const [timeRange, setTimeRange] = useState('30d');
  const [customerSort, setCustomerSort] = useState('returns');
  const [overview, setOverview] = useState(null);
  const [trends, setTrends] = useState([]);
  const [riskDistrib, setRiskDistrib] = useState(null);
  const [reasons, setReasons] = useState([]);
  const [products, setProducts] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [evidence, setEvidence] = useState(null);
  const [decisions, setDecisions] = useState(null);
  const [matrix, setMatrix] = useState(null);
  const [financial, setFinancial] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [returns, setReturns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const navigate = useNavigate();

  const loadData = async (range, sort) => {
    setLoading(true);
    setError(null);
    try {
      const [
        ovRes,
        trRes,
        rdRes,
        rrRes,
        prRes,
        cuRes,
        evRes,
        dcRes,
        mxRes,
        fnRes,
        alRes,
        rtRes,
      ] = await Promise.all([
        merchantApiCall(`/analytics/overview?time_range=${range}`),
        merchantApiCall(`/analytics/returns-trend?time_range=${range}`),
        merchantApiCall(`/analytics/risk-distribution?time_range=${range}`),
        merchantApiCall(`/analytics/return-reasons?time_range=${range}`),
        merchantApiCall(`/analytics/products?time_range=${range}`),
        merchantApiCall(`/analytics/customers?time_range=${range}&sort_by=${sort}`),
        merchantApiCall(`/analytics/evidence?time_range=${range}`),
        merchantApiCall(`/analytics/decisions?time_range=${range}`),
        merchantApiCall(`/analytics/risk-vs-decision?time_range=${range}`),
        merchantApiCall(`/analytics/financial?time_range=${range}`),
        merchantApiCall('/analytics/alerts'),
        merchantApiCall('/returns'),
      ]);

      setOverview(ovRes);
      setTrends((trRes && trRes.points) ? trRes.points : []);
      setRiskDistrib(rdRes);
      setReasons(rrRes.reasons || []);
      setProducts(prRes.products || []);
      setCustomers(cuRes.customers || []);
      setEvidence(evRes);
      setDecisions(dcRes);
      setMatrix(mxRes);
      setFinancial(fnRes);
      setAlerts((alRes && alRes.alerts) ? alRes.alerts : []);
      setReturns(rtRes || []);
    } catch (err) {
      console.error('Failed loading merchant analytics:', err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const token = localStorage.getItem('rs_merchant_token');
    if (!token) {
      navigate('/login');
      return;
    }
    loadData(timeRange, customerSort);
  }, [timeRange, navigate]);

  useEffect(() => {
    merchantApiCall(`/analytics/customers?time_range=${timeRange}&sort_by=${customerSort}`)
      .then((res) => setCustomers(res.customers || []))
      .catch((err) => console.error('Failed sorting customers:', err));
  }, [customerSort]);

  return (
    <div className="content-body">
      {/* Header with Title & Date Filter Bar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1.5rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.75rem', fontWeight: 800 }}>Merchant Analytics & Risk Intelligence</h1>
          <p style={{ color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
            Store-wide return trends, fraud signals, catalog vulnerability, and operational decision outcomes.
          </p>
        </div>
        <DateFilterBar timeRange={timeRange} setTimeRange={setTimeRange} />
      </div>

      {/* Operational Attention Alerts */}
      <AttentionAlertsPanel alerts={alerts} />

      {loading ? (
        <div style={{ padding: '3rem 0', textAlign: 'center', color: 'var(--text-secondary)' }}>
          Computing real-time store analytics & fraud intelligence...
        </div>
      ) : error ? (
        <div style={{ padding: '1.25rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', marginBottom: '2rem' }}>
          <strong>Error loading analytics:</strong> {error}
        </div>
      ) : (
        <>
          {/* Executive KPI Cards */}
          {overview && (
            <div className="metrics-grid">
              <div className="metric-card">
                <small>Total Returns</small>
                <div className="metric-value">{overview.total_returns.current}</div>
                <MetricDeltaBadge metric={overview.total_returns} />
              </div>

              <div className="metric-card" style={{ borderColor: 'rgba(245, 158, 11, 0.4)' }}>
                <small style={{ color: '#fcd34d' }}>Suspicious Return %</small>
                <div className="metric-value" style={{ color: '#f59e0b' }}>
                  {overview.total_returns?.current > 0
                    ? ((overview.suspicious_returns?.current / overview.total_returns.current) * 100).toFixed(1)
                    : '0.0'}%
                </div>
                <MetricDeltaBadge metric={overview.suspicious_returns} />
              </div>

              <div className="metric-card" style={{ borderColor: 'rgba(239, 68, 68, 0.4)' }}>
                <small style={{ color: '#fca5a5' }}>High-Risk Claims</small>
                <div className="metric-value" style={{ color: '#ef4444' }}>
                  {overview.high_risk_returns?.current || 0} ({overview.total_returns?.current > 0
                    ? ((overview.high_risk_returns?.current / overview.total_returns.current) * 100).toFixed(1)
                    : '0.0'}%)
                </div>
                <MetricDeltaBadge metric={overview.high_risk_returns} />
              </div>

              <div className="metric-card">
                <small>Store Return Rate</small>
                <div className="metric-value">
                  {(overview.return_rate_pct?.current ?? 0).toFixed(1)}%
                </div>
                <MetricDeltaBadge metric={overview.return_rate_pct} />
              </div>

              <div className="metric-card" style={{ borderColor: 'rgba(59, 130, 246, 0.4)' }}>
                <small style={{ color: '#93c5fd' }}>Pending Decisions</small>
                <div className="metric-value" style={{ color: '#38bdf8' }}>
                  {overview.pending_review_count ?? overview.pending_decisions ?? 0}
                </div>
                <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Require merchant review</span>
              </div>

              <div className="metric-card">
                <small>Suspicious Exposure</small>
                <div className="metric-value" style={{ color: '#f87171' }}>
                  ₹{((overview.suspicious_refund_value?.current ?? overview.suspicious_refund_amount?.current) || 0).toLocaleString('en-IN')}
                </div>
                <MetricDeltaBadge metric={overview.suspicious_refund_value ?? overview.suspicious_refund_amount} />
              </div>
            </div>
          )}

          {/* Grid 1: Daily Trends & Risk Distribution */}
          <div className="analytics-grid-2">
            <div className="chart-card">
              <ReturnTrendsChart trends={trends} />
            </div>
            <div className="chart-card">
              <RiskDistributionCard
                distribution={riskDistrib?.tiers}
                avgScore={null}
              />
            </div>
          </div>

          {/* Grid 2: Return Reasons & Decision Matrix */}
          <div className="analytics-grid-2">
            <div className="chart-card">
              <div style={{ marginBottom: '1rem' }}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700 }}>Return Reason Distribution & Suspicion</h3>
                <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Identify high-frequency or abuse-heavy claim reasons</p>
              </div>
              <ReturnReasonsTable reasons={reasons} />
            </div>
            <div className="chart-card">
              <div style={{ marginBottom: '1rem' }}>
                <h3 style={{ fontSize: '1rem', fontWeight: 700 }}>Merchant Decision Outcomes & Alignment</h3>
                <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)' }}>Operational actions vs Return Shield risk classifications</p>
              </div>
              <DecisionAnalyticsCard decisions={decisions} matrix={matrix} />
            </div>
          </div>

          {/* Product Risk Insights */}
          <div className="chart-card" style={{ marginBottom: '2rem' }}>
            <ProductRiskTable products={products} />
          </div>

          {/* Grid 3: Evidence Intelligence & Financial Impact */}
          <div className="analytics-grid-2">
            <EvidenceSummaryCard evidence={evidence} />
            <FinancialSummaryCard financial={financial} />
          </div>

          {/* Customer Return Pattern Intelligence */}
          <div className="chart-card" style={{ marginBottom: '2.5rem' }}>
            <CustomerPatternsTable
              customers={customers}
              sortBy={customerSort}
              setSortBy={setCustomerSort}
            />
          </div>

          {/* Live Return Claims Queue preserved at bottom */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
            <div>
              <h2 style={{ fontSize: '1.25rem', fontWeight: 700 }}>Live Return Claims Queue</h2>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Recent claims submitted to Return Shield</p>
            </div>
            <Link to="/returns" className="btn btn-outline">Full Return Claims Queue</Link>
          </div>

          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>Return ID</th>
                  <th>Order</th>
                  <th>Customer</th>
                  <th>Product</th>
                  <th>Claim Value</th>
                  <th>Risk Engine</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {returns.slice(0, 10).map((ret) => (
                  <tr key={ret.id}>
                    <td><strong>{ret.return_reference}</strong></td>
                    <td>#{ret.order_number || ret.order_id}</td>
                    <td>
                      {ret.user_id || ret.customer_id ? (
                        <Link to={`/customers/${ret.user_id || ret.customer_id}`} style={{ color: '#38bdf8', textDecoration: 'none', fontWeight: 600 }}>
                          {ret.customer_name || `User #${ret.user_id || ret.customer_id}`}
                        </Link>
                      ) : (
                        ret.customer_name || `User #${ret.user_id}`
                      )}
                    </td>
                    <td>{ret.product_name}</td>
                    <td>₹{(ret.refund_amount || 0).toLocaleString('en-IN')}</td>
                    <td>
                      {ret.risk_assessment ? (
                        <span className={`risk-badge ${ret.risk_assessment.risk_level.toLowerCase()}`}>
                          {ret.risk_assessment.risk_level} ({(ret.risk_assessment.final_risk_score ?? ret.risk_assessment.risk_score ?? 0).toFixed(0)})
                        </span>
                      ) : (
                        <span className="risk-badge med">Pending Evaluation</span>
                      )}
                    </td>
                    <td>
                      <span className={`risk-badge ${ret.status === 'APPROVED' ? 'low' : ret.status === 'REJECTED' ? 'high' : 'med'}`}>
                        {ret.status}
                      </span>
                    </td>
                    <td>
                      <Link to={`/returns/${ret.id}`} className="btn btn-outline" style={{ padding: '0.35rem 0.75rem', fontSize: '0.8rem' }}>
                        Inspect
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

function ReturnClaimsQueue() {
  const [returns, setReturns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [analyzingId, setAnalyzingId] = useState(null);

  useEffect(() => {
    merchantApiCall('/returns')
      .then(setReturns)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const handleRunRiskAnalysis = async (returnId) => {
    try {
      setAnalyzingId(returnId);
      const assessment = await merchantApiCall(`/returns/${returnId}/analyze-risk`, {
        method: 'POST',
      });
      setReturns((prev) =>
        prev.map((r) =>
          r.id === returnId ? { ...r, risk_assessment: assessment } : r
        )
      );
    } catch (err) {
      alert(`Error analyzing risk: ${err.message}`);
    } finally {
      setAnalyzingId(null);
    }
  };

  return (
    <div className="content-body">
      <div style={{ marginBottom: '2rem' }}>
        <h1 style={{ fontSize: '1.75rem', fontWeight: 800 }}>Incoming Return Claims Queue</h1>
        <p style={{ color: 'var(--text-secondary)' }}>
          Inspect returned products, evaluate Return Shield risk assessments, and examine customer-attached evidence.
        </p>
      </div>

      {loading ? (
        <p style={{ color: 'var(--text-secondary)' }}>Loading return queue...</p>
      ) : error ? (
        <div style={{ padding: '1rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)' }}>
          {error}
        </div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Reference</th>
                <th>Date</th>
                <th>Customer</th>
                <th>Product</th>
                <th>Reason</th>
                <th>Evidence</th>
                <th>Return Shield Risk</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {returns.map((ret) => (
                <tr key={ret.id}>
                  <td><strong>{ret.return_reference}</strong></td>
                  <td>{new Date(ret.created_at).toLocaleDateString()}</td>
                  <td>
                    {ret.user_id || ret.customer_id ? (
                      <Link to={`/customers/${ret.user_id || ret.customer_id}`} style={{ color: '#38bdf8', textDecoration: 'none', fontWeight: 600 }} title="View customer profile">
                        {ret.customer_name || `User #${ret.user_id || ret.customer_id}`}
                      </Link>
                    ) : (
                      ret.customer_name || `User #${ret.user_id}`
                    )}
                  </td>
                  <td>{ret.product_name}</td>
                  <td>{ret.reason}</td>
                  <td>
                    {ret.evidence_files && ret.evidence_files.length > 0 ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                        <span style={{ fontSize: '0.78rem', fontWeight: 600, color: '#f8fafc' }}>
                          📷 {ret.evidence_files.length} Photo{ret.evidence_files.length > 1 ? 's' : ''}
                        </span>
                        {ret.evidence_files.some((f) => f.analysis?.duplicate_detected) ? (
                          <span
                            style={{
                              fontSize: '0.65rem',
                              padding: '0.1rem 0.35rem',
                              borderRadius: '3px',
                              background: 'rgba(239, 68, 68, 0.2)',
                              color: '#fca5a5',
                              fontWeight: 700,
                              display: 'inline-block',
                              width: 'fit-content',
                            }}
                          >
                            ⚠️ Reuse Match
                          </span>
                        ) : ret.evidence_files.some((f) => f.analysis) ? (
                          <span
                            style={{
                              fontSize: '0.65rem',
                              padding: '0.1rem 0.35rem',
                              borderRadius: '3px',
                              background: 'rgba(16, 185, 129, 0.15)',
                              color: '#86efac',
                              fontWeight: 600,
                              display: 'inline-block',
                              width: 'fit-content',
                            }}
                          >
                            ✓ Evaluated
                          </span>
                        ) : (
                          <span style={{ fontSize: '0.68rem', color: 'var(--text-muted)' }}>Pending CV</span>
                        )}
                      </div>
                    ) : (
                      <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>None</span>
                    )}
                  </td>
                  <td>
                    {ret.risk_assessment ? (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                          <span
                            className={`risk-badge ${
                              ret.risk_assessment.risk_level === 'LOW'
                                ? 'low'
                                : ret.risk_assessment.risk_level === 'HIGH'
                                ? 'high'
                                : 'med'
                            }`}
                          >
                            {ret.risk_assessment.risk_level} · {ret.risk_assessment.final_risk_score ?? ret.risk_assessment.risk_score}/100
                          </span>
                          {ret.risk_assessment.ml_probability !== null && ret.risk_assessment.ml_probability !== undefined && (
                            <span style={{ fontSize: '0.7rem', padding: '0.15rem 0.4rem', borderRadius: '4px', background: 'rgba(99, 102, 241, 0.2)', color: '#c7d2fe', fontWeight: 600 }}>
                              ML {Math.round(ret.risk_assessment.ml_probability * 100)}%
                            </span>
                          )}
                        </div>
                        <span style={{ color: 'var(--text-muted)', fontSize: '0.72rem' }}>
                          {ret.risk_assessment.recommended_action} · Rule {ret.risk_assessment.rule_score ?? ret.risk_assessment.risk_score}/100
                        </span>
                      </div>
                    ) : (
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                        <span className="risk-badge med">Pending</span>
                        <button
                          onClick={() => handleRunRiskAnalysis(ret.id)}
                          disabled={analyzingId === ret.id}
                          className="btn btn-outline"
                          style={{ padding: '0.2rem 0.5rem', fontSize: '0.72rem' }}
                        >
                          {analyzingId === ret.id ? 'Analyzing...' : '⚡ Analyze'}
                        </button>
                      </div>
                    )}
                  </td>
                  <td>
                    <span className={`risk-badge ${ret.status === 'APPROVED' ? 'low' : ret.status === 'REJECTED' ? 'high' : 'med'}`}>
                      {ret.status}
                    </span>
                  </td>
                  <td>
                    <Link to={`/returns/${ret.id}`} className="btn btn-primary" style={{ padding: '0.35rem 0.85rem', fontSize: '0.8rem' }}>
                      Inspect Claim
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const REJECTION_PRESETS = {
  RETURN_WINDOW_EXPIRED: 'Your return request was submitted outside of the allowed store return policy window.',
  PRODUCT_NON_RETURNABLE: 'This product is designated as non-returnable under our standard store policy.',
  INSUFFICIENT_EVIDENCE: 'The submitted photo evidence was insufficient to verify the reported condition.',
  POLICY_VIOLATION: 'The return claim does not meet our store return guidelines and terms of service.',
  DUPLICATE_RETURN_PATTERN: 'The claim could not be processed in accordance with our return verification policy.',
  EVIDENCE_INCONSISTENCY: 'The submitted visual documentation did not meet product verification criteria.',
  MANUAL_REVIEW_DECISION: 'After manual review by our returns team, this return claim could not be accepted.',
  OTHER: 'Your return request did not meet our verification criteria under store return policy.',
};

const ESCALATION_PRESETS = [
  { value: 'HIGH_RISK_PATTERN', label: 'High Risk Pattern & Score' },
  { value: 'MULTIPLE_SIGNAL_CONFLICT', label: 'Multiple Conflicting Signals' },
  { value: 'EVIDENCE_CONFLICT', label: 'Image / Evidence Consistency Conflict' },
  { value: 'HIGH_VALUE_RETURN', label: 'High Value Merchandise Return' },
  { value: 'MANUAL_INVESTIGATION_REQUIRED', label: 'Requires Senior Staff / Fraud Investigation' },
  { value: 'OTHER', label: 'Other Staff Escalation Reason' },
];

function RiskDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [claim, setClaim] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [actionSuccess, setActionSuccess] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [analyzingEvidenceId, setAnalyzingEvidenceId] = useState(null);

  // Phase 6 Decision Engine States
  const [activeModal, setActiveModal] = useState(null); // 'APPROVE' | 'REJECT' | 'REQUEST_EVIDENCE' | 'ESCALATE'
  const [modalSubmitting, setModalSubmitting] = useState(false);
  const [approveNote, setApproveNote] = useState('');
  const [approveRefundAmount, setApproveRefundAmount] = useState('');
  const [rejectReason, setRejectReason] = useState('POLICY_VIOLATION');
  const [rejectCustomerMessage, setRejectCustomerMessage] = useState(REJECTION_PRESETS['POLICY_VIOLATION']);
  const [rejectInternalNote, setRejectInternalNote] = useState('');
  const [evidenceInstructions, setEvidenceInstructions] = useState('Please provide a clear, well-lit photo of the product serial number label and reported physical defect.');
  const [evidenceInternalNote, setEvidenceInternalNote] = useState('');
  const [escalateReason, setEscalateReason] = useState('HIGH_RISK_PATTERN');
  const [escalateInternalNote, setEscalateInternalNote] = useState('');
  const [quickNote, setQuickNote] = useState('');
  const [quickNoteSubmitting, setQuickNoteSubmitting] = useState(false);

  const refreshClaim = async () => {
    const updated = await merchantApiCall(`/returns/${id}`);
    setClaim(updated);
    return updated;
  };

  useEffect(() => {
    merchantApiCall(`/returns/${id}`)
      .then(setClaim)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  const handleAnalyzeEvidence = async (evidenceId) => {
    try {
      setAnalyzingEvidenceId(evidenceId);
      const analysisData = await merchantApiCall(`/evidence/${evidenceId}/analyze`, {
        method: 'POST',
      });
      // Update claim evidence_files in state
      setClaim((prev) => ({
        ...prev,
        evidence_files: prev.evidence_files.map((f) =>
          f.id === evidenceId ? { ...f, analysis: analysisData } : f
        ),
      }));
      // Automatically refresh risk assessment with new evidence signals
      const assessment = await merchantApiCall(`/returns/${id}/analyze-risk`, {
        method: 'POST',
      });
      setClaim((prev) => ({ ...prev, risk_assessment: assessment }));
      setActionSuccess('Evidence analyzed & risk assessment updated.');
      setTimeout(() => setActionSuccess(null), 3500);
    } catch (err) {
      setError(err.message);
    } finally {
      setAnalyzingEvidenceId(null);
    }
  };

  const handleRunAnalysis = async () => {
    try {
      setAnalyzing(true);
      const assessment = await merchantApiCall(`/returns/${id}/analyze-risk`, {
        method: 'POST',
      });
      setClaim((prev) => ({ ...prev, risk_assessment: assessment }));
      setActionSuccess('Return Shield Risk Engine successfully completed evaluation.');
      setTimeout(() => setActionSuccess(null), 3500);
    } catch (err) {
      setError(err.message);
    } finally {
      setAnalyzing(false);
    }
  };

  // Phase 6 Operational Decision Handlers
  const handleApprove = async (e) => {
    e.preventDefault();
    try {
      setModalSubmitting(true);
      await merchantApiCall(`/returns/${id}/approve`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          merchant_note: approveNote || null,
          refund_amount: approveRefundAmount ? Number(approveRefundAmount) : null,
        }),
      });
      await refreshClaim();
      setActionSuccess('Return request APPROVED by merchant authority.');
      setActiveModal(null);
      setApproveNote('');
      setTimeout(() => setActionSuccess(null), 4000);
    } catch (err) {
      setError(err.message);
    } finally {
      setModalSubmitting(false);
    }
  };

  const handleReject = async (e) => {
    e.preventDefault();
    try {
      setModalSubmitting(true);
      await merchantApiCall(`/returns/${id}/reject`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reason: rejectReason,
          customer_message: rejectCustomerMessage || null,
          internal_note: rejectInternalNote || null,
        }),
      });
      await refreshClaim();
      setActionSuccess('Return request REJECTED by merchant authority.');
      setActiveModal(null);
      setTimeout(() => setActionSuccess(null), 4000);
    } catch (err) {
      setError(err.message);
    } finally {
      setModalSubmitting(false);
    }
  };

  const handleRequestEvidence = async (e) => {
    e.preventDefault();
    try {
      setModalSubmitting(true);
      await merchantApiCall(`/returns/${id}/request-evidence`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          instructions: evidenceInstructions,
          internal_note: evidenceInternalNote || null,
        }),
      });
      await refreshClaim();
      setActionSuccess('Additional evidence request sent. Status changed to ADDITIONAL_EVIDENCE_REQUIRED.');
      setActiveModal(null);
      setTimeout(() => setActionSuccess(null), 4000);
    } catch (err) {
      setError(err.message);
    } finally {
      setModalSubmitting(false);
    }
  };

  const handleEscalate = async (e) => {
    e.preventDefault();
    try {
      setModalSubmitting(true);
      await merchantApiCall(`/returns/${id}/escalate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          reason: escalateReason,
          internal_note: escalateInternalNote || null,
        }),
      });
      await refreshClaim();
      setActionSuccess('Return claim ESCALATED for review.');
      setActiveModal(null);
      setTimeout(() => setActionSuccess(null), 4000);
    } catch (err) {
      setError(err.message);
    } finally {
      setModalSubmitting(false);
    }
  };

  const handleAddQuickNote = async (e) => {
    e.preventDefault();
    if (!quickNote.trim()) return;
    try {
      setQuickNoteSubmitting(true);
      await merchantApiCall(`/returns/${id}/notes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ note: quickNote }),
      });
      await refreshClaim();
      setQuickNote('');
      setActionSuccess('Confidential internal note added.');
      setTimeout(() => setActionSuccess(null), 3500);
    } catch (err) {
      setError(err.message);
    } finally {
      setQuickNoteSubmitting(false);
    }
  };

  const handleRejectReasonChange = (newReason) => {
    setRejectReason(newReason);
    setRejectCustomerMessage(REJECTION_PRESETS[newReason] || '');
  };

  if (loading) return <div className="content-body"><p>Loading claim details...</p></div>;
  if (!claim) return <div className="content-body"><p>Claim not found.</p></div>;

  const ra = claim.risk_assessment;

  return (
    <div className="content-body">
      <button onClick={() => navigate('/returns')} className="btn btn-outline" style={{ marginBottom: '1.5rem' }}>
        ← Back to Claims Queue
      </button>

      {actionSuccess && (
        <div style={{ padding: '0.85rem', background: 'rgba(16, 185, 129, 0.15)', color: '#6ee7b7', borderRadius: 'var(--radius-sm)', marginBottom: '1.5rem' }}>
          ✓ {actionSuccess}
        </div>
      )}

      {error && (
        <div style={{ padding: '0.85rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', marginBottom: '1.5rem' }}>
          {error}
        </div>
      )}

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '2rem' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '0.5rem' }}>
            <h1 style={{ fontSize: '2rem', fontWeight: 800 }}>{claim.return_reference}</h1>
            <span className={`risk-badge ${claim.status === 'APPROVED' ? 'low' : claim.status === 'REJECTED' ? 'high' : 'med'}`} style={{ fontSize: '0.9rem', padding: '0.4rem 0.8rem' }}>
              {claim.status}
            </span>
          </div>
          <p style={{ color: 'var(--text-secondary)' }}>
            Order #{claim.order_number || claim.order_id} · Filed by{' '}
            {claim.user_id || claim.customer_id ? (
              <Link to={`/customers/${claim.user_id || claim.customer_id}`} style={{ color: '#38bdf8', textDecoration: 'underline', fontWeight: 600 }}>
                {claim.customer_name || `Customer #${claim.user_id || claim.customer_id}`}
              </Link>
            ) : (
              <strong>{claim.customer_name}</strong>
            )}{' '}
            ({claim.customer_email}) on {new Date(claim.created_at).toLocaleString()}
          </p>
        </div>

        <div style={{ textAlign: 'right' }}>
          <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Refund Standing</div>
          <div style={{ fontWeight: 700, color: '#a5b4fc', marginTop: '0.2rem' }}>
            {claim.refund_status} (₹{(claim.refund_amount || 0).toLocaleString('en-IN')})
          </div>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.4fr 1fr', gap: '2rem' }}>
        {/* Left Column: Product Info & Risk Engine */}
        <div>
          <div className="metric-card" style={{ padding: '1.75rem', marginBottom: '1.5rem' }}>
            <h3 style={{ fontSize: '1.1rem', marginBottom: '1rem' }}>Claimed Product & Policy Context</h3>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1.25rem', fontSize: '0.95rem' }}>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Product Name:</span>
                <div style={{ fontWeight: 600 }}>{claim.product_name}</div>
              </div>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Product Category:</span>
                <div style={{ fontWeight: 600 }}>{claim.product_category || 'Electronics'}</div>
              </div>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Claim Value:</span>
                <div style={{ fontWeight: 600, color: '#a5b4fc' }}>₹{(claim.refund_amount || 0).toLocaleString('en-IN')}</div>
              </div>
              <div>
                <span style={{ color: 'var(--text-muted)' }}>Policy Check:</span>
                <div style={{ color: '#10b981', fontWeight: 600 }}>Eligibility Passed</div>
              </div>
            </div>

            <div style={{ marginTop: '1.5rem', borderTop: '1px solid var(--border-color)', paddingTop: '1.25rem' }}>
              <h4 style={{ fontSize: '0.95rem', color: 'var(--text-muted)', marginBottom: '0.4rem' }}>Customer Reason:</h4>
              <div style={{ fontSize: '1.05rem', fontWeight: 700, color: '#f8fafc' }}>
                {claim.reason}
              </div>
              <p style={{ marginTop: '0.5rem', color: 'var(--text-secondary)', background: 'rgba(0,0,0,0.2)', padding: '0.85rem', borderRadius: 'var(--radius-sm)' }}>
                "{claim.reason_details || 'No additional details provided by customer.'}"
              </p>
            </div>
          </div>

          {/* Return Shield Phase 3 Risk Engine */}
          <div className="metric-card" style={{ padding: '1.75rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <div>
                <h3 style={{ fontSize: '1.2rem', fontWeight: 800, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  🛡️ Return Shield Fraud Engine
                </h3>
                <small style={{ color: 'var(--text-muted)' }}>Engine Version: {ra?.engine_version || '1.0.0-rules'}</small>
              </div>
              <button
                onClick={handleRunAnalysis}
                disabled={analyzing}
                className="btn btn-primary"
                style={{ fontSize: '0.8rem', padding: '0.45rem 0.85rem' }}
              >
                {analyzing ? 'Evaluating...' : ra ? '⚡ Re-evaluate Risk' : '⚡ Run Risk Engine'}
              </button>
            </div>

            {ra ? (
              <div>
                {/* Composite Risk Score Header */}
                <div
                  style={{
                    background:
                      ra.risk_level === 'HIGH'
                        ? 'rgba(239, 68, 68, 0.1)'
                        : ra.risk_level === 'MEDIUM'
                        ? 'rgba(245, 158, 11, 0.1)'
                        : 'rgba(16, 185, 129, 0.1)',
                    border: `1px solid ${
                      ra.risk_level === 'HIGH'
                        ? 'rgba(239, 68, 68, 0.3)'
                        : ra.risk_level === 'MEDIUM'
                        ? 'rgba(245, 158, 11, 0.3)'
                        : 'rgba(16, 185, 129, 0.3)'
                    }`,
                    borderRadius: 'var(--radius-md)',
                    padding: '1.25rem',
                    marginBottom: '1.5rem',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                    <div>
                      <div style={{ fontSize: '0.8rem', textTransform: 'uppercase', letterSpacing: '0.05em', color: 'var(--text-muted)', fontWeight: 700 }}>
                        Composite Fraud Risk Score
                      </div>
                      <div style={{ fontSize: '2.5rem', fontWeight: 900, lineHeight: 1.1, marginTop: '0.3rem', color: ra.risk_level === 'HIGH' ? '#fca5a5' : ra.risk_level === 'MEDIUM' ? '#fcd34d' : '#86efac' }}>
                        {ra.risk_score} <span style={{ fontSize: '1.2rem', color: 'var(--text-muted)', fontWeight: 500 }}>/ 100</span>
                      </div>
                    </div>
                    <div style={{ textAlign: 'right' }}>
                      <span
                        className={`risk-badge ${
                          ra.risk_level === 'LOW' ? 'low' : ra.risk_level === 'HIGH' ? 'high' : 'med'
                        }`}
                        style={{ fontSize: '0.95rem', padding: '0.4rem 0.9rem', marginBottom: '0.4rem' }}
                      >
                        {ra.risk_level} RISK
                      </span>
                      <div style={{ fontSize: '0.85rem', fontWeight: 700, color: '#f8fafc', marginTop: '0.35rem' }}>
                        Action: <span style={{ color: ra.risk_level === 'HIGH' ? '#f87171' : ra.risk_level === 'MEDIUM' ? '#fbbf24' : '#34d399' }}>{ra.recommended_action}</span>
                      </div>
                    </div>
                  </div>

                  {/* Progress Meter Bar */}
                  <div className="risk-meter" style={{ marginTop: '1rem' }}>
                    <div
                      className={`risk-meter-bar ${
                        ra.risk_level === 'HIGH' ? 'high' : ra.risk_level === 'MEDIUM' ? 'med' : 'low'
                      }`}
                      style={{ width: `${Math.max(5, ra.final_risk_score ?? ra.risk_score)}%` }}
                    />
                  </div>
                </div>

                {/* Combined Intelligence Breakdown: Rule Score (70%) vs ML Probability (30%) */}
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginBottom: '1.25rem' }}>
                  <div
                    style={{
                      background: 'rgba(255, 255, 255, 0.03)',
                      border: '1px solid var(--border-color)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '1rem',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span style={{ fontSize: '0.78rem', textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>
                        Rule Score
                      </span>
                      <span style={{ fontSize: '0.72rem', color: '#a5b4fc', background: 'rgba(99, 102, 241, 0.15)', padding: '0.15rem 0.4rem', borderRadius: '4px' }}>
                        Weight: 70%
                      </span>
                    </div>
                    <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '0.4rem', color: '#f1f5f9' }}>
                      {ra.rule_score ?? ra.risk_score} <span style={{ fontSize: '0.9rem', color: 'var(--text-muted)' }}>/ 100</span>
                    </div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
                      Deterministic governance & policy
                    </div>
                  </div>

                  <div
                    style={{
                      background: 'rgba(255, 255, 255, 0.03)',
                      border: '1px solid var(--border-color)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '1rem',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <span style={{ fontSize: '0.78rem', textTransform: 'uppercase', color: 'var(--text-muted)', fontWeight: 700 }}>
                        ML Probability
                      </span>
                      <span style={{ fontSize: '0.72rem', color: '#6ee7b7', background: 'rgba(16, 185, 129, 0.15)', padding: '0.15rem 0.4rem', borderRadius: '4px' }}>
                        Weight: 30%
                      </span>
                    </div>
                    <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '0.4rem', color: '#38bdf8' }}>
                      {ra.ml_probability !== null && ra.ml_probability !== undefined
                        ? `${Math.round(ra.ml_probability * 100)}%`
                        : ra.ml_available === false
                        ? 'Unavailable'
                        : '—'}
                    </div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
                      RandomForest behavioral classifier
                    </div>
                  </div>
                </div>

                {/* Clear Guidance Banner: Rules explain WHY. ML estimates HOW LIKELY. */}
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '0.75rem 1rem',
                    background: 'linear-gradient(90deg, rgba(99, 102, 241, 0.12) 0%, rgba(56, 189, 248, 0.08) 100%)',
                    border: '1px solid rgba(99, 102, 241, 0.25)',
                    borderRadius: 'var(--radius-sm)',
                    marginBottom: '1.25rem',
                    fontSize: '0.85rem',
                  }}
                >
                  <div style={{ color: '#e0e7ff', fontWeight: 600 }}>
                    💡 <strong>Rules explain WHY. ML estimates HOW LIKELY.</strong>
                  </div>
                  <div style={{ fontSize: '0.75rem', color: '#94a3b8' }}>
                    Engine: {ra.engine_version || '2.0.0-rules+ml'}
                  </div>
                </div>

                {/* ML Contribution Card */}
                <div
                  style={{
                    padding: '0.85rem 1rem',
                    background: 'rgba(15, 23, 42, 0.6)',
                    border: '1px solid rgba(148, 163, 184, 0.15)',
                    borderRadius: 'var(--radius-sm)',
                    marginBottom: '1.5rem',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.75rem',
                  }}
                >
                  <span style={{ fontSize: '1.25rem' }}>🤖</span>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: '0.88rem', color: '#f8fafc' }}>
                      ML Contribution
                    </div>
                    <div style={{ fontSize: '0.82rem', color: '#cbd5e1', marginTop: '0.15rem' }}>
                      {ra.ml_available && ra.ml_probability !== null && ra.ml_probability !== undefined
                        ? `ML model estimates an ${Math.round(ra.ml_probability * 100)}% probability of suspicious return behavior.`
                        : 'ML model risk estimation unavailable; evaluated using 100% deterministic rule governance.'}
                    </div>
                  </div>
                </div>

                {/* Explainable Reasons */}
                <div style={{ marginBottom: '1.5rem' }}>
                  <h4 style={{ fontSize: '0.95rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '0.75rem' }}>
                    Explainable Drivers ({ra.reasons?.length || 0})
                  </h4>

                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                    {ra.reasons?.map((reason, idx) => (
                      <div
                        key={idx}
                        style={{
                          display: 'flex',
                          alignItems: 'flex-start',
                          gap: '0.65rem',
                          background: 'rgba(255, 255, 255, 0.02)',
                          padding: '0.75rem 1rem',
                          borderRadius: 'var(--radius-sm)',
                          borderLeft: `3px solid ${
                            ra.risk_level === 'HIGH' ? '#ef4444' : ra.risk_level === 'MEDIUM' ? '#f59e0b' : '#10b981'
                          }`,
                          fontSize: '0.9rem',
                        }}
                      >
                        <span>{ra.risk_level === 'HIGH' ? '⚠️' : ra.risk_level === 'MEDIUM' ? '⚡' : '✓'}</span>
                        <span style={{ color: '#e2e8f0', lineHeight: 1.4 }}>{reason}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Contributing Signals Breakdown */}
                <div>
                  <h4 style={{ fontSize: '0.95rem', color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: '0.75rem' }}>
                    Signal Weight Breakdown
                  </h4>
                  {ra.signals && ra.signals.length > 0 ? (
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                      {ra.signals.map((sig, idx) => (
                        <div
                          key={idx}
                          className={`signal-row ${
                            sig.severity === 'HIGH' ? 'high' : sig.severity === 'MEDIUM' ? 'med' : 'low'
                          }`}
                        >
                          <div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                              <span style={{ fontWeight: 700, fontSize: '0.85rem', color: '#f1f5f9' }}>
                                {sig.name}
                              </span>
                              <span
                                className={`risk-badge ${
                                  sig.severity === 'HIGH' ? 'high' : sig.severity === 'MEDIUM' ? 'med' : 'low'
                                }`}
                                style={{ fontSize: '0.65rem', padding: '0.15rem 0.4rem' }}
                              >
                                {sig.severity}
                              </span>
                            </div>
                            <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
                              {sig.reason}
                            </div>
                          </div>
                          <span className="signal-contribution-badge">
                            +{sig.score_contribution} pts
                          </span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div style={{ padding: '0.75rem', background: 'rgba(255, 255, 255, 0.02)', borderRadius: 'var(--radius-sm)', fontSize: '0.85rem', color: 'var(--text-muted)' }}>
                      No adverse risk signals triggered. Clean customer return history.
                    </div>
                  )}
                </div>

                {/* Multi-Signal Governance Notice */}
                <div
                  style={{
                    marginTop: '1.5rem',
                    padding: '0.85rem',
                    background: 'rgba(99, 102, 241, 0.08)',
                    borderRadius: 'var(--radius-sm)',
                    border: '1px solid rgba(99, 102, 241, 0.2)',
                    fontSize: '0.8rem',
                    color: '#c7d2fe',
                    lineHeight: 1.4,
                  }}
                >
                  💡 <strong>Multi-Signal Consensus Guarantee:</strong> Return Shield requires compounding behavioral evidence before designating a return as HIGH risk. Single signals alone never convict a customer. Final decision rests with the merchant.
                </div>
              </div>
            ) : (
              <div
                style={{
                  padding: '2rem',
                  textAlign: 'center',
                  background: 'rgba(0, 0, 0, 0.2)',
                  borderRadius: 'var(--radius-md)',
                  border: '1px dashed var(--border-color)',
                }}
              >
                <div style={{ fontSize: '2rem', marginBottom: '0.5rem' }}>🛡️</div>
                <h4 style={{ fontWeight: 700, marginBottom: '0.35rem' }}>Pending Risk Engine Evaluation</h4>
                <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', maxWidth: '380px', margin: '0 auto 1.25rem' }}>
                  Analyze customer order history, return velocity, refund ratios, and evidence patterns with Return Shield.
                </p>
                <button
                  onClick={handleRunAnalysis}
                  disabled={analyzing}
                  className="btn btn-primary"
                  style={{ padding: '0.65rem 1.25rem' }}
                >
                  {analyzing ? 'Evaluating Claim...' : '⚡ Run Return Shield Risk Engine'}
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Right Column: Evidence & Action Controls */}
        <div>
          <div className="metric-card" style={{ padding: '1.5rem', marginBottom: '1.5rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 800, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                📷 Evidence & Image Intelligence
              </h3>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                {claim.evidence_files?.length || 0} File(s)
              </span>
            </div>

            {claim.evidence_files && claim.evidence_files.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
                {claim.evidence_files.map((file) => (
                  <div
                    key={file.id}
                    style={{
                      borderRadius: 'var(--radius-md)',
                      overflow: 'hidden',
                      border: '1px solid var(--border-color)',
                      background: 'rgba(15, 23, 42, 0.6)',
                    }}
                  >
                    <div style={{ position: 'relative' }}>
                      <AuthenticatedEvidenceImage file={file} />
                      {file.analysis && (
                        <div style={{ position: 'absolute', top: '8px', right: '8px' }}>
                          <span
                            className={`risk-badge ${
                              file.analysis.quality_level === 'GOOD'
                                ? 'low'
                                : file.analysis.quality_level === 'POOR'
                                ? 'high'
                                : 'med'
                            }`}
                            style={{ fontSize: '0.7rem', boxShadow: '0 2px 4px rgba(0,0,0,0.5)' }}
                          >
                            {file.analysis.quality_level} Quality
                          </span>
                        </div>
                      )}
                    </div>

                    <div style={{ padding: '1rem' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
                        <span style={{ fontWeight: 700, fontSize: '0.85rem', color: '#f8fafc' }}>
                          {file.file_name}
                        </span>
                        <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                          {file.file_size_bytes ? `${Math.round(file.file_size_bytes / 1024)} KB` : 'Attached'}
                        </span>
                      </div>

                      {file.analysis ? (
                        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem', fontSize: '0.8rem' }}>
                          {/* Quality Metrics */}
                          <div
                            style={{
                              display: 'grid',
                              gridTemplateColumns: '1fr 1fr',
                              gap: '0.5rem',
                              background: 'rgba(255, 255, 255, 0.02)',
                              padding: '0.6rem',
                              borderRadius: 'var(--radius-sm)',
                            }}
                          >
                            <div>
                              <div style={{ color: 'var(--text-muted)', fontSize: '0.68rem', textTransform: 'uppercase' }}>
                                Blur / Variance
                              </div>
                              <div
                                style={{
                                  fontWeight: 700,
                                  color: file.analysis.blur_score < 100 ? '#fca5a5' : '#86efac',
                                  marginTop: '0.1rem',
                                }}
                              >
                                {Math.round(file.analysis.blur_score)}{' '}
                                <span style={{ fontSize: '0.7rem', fontWeight: 500 }}>
                                  {file.analysis.blur_score < 100 ? '(Blurry)' : '(Sharp)'}
                                </span>
                              </div>
                            </div>
                            <div>
                              <div style={{ color: 'var(--text-muted)', fontSize: '0.68rem', textTransform: 'uppercase' }}>
                                Bright / Contrast
                              </div>
                              <div style={{ fontWeight: 600, color: '#e2e8f0', marginTop: '0.1rem' }}>
                                {Math.round(file.analysis.brightness_score)} / {Math.round(file.analysis.contrast_score)}
                              </div>
                            </div>
                          </div>

                          {/* Perceptual Hash Duplicate Detection */}
                          <div
                            style={{
                              padding: '0.5rem 0.65rem',
                              borderRadius: 'var(--radius-sm)',
                              background: file.analysis.duplicate_detected
                                ? 'rgba(239, 68, 68, 0.15)'
                                : 'rgba(16, 185, 129, 0.1)',
                              border: `1px solid ${
                                file.analysis.duplicate_detected
                                  ? 'rgba(239, 68, 68, 0.3)'
                                  : 'rgba(16, 185, 129, 0.2)'
                              }`,
                            }}
                          >
                            <div
                              style={{
                                fontWeight: 700,
                                color: file.analysis.duplicate_detected ? '#fca5a5' : '#86efac',
                                display: 'flex',
                                alignItems: 'center',
                                gap: '0.35rem',
                              }}
                            >
                              <span>{file.analysis.duplicate_detected ? '⚠️' : '✓'}</span>
                              <span>
                                {file.analysis.duplicate_detected
                                  ? 'Duplicate Image Detected'
                                  : 'Unique Evidence Photo'}
                              </span>
                            </div>
                            <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>
                              dHash: {file.analysis.perceptual_hash ? `${file.analysis.perceptual_hash.slice(0, 16)}...` : 'N/A'}
                              {file.analysis.matched_evidence_id && ` · Match Return ID: #${file.analysis.matched_evidence_id}`}
                            </div>
                          </div>

                          {/* Catalog Match & Damage Heuristic */}
                          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem' }}>
                            <div
                              style={{
                                padding: '0.5rem 0.65rem',
                                background: 'rgba(255, 255, 255, 0.02)',
                                borderRadius: 'var(--radius-sm)',
                              }}
                            >
                              <div style={{ color: 'var(--text-muted)', fontSize: '0.68rem', textTransform: 'uppercase' }}>
                                Product Catalog Match
                              </div>
                              <div
                                style={{
                                  fontWeight: 700,
                                  color:
                                    file.analysis.product_similarity_score !== null
                                      ? file.analysis.product_similarity_score >= 50
                                        ? '#86efac'
                                        : '#fcd34d'
                                      : '#94a3b8',
                                  marginTop: '0.1rem',
                                }}
                              >
                                {file.analysis.product_similarity_score !== null
                                  ? `${Math.round(file.analysis.product_similarity_score)}% (${file.analysis.similarity_level})`
                                  : 'No Reference'}
                              </div>
                            </div>
                            <div
                              style={{
                                padding: '0.5rem 0.65rem',
                                background: 'rgba(255, 255, 255, 0.02)',
                                borderRadius: 'var(--radius-sm)',
                              }}
                            >
                              <div style={{ color: 'var(--text-muted)', fontSize: '0.68rem', textTransform: 'uppercase' }}>
                                Damage Heuristic
                              </div>
                              <div
                                style={{
                                  fontWeight: 700,
                                  color: file.analysis.damage_signal === 'POSSIBLE' ? '#fcd34d' : '#e2e8f0',
                                  marginTop: '0.1rem',
                                }}
                              >
                                {file.analysis.damage_signal}
                                {file.analysis.damage_confidence
                                  ? ` (${Math.round(file.analysis.damage_confidence * 100)}%)`
                                  : ''}
                              </div>
                            </div>
                          </div>

                          {/* Normalized Consistency Meter */}
                          <div
                            style={{
                              background: 'rgba(255, 255, 255, 0.03)',
                              padding: '0.65rem',
                              borderRadius: 'var(--radius-sm)',
                            }}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.35rem' }}>
                              <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                                Evidence Consistency Score
                              </span>
                              <span
                                style={{
                                  fontWeight: 800,
                                  fontSize: '0.8rem',
                                  color:
                                    file.analysis.evidence_consistency_score >= 60
                                      ? '#86efac'
                                      : file.analysis.evidence_consistency_score >= 40
                                      ? '#fcd34d'
                                      : '#fca5a5',
                                }}
                              >
                                {file.analysis.evidence_consistency_score} / 100 ({file.analysis.consistency_level})
                              </span>
                            </div>
                            <div className="risk-meter" style={{ height: '6px' }}>
                              <div
                                className={`risk-meter-bar ${
                                  file.analysis.evidence_consistency_score >= 60
                                    ? 'low'
                                    : file.analysis.evidence_consistency_score >= 40
                                    ? 'med'
                                    : 'high'
                                }`}
                                style={{ width: `${Math.max(5, file.analysis.evidence_consistency_score)}%` }}
                              />
                            </div>
                          </div>

                          <button
                            onClick={() => handleAnalyzeEvidence(file.id)}
                            disabled={analyzingEvidenceId === file.id}
                            className="btn btn-outline"
                            style={{ width: '100%', fontSize: '0.75rem', padding: '0.4rem 0.6rem', marginTop: '0.2rem' }}
                          >
                            {analyzingEvidenceId === file.id ? 'Analyzing Image...' : '🔄 Re-run Image Intelligence'}
                          </button>
                        </div>
                      ) : (
                        <div>
                          <p style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginBottom: '0.75rem' }}>
                            Visual quality, hashing, and reference similarity not yet processed.
                          </p>
                          <button
                            onClick={() => handleAnalyzeEvidence(file.id)}
                            disabled={analyzingEvidenceId === file.id}
                            className="btn btn-primary"
                            style={{ width: '100%', fontSize: '0.8rem', padding: '0.5rem' }}
                          >
                            {analyzingEvidenceId === file.id ? 'Processing Computer Vision...' : '⚡ Run Evidence Analysis'}
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}

                {/* Evidence Intelligence Governance Disclaimer */}
                <div
                  style={{
                    padding: '0.75rem',
                    background: 'rgba(99, 102, 241, 0.06)',
                    border: '1px solid rgba(99, 102, 241, 0.15)',
                    borderRadius: 'var(--radius-sm)',
                    fontSize: '0.72rem',
                    color: '#94a3b8',
                    lineHeight: 1.4,
                  }}
                >
                  ℹ️ <strong>Evidence Governance Notice:</strong> Evidence heuristics provide consistency signals for merchant evaluation and do not constitute an automated fraud determination.
                </div>
              </div>
            ) : (
              <div
                style={{
                  height: '180px',
                  borderRadius: 'var(--radius-md)',
                  background: '#090d16',
                  border: '1px dashed var(--border-color)',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  textAlign: 'center',
                  padding: '1rem',
                }}
              >
                <div style={{ fontSize: '2rem', marginBottom: '0.35rem' }}>📸</div>
                <p style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>No evidence photos attached by customer.</p>
              </div>
            )}
          </div>

          {/* Phase 6 Operational Recommendation Banner */}
          <div
            style={{
              padding: '1.25rem',
              borderRadius: 'var(--radius-md)',
              marginBottom: '1.5rem',
              background: ra
                ? ra.recommended_action === 'AUTO_APPROVE_RECOMMENDED'
                  ? 'linear-gradient(135deg, rgba(16, 185, 129, 0.15) 0%, rgba(16, 185, 129, 0.05) 100%)'
                  : ra.recommended_action === 'MANUAL_REVIEW'
                  ? 'linear-gradient(135deg, rgba(239, 68, 68, 0.15) 0%, rgba(239, 68, 68, 0.05) 100%)'
                  : 'linear-gradient(135deg, rgba(245, 158, 11, 0.15) 0%, rgba(245, 158, 11, 0.05) 100%)'
                : 'rgba(255, 255, 255, 0.03)',
              border: `1px solid ${
                ra
                  ? ra.recommended_action === 'AUTO_APPROVE_RECOMMENDED'
                    ? 'rgba(16, 185, 129, 0.35)'
                    : ra.recommended_action === 'MANUAL_REVIEW'
                    ? 'rgba(239, 68, 68, 0.35)'
                    : 'rgba(245, 158, 11, 0.35)'
                  : 'var(--border-color)'
              }`,
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
              <div style={{ fontSize: '0.75rem', textTransform: 'uppercase', letterSpacing: '0.05em', color: 'var(--text-muted)', fontWeight: 700 }}>
                🤖 Recommended Operational Action (Advisory)
              </div>
              <span
                className={`risk-badge ${
                  ra?.recommended_action === 'AUTO_APPROVE_RECOMMENDED'
                    ? 'low'
                    : ra?.recommended_action === 'MANUAL_REVIEW'
                    ? 'high'
                    : 'med'
                }`}
                style={{ fontSize: '0.75rem' }}
              >
                {ra ? ra.recommended_action : 'EVALUATION PENDING'}
              </span>
            </div>
            <div style={{ fontSize: '1.05rem', fontWeight: 800, color: '#f8fafc', marginBottom: '0.35rem' }}>
              {ra?.recommended_action === 'AUTO_APPROVE_RECOMMENDED' && 'Eligible for Auto-Approval'}
              {ra?.recommended_action === 'STANDARD_REVIEW' && 'Standard Return Review Recommended'}
              {ra?.recommended_action === 'ADDITIONAL_REVIEW' && 'Additional Inspection / Evidence Recommended'}
              {ra?.recommended_action === 'MANUAL_REVIEW' && 'Manual Investigation & Escalation Recommended'}
              {!ra && 'Run Risk Evaluation to generate decision recommendation'}
            </div>
            <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', margin: 0, lineHeight: 1.4 }}>
              {ra?.recommended_action === 'AUTO_APPROVE_RECOMMENDED' &&
                'Low risk composite score (0-15). Customer order history & policy check passed.'}
              {ra?.recommended_action === 'STANDARD_REVIEW' &&
                'Low-to-moderate risk (16-29). Standard merchant verification recommended.'}
              {ra?.recommended_action === 'ADDITIONAL_REVIEW' &&
                'Moderate risk (30-69) or image inconsistency detected. Requesting additional evidence is advised.'}
              {ra?.recommended_action === 'MANUAL_REVIEW' &&
                'Elevated composite risk (70-100) or high suspicious signals. Requires merchant investigation.'}
              {!ra && 'Evaluates deterministic rules, ML behavioral probability, and image consistency.'}
            </p>
            <div style={{ marginTop: '0.75rem', paddingTop: '0.65rem', borderTop: '1px solid rgba(255,255,255,0.06)', fontSize: '0.72rem', color: '#94a3b8' }}>
              ⚠️ <strong>Decision Governance:</strong> The recommended action is advisory. Return Shield never auto-approves or auto-rejects claims. All decisions are executed by authorized merchant personnel.
            </div>
          </div>

          {/* Merchant Decision Authority Controls */}
          <div className="metric-card" style={{ padding: '1.5rem', marginBottom: '1.5rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 800 }}>⚖️ Merchant Decision Authority</h3>
              <span className={`risk-badge ${claim.status === 'APPROVED' ? 'low' : claim.status === 'REJECTED' ? 'high' : 'med'}`}>
                {claim.status}
              </span>
            </div>

            {claim.status === 'APPROVED' || claim.status === 'REJECTED' || claim.status === 'COMPLETED' ? (
              <div style={{ padding: '1rem', background: 'rgba(255, 255, 255, 0.03)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
                <div style={{ fontWeight: 700, color: claim.status === 'APPROVED' ? '#86efac' : '#fca5a5' }}>
                  ✓ Claim is in Terminal State: {claim.status}
                </div>
                <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginTop: '0.35rem', marginBottom: 0 }}>
                  This return request has reached completion. Historical decisions and audit logs are permanently recorded below.
                </p>
                {claim.customer_message && (
                  <div style={{ marginTop: '0.75rem', padding: '0.5rem 0.75rem', background: 'rgba(0,0,0,0.25)', borderRadius: '4px', fontSize: '0.8rem' }}>
                    <strong style={{ color: 'var(--text-muted)' }}>Customer Notice: </strong>
                    <span style={{ color: '#e2e8f0' }}>"{claim.customer_message}"</span>
                  </div>
                )}
              </div>
            ) : (
              <div>
                <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: '1rem' }}>
                  Select an operational action to progress this return claim:
                </p>
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
                  <button
                    onClick={() => {
                      setApproveRefundAmount(claim.refund_amount || '');
                      setActiveModal('APPROVE');
                    }}
                    className="btn btn-success"
                    style={{ padding: '0.7rem 0.5rem', fontSize: '0.85rem', fontWeight: 700 }}
                  >
                    ✓ Approve Return
                  </button>
                  <button
                    onClick={() => setActiveModal('REQUEST_EVIDENCE')}
                    className="btn"
                    style={{ padding: '0.7rem 0.5rem', fontSize: '0.85rem', fontWeight: 700, background: '#f59e0b', color: '#111827' }}
                  >
                    📋 Request Evidence
                  </button>
                  <button
                    onClick={() => setActiveModal('ESCALATE')}
                    className="btn"
                    style={{ padding: '0.7rem 0.5rem', fontSize: '0.85rem', fontWeight: 700, background: '#6366f1', color: '#fff' }}
                  >
                    ⬆️ Escalate Claim
                  </button>
                  <button
                    onClick={() => setActiveModal('REJECT')}
                    className="btn btn-danger"
                    style={{ padding: '0.7rem 0.5rem', fontSize: '0.85rem', fontWeight: 700 }}
                  >
                    ✕ Reject Return
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Confidential Internal Notes */}
          <div className="metric-card" style={{ padding: '1.5rem', marginBottom: '1.5rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 800, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                🔒 Internal Staff Notes
              </h3>
              <span style={{ fontSize: '0.68rem', padding: '0.15rem 0.4rem', borderRadius: '4px', background: 'rgba(99, 102, 241, 0.15)', color: '#c7d2fe', fontWeight: 600 }}>
                Confidential / Merchant Only
              </span>
            </div>

            <div style={{ maxHeight: '220px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.65rem', marginBottom: '1rem' }}>
              {claim.internal_notes && claim.internal_notes.length > 0 ? (
                claim.internal_notes.map((note) => (
                  <div
                    key={note.id}
                    style={{
                      padding: '0.65rem 0.85rem',
                      background: 'rgba(255, 255, 255, 0.02)',
                      borderRadius: 'var(--radius-sm)',
                      borderLeft: '3px solid #6366f1',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--text-muted)', marginBottom: '0.25rem' }}>
                      <span style={{ fontWeight: 600, color: '#e0e7ff' }}>{note.merchant_name || `Merchant #${note.merchant_id}`}</span>
                      <span>{new Date(note.created_at).toLocaleString()}</span>
                    </div>
                    <p style={{ fontSize: '0.85rem', color: '#f1f5f9', margin: 0, lineHeight: 1.4 }}>
                      {note.note}
                    </p>
                  </div>
                ))
              ) : (
                <div style={{ padding: '0.75rem', background: 'rgba(0,0,0,0.15)', borderRadius: 'var(--radius-sm)', fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                  No internal notes recorded yet.
                </div>
              )}
            </div>

            <form onSubmit={handleAddQuickNote} style={{ display: 'flex', gap: '0.5rem' }}>
              <input
                type="text"
                className="form-input"
                placeholder="Write confidential note..."
                value={quickNote}
                onChange={(e) => setQuickNote(e.target.value)}
                style={{ fontSize: '0.82rem', padding: '0.45rem 0.75rem' }}
              />
              <button
                type="submit"
                disabled={quickNoteSubmitting || !quickNote.trim()}
                className="btn btn-outline"
                style={{ padding: '0.45rem 0.85rem', fontSize: '0.82rem', whiteSpace: 'nowrap' }}
              >
                {quickNoteSubmitting ? 'Saving...' : 'Add Note'}
              </button>
            </form>
          </div>

          {/* Audit Trail & Decision History */}
          <div className="metric-card" style={{ padding: '1.5rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
              <h3 style={{ fontSize: '1.05rem', fontWeight: 800, display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
                📜 Audit Trail & History
              </h3>
              <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                {claim.audit_trail?.length || 0} Event(s)
              </span>
            </div>

            {claim.audit_trail && claim.audit_trail.length > 0 ? (
              <div className="timeline-list">
                {claim.audit_trail.map((event) => {
                  let dotClass = 'info';
                  if (event.action === 'RETURN_APPROVED') dotClass = 'success';
                  else if (event.action === 'RETURN_REJECTED') dotClass = 'danger';
                  else if (event.action === 'EVIDENCE_REQUESTED' || event.action === 'RETURN_ESCALATED') dotClass = 'warning';

                  return (
                    <div key={event.id} className="timeline-item">
                      <div className={`timeline-dot ${dotClass}`} />
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                        <div>
                          <span style={{ fontWeight: 700, fontSize: '0.82rem', color: '#f8fafc' }}>
                            {event.action.replace(/_/g, ' ')}
                          </span>
                          <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginLeft: '0.5rem' }}>
                            by {event.actor_name || event.actor_role}
                          </span>
                        </div>
                        <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                          {new Date(event.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                        </span>
                      </div>

                      {event.previous_status && event.new_status && (
                        <div style={{ fontSize: '0.75rem', marginTop: '0.2rem', color: 'var(--text-secondary)' }}>
                          Status: <span style={{ textDecoration: 'line-through' }}>{event.previous_status}</span> → <strong>{event.new_status}</strong>
                        </div>
                      )}

                      {event.reason && (
                        <div style={{ fontSize: '0.78rem', color: '#cbd5e1', marginTop: '0.2rem' }}>
                          Reason: <em>{event.reason}</em>
                        </div>
                      )}

                      {event.note && (
                        <div style={{ fontSize: '0.75rem', color: '#94a3b8', background: 'rgba(0,0,0,0.2)', padding: '0.35rem 0.5rem', borderRadius: '4px', marginTop: '0.3rem' }}>
                          "{event.note}"
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            ) : (
              <p style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>No audit events logged yet.</p>
            )}
          </div>
        </div>
      </div>

      {/* Decision Modals */}
      {activeModal === 'APPROVE' && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3 style={{ color: '#86efac' }}>✓ Approve Return & Refund</h3>
              <button className="modal-close-btn" onClick={() => setActiveModal(null)}>×</button>
            </div>
            <form onSubmit={handleApprove}>
              <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', marginBottom: '1.25rem' }}>
                Approving return <strong>{claim.return_reference}</strong> will advance the claim status to <strong>APPROVED</strong> and authorize the refund payout.
              </p>

              <div className="form-group">
                <label className="form-label">Authorized Refund Amount (₹)</label>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  className="form-input"
                  value={approveRefundAmount}
                  onChange={(e) => setApproveRefundAmount(e.target.value)}
                  placeholder={`Default: ₹${claim.refund_amount || 0}`}
                />
                <small style={{ color: 'var(--text-muted)', display: 'block', marginTop: '0.3rem' }}>
                  Standard order item value: ₹{(claim.refund_amount || 0).toLocaleString('en-IN')}
                </small>
              </div>

              <div className="form-group">
                <label className="form-label">Internal Approval Note (Optional)</label>
                <textarea
                  className="form-textarea"
                  rows="3"
                  placeholder="e.g., Customer verified; satisfactory defect photo confirmed; policy exception approved..."
                  value={approveNote}
                  onChange={(e) => setApproveNote(e.target.value)}
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1.5rem' }}>
                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={() => setActiveModal(null)}
                  disabled={modalSubmitting}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-success"
                  disabled={modalSubmitting}
                >
                  {modalSubmitting ? 'Processing Approval...' : 'Confirm & Authorize Refund'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {activeModal === 'REJECT' && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3 style={{ color: '#fca5a5' }}>✕ Reject Return Claim</h3>
              <button className="modal-close-btn" onClick={() => setActiveModal(null)}>×</button>
            </div>
            <form onSubmit={handleReject}>
              <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', marginBottom: '1.25rem' }}>
                Rejecting return <strong>{claim.return_reference}</strong> transitions the status to terminal <strong>REJECTED</strong>.
              </p>

              <div className="form-group">
                <label className="form-label">Structured Rejection Reason</label>
                <select
                  className="form-select"
                  value={rejectReason}
                  onChange={(e) => handleRejectReasonChange(e.target.value)}
                >
                  <option value="RETURN_WINDOW_EXPIRED">Outside Return Policy Window</option>
                  <option value="PRODUCT_NON_RETURNABLE">Product Non-Returnable Item</option>
                  <option value="INSUFFICIENT_EVIDENCE">Insufficient / Inconclusive Evidence</option>
                  <option value="POLICY_VIOLATION">Store Policy Terms Violation</option>
                  <option value="DUPLICATE_RETURN_PATTERN">Duplicate / Repeated Claim Pattern</option>
                  <option value="EVIDENCE_INCONSISTENCY">Evidence / Image Inconsistency</option>
                  <option value="MANUAL_REVIEW_DECISION">Manual Review Determination</option>
                  <option value="OTHER">Other Rejection Reason</option>
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Customer-Facing Explanation (Safe Policy Text)</label>
                <textarea
                  className="form-textarea"
                  rows="3"
                  value={rejectCustomerMessage}
                  onChange={(e) => setRejectCustomerMessage(e.target.value)}
                  placeholder="Polite, policy-compliant explanation shown to customer in their portal..."
                />
                <small style={{ color: 'var(--text-muted)', display: 'block', marginTop: '0.3rem' }}>
                  🛡️ Customer safety guarantee: Raw fraud scores or internal ML metrics will NEVER be displayed to the customer.
                </small>
              </div>

              <div className="form-group">
                <label className="form-label">Confidential Internal Staff Note (Optional)</label>
                <textarea
                  className="form-textarea"
                  rows="2"
                  value={rejectInternalNote}
                  onChange={(e) => setRejectInternalNote(e.target.value)}
                  placeholder="Staff-only rationale, evidence analysis details, or investigator notes..."
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1.5rem' }}>
                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={() => setActiveModal(null)}
                  disabled={modalSubmitting}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-danger"
                  disabled={modalSubmitting}
                >
                  {modalSubmitting ? 'Rejecting Claim...' : 'Confirm Claim Rejection'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {activeModal === 'REQUEST_EVIDENCE' && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3 style={{ color: '#fcd34d' }}>📋 Request Additional Evidence</h3>
              <button className="modal-close-btn" onClick={() => setActiveModal(null)}>×</button>
            </div>
            <form onSubmit={handleRequestEvidence}>
              <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', marginBottom: '1.25rem' }}>
                Updates return <strong>{claim.return_reference}</strong> to <strong>ADDITIONAL_EVIDENCE_REQUIRED</strong> and prompts the customer to upload new photos.
              </p>

              <div className="form-group">
                <label className="form-label">Customer Instructions (Required)</label>
                <textarea
                  className="form-textarea"
                  rows="4"
                  required
                  value={evidenceInstructions}
                  onChange={(e) => setEvidenceInstructions(e.target.value)}
                  placeholder="Provide specific instructions (e.g. upload clear photo of item serial number barcode)..."
                />
                <small style={{ color: 'var(--text-muted)', display: 'block', marginTop: '0.3rem' }}>
                  This instruction will be prominently displayed in the customer portal with an upload prompt.
                </small>
              </div>

              <div className="form-group">
                <label className="form-label">Internal Staff Note (Optional)</label>
                <textarea
                  className="form-textarea"
                  rows="2"
                  value={evidenceInternalNote}
                  onChange={(e) => setEvidenceInternalNote(e.target.value)}
                  placeholder="Context for team members..."
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1.5rem' }}>
                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={() => setActiveModal(null)}
                  disabled={modalSubmitting}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn"
                  style={{ background: '#f59e0b', color: '#111827', fontWeight: 700 }}
                  disabled={modalSubmitting || !evidenceInstructions.trim()}
                >
                  {modalSubmitting ? 'Sending Request...' : 'Send Evidence Request'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {activeModal === 'ESCALATE' && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3 style={{ color: '#c7d2fe' }}>⬆️ Escalate Claim for Review</h3>
              <button className="modal-close-btn" onClick={() => setActiveModal(null)}>×</button>
            </div>
            <form onSubmit={handleEscalate}>
              <p style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', marginBottom: '1.25rem' }}>
                Escalate <strong>{claim.return_reference}</strong> to <strong>ESCALATED</strong> status for supervisor review or specialized fraud investigation.
              </p>

              <div className="form-group">
                <label className="form-label">Escalation Reason</label>
                <select
                  className="form-select"
                  value={escalateReason}
                  onChange={(e) => setEscalateReason(e.target.value)}
                >
                  {ESCALATION_PRESETS.map((p) => (
                    <option key={p.value} value={p.value}>{p.label}</option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">Investigator / Supervisor Note (Optional)</label>
                <textarea
                  className="form-textarea"
                  rows="3"
                  value={escalateInternalNote}
                  onChange={(e) => setEscalateInternalNote(e.target.value)}
                  placeholder="Describe why this claim requires senior review or manual investigation..."
                />
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.75rem', marginTop: '1.5rem' }}>
                <button
                  type="button"
                  className="btn btn-outline"
                  onClick={() => setActiveModal(null)}
                  disabled={modalSubmitting}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={modalSubmitting}
                >
                  {modalSubmitting ? 'Escalating...' : 'Confirm Escalation'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function CustomerHistory() {
  const [customers, setCustomers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [sortBy, setSortBy] = useState('returns');
  const [search, setSearch] = useState('');

  useEffect(() => {
    merchantApiCall(`/analytics/customers?time_range=all&sort_by=${sortBy}`)
      .then((res) => setCustomers(res.customers || []))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [sortBy]);

  const filtered = customers.filter(
    (c) =>
      c.customer_name?.toLowerCase().includes(search.toLowerCase()) ||
      c.customer_email?.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="content-body">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '2rem', flexWrap: 'wrap', gap: '1rem' }}>
        <div>
          <h1 style={{ fontSize: '1.75rem', fontWeight: 800 }}>Customer Return Behavioral Profiles</h1>
          <p style={{ color: 'var(--text-secondary)' }}>
            All customers — order history, return frequency, risk classification, and trust scoring.
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
          <input
            type="text"
            placeholder="Search name or email..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{
              padding: '0.4rem 0.8rem',
              background: 'var(--bg-secondary)',
              border: '1px solid var(--border-color)',
              borderRadius: 'var(--radius-sm)',
              color: '#fff',
              fontSize: '0.85rem',
              width: 220,
            }}
          />
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>SORT:</span>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              style={{
                padding: '0.35rem 0.6rem',
                background: 'var(--bg-secondary)',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-sm)',
                color: '#fff',
                fontSize: '0.8rem',
              }}
            >
              <option value="returns">Total Returns</option>
              <option value="return_ratio">Return Ratio %</option>
              <option value="high_risk">High Risk Claims</option>
              <option value="refund_value">Refund Amount</option>
            </select>
          </div>
        </div>
      </div>

      <div style={{ padding: '0.65rem 1rem', background: 'rgba(239, 68, 68, 0.08)', border: '1px solid rgba(239, 68, 68, 0.25)', borderRadius: 'var(--radius-sm)', color: '#fca5a5', fontSize: '0.75rem', marginBottom: '1.5rem' }}>
        🔒 <strong>CONFIDENTIAL INTERNAL INTELLIGENCE:</strong> Customer risk metrics and trust scores are strictly restricted to authorized merchant personnel.
      </div>

      {loading ? (
        <p style={{ color: 'var(--text-secondary)' }}>Loading customer profiles...</p>
      ) : error ? (
        <div style={{ padding: '1rem', background: 'rgba(239,68,68,0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)' }}>{error}</div>
      ) : (
        <div className="table-container">
          <table>
            <thead>
              <tr>
                <th>Customer</th>
                <th>Email</th>
                <th style={{ textAlign: 'center' }}>Orders</th>
                <th style={{ textAlign: 'center' }}>Returns</th>
                <th style={{ textAlign: 'center' }}>Return Ratio</th>
                <th style={{ textAlign: 'center' }}>High Risk</th>
                <th style={{ textAlign: 'right' }}>Total Refund ₹</th>
                <th style={{ textAlign: 'center' }}>AI Trust Score</th>
                <th style={{ textAlign: 'center' }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr><td colSpan="9" style={{ textAlign: 'center', color: 'var(--text-muted)', padding: '2rem' }}>No customers found.</td></tr>
              ) : filtered.map((c) => (
                <tr key={c.user_id}>
                  <td>
                    <strong>{c.customer_name}</strong>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>ID #{c.user_id}</div>
                  </td>
                  <td style={{ color: 'var(--text-secondary)' }}>{c.customer_email}</td>
                  <td style={{ textAlign: 'center' }}>{c.total_orders}</td>
                  <td style={{ textAlign: 'center' }}>{c.total_returns}</td>
                  <td style={{ textAlign: 'center' }}>
                    <span style={{ fontWeight: 600, color: c.return_ratio_pct >= 40 ? '#ef4444' : c.return_ratio_pct >= 20 ? '#f59e0b' : 'inherit' }}>
                      {(c.return_ratio_pct || 0).toFixed(1)}%
                    </span>
                  </td>
                  <td style={{ textAlign: 'center' }}>
                    {(c.high_risk_returns || 0) > 0 ? (
                      <span className="risk-badge high">{c.high_risk_returns}</span>
                    ) : '0'}
                  </td>
                  <td style={{ textAlign: 'right' }}>₹{(c.total_refund_value || 0).toLocaleString('en-IN')}</td>
                  <td style={{ textAlign: 'center' }}>
                    <span className={`risk-badge ${(c.trust_score || 0) >= 70 ? 'low' : (c.trust_score || 0) >= 40 ? 'med' : 'high'}`}>
                      {(c.trust_score || 0).toFixed(0)} / 100
                    </span>
                  </td>
                  <td style={{ textAlign: 'center' }}>
                    {c.user_id || c.customer_id || c.id ? (
                      <Link
                        to={`/customers/${c.user_id || c.customer_id || c.id}`}
                        className="btn btn-primary"
                        style={{ padding: '0.35rem 0.8rem', fontSize: '0.78rem', whiteSpace: 'nowrap' }}
                      >
                        👤 View Profile
                      </Link>
                    ) : (
                      <span style={{ color: 'var(--text-muted)', fontSize: '0.75rem' }}>—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function CustomerProfilePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('orders');

  useEffect(() => {
    if (!id || id === 'undefined' || isNaN(Number(id))) {
      setError('Invalid customer ID specified. Please choose a customer from the customer directory.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    merchantApiCall(`/analytics/customers/${id}`)
      .then(setProfile)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="content-body"><p style={{ color: 'var(--text-secondary)' }}>Loading customer profile...</p></div>;
  if (error) return (
    <div className="content-body">
      <button onClick={() => navigate('/customers')} className="btn btn-outline" style={{ marginBottom: '1.5rem' }}>← Back to Customers</button>
      <div style={{ padding: '1.25rem', background: 'rgba(239,68,68,0.12)', border: '1px solid rgba(239,68,68,0.25)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', maxWidth: 600 }}>
        <h4 style={{ marginBottom: '0.5rem', color: '#ef4444', fontSize: '1rem' }}>Unable to load customer profile</h4>
        <p style={{ fontSize: '0.88rem', marginBottom: '1rem', color: '#e2e8f0' }}>{error}</p>
        <button onClick={() => navigate('/customers')} className="btn btn-primary" style={{ fontSize: '0.8rem' }}>
          Browse Customer Profiles
        </button>
      </div>
    </div>
  );
  if (!profile) return null;

  const trustColor = profile.trust_score >= 70 ? '#10b981' : profile.trust_score >= 40 ? '#f59e0b' : '#ef4444';
  const trustClass = profile.trust_score >= 70 ? 'low' : profile.trust_score >= 40 ? 'med' : 'high';

  return (
    <div className="content-body">
      <button onClick={() => navigate('/customers')} className="btn btn-outline" style={{ marginBottom: '1.5rem' }}>← Back to Customer Profiles</button>

      {/* Customer Profile Header Card */}
      <div
        style={{
          background: 'linear-gradient(135deg, rgba(99,102,241,0.12) 0%, rgba(56,189,248,0.07) 100%)',
          border: '1px solid rgba(99,102,241,0.3)',
          borderRadius: 'var(--radius-md)',
          padding: '2rem',
          marginBottom: '2rem',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          flexWrap: 'wrap',
          gap: '1.5rem',
        }}
      >
        <div style={{ display: 'flex', gap: '1.5rem', alignItems: 'flex-start' }}>
          <div
            style={{
              width: 64,
              height: 64,
              borderRadius: '50%',
              background: `linear-gradient(135deg, ${trustColor}33 0%, ${trustColor}11 100%)`,
              border: `2px solid ${trustColor}55`,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontSize: '1.75rem',
              flexShrink: 0,
            }}
          >
            👤
          </div>
          <div>
            <h1 style={{ fontSize: '1.65rem', fontWeight: 800, marginBottom: '0.2rem' }}>{profile.customer_name}</h1>
            <p style={{ color: 'var(--text-secondary)', fontSize: '0.92rem', marginBottom: '0.6rem' }}>{profile.customer_email}</p>
            <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
              <span className={`risk-badge ${trustClass}`} style={{ fontSize: '0.8rem' }}>Trust: {profile.trust_score.toFixed(0)}/100</span>
              <span className={`risk-badge ${profile.is_active ? 'low' : 'high'}`} style={{ fontSize: '0.8rem' }}>{profile.is_active ? 'Active Account' : 'Inactive'}</span>
              {profile.high_risk_return_count > 0 && (
                <span className="risk-badge high" style={{ fontSize: '0.8rem' }}>⚠️ {profile.high_risk_return_count} High Risk Claims</span>
              )}
            </div>
          </div>
        </div>

        {/* Summary Stats */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '1rem', minWidth: 400 }}>
          <div style={{ textAlign: 'center', padding: '0.85rem', background: 'rgba(255,255,255,0.04)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
            <div style={{ fontSize: '1.6rem', fontWeight: 800 }}>{profile.total_orders}</div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>Total Orders</div>
          </div>
          <div style={{ textAlign: 'center', padding: '0.85rem', background: 'rgba(255,255,255,0.04)', borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-color)' }}>
            <div style={{ fontSize: '1.6rem', fontWeight: 800 }}>{profile.total_returns}</div>
            <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: '0.2rem' }}>Total Returns</div>
          </div>
          <div style={{ textAlign: 'center', padding: '0.85rem', background: 'rgba(16,185,129,0.06)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(16,185,129,0.2)' }}>
            <div style={{ fontSize: '1.6rem', fontWeight: 800, color: '#10b981' }}>{profile.return_ratio_pct.toFixed(1)}%</div>
            <div style={{ fontSize: '0.72rem', color: '#86efac', marginTop: '0.2rem' }}>Return Ratio</div>
          </div>
          <div style={{ textAlign: 'center', padding: '0.85rem', background: 'rgba(99,102,241,0.06)', borderRadius: 'var(--radius-sm)', border: '1px solid rgba(99,102,241,0.2)' }}>
            <div style={{ fontSize: '1.4rem', fontWeight: 800, color: '#a5b4fc' }}>₹{(profile.total_refund_value || 0).toLocaleString('en-IN')}</div>
            <div style={{ fontSize: '0.72rem', color: '#c7d2fe', marginTop: '0.2rem' }}>Total Refunds</div>
          </div>
        </div>
      </div>

      {/* Tab Switcher */}
      <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.5rem', borderBottom: '1px solid var(--border-color)', paddingBottom: '0' }}>
        {[{ key: 'orders', label: `📦 Order History (${profile.orders.length})` }, { key: 'returns', label: `⚠️ Return Claims (${profile.returns.length})` }].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key)}
            style={{
              padding: '0.65rem 1.25rem',
              background: 'none',
              border: 'none',
              borderBottom: activeTab === tab.key ? '2px solid #6366f1' : '2px solid transparent',
              color: activeTab === tab.key ? '#a5b4fc' : 'var(--text-muted)',
              fontWeight: activeTab === tab.key ? 700 : 400,
              fontSize: '0.9rem',
              cursor: 'pointer',
              transition: 'all 0.15s ease',
              marginBottom: '-1px',
            }}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Orders Tab */}
      {activeTab === 'orders' && (
        <div className="chart-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
            <div>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700 }}>Complete Order History</h3>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>All orders placed by this customer, newest first</p>
            </div>
            <span className="risk-badge info" style={{ fontSize: '0.75rem' }}>{profile.orders.length} Orders</span>
          </div>

          {profile.orders.length === 0 ? (
            <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>No orders found for this customer.</div>
          ) : (
            <div className="table-container">
              <table>
                <thead>
                  <tr>
                    <th>Order #</th>
                    <th>Date</th>
                    <th>Items</th>
                    <th style={{ textAlign: 'right' }}>Total ₹</th>
                    <th style={{ textAlign: 'center' }}>Status</th>
                    <th>Delivered</th>
                  </tr>
                </thead>
                <tbody>
                  {profile.orders.map((order) => (
                    <tr key={order.id}>
                      <td><strong>#{order.order_number}</strong></td>
                      <td style={{ color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
                        {order.created_at ? new Date(order.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—'}
                      </td>
                      <td>
                        {order.items && order.items.length > 0 ? (
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
                            {order.items.map((item, idx) => (
                              <div key={idx} style={{ fontSize: '0.82rem' }}>
                                <span style={{ fontWeight: 600 }}>{item.product_name}</span>
                                <span style={{ color: 'var(--text-muted)', marginLeft: '0.4rem' }}>×{item.quantity} @ ₹{item.unit_price.toLocaleString('en-IN')}</span>
                              </div>
                            ))}
                          </div>
                        ) : '—'}
                      </td>
                      <td style={{ textAlign: 'right', fontWeight: 700, color: '#a5b4fc' }}>₹{(order.total_amount || 0).toLocaleString('en-IN')}</td>
                      <td style={{ textAlign: 'center' }}>
                        <span className={`risk-badge ${order.status === 'DELIVERED' ? 'low' : order.status === 'CANCELLED' ? 'high' : 'med'}`}>
                          {order.status}
                        </span>
                      </td>
                      <td style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
                        {order.delivered_at ? new Date(order.delivered_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Returns Tab */}
      {activeTab === 'returns' && (
        <div className="chart-card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1.25rem' }}>
            <div>
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700 }}>Complete Return Claim History</h3>
              <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>All return requests filed by this customer with risk scores</p>
            </div>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <span className="risk-badge low" style={{ fontSize: '0.75rem' }}>{profile.approved_returns} Approved</span>
              <span className="risk-badge high" style={{ fontSize: '0.75rem' }}>{profile.rejected_returns} Rejected</span>
            </div>
          </div>

          {profile.returns.length === 0 ? (
            <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--text-muted)' }}>No return claims filed by this customer.</div>
          ) : (
            <div className="table-container">
              <table>
                <thead>
                  <tr>
                    <th>Return Ref.</th>
                    <th>Date</th>
                    <th>Product</th>
                    <th>Reason</th>
                    <th style={{ textAlign: 'center' }}>Risk</th>
                    <th style={{ textAlign: 'center' }}>Status</th>
                    <th style={{ textAlign: 'right' }}>Refund ₹</th>
                    <th style={{ textAlign: 'center' }}>Evidence</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {profile.returns.map((ret) => (
                    <tr key={ret.id}>
                      <td><strong style={{ fontFamily: 'monospace', fontSize: '0.82rem' }}>{ret.return_reference}</strong></td>
                      <td style={{ color: 'var(--text-secondary)', fontSize: '0.82rem' }}>
                        {ret.created_at ? new Date(ret.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—'}
                      </td>
                      <td>
                        <div style={{ fontWeight: 600, fontSize: '0.88rem' }}>{ret.product_name}</div>
                        {ret.product_category && <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{ret.product_category}</div>}
                      </td>
                      <td style={{ fontSize: '0.85rem', color: 'var(--text-secondary)' }}>{ret.reason}</td>
                      <td style={{ textAlign: 'center' }}>
                        {ret.risk_score !== null && ret.risk_score !== undefined ? (
                          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '0.2rem' }}>
                            <span className={`risk-badge ${ret.risk_level === 'LOW' ? 'low' : ret.risk_level === 'HIGH' ? 'high' : 'med'}`}>
                              {ret.risk_level} · {ret.risk_score.toFixed(0)}
                            </span>
                            {ret.ml_probability !== null && ret.ml_probability !== undefined && (
                              <span style={{ fontSize: '0.65rem', padding: '0.1rem 0.35rem', borderRadius: '3px', background: 'rgba(99,102,241,0.2)', color: '#c7d2fe' }}>
                                ML {Math.round(ret.ml_probability * 100)}%
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="risk-badge med" style={{ fontSize: '0.72rem' }}>Not Evaluated</span>
                        )}
                      </td>
                      <td style={{ textAlign: 'center' }}>
                        <span className={`risk-badge ${ret.status === 'APPROVED' ? 'low' : ret.status === 'REJECTED' ? 'high' : 'med'}`}>
                          {ret.status}
                        </span>
                      </td>
                      <td style={{ textAlign: 'right', fontWeight: 700, color: ret.refund_amount > 0 ? '#a5b4fc' : 'var(--text-muted)' }}>
                        {ret.refund_amount > 0 ? `₹${ret.refund_amount.toLocaleString('en-IN')}` : '—'}
                      </td>
                      <td style={{ textAlign: 'center', fontSize: '0.82rem', color: 'var(--text-muted)' }}>
                        {ret.evidence_count > 0 ? `📷 ${ret.evidence_count}` : '—'}
                      </td>
                      <td>
                        <Link
                          to={`/returns/${ret.id}`}
                          className="btn btn-outline"
                          style={{ padding: '0.3rem 0.65rem', fontSize: '0.75rem', whiteSpace: 'nowrap' }}
                        >
                          Inspect
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function Login({ onAuthenticated }) {
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const data = await merchantApiCall('/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });

      // Verify merchant role via /me
      const profile = await merchantApiCall('/auth/me', {
        headers: { Authorization: `Bearer ${data.access_token}` },
      });

      if (profile.role !== 'merchant' && profile.role !== 'admin') {
        throw new Error('Access denied: User does not have merchant privileges.');
      }

      localStorage.setItem('rs_merchant_token', data.access_token);
      localStorage.setItem('rs_merchant_user', JSON.stringify(profile));
      onAuthenticated(profile);
      navigate('/');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '100vh', width: '100%' }}>
      <div className="metric-card" style={{ width: '440px', padding: '2.5rem' }}>
        <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
          <div style={{ fontSize: '2.5rem', marginBottom: '0.5rem' }}>🛡️</div>
          <h2>Merchant Risk Portal</h2>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.9rem', marginTop: '0.25rem' }}>
            Return Shield Fraud Management System
          </p>
        </div>

        {error && (
          <div style={{ padding: '0.75rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', marginBottom: '1.25rem', fontSize: '0.9rem' }}>
            {error}
          </div>
        )}

        <form onSubmit={handleLogin}>
          <div style={{ marginBottom: '1.25rem' }}>
            <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '0.4rem' }}>
              Merchant Work Email
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              style={{
                width: '100%',
                padding: '0.75rem',
                background: '#090d16',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-sm)',
                color: '#fff',
              }}
              required
            />
          </div>
          <div style={{ marginBottom: '1.5rem' }}>
            <label style={{ display: 'block', fontSize: '0.8rem', color: 'var(--text-secondary)', marginBottom: '0.4rem' }}>
              Password
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              style={{
                width: '100%',
                padding: '0.75rem',
                background: '#090d16',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-sm)',
                color: '#fff',
              }}
              required
            />
          </div>
          <button type="submit" disabled={loading} className="btn btn-primary" style={{ width: '100%', padding: '0.75rem' }}>
            {loading ? 'Authenticating...' : 'Access Merchant Portal'}
          </button>
        </form>
      </div>
    </div>
  );
}

function MerchantAccounts({ currentUser }) {
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    store_name: '',
    password: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  if (currentUser?.role !== 'admin') {
    return (
      <div className="content-body">
        <h1>Administrator access required</h1>
      </div>
    );
  }

  const handleSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    setError(null);
    setSuccess(null);

    try {
      const merchant = await merchantApiCall('/auth/merchants', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...form,
          store_name: form.store_name || null,
        }),
      });
      setSuccess(`Merchant account created for ${merchant.email}.`);
      setForm({ full_name: '', email: '', store_name: '', password: '' });
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="content-body">
      <h1 style={{ fontSize: '1.75rem', fontWeight: 800 }}>Create Merchant Account</h1>
      <p style={{ color: 'var(--text-secondary)', margin: '0.5rem 0 1.5rem' }}>
        Create a merchant login for this store. Passwords must be at least 12 characters.
      </p>
      <form className="metric-card" onSubmit={handleSubmit} style={{ maxWidth: '560px', gap: '1rem' }}>
        {error && (
          <div role="alert" style={{ color: '#fca5a5' }}>{error}</div>
        )}
        {success && (
          <div role="status" style={{ color: '#86efac' }}>{success}</div>
        )}
        <label>
          Full name
          <input
            required
            minLength={2}
            value={form.full_name}
            onChange={(event) => setForm({ ...form, full_name: event.target.value })}
            style={accountInputStyle}
          />
        </label>
        <label>
          Work email
          <input
            required
            type="email"
            value={form.email}
            onChange={(event) => setForm({ ...form, email: event.target.value })}
            style={accountInputStyle}
          />
        </label>
        <label>
          Store name (optional)
          <input
            value={form.store_name}
            onChange={(event) => setForm({ ...form, store_name: event.target.value })}
            style={accountInputStyle}
          />
        </label>
        <label>
          Temporary password
          <input
            required
            type="password"
            minLength={12}
            maxLength={72}
            autoComplete="new-password"
            value={form.password}
            onChange={(event) => setForm({ ...form, password: event.target.value })}
            style={accountInputStyle}
          />
        </label>
        <button type="submit" className="btn btn-primary" disabled={loading}>
          {loading ? 'Creating account...' : 'Create merchant account'}
        </button>
      </form>
    </div>
  );
}

const accountInputStyle = {
  display: 'block',
  width: '100%',
  marginTop: '0.4rem',
  padding: '0.75rem',
  background: '#090d16',
  border: '1px solid var(--border-color)',
  borderRadius: 'var(--radius-sm)',
  color: '#fff',
};

export default function App() {
  const location = useLocation();
  const [currentUser, setCurrentUser] = useState(() => {
    const storedUser = localStorage.getItem('rs_merchant_user');
    return storedUser ? JSON.parse(storedUser) : null;
  });
  const isLoginPage = location.pathname === '/login';

  const handleLogout = () => {
    localStorage.removeItem('rs_merchant_token');
    localStorage.removeItem('rs_merchant_user');
  };

  if (isLoginPage) {
    return <Login onAuthenticated={setCurrentUser} />;
  }

  return (
    <div className="app-layout">
      <Sidebar isAdmin={currentUser?.role === 'admin'} />
      <div className="main-content">
        <header className="top-bar">
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <span style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Connected Service:</span>
            <span className="risk-badge low" style={{ fontSize: '0.7rem' }}>API v1 Live</span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
            <span style={{ fontSize: '0.9rem', fontWeight: 600 }}>Risk Operations Manager</span>
            <Link to="/login" onClick={handleLogout} className="btn btn-outline" style={{ padding: '0.35rem 0.75rem', fontSize: '0.8rem' }}>
              Sign Out
            </Link>
          </div>
        </header>
        <Routes>
          <Route path="/accounts" element={<MerchantAccounts currentUser={currentUser} />} />
          <Route path="/" element={<DashboardOverview />} />
          <Route path="/analytics" element={<DashboardOverview />} />
          <Route path="/returns" element={<ReturnClaimsQueue />} />
          <Route path="/returns/:id" element={<RiskDetails />} />
          <Route path="/customers" element={<CustomerHistory />} />
          <Route path="/customers/:id" element={<CustomerProfilePage />} />
          <Route path="/login" element={<Login />} />
        </Routes>
      </div>
    </div>
  );
}
