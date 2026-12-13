/**
 * SeatPulse — Real-Time AI Table Intelligence
 * Modern Light Theme Client Application
 */

// Global state
let currentMinutes = 60;
let statsPollInterval = null;
let currentView = 'live';

// Default Sample Telemetry for preview / fallback
const SAMPLE_STATS = {
  ready: true,
  occupied_tables: 3,
  total_tables: 6,
  guests: 10,
  seats_per_table: 4,
  seats: 24,
  fps: 15.0,
  processing_fps: 14.8,
  uptime: 15512,
  video: 'Cctv-Resturant-Demo.mp4',
  tables: [
    { name: 'Table 1', position: [0, 0], shape: 'rect', occupied: true, guests: 4, seconds_seated: 1420, seconds_free: 0, seats_taken: [true, true, true, true] },
    { name: 'Table 2', position: [1, 0], shape: 'round', occupied: false, guests: 0, seconds_seated: 0, seconds_free: 615, seats_taken: [false, false, false, false] },
    { name: 'Table 3', position: [2, 0], shape: 'rect', occupied: true, guests: 2, seconds_seated: 495, seconds_free: 0, seats_taken: [true, false, true, false] },
    { name: 'Table 4', position: [0, 1], shape: 'round', occupied: false, guests: 0, seconds_seated: 0, seconds_free: 1120, seats_taken: [false, false, false, false] },
    { name: 'Table 5', position: [1, 1], shape: 'rect', occupied: true, guests: 4, seconds_seated: 2180, seconds_free: 0, seats_taken: [true, true, true, true] },
    { name: 'Table 6', position: [2, 1], shape: 'round', occupied: false, guests: 0, seconds_seated: 0, seconds_free: 340, seats_taken: [false, false, false, false] }
  ]
};

const SAMPLE_HISTORY = {
  counts: { visits: 28, snapshots: 120 },
  snapshots: [
    { timestamp: '18:00', occupied_tables: 1, guests: 2 },
    { timestamp: '18:10', occupied_tables: 2, guests: 6 },
    { timestamp: '18:20', occupied_tables: 3, guests: 9 },
    { timestamp: '18:30', occupied_tables: 5, guests: 16 },
    { timestamp: '18:40', occupied_tables: 4, guests: 14 },
    { timestamp: '18:50', occupied_tables: 3, guests: 10 },
    { timestamp: '19:00', occupied_tables: 3, guests: 10 }
  ],
  tables_stats: [
    { table_name: 'Table 1', visits: 6, avg_time: 1840, longest: 2640, avg_guests: 3.2 },
    { table_name: 'Table 2', visits: 4, avg_time: 1420, longest: 1980, avg_guests: 2.5 },
    { table_name: 'Table 3', visits: 5, avg_time: 1650, longest: 2310, avg_guests: 2.8 },
    { table_name: 'Table 4', visits: 3, avg_time: 1290, longest: 1740, avg_guests: 2.0 },
    { table_name: 'Table 5', visits: 6, avg_time: 2010, longest: 2890, avg_guests: 3.5 },
    { table_name: 'Table 6', visits: 4, avg_time: 1510, longest: 2100, avg_guests: 2.5 }
  ],
  recent_visits: [
    { table_name: 'Table 3', started: '18:14:20', ended: '18:48:10', seconds: 2030, guests: 3 },
    { table_name: 'Table 1', started: '18:02:05', ended: '18:41:55', seconds: 2390, guests: 4 },
    { table_name: 'Table 6', started: '17:52:40', ended: '18:22:10', seconds: 1770, guests: 2 },
    { table_name: 'Table 2', started: '17:40:12', ended: '18:05:30', seconds: 1518, guests: 2 },
    { table_name: 'Table 5', started: '17:20:00', ended: '18:01:45', seconds: 2505, guests: 4 },
    { table_name: 'Table 4', started: '17:05:10', ended: '17:32:40', seconds: 1650, guests: 2 }
  ]
};

// ============================================================================
// Time & Number Formatting Helpers
// ============================================================================

function formatDuration(totalSeconds) {
  const sec = Math.max(0, Math.floor(Number(totalSeconds) || 0));
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  if (h > 0) {
    return `${String(h).padStart(2, '0')}h ${String(m).padStart(2, '0')}m ${String(s).padStart(2, '0')}s`;
  }
  return m > 0 ? `${m}m ${String(s).padStart(2, '0')}s` : `${s}s`;
}

function formatShortDuration(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return m > 0 ? `${m}m ${rem}s` : `${rem}s`;
}

// ============================================================================
// Navigation & Views
// ============================================================================

function initNavigation() {
  const navBtns = {
    live: document.getElementById('nav-btn-live'),
    history: document.getElementById('nav-btn-history'),
    settings: document.getElementById('nav-btn-settings'),
  };

  const panels = {
    live: document.getElementById('view-live'),
    history: document.getElementById('view-history'),
    settings: document.getElementById('view-settings'),
  };

  const titles = {
    live: 'Live Floor',
    history: 'History',
    settings: 'Settings',
  };

  function switchView(viewName) {
    if (!panels[viewName]) return;
    currentView = viewName;

    // Update URL hash
    if (window.location.hash !== `#${viewName}`) {
      history.replaceState(null, '', `#${viewName}`);
    }

    // Update Header title
    const headerTitle = document.getElementById('header-title');
    if (headerTitle) headerTitle.textContent = titles[viewName] || 'SeatPulse';

    // Update nav button styles (Light Theme)
    Object.entries(navBtns).forEach(([key, btn]) => {
      if (!btn) return;
      const icon = btn.querySelector('.nav-icon');
      if (key === viewName) {
        btn.className = 'nav-link w-full text-left flex items-center gap-3 px-3.5 py-2.5 rounded-lg bg-[#EEF2FF] text-[#4338CA] font-medium text-sm transition-colors';
        if (icon) icon.style.fontVariationSettings = "'FILL' 1";
      } else {
        btn.className = 'nav-link w-full text-left flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-[#64748B] hover:bg-[#F1F5F9] hover:text-[#0F172A] font-medium text-sm transition-colors';
        if (icon) icon.style.fontVariationSettings = "'FILL' 0";
      }
    });

    // Show/hide view panels
    Object.entries(panels).forEach(([key, panel]) => {
      if (!panel) return;
      if (key === viewName) {
        panel.classList.remove('hidden');
      } else {
        panel.classList.add('hidden');
      }
    });

    // Trigger data loads
    if (viewName === 'history') {
      loadHistory(currentMinutes);
    } else if (viewName === 'settings') {
      loadSettings();
    }
  }

  // Bind clicks
  Object.entries(navBtns).forEach(([viewName, btn]) => {
    if (btn) {
      btn.addEventListener('click', () => switchView(viewName));
    }
  });

  // Check initial hash
  const initialHash = (window.location.hash || '').replace('#', '').toLowerCase();
  if (['live', 'history', 'settings'].includes(initialHash)) {
    switchView(initialHash);
  } else {
    switchView('live');
  }
}

// ============================================================================
// View 1: Live Floor Telemetry
// ============================================================================

function renderStats(data, isLive) {
  const previewBadge = document.getElementById('preview-badge');
  if (previewBadge) {
    previewBadge.classList.toggle('hidden', isLive);
  }

  const readyEl = document.getElementById('ready-indicator');
  const readyText = document.getElementById('ready-text');
  const readyDot = document.getElementById('ready-dot');
  if (readyEl && readyText) {
    const isReady = Boolean(data.ready);
    readyText.textContent = isReady ? 'System Ready' : 'Initializing';
    if (readyDot) {
      readyDot.className = isReady
        ? 'w-2 h-2 rounded-full bg-[#16A34A]'
        : 'w-2 h-2 rounded-full bg-amber-500 animate-pulse';
    }
  }

  // KPI 1: Occupied Tables
  const occupiedCount = Number(data.occupied_tables || 0);
  const totalTables = Number(data.total_tables || 6);
  const elOcc = document.getElementById('kpi-occupied-tables');
  if (elOcc) elOcc.textContent = `${occupiedCount} / ${totalTables}`;

  // KPI 2: Total Guests
  const guestsCount = Number(data.guests || 0);
  const totalSeats = Number(data.seats || 24);
  const elGuests = document.getElementById('kpi-guests');
  if (elGuests) elGuests.textContent = `${guestsCount}`;
  const elSeatsCap = document.getElementById('kpi-seats-cap');
  if (elSeatsCap) elSeatsCap.textContent = `/ ${totalSeats} seats`;

  // KPI 3: Seating Utilization
  const util = totalSeats > 0 ? ((guestsCount / totalSeats) * 100).toFixed(1) : '0.0';
  const elUtil = document.getElementById('kpi-utilization');
  if (elUtil) elUtil.textContent = `${util}%`;

  // KPI 4: Processing FPS
  const elFps = document.getElementById('kpi-fps');
  if (elFps) elFps.textContent = Number(data.processing_fps || 0).toFixed(1);

  // KPI 5: Uptime
  const elUptime = document.getElementById('kpi-uptime');
  if (elUptime) {
    elUptime.textContent = typeof data.uptime === 'number'
      ? formatDuration(data.uptime)
      : (data.uptime || '00m 00s');
  }

  // CCTV Header & source info
  const streamFps = document.getElementById('stream-fps-label');
  if (streamFps && data.fps !== undefined) {
    streamFps.textContent = `${Number(data.fps).toFixed(1)} fps`;
  }
  const videoSource = document.getElementById('stream-video-source');
  if (videoSource && data.video) {
    videoSource.textContent = data.video;
  }

  // Render Table Floor Plan Grid
  renderFloorPlan(data.tables);
}

function renderFloorPlan(rawTables) {
  const grid = document.getElementById('floor-plan-grid');
  if (!grid) return;

  // Normalize rawTables (handles both Array and Object/Dict format)
  let tablesList = [];
  if (Array.isArray(rawTables)) {
    tablesList = rawTables;
  } else if (rawTables && typeof rawTables === 'object') {
    tablesList = Object.entries(rawTables).map(([name, item]) => ({
      name,
      ...item
    }));
  }

  if (tablesList.length === 0) {
    return;
  }

  grid.innerHTML = tablesList.slice(0, 6).map((t, idx) => {
    const isOccupied = Boolean(t.occupied);
    const isCleaning = !isOccupied && Boolean(t.is_cleaning);
    const cleaningSeconds = Number(t.cleaning_seconds || 0);
    const tableName = t.name || `Table ${idx + 1}`;
    const shapeStr = String(t.shape || '').toLowerCase();
    const isRound = shapeStr.includes('round') || shapeStr.includes('circle');
    const durationText = isOccupied ? formatDuration(t.seconds_seated) : formatDuration(t.seconds_free);
    const durationLabel = isOccupied ? 'Seated' : 'Free';

    // Backend radial indices: 0 = Right, 1 = Bottom, 2 = Left, 3 = Top
    const isSeatOccupied = (idx) => {
      if (!Array.isArray(t.seats_taken)) return false;
      if (t.seats_taken.some(x => typeof x === 'number')) {
        return t.seats_taken.includes(idx);
      }
      return Boolean(t.seats_taken[idx]);
    };

    let rightOccupied = isSeatOccupied(0);
    let bottomOccupied = isSeatOccupied(1);
    let leftOccupied = isSeatOccupied(2);
    let topOccupied = isSeatOccupied(3);

    // Fallback: If guests are seated but radial seat detection missed one chair,
    // ensure the displayed chairs match the guest count (Left & Right first for 2 guests)
    const guestCount = Number(t.guests || 0);
    const activeSeats = (rightOccupied ? 1 : 0) + (bottomOccupied ? 1 : 0) + (leftOccupied ? 1 : 0) + (topOccupied ? 1 : 0);
    if (guestCount > 0 && activeSeats < guestCount) {
      if (!rightOccupied && guestCount >= 1) rightOccupied = true;
      if (!leftOccupied && guestCount >= 2) leftOccupied = true;
      if (!bottomOccupied && guestCount >= 3) bottomOccupied = true;
      if (!topOccupied && guestCount >= 4) topOccupied = true;
    }

    // Modern Light Theme classes
    const cardBorder = isOccupied
      ? 'border-[#FECACA] bg-white shadow-card'
      : isCleaning
        ? 'border-[#FDE68A] bg-white shadow-card'
        : 'border-[#E2E8F0] bg-white shadow-card';

    const statusBadgeClass = isOccupied
      ? 'bg-[#FEE2E2] text-[#B91C1C] border border-[#FECACA]'
      : isCleaning
        ? 'bg-[#FEF3C7] text-[#B45309] border border-[#FDE68A]'
        : 'bg-[#DCFCE7] text-[#15803D] border border-[#BBF7D0]';

    const statusDotClass = isOccupied
      ? 'bg-[#DC2626]'
      : isCleaning
        ? 'bg-[#D97706]'
        : 'bg-[#16A34A]';

    const statusLabel = isOccupied ? 'Occupied' : (isCleaning ? 'Cleaning' : 'Free');

    const tableSurfaceClass = isOccupied
      ? 'border-[#DC2626] bg-[#FEF2F2] text-[#991B1B]'
      : isCleaning
        ? 'border-[#D97706] bg-[#FFFBEB] text-[#B45309]'
        : 'border-[#16A34A] bg-[#F0FDF4] text-[#166534]';

    const seatClass = (taken) => taken
      ? 'bg-[#DC2626] border-[#DC2626]'
      : 'bg-[#F1F5F9] border-[#CBD5E1]';

    return `
      <div class="rounded-xl border ${cardBorder} p-4 flex flex-col gap-3">
        <div class="flex items-center justify-between gap-2">
          <span class="font-semibold text-sm text-[#0F172A] whitespace-nowrap">${tableName}</span>
          <span class="shrink-0 inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold whitespace-nowrap ${statusBadgeClass}">
            <span class="w-1.5 h-1.5 rounded-full ${statusDotClass}" aria-hidden="true"></span>
            <span>${statusLabel}</span>
          </span>
        </div>

        <!-- Table Shape & 4 Chair Positions -->
        <div class="py-2 flex items-center justify-center">
          <div class="relative w-32 h-24 flex items-center justify-center">
            <!-- Top Chair (Seat 3) -->
            <span title="Top Seat" class="absolute top-0 left-1/2 -translate-x-1/2 w-6 h-2 rounded-sm border ${seatClass(topOccupied)}"></span>
            <!-- Right Chair (Seat 0) -->
            <span title="Right Seat" class="absolute right-0 top-1/2 -translate-y-1/2 w-2 h-6 rounded-sm border ${seatClass(rightOccupied)}"></span>
            <!-- Bottom Chair (Seat 1) -->
            <span title="Bottom Seat" class="absolute bottom-0 left-1/2 -translate-x-1/2 w-6 h-2 rounded-sm border ${seatClass(bottomOccupied)}"></span>
            <!-- Left Chair (Seat 2) -->
            <span title="Left Seat" class="absolute left-0 top-1/2 -translate-y-1/2 w-2 h-6 rounded-sm border ${seatClass(leftOccupied)}"></span>

            <!-- Table Surface (rect vs round) -->
            <div class="${isRound ? 'w-16 h-16 rounded-full' : 'w-20 h-14 rounded-lg'} border-2 ${tableSurfaceClass} flex flex-col items-center justify-center shadow-sm">
              <span class="font-mono text-sm font-semibold tabular-nums">${t.guests || 0} / 4</span>
            </div>
          </div>
        </div>

        <div class="flex items-center justify-between gap-2 pt-2 border-t border-[#E2E8F0] text-xs">
          <span class="text-[#64748B]">${durationLabel}</span>
          <div class="flex items-center gap-2">
            ${!isOccupied && cleaningSeconds > 0
              ? `<span class="px-1.5 py-0.5 rounded bg-[#FEF3C7] text-[#B45309] border border-[#FDE68A] font-mono text-[11px] font-semibold tabular-nums">Cleaned: ${formatDuration(cleaningSeconds)}</span>`
              : ''
            }
            <span class="font-mono font-semibold text-[#0F172A] tabular-nums">${durationText}</span>
          </div>
        </div>
      </div>
    `;
  }).join('');
}

async function fetchStats() {
  try {
    const res = await fetch('/stats');
    if (res.ok) {
      const stats = await res.json();
      renderStats(stats, true);
      return;
    }
  } catch (_) {
    // Offline / design preview mode
  }
}

function initLiveFloor() {
  // Render placeholder initially
  renderStats(SAMPLE_STATS, false);

  // Initial fetch and start polling every 1000ms
  fetchStats();
  if (statsPollInterval) clearInterval(statsPollInterval);
  statsPollInterval = setInterval(fetchStats, 1000);

  // Optional: SSE fallback
  try {
    const evtSource = new EventSource('/events');
    evtSource.onmessage = (e) => {
      try {
        const payload = JSON.parse(e.data);
        renderStats(payload, true);
      } catch (_) {}
    };
    evtSource.onerror = () => {
      evtSource.close();
    };
  } catch (_) {}
}

// ============================================================================
// View 2: History Telemetry & SVG Line Charts (Modern Light)
// ============================================================================

function renderLineChart(containerId, snapshots, field, maxVal) {
  const container = document.getElementById(containerId);
  if (!container) return;

  if (!Array.isArray(snapshots) || snapshots.length === 0) {
    container.innerHTML = `<span class="text-xs text-[#64748B]">No snapshot data available for this range.</span>`;
    return;
  }

  const w = 520;
  const h = 160;
  const padL = 32;
  const padR = 16;
  const padT = 16;
  const padB = 26;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  const pts = snapshots.map((snap, i) => {
    const x = snapshots.length === 1
      ? padL + plotW / 2
      : padL + (i / (snapshots.length - 1)) * plotW;
    const val = Math.min(maxVal, Math.max(0, Number(snap[field]) || 0));
    const y = padT + plotH - (val / maxVal) * plotH;
    return { x, y, val, label: snap.timestamp || '' };
  });

  const polyline = pts.map(p => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');

  // Clean Light Theme grid lines & text
  const gridLines = [0, 0.5, 1].map(ratio => {
    const gy = padT + plotH - ratio * plotH;
    const gVal = Math.round(ratio * maxVal);
    return `
      <line x1="${padL}" y1="${gy}" x2="${w - padR}" y2="${gy}" stroke="#E2E8F0" stroke-width="1" stroke-dasharray="3 3" />
      <text x="${padL - 6}" y="${gy + 4}" text-anchor="end" font-size="10" fill="#64748B">${gVal}</text>
    `;
  }).join('');

  const xLabels = pts.length > 0
    ? [pts[0], pts[Math.floor(pts.length / 2)], pts[pts.length - 1]]
        .filter((p, idx, arr) => arr.indexOf(p) === idx)
        .map(p => `
          <text x="${p.x}" y="${h - 6}" text-anchor="middle" font-size="10" fill="#64748B">${p.label}</text>
        `).join('')
    : '';

  const dots = pts.map(p => `
    <circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3" fill="#4338CA" />
  `).join('');

  container.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" class="w-full h-full font-mono select-none" role="img" aria-label="${field} trend chart">
      ${gridLines}
      <polyline fill="none" stroke="#4338CA" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" points="${polyline}" />
      ${dots}
      ${xLabels}
    </svg>
  `;
}

function renderHistory(data, isLive) {
  const previewBadge = document.getElementById('preview-badge');
  if (previewBadge) previewBadge.classList.toggle('hidden', isLive);

  const counts = data.counts || { visits: 0, snapshots: 0 };
  const totalVisitsEl = document.getElementById('kpi-total-visits');
  if (totalVisitsEl) totalVisitsEl.textContent = counts.visits ?? 0;

  const totalSnapshotsEl = document.getElementById('kpi-total-snapshots');
  if (totalSnapshotsEl) totalSnapshotsEl.textContent = counts.snapshots ?? 0;

  renderLineChart('chart-occupied-container', data.snapshots || [], 'occupied_tables', 6);
  renderLineChart('chart-guests-container', data.snapshots || [], 'guests', 24);

  // Table Performance Summary
  const statsBody = document.getElementById('table-stats-body');
  if (statsBody) {
    const statsRows = data.tables_stats || [];
    statsBody.innerHTML = statsRows.length === 0
      ? `<tr><td colspan="5" class="px-5 py-4 text-center text-xs text-[#64748B]">No table statistics recorded yet.</td></tr>`
      : statsRows.map(row => `
        <tr class="hover:bg-[#F8FAFC] transition-colors">
          <td class="px-5 py-3 font-medium text-sm text-[#0F172A]">${row.table_name}</td>
          <td class="px-5 py-3 font-mono text-sm text-[#0F172A] text-right tabular-nums">${row.visits}</td>
          <td class="px-5 py-3 font-mono text-sm text-[#64748B] text-right tabular-nums">${formatShortDuration(row.avg_time)}</td>
          <td class="px-5 py-3 font-mono text-sm text-[#64748B] text-right tabular-nums">${formatShortDuration(row.longest)}</td>
          <td class="px-5 py-3 font-mono text-sm text-[#0F172A] text-right tabular-nums">${Number(row.avg_guests || 0).toFixed(1)}</td>
        </tr>
      `).join('');
  }

  // Recent Visits
  const visitsBody = document.getElementById('recent-visits-body');
  if (visitsBody) {
    const visitRows = data.recent_visits || [];
    visitsBody.innerHTML = visitRows.length === 0
      ? `<tr><td colspan="5" class="px-5 py-4 text-center text-xs text-[#64748B]">No completed visits recorded.</td></tr>`
      : visitRows.map(v => `
        <tr class="hover:bg-[#F8FAFC] transition-colors">
          <td class="px-5 py-3 font-medium text-sm text-[#0F172A]">${v.table_name}</td>
          <td class="px-5 py-3 font-mono text-xs text-[#64748B] tabular-nums">${v.started}</td>
          <td class="px-5 py-3 font-mono text-xs text-[#64748B] tabular-nums">${v.ended}</td>
          <td class="px-5 py-3 font-mono text-sm font-semibold text-[#0F172A] text-right tabular-nums">${formatShortDuration(v.seconds)}</td>
          <td class="px-5 py-3 font-mono text-sm font-semibold text-[#0F172A] text-right tabular-nums">${v.guests}</td>
        </tr>
      `).join('');
  }
}

async function loadHistory(minutes) {
  currentMinutes = minutes;
  try {
    const res = await fetch(`/history?minutes=${minutes}`);
    if (res.ok) {
      const data = await res.json();
      renderHistory(data, true);
      return;
    }
  } catch (_) {}
  // Preview fallback
  renderHistory(SAMPLE_HISTORY, false);
}

function initHistory() {
  document.querySelectorAll('.filter-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.filter-btn').forEach(b => {
        b.className = 'filter-btn px-4 py-1.5 rounded-md text-xs font-medium text-[#64748B] hover:bg-[#F1F5F9] hover:text-[#0F172A] transition-colors';
      });
      btn.className = 'filter-btn px-4 py-1.5 rounded-md text-xs font-semibold bg-[#4338CA] text-white shadow-sm transition-colors';
      loadHistory(btn.dataset.minutes);
    });
  });
}

// ============================================================================
// View 3: Settings Management (Modern Light)
// ============================================================================

function setSwitchState(btn, checked) {
  if (!btn) return;
  btn.setAttribute('aria-checked', String(checked));
  const thumb = btn.querySelector('.switch-thumb');
  if (checked) {
    btn.classList.remove('bg-[#CBD5E1]');
    btn.classList.add('bg-[#4338CA]');
    if (thumb) {
      thumb.classList.remove('translate-x-1');
      thumb.classList.add('translate-x-6');
    }
  } else {
    btn.classList.remove('bg-[#4338CA]');
    btn.classList.add('bg-[#CBD5E1]');
    if (thumb) {
      thumb.classList.remove('translate-x-6');
      thumb.classList.add('translate-x-1');
    }
  }
}

function applySettings(cfg, isLive) {
  const previewBadge = document.getElementById('preview-badge');
  if (previewBadge) previewBadge.classList.toggle('hidden', isLive);

  const confInput = document.getElementById('confidence');
  if (confInput && cfg.confidence !== undefined) confInput.value = cfg.confidence;

  const poseInput = document.getElementById('pose_confidence');
  if (poseInput && cfg.pose_confidence !== undefined) poseInput.value = cfg.pose_confidence;

  const occInput = document.getElementById('occupy_seconds');
  if (occInput && cfg.occupy_seconds !== undefined) occInput.value = cfg.occupy_seconds;

  const freeInput = document.getElementById('free_seconds');
  if (freeInput && cfg.free_seconds !== undefined) freeInput.value = cfg.free_seconds;

  const upInput = document.getElementById('up_seconds');
  if (upInput && cfg.up_seconds !== undefined) upInput.value = cfg.up_seconds;

  const downInput = document.getElementById('down_seconds');
  if (downInput && cfg.down_seconds !== undefined) downInput.value = cfg.down_seconds;

  const seatsDisp = document.getElementById('seats_per_table_display');
  if (seatsDisp && cfg.seats_per_table !== undefined) seatsDisp.textContent = cfg.seats_per_table;

  const streamQual = document.getElementById('stream_quality');
  if (streamQual && cfg.stream_quality !== undefined) streamQual.value = cfg.stream_quality;

  if (Array.isArray(cfg.available_videos)) {
    const select = document.getElementById('video_source');
    if (select) {
      select.innerHTML = cfg.available_videos.map(v => `<option value="${v}">${v}</option>`).join('');
    }
  }
  if (cfg.video_source) {
    const select = document.getElementById('video_source');
    if (select) select.value = cfg.video_source;
  }

  if (cfg.draw_tables !== undefined) {
    setSwitchState(document.getElementById('toggle-draw-tables'), Boolean(cfg.draw_tables));
  }
  if (cfg.draw_labels !== undefined) {
    setSwitchState(document.getElementById('toggle-draw-labels'), Boolean(cfg.draw_labels));
  }

  if (cfg.token_required) {
    const authRow = document.getElementById('token-auth-row');
    if (authRow) authRow.classList.remove('hidden');
  }
}

async function loadSettings() {
  try {
    const res = await fetch('/settings');
    if (res.ok) {
      const data = await res.json();
      const cfg = data.settings || data;
      if (data.available_videos) cfg.available_videos = data.available_videos;
      applySettings(cfg, true);
    }
  } catch (_) {}
}

function initSettings() {
  document.querySelectorAll('.switch-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      const current = btn.getAttribute('aria-checked') === 'true';
      setSwitchState(btn, !current);
    });
  });

  const form = document.getElementById('settings-form');
  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const statusEl = document.getElementById('save-status');

      const payload = {
        confidence: Number(document.getElementById('confidence')?.value || 0.2),
        pose_confidence: Number(document.getElementById('pose_confidence')?.value || 0.3),
        occupy_seconds: Number(document.getElementById('occupy_seconds')?.value || 1),
        free_seconds: Number(document.getElementById('free_seconds')?.value || 1),
        up_seconds: Number(document.getElementById('up_seconds')?.value || 2),
        down_seconds: Number(document.getElementById('down_seconds')?.value || 10),
        seats_per_table: 4,
        stream_quality: Number(document.getElementById('stream_quality')?.value || 80),
        video_source: document.getElementById('video_source')?.value || 'videos/Cctv-Resturant-Demo.mp4',
        draw_tables: document.getElementById('toggle-draw-tables')?.getAttribute('aria-checked') === 'true',
        draw_labels: document.getElementById('toggle-draw-labels')?.getAttribute('aria-checked') === 'true'
      };

      const token = document.getElementById('auth-token')?.value;
      const headers = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;

      try {
        const res = await fetch('/settings', {
          method: 'POST',
          headers,
          body: JSON.stringify(payload)
        });
        if (res.ok) {
          if (statusEl) {
            statusEl.textContent = 'Settings saved successfully to runtime backend.';
            statusEl.className = 'text-xs text-[#16A34A] font-medium';
          }
        } else {
          if (statusEl) {
            statusEl.textContent = `Save failed (${res.status}). Verify values.`;
            statusEl.className = 'text-xs text-[#DC2626] font-medium';
          }
        }
      } catch (_) {
        if (statusEl) {
          statusEl.textContent = 'Backend offline. Preview mode only.';
          statusEl.className = 'text-xs text-[#64748B] font-medium';
        }
      }
    });
  }
}

// ============================================================================
// Application Entry Point
// ============================================================================

document.addEventListener('DOMContentLoaded', () => {
  initNavigation();
  initLiveFloor();
  initHistory();
  initSettings();
});
