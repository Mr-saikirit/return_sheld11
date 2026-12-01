import React, { useState, useEffect } from 'react';
import { Routes, Route, Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import './index.css';

const API_BASE = import.meta.env.VITE_API_URL || (
  import.meta.env.DEV ? 'http://localhost:8000/api/v1' : ''
);

// Helper for API calls with token management
async function apiCall(endpoint, options = {}) {
  if (!API_BASE) {
    throw new Error('VITE_API_URL must be configured for production.');
  }

  const token = localStorage.getItem('rs_customer_token');
  const headers = { ...options.headers };

  if (token && !headers['Authorization']) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const errorMsg = data.detail || data.message || 'API request failed';
    throw new Error(typeof errorMsg === 'string' ? errorMsg : JSON.stringify(errorMsg));
  }
  return data;
}

function Header({ user, onLogout }) {
  return (
    <header className="header">
      <Link to="/" className="brand">
        <span>🛡️</span> Return Shield Store
      </Link>
      <nav className="nav-links">
        <Link to="/" className="nav-link">Home</Link>
        <Link to="/products" className="nav-link">Catalog</Link>
        <Link to="/orders" className="nav-link">Orders</Link>
        <Link to="/returns" className="nav-link">My Returns</Link>
        <Link to="/dashboard" className="nav-link">Dashboard</Link>
        {user ? (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <span style={{ fontSize: '0.85rem', color: '#a5b4fc', fontWeight: 600 }}>
              {user.name}
            </span>
            <button onClick={onLogout} className="btn btn-outline btn-sm">
              Sign Out
            </button>
          </div>
        ) : (
          <Link to="/login" className="btn btn-primary btn-sm">
            Sign In
          </Link>
        )}
      </nav>
    </header>
  );
}

function Home() {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiCall('/products')
      .then(setProducts)
      .catch((err) => console.error(err))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="container">
      <section className="hero">
        <span className="hero-tag">Return Shield Verified Storefront</span>
        <h1>Shop with Confidence.<br />Transparent Return Policies.</h1>
        <p>
          Experience our live catalog with clear return eligibility upfront. Return Shield verifies policy
          windows, order integrity, and evidence validation seamlessly.
        </p>
        <div style={{ display: 'flex', gap: '1rem', justifyContent: 'center' }}>
          <Link to="/products" className="btn btn-primary">Explore Products</Link>
          <Link to="/orders" className="btn btn-outline">My Orders</Link>
        </div>
      </section>

      <h2 style={{ marginBottom: '1.5rem' }}>Featured Products</h2>
      {loading ? (
        <p style={{ color: 'var(--text-secondary)' }}>Loading catalog from Return Shield API...</p>
      ) : (
        <div className="grid">
          {products.slice(0, 4).map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      )}
    </div>
  );
}

function ProductCard({ product }) {
  return (
    <div className="card">
      <img
        src={product.image_url || 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=800'}
        alt={product.name}
        className="card-img"
      />
      <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>{product.category}</span>
      <h3>{product.name}</h3>
      <div className="card-price">₹{product.price.toLocaleString('en-IN')}</div>
      <div style={{ marginBottom: '1rem' }}>
        {product.is_returnable ? (
          <span className="badge badge-success">✓ Returnable ({product.return_window_days} days)</span>
        ) : (
          <span className="badge badge-warning">⚠ Non-Returnable Policy</span>
        )}
      </div>
      <Link to={`/product/${product.id}`} className="btn btn-outline btn-sm" style={{ marginTop: 'auto' }}>
        View Details & Policy
      </Link>
    </div>
  );
}

function Products() {
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiCall('/products')
      .then(setProducts)
      .catch((err) => console.error(err))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="container">
      <div style={{ marginBottom: '2rem' }}>
        <h1>Product Catalog</h1>
        <p style={{ color: 'var(--text-secondary)' }}>
          Browse returnable products and protected non-returnable goods.
        </p>
      </div>

      {loading ? (
        <p style={{ color: 'var(--text-secondary)' }}>Loading catalog...</p>
      ) : (
        <div className="grid">
          {products.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      )}
    </div>
  );
}

function ProductDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [product, setProduct] = useState(null);
  const [loading, setLoading] = useState(true);
  const [orderProcessing, setOrderProcessing] = useState(false);
  const [orderSuccess, setOrderSuccess] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    apiCall(`/products/${id}`)
      .then(setProduct)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  const handleOrder = async () => {
    const token = localStorage.getItem('rs_customer_token');
    if (!token) {
      navigate('/login');
      return;
    }

    setOrderProcessing(true);
    setError(null);

    try {
      const order = await apiCall('/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          items: [{ product_id: product.id, quantity: 1 }],
        }),
      });
      setOrderSuccess(order);
    } catch (err) {
      setError(err.message);
    } finally {
      setOrderProcessing(false);
    }
  };

  if (loading) return <div className="container"><p>Loading product details...</p></div>;
  if (!product) return <div className="container"><p>Product not found.</p></div>;

  return (
    <div className="container">
      {orderSuccess ? (
        <div className="form-card" style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>🎉</div>
          <h2>Order Placed Successfully!</h2>
          <p style={{ color: 'var(--text-secondary)', marginTop: '0.5rem' }}>
            Order Number: <strong>{orderSuccess.order_number}</strong>
          </p>
          <p style={{ marginTop: '0.5rem' }}>Total Amount: ₹{orderSuccess.total_amount.toLocaleString('en-IN')}</p>
          <div style={{ marginTop: '1.5rem', display: 'flex', gap: '1rem', justifyContent: 'center' }}>
            <Link to="/orders" className="btn btn-primary">View in My Orders</Link>
            <Link to="/products" className="btn btn-outline">Continue Shopping</Link>
          </div>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '3rem', alignItems: 'center' }}>
          <img
            src={product.image_url || 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=800'}
            alt={product.name}
            style={{ width: '100%', height: '420px', objectFit: 'cover', borderRadius: 'var(--radius-lg)' }}
          />
          <div>
            <span className="badge badge-primary" style={{ marginBottom: '0.5rem' }}>{product.category}</span>
            <h1 style={{ marginBottom: '1rem' }}>{product.name}</h1>
            <div className="card-price" style={{ fontSize: '2rem', marginBottom: '1rem' }}>
              ₹{product.price.toLocaleString('en-IN')}
            </div>
            <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem' }}>{product.description}</p>

            <div style={{ marginBottom: '2rem', padding: '1rem', background: 'rgba(255,255,255,0.03)', borderRadius: 'var(--radius-md)' }}>
              <div style={{ fontWeight: 600, marginBottom: '0.4rem' }}>Return Policy:</div>
              {product.is_returnable ? (
                <div className="badge badge-success" style={{ padding: '0.5rem 1rem', fontSize: '0.9rem' }}>
                  ✓ Return eligible within {product.return_window_days} days of delivery
                </div>
              ) : (
                <div className="badge badge-warning" style={{ padding: '0.5rem 1rem', fontSize: '0.9rem' }}>
                  ⚠ Non-Returnable: This item is protected against return claims under store policy.
                </div>
              )}
            </div>

            {error && (
              <div style={{ padding: '0.75rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', marginBottom: '1rem' }}>
                {error}
              </div>
            )}

            <button
              onClick={handleOrder}
              disabled={orderProcessing}
              className="btn btn-primary"
              style={{ width: '100%', padding: '0.85rem' }}
            >
              {orderProcessing ? 'Processing Order...' : 'Place Instant Order'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function Orders() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const navigate = useNavigate();

  useEffect(() => {
    const token = localStorage.getItem('rs_customer_token');
    if (!token) {
      navigate('/login');
      return;
    }
    apiCall('/orders')
      .then(setOrders)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [navigate]);

  if (loading) return <div className="container"><p>Loading orders from database...</p></div>;

  return (
    <div className="container">
      <h1 style={{ marginBottom: '0.5rem' }}>Your Orders</h1>
      <p style={{ color: 'var(--text-secondary)', marginBottom: '2rem' }}>
        Select any delivered order item to initiate an eligible return request.
      </p>

      {error && (
        <div style={{ padding: '0.75rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', marginBottom: '1rem' }}>
          {error}
        </div>
      )}

      {orders.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: '3rem' }}>
          <h3>No Orders Found</h3>
          <p style={{ color: 'var(--text-secondary)', margin: '0.5rem 0 1.5rem' }}>You haven't placed any orders yet.</p>
          <Link to="/products" className="btn btn-primary">Shop Products Now</Link>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {orders.map((order) => (
            <div key={order.id} className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', borderBottom: '1px solid var(--border-color)', paddingBottom: '0.75rem', marginBottom: '1rem' }}>
                <div>
                  <strong>{order.order_number}</strong>
                  <span style={{ color: 'var(--text-muted)', marginLeft: '1rem', fontSize: '0.85rem' }}>
                    {new Date(order.created_at).toLocaleDateString()}
                  </span>
                </div>
                <div>
                  <span className="badge badge-success">{order.status}</span>
                  <strong style={{ marginLeft: '1rem' }}>₹{order.total_amount.toLocaleString('en-IN')}</strong>
                </div>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
                {order.items.map((item) => (
                  <div key={item.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div>
                      <h4 style={{ margin: 0 }}>{item.product_name}</h4>
                      <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', marginTop: '0.2rem' }}>
                        Qty: {item.quantity} · Price: ₹{item.unit_price.toLocaleString('en-IN')}
                      </div>
                      <div style={{ marginTop: '0.35rem' }}>
                        {item.is_returnable ? (
                          <span className="badge badge-success" style={{ fontSize: '0.75rem' }}>
                            ✓ Returnable ({item.return_window_days} days)
                          </span>
                        ) : (
                          <span className="badge badge-warning" style={{ fontSize: '0.75rem' }}>
                            ⚠ Non-Returnable Policy
                          </span>
                        )}
                      </div>
                    </div>

                    <div>
                      {item.is_returnable ? (
                        <Link
                          to={`/return/${order.id}?productId=${item.product_id}&name=${encodeURIComponent(item.product_name)}`}
                          className="btn btn-outline btn-sm"
                        >
                          Request Return
                        </Link>
                      ) : (
                        <span style={{ fontSize: '0.8rem', color: '#f59e0b', fontWeight: 600 }}>
                          Policy: Non-Returnable
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function RequestReturn() {
  const { orderId } = useParams();
  const [searchParams] = useSearchParams();
  const productIdFromQuery = searchParams.get('productId');
  const productNameFromQuery = searchParams.get('name');

  const navigate = useNavigate();
  const [order, setOrder] = useState(null);
  const [selectedProductId, setSelectedProductId] = useState(productIdFromQuery ? Number(productIdFromQuery) : null);
  const [reason, setReason] = useState('Damaged product');
  const [details, setDetails] = useState('');
  const [file, setFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successResult, setSuccessResult] = useState(null);

  useEffect(() => {
    apiCall(`/orders/${orderId}`)
      .then((ord) => {
        setOrder(ord);
        if (!selectedProductId && ord.items.length > 0) {
          setSelectedProductId(ord.items[0].product_id);
        }
      })
      .catch((err) => setError(err.message));
  }, [orderId, selectedProductId]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedProductId) {
      setError('Please select a product item to return.');
      return;
    }

    setSubmitting(true);
    setError(null);

    try {
      // 1. Submit return request payload
      const returnResult = await apiCall('/returns', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          order_id: Number(orderId),
          product_id: Number(selectedProductId),
          reason,
          reason_details: details,
        }),
      });

      // 2. Upload evidence file if provided
      if (file) {
        const formData = new FormData();
        formData.append('file', file);
        const token = localStorage.getItem('rs_customer_token');
        await fetch(`${API_BASE}/returns/${returnResult.id}/evidence`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
          body: formData,
        });
      }

      setSuccessResult(returnResult);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="container">
      <div className="form-card" style={{ maxWidth: '580px' }}>
        <h2 style={{ marginBottom: '0.5rem' }}>Submit Return Request</h2>
        <p style={{ color: 'var(--text-secondary)', marginBottom: '1.5rem', fontSize: '0.9rem' }}>
          Order Reference: #{order ? order.order_number : `ORD-${orderId}`}
        </p>

        {successResult ? (
          <div style={{ textAlign: 'center', padding: '2rem 0' }}>
            <div style={{ fontSize: '3rem', marginBottom: '1rem' }}>🛡️</div>
            <h3>Return Request Submitted Successfully!</h3>
            <p style={{ color: 'var(--text-secondary)', marginTop: '0.5rem' }}>
              Return Reference ID: <strong>{successResult.return_reference}</strong>
            </p>
            <div style={{ marginTop: '1rem', padding: '0.85rem', background: 'rgba(99, 102, 241, 0.12)', borderRadius: 'var(--radius-sm)' }}>
              <span style={{ fontSize: '0.9rem', color: '#a5b4fc' }}>
                Status: <strong>{successResult.status}</strong> · Stored in database and ready for merchant review.
              </span>
            </div>
            <div style={{ marginTop: '1.5rem', display: 'flex', gap: '1rem', justifyContent: 'center' }}>
              <Link to="/returns" className="btn btn-primary">Track My Returns</Link>
              <Link to="/orders" className="btn btn-outline">Back to Orders</Link>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            {error && (
              <div style={{ padding: '0.85rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', marginBottom: '1.25rem', fontSize: '0.9rem' }}>
                ⚠️ Policy Notice: {error}
              </div>
            )}

            {order && (
              <div className="form-group">
                <label className="form-label">Select Item to Return</label>
                <select
                  className="form-select"
                  value={selectedProductId || ''}
                  onChange={(e) => setSelectedProductId(Number(e.target.value))}
                >
                  {order.items.map((item) => (
                    <option key={item.id} value={item.product_id}>
                      {item.product_name} (₹{item.unit_price.toLocaleString('en-IN')}) {item.is_returnable ? '' : '— [NON-RETURNABLE]'}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="form-group">
              <label className="form-label">Return Reason</label>
              <select
                className="form-select"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
              >
                <option value="Damaged product">Damaged product</option>
                <option value="Wrong product received">Wrong product received</option>
                <option value="Product not as described">Product not as described</option>
                <option value="Missing item/accessory">Missing item/accessory</option>
                <option value="Defective product">Defective product</option>
                <option value="Size/fit issue">Size/fit issue</option>
                <option value="Changed mind">Changed mind</option>
                <option value="Other">Other</option>
              </select>
            </div>

            <div className="form-group">
              <label className="form-label">Detailed Explanation</label>
              <textarea
                className="form-textarea"
                rows="4"
                placeholder="Describe the issue with clear specifics..."
                value={details}
                onChange={(e) => setDetails(e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label">Attach Photo Evidence (JPG, JPEG, PNG)</label>
              <input
                type="file"
                className="form-input"
                accept=".jpg,.jpeg,.png,image/jpeg,image/png"
                onChange={(e) => setFile(e.target.files[0])}
              />
              <small style={{ color: 'var(--text-muted)', display: 'block', marginTop: '0.4rem' }}>
                Required for unboxing, defect verification, and physical inspection review.
              </small>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="btn btn-primary"
              style={{ width: '100%', marginTop: '1rem' }}
            >
              {submitting ? 'Verifying Eligibility & Submitting...' : 'Submit Return Request'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}

function Returns() {
  const [returns, setReturns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [uploadingId, setUploadingId] = useState(null);
  const [selectedFiles, setSelectedFiles] = useState({});
  const [uploadSuccess, setUploadSuccess] = useState(null);
  const navigate = useNavigate();

  const loadReturns = () => {
    return apiCall('/returns')
      .then(setReturns)
      .catch((err) => setError(err.message));
  };

  useEffect(() => {
    const token = localStorage.getItem('rs_customer_token');
    if (!token) {
      navigate('/login');
      return;
    }
    loadReturns().finally(() => setLoading(false));
  }, [navigate]);

  const handleFileChange = (returnId, file) => {
    setSelectedFiles((prev) => ({ ...prev, [returnId]: file }));
  };

  const handleUploadEvidence = async (returnId) => {
    const file = selectedFiles[returnId];
    if (!file) return;

    try {
      setUploadingId(returnId);
      setError(null);
      const formData = new FormData();
      formData.append('file', file);
      const token = localStorage.getItem('rs_customer_token');

      const res = await fetch(`${API_BASE}/returns/${returnId}/evidence`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });

      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || 'Failed to upload additional evidence');
      }

      setUploadSuccess('Additional evidence uploaded! Your return status is now UNDER_REVIEW.');
      setSelectedFiles((prev) => ({ ...prev, [returnId]: null }));
      await loadReturns();
      setTimeout(() => setUploadSuccess(null), 5000);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploadingId(null);
    }
  };

  if (loading) return <div className="container"><p>Loading your return requests...</p></div>;

  return (
    <div className="container">
      <h1 style={{ marginBottom: '0.5rem' }}>My Return Claims</h1>
      <p style={{ color: 'var(--text-secondary)', marginBottom: '2rem' }}>
        Track your submitted return requests, merchant inspection progress, and refund status.
      </p>

      {/* Customer Notification / Alert Banner Foundation */}
      <div style={{ marginBottom: '1.5rem', padding: '1rem', background: 'rgba(99, 102, 241, 0.1)', border: '1px solid rgba(99, 102, 241, 0.25)', borderRadius: 'var(--radius-md)' }}>
        <h4 style={{ margin: '0 0 0.35rem 0', color: '#a5b4fc' }}>🔔 Return Policy & Claim Updates</h4>
        <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--text-secondary)' }}>
          "Your return requests are verified against item return policies. Additional unboxing or physical defect evidence may be requested during review."
        </p>
      </div>

      {uploadSuccess && (
        <div style={{ padding: '0.85rem', background: 'rgba(16, 185, 129, 0.15)', color: '#6ee7b7', borderRadius: 'var(--radius-sm)', marginBottom: '1.5rem' }}>
          ✓ {uploadSuccess}
        </div>
      )}

      {error && (
        <div style={{ padding: '0.75rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', marginBottom: '1rem' }}>
          {error}
        </div>
      )}

      {returns.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: '3rem' }}>
          <h3>No Returns Submitted</h3>
          <p style={{ color: 'var(--text-secondary)', margin: '0.5rem 0 1.5rem' }}>You have not submitted any return requests.</p>
          <Link to="/orders" className="btn btn-outline">Check Order History</Link>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {returns.map((ret) => {
            const isApproved = ret.status === 'APPROVED';
            const isRejected = ret.status === 'REJECTED';
            const isEvidenceReq = ret.status === 'ADDITIONAL_EVIDENCE_REQUIRED';
            const isEscalated = ret.status === 'ESCALATED';

            return (
              <div
                key={ret.id}
                className="card"
                style={{
                  borderLeft: isApproved
                    ? '4px solid var(--success)'
                    : isRejected
                    ? '4px solid var(--danger)'
                    : isEvidenceReq
                    ? '4px solid #f59e0b'
                    : isEscalated
                    ? '4px solid #6366f1'
                    : '4px solid var(--warning)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                  <div>
                    <strong>{ret.return_reference}</strong>
                    <span style={{ color: 'var(--text-muted)', marginLeft: '1rem', fontSize: '0.85rem' }}>
                      Order #{ret.order_number || ret.order_id} · {new Date(ret.created_at).toLocaleDateString()}
                    </span>
                  </div>
                  <div>
                    <span
                      className={`badge ${
                        isApproved
                          ? 'badge-success'
                          : isRejected
                          ? 'badge-danger'
                          : isEvidenceReq
                          ? 'badge-warning'
                          : 'badge-primary'
                      }`}
                    >
                      {ret.status.replace(/_/g, ' ')}
                    </span>
                  </div>
                </div>

                <div style={{ marginTop: '0.5rem' }}>
                  <h4 style={{ margin: '0 0 0.25rem 0' }}>{ret.product_name}</h4>
                  <p style={{ color: 'var(--text-secondary)', fontSize: '0.95rem', margin: 0 }}>
                    Reason: <strong>{ret.reason}</strong> — <em>"{ret.reason_details}"</em>
                  </p>
                  <div style={{ marginTop: '0.5rem', display: 'flex', gap: '1.5rem', fontSize: '0.85rem' }}>
                    <span>Refund Status: <strong>{ret.refund_status}</strong> (₹{ret.refund_amount.toLocaleString('en-IN')})</span>
                    <span>
                      Evidence: {ret.evidence_files && ret.evidence_files.length > 0 ? (
                        <strong style={{ color: '#10b981' }}>{ret.evidence_files.length} Photo(s) Attached ✓</strong>
                      ) : (
                        <span style={{ color: 'var(--text-muted)' }}>None attached</span>
                      )}
                    </span>
                  </div>

                  {/* Customer Action Notice for ADDITIONAL_EVIDENCE_REQUIRED */}
                  {isEvidenceReq && (
                    <div
                      style={{
                        marginTop: '1rem',
                        padding: '1rem',
                        background: 'rgba(245, 158, 11, 0.1)',
                        border: '1px solid rgba(245, 158, 11, 0.3)',
                        borderRadius: 'var(--radius-sm)',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', color: '#fcd34d', fontWeight: 700, fontSize: '0.9rem', marginBottom: '0.4rem' }}>
                        <span>⚠️</span> Action Required: Additional Evidence Requested by Store
                      </div>
                      <p style={{ color: '#e2e8f0', fontSize: '0.85rem', marginBottom: '0.75rem', lineHeight: 1.4 }}>
                        <strong>Instructions:</strong> {ret.customer_message || 'Please upload a clear photograph of the defect or product serial number to verify your return claim.'}
                      </p>
                      <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center', flexWrap: 'wrap' }}>
                        <input
                          type="file"
                          accept=".jpg,.jpeg,.png,image/jpeg,image/png"
                          onChange={(e) => handleFileChange(ret.id, e.target.files[0])}
                          style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}
                        />
                        <button
                          onClick={() => handleUploadEvidence(ret.id)}
                          disabled={uploadingId === ret.id || !selectedFiles[ret.id]}
                          className="btn btn-primary"
                          style={{ padding: '0.4rem 0.85rem', fontSize: '0.82rem' }}
                        >
                          {uploadingId === ret.id ? 'Uploading & Re-evaluating...' : 'Upload Additional Evidence'}
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Customer Policy Notice for REJECTED */}
                  {isRejected && (
                    <div
                      style={{
                        marginTop: '0.85rem',
                        padding: '0.75rem 1rem',
                        background: 'rgba(239, 68, 68, 0.1)',
                        border: '1px solid rgba(239, 68, 68, 0.25)',
                        borderRadius: 'var(--radius-sm)',
                      }}
                    >
                      <strong style={{ color: '#fca5a5', fontSize: '0.85rem' }}>Store Return Decision: </strong>
                      <span style={{ color: '#e2e8f0', fontSize: '0.85rem' }}>
                        {ret.customer_message || 'This return request does not meet our store return guidelines.'}
                      </span>
                    </div>
                  )}

                  {/* Customer Notice for APPROVED */}
                  {isApproved && (
                    <div
                      style={{
                        marginTop: '0.85rem',
                        padding: '0.75rem 1rem',
                        background: 'rgba(16, 185, 129, 0.1)',
                        border: '1px solid rgba(16, 185, 129, 0.25)',
                        borderRadius: 'var(--radius-sm)',
                      }}
                    >
                      <strong style={{ color: '#86efac', fontSize: '0.85rem' }}>Return Request Approved: </strong>
                      <span style={{ color: '#e2e8f0', fontSize: '0.85rem' }}>
                        {ret.customer_message || `Your return request has been approved. A refund of ₹${(ret.refund_amount || 0).toLocaleString('en-IN')} is being processed.`}
                      </span>
                    </div>
                  )}

                  {/* Customer Notice for ESCALATED */}
                  {isEscalated && (
                    <div
                      style={{
                        marginTop: '0.85rem',
                        padding: '0.75rem 1rem',
                        background: 'rgba(99, 102, 241, 0.1)',
                        border: '1px solid rgba(99, 102, 241, 0.25)',
                        borderRadius: 'var(--radius-sm)',
                      }}
                    >
                      <strong style={{ color: '#c7d2fe', fontSize: '0.85rem' }}>Review In Progress: </strong>
                      <span style={{ color: '#e2e8f0', fontSize: '0.85rem' }}>
                        Your claim is receiving specialized review by our returns inspection department.
                      </span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function Dashboard() {
  const [orders, setOrders] = useState([]);
  const [returns, setReturns] = useState([]);
  const [user, setUser] = useState(null);

  useEffect(() => {
    const storedUser = localStorage.getItem('rs_customer_user');
    if (storedUser) setUser(JSON.parse(storedUser));

    apiCall('/orders').then(setOrders).catch(() => {});
    apiCall('/returns').then(setReturns).catch(() => {});
  }, []);

  return (
    <div className="container">
      <h1 style={{ marginBottom: '0.5rem' }}>Customer Dashboard</h1>
      <p style={{ color: 'var(--text-secondary)', marginBottom: '2rem' }}>
        Welcome back, {user ? user.name : 'Customer'}!
      </p>

      <div className="grid" style={{ gridTemplateColumns: 'repeat(3, 1fr)', marginBottom: '2rem' }}>
        <div className="card" style={{ textAlign: 'center' }}>
          <small style={{ color: 'var(--text-muted)' }}>Total Orders</small>
          <div style={{ fontSize: '2rem', fontWeight: 700, margin: '0.5rem 0' }}>{orders.length}</div>
          <span className="badge badge-success">Active Account</span>
        </div>
        <div className="card" style={{ textAlign: 'center' }}>
          <small style={{ color: 'var(--text-muted)' }}>Returns Submitted</small>
          <div style={{ fontSize: '2rem', fontWeight: 700, margin: '0.5rem 0' }}>{returns.length}</div>
          <span className="badge badge-warning">
            {returns.filter((r) => r.status === 'PENDING' || r.status === 'UNDER_REVIEW').length} In Review
          </span>
        </div>
        <div className="card" style={{ textAlign: 'center' }}>
          <small style={{ color: 'var(--text-muted)' }}>Refund Standing</small>
          <div style={{ fontSize: '2rem', fontWeight: 700, margin: '0.5rem 0', color: 'var(--success)' }}>
            {returns.filter((r) => r.status === 'APPROVED').length}
          </div>
          <span className="badge badge-success">Approved Claims</span>
        </div>
      </div>

      <div className="card">
        <h3>Return Shield Transparency Notice</h3>
        <p style={{ color: 'var(--text-secondary)', marginTop: '0.5rem', fontSize: '0.95rem' }}>
          All return requests are processed against validated store policy windows. Uploading clear unboxing
          photos helps merchant operators review and resolve claims swiftly.
        </p>
      </div>
    </div>
  );
}

function Login({ onLogin }) {
  const navigate = useNavigate();
  const [email, setEmail] = useState('customer@returnshield.com');
  const [password, setPassword] = useState('Customer123!');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const data = await apiCall('/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });

      localStorage.setItem('rs_customer_token', data.access_token);

      // Fetch user profile
      const userProfile = await apiCall('/auth/me', {
        headers: { Authorization: `Bearer ${data.access_token}` },
      });

      const userObj = { id: userProfile.id, name: userProfile.full_name, email: userProfile.email };
      localStorage.setItem('rs_customer_user', JSON.stringify(userObj));
      onLogin(userObj);
      navigate('/orders');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container">
      <div className="form-card">
        <h2 style={{ textAlign: 'center', marginBottom: '0.5rem' }}>Customer Sign In</h2>
        <p style={{ textAlign: 'center', color: 'var(--text-secondary)', fontSize: '0.85rem', marginBottom: '1.5rem' }}>
          Demo customer: <code>customer@returnshield.com</code> / <code>Customer123!</code>
        </p>

        {error && (
          <div style={{ padding: '0.75rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', marginBottom: '1rem' }}>
            {error}
          </div>
        )}

        <form onSubmit={handleLogin}>
          <div className="form-group">
            <label className="form-label">Email Address</label>
            <input
              type="email"
              className="form-input"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div className="form-group">
            <label className="form-label">Password</label>
            <input
              type="password"
              className="form-input"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          <button type="submit" disabled={loading} className="btn btn-primary" style={{ width: '100%', marginTop: '1rem' }}>
            {loading ? 'Authenticating...' : 'Sign In to Storefront'}
          </button>
        </form>
        <p style={{ textAlign: 'center', marginTop: '1.5rem', fontSize: '0.85rem', color: 'var(--text-muted)' }}>
          Need an account? <Link to="/signup" style={{ color: '#818cf8' }}>Register New Customer</Link>
        </p>
      </div>
    </div>
  );
}

function Signup({ onLogin }) {
  const navigate = useNavigate();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSignup = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      await apiCall('/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password, full_name: name, role: 'customer' }),
      });

      // Login immediately
      const data = await apiCall('/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });

      localStorage.setItem('rs_customer_token', data.access_token);
      const userObj = { name, email };
      localStorage.setItem('rs_customer_user', JSON.stringify(userObj));
      onLogin(userObj);
      navigate('/products');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container">
      <div className="form-card">
        <h2 style={{ textAlign: 'center', marginBottom: '1.5rem' }}>Create Customer Account</h2>
        {error && (
          <div style={{ padding: '0.75rem', background: 'rgba(239, 68, 68, 0.15)', color: '#fca5a5', borderRadius: 'var(--radius-sm)', marginBottom: '1rem' }}>
            {error}
          </div>
        )}
        <form onSubmit={handleSignup}>
          <div className="form-group">
            <label className="form-label">Full Name</label>
            <input
              type="text"
              className="form-input"
              placeholder="Jane Doe"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div className="form-group">
            <label className="form-label">Email Address</label>
            <input
              type="email"
              className="form-input"
              placeholder="jane@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div className="form-group">
            <label className="form-label">Password</label>
            <input
              type="password"
              className="form-input"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          <button type="submit" disabled={loading} className="btn btn-primary" style={{ width: '100%', marginTop: '1rem' }}>
            {loading ? 'Creating Account...' : 'Register Account'}
          </button>
        </form>
      </div>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem('rs_customer_user');
    return saved ? JSON.parse(saved) : { name: 'Vikram Mehta', email: 'customer@returnshield.com' };
  });

  const handleLogout = () => {
    localStorage.removeItem('rs_customer_token');
    localStorage.removeItem('rs_customer_user');
    setUser(null);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
      <Header user={user} onLogout={handleLogout} />
      <main style={{ flex: 1 }}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/products" element={<Products />} />
          <Route path="/product/:id" element={<ProductDetails />} />
          <Route path="/orders" element={<Orders />} />
          <Route path="/return/:orderId" element={<RequestReturn />} />
          <Route path="/returns" element={<Returns />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/login" element={<Login onLogin={setUser} />} />
          <Route path="/signup" element={<Signup onLogin={setUser} />} />
        </Routes>
      </main>
      <footer className="footer">
        © 2026 Return Shield Demo Storefront · Powered by Return Shield Fraud Prevention Engine
      </footer>
    </div>
  );
}
