const $ = (id) => document.getElementById(id);
const show = (id, data) => { $(id).textContent = typeof data === 'string' ? data : JSON.stringify(data, null, 2); };

async function loadConfig() {
  const cfg = await (await fetch('/api/config')).json();
  $('mode-badge').textContent = cfg.mode + (cfg.synthetic ? ' · synthetic' : '');
  $('shift').value = cfg.static_shift_px;
  return cfg;
}

$('detect-run').onclick = async () => {
  const f = $('detect-file').files[0];
  if (!f) return show('detect-out', 'Choose an image first.');
  const body = new FormData(); body.append('file', f);
  show('detect-out', 'running...');
  show('detect-out', await (await fetch('/api/detect', { method: 'POST', body })).json());
};

$('compare-run').onclick = async () => {
  const a = $('frame-a').files[0], b = $('frame-b').files[0];
  if (!a || !b) return show('compare-out', 'Choose both frames.');
  const body = new FormData();
  body.append('frame_a', a); body.append('frame_b', b);
  body.append('gap_seconds', $('gap').value); body.append('shift_px', $('shift').value);
  show('compare-out', 'running...');
  show('compare-out', await (await fetch('/api/compare', { method: 'POST', body })).json());
};

$('pay-approve').onclick = async () => {
  const paymentId = $('payment-id').value.trim();
  if (!paymentId) return show('pay-out', 'Payment ID required.');
  show('pay-out', await (await fetch('/api/payments/approve', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ paymentId })
  })).json());
};

$('pay-complete').onclick = async () => {
  const paymentId = $('payment-id').value.trim(), txid = $('txid').value.trim();
  if (!paymentId || !txid) return show('pay-out', 'Payment ID and TxID required.');
  show('pay-out', await (await fetch('/api/payments/complete', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ paymentId, txid })
  })).json());
};

$('pi-login').onclick = async () => {
  if (!window.Pi) return show('pi-user', 'Pi SDK not loaded outside Pi Browser.');
  const sandbox = new URLSearchParams(location.search).get('sandbox') === '1';
  Pi.init({ version: '2.0', sandbox });
  const auth = await Pi.authenticate(['username', 'payments'], () => {});
  const result = await fetch('/api/auth/verify', {
    method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ accessToken: auth.accessToken })
  }).then(r => r.json());
  show('pi-user', result.ok ? (result.user?.username || result.user?.uid || 'signed in') : 'sign-in failed');
};

if (location.search.includes('piSdk=1')) {
  const s = document.createElement('script');
  s.src = 'https://sdk.minepi.com/pi-sdk.js';
  document.head.appendChild(s);
}
loadConfig();
