let guestsChart = null;
let tablesChart = null;
let currentMinutesFilter = 5;

// ==========================================
// TAB SWITCHING
// ==========================================
document.querySelectorAll(".nav-tab").forEach(tabBtn => {
    tabBtn.addEventListener("click", () => {
        document.querySelectorAll(".nav-tab").forEach(b => b.classList.remove("active"));
        document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));

        tabBtn.classList.add("active");
        const tabId = "tab-" + tabBtn.getAttribute("data-tab");
        const target = document.getElementById(tabId);
        if (target) target.classList.add("active");

        if (tabBtn.getAttribute("data-tab") === "history") {
            fetchHistory();
        } else if (tabBtn.getAttribute("data-tab") === "settings") {
            loadSettings();
        }
    });
});

// ==========================================
// TAB 1: LIVE FLOOR (drawSummary & drawFloorPlan)
// ==========================================
async function fetchLiveStats() {
    try {
        const response = await fetch("/stats");
        const data = await response.json();
        if (!data || !data.ready) return;

        // Top bar
        document.getElementById("fps-badge").textContent = data.processing_fps || 20;
        document.getElementById("uptime-clock").textContent = formatDuration(data.uptime || 0);
        if (data.video) {
            document.getElementById("video-filename").textContent = data.video;
        }

        drawSummary(data);
        drawFloorPlan(data);
    } catch (err) {
        console.error("Live stats error:", err);
    }
}

function drawSummary(data) {
    const tables = data.tables || {};
    const totalTables = data.total_tables || Object.keys(tables).length || 6;
    const occTables = data.occupied_tables || 0;
    const guests = data.guests || 0;
    const seatsPerTable = data.seats_per_table || 4;
    const totalCovers = data.seats || (totalTables * seatsPerTable);

    // Card 1: Occupied Tables
    document.getElementById("kpi-occ-tables").textContent = occTables;
    document.getElementById("kpi-total-tables").textContent = totalTables;
    const avail = Math.max(0, totalTables - occTables);
    document.getElementById("kpi-avail-tables").textContent = `${avail} available for walk-ins`;

    // Card 2: Guests Seated
    document.getElementById("kpi-guest-count").textContent = guests;
    document.getElementById("kpi-total-covers").textContent = totalCovers;
    const capPct = Math.round((guests / Math.max(1, totalCovers)) * 100);
    document.getElementById("kpi-dining-cap").textContent = `${capPct}% dining capacity`;

    // Card 3: Seat Utilization (Gold text)
    document.getElementById("kpi-utilization").textContent = `${capPct}%`;
    const freeSeats = Math.max(0, totalCovers - guests);
    document.getElementById("kpi-seats-free").textContent = `${freeSeats} seats free`;

    // Card 4: Avg Seated Time
    let totalSec = 0;
    let countOcc = 0;
    let longestName = "";
    let longestSec = 0;

    for (const [name, t] of Object.entries(tables)) {
        if (t.occupied) {
            countOcc++;
            const sec = t.seconds_seated || 0;
            totalSec += sec;
            if (sec > longestSec) {
                longestSec = sec;
                longestName = name;
            }
        }
    }

    const avgSec = countOcc > 0 ? Math.round(totalSec / countOcc) : 0;
    document.getElementById("kpi-avg-time").textContent = avgSec;
    if (longestName && longestSec > 0) {
        document.getElementById("kpi-longest-table").textContent = `Longest: ${longestName} • ${longestSec}s`;
    } else {
        document.getElementById("kpi-longest-table").textContent = "No tables occupied";
    }

    document.getElementById("fp-table-count").textContent = totalTables;
}

function drawFloorPlan(data) {
    const container = document.getElementById("floorplan-tables");
    container.innerHTML = "";

    const tables = data.tables || {};
    const seatsPerTable = data.seats_per_table || 4;

    const names = Object.keys(tables).sort((a, b) => {
        const numA = parseInt(a.replace(/\D/g, "")) || 0;
        const numB = parseInt(b.replace(/\D/g, "")) || 0;
        return numA - numB;
    });

    names.forEach((name, idx) => {
        const t = tables[name];
        const isOccupied = t.occupied;
        // In tutorial screenshot: 01 sq, 02 round, 03 sq, 04 round, 05 sq, 06 sq
        const shape = t.shape || (idx === 1 || idx === 3 ? "round" : "square");
        const seatsTaken = Array.isArray(t.seats_taken) ? t.seats_taken : [];

        const parsedNum = parseInt(name.replace(/\D/g, "")) || (idx + 1);
        const displayNum = parsedNum.toString().padStart(2, "0");

        const unit = document.createElement("div");
        unit.className = `table-unit ${isOccupied ? "occupied" : "free"}`;

        // 4 seats around table: 0=top, 1=right, 2=bottom, 3=left
        const seatClasses = ["seat-top", "seat-right", "seat-bottom", "seat-left"];
        let seatsHTML = "";

        for (let s = 0; s < Math.min(4, seatsPerTable); s++) {
            const isTaken = seatsTaken.includes(s) || (isOccupied && s < (t.guests || 0));
            seatsHTML += `<div class="seat ${seatClasses[s]} ${isTaken ? "taken" : ""}"></div>`;
        }

        let innerHTML = "";
        if (isOccupied) {
            innerHTML = `
                <div class="table-body ${shape}">
                    <span class="t-num">${displayNum}</span>
                    <span class="t-count">${t.guests}/${seatsPerTable}</span>
                    <span class="t-timer">${t.seconds_seated || 0}s</span>
                </div>
            `;
        } else {
            innerHTML = `
                <div class="table-body ${shape}">
                    <span class="t-num">${displayNum}</span>
                    <span class="t-status">Free</span>
                </div>
            `;
        }

        unit.innerHTML = seatsHTML + innerHTML;
        container.appendChild(unit);
    });
}

// ==========================================
// TAB 2: HISTORY & CHARTS (Image 2 & 3)
// ==========================================
function initCharts() {
    const commonScales = {
        x: {
            grid: { display: false },
            ticks: { color: "#a0aec0", font: { size: 10 } }
        },
        y: {
            grid: { color: "#f0eee9" },
            ticks: { color: "#718096", font: { size: 11 }, precision: 0 }
        }
    };

    // Guests Chart
    const ctx1 = document.getElementById("guestsChart").getContext("2d");
    guestsChart = new Chart(ctx1, {
        type: "line",
        data: {
            labels: [],
            datasets: [{
                data: [],
                borderColor: "#b8860b",
                backgroundColor: "rgba(184, 134, 11, 0.15)",
                borderWidth: 2,
                fill: true,
                stepped: true,
                pointRadius: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: commonScales
        }
    });

    // Tables Chart
    const ctx2 = document.getElementById("tablesChart").getContext("2d");
    tablesChart = new Chart(ctx2, {
        type: "line",
        data: {
            labels: [],
            datasets: [{
                data: [],
                borderColor: "#b8860b",
                backgroundColor: "rgba(184, 134, 11, 0.15)",
                borderWidth: 2,
                fill: true,
                stepped: true,
                pointRadius: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: commonScales
        }
    });
}

async function fetchHistory() {
    try {
        const res = await fetch(`/history?minutes=${currentMinutesFilter}`);
        const data = await res.json();
        if (!data) return;

        // Badge
        const counts = data.counts || {};
        document.getElementById("db-summary-badge").textContent = 
            `Saved in the database: ${counts.visits || 0} visits and ${counts.snapshots || 0} snapshots`;

        // Update Charts
        const snaps = data.snapshots || [];
        const labels = snaps.map(s => {
            const parts = s.timestamp.split(" ");
            return parts[1] || s.timestamp;
        });

        if (guestsChart) {
            guestsChart.data.labels = labels;
            guestsChart.data.datasets[0].data = snaps.map(s => s.guests);
            guestsChart.update();
        }

        if (tablesChart) {
            tablesChart.data.labels = labels;
            tablesChart.data.datasets[0].data = snaps.map(s => s.occupied_tables);
            tablesChart.update();
        }

        // Table 1: Tables Aggregated Stats
        const tStatsBody = document.getElementById("tables-stats-tbody");
        const tStats = data.tables_stats || [];
        if (tStats.length === 0) {
            tStatsBody.innerHTML = '<tr><td colspan="5" class="empty-cell">No visit records yet.</td></tr>';
        } else {
            tStatsBody.innerHTML = tStats.map(row => `
                <tr>
                    <td><strong>${row.table_name}</strong></td>
                    <td>${row.visits}</td>
                    <td>${row.avg_time}s</td>
                    <td>${row.longest}s</td>
                    <td>${row.avg_guests}</td>
                </tr>
            `).join("");
        }

        // Table 2: Recent Visits
        const rVisitsBody = document.getElementById("recent-visits-tbody");
        const rVisits = data.recent_visits || [];
        if (rVisits.length === 0) {
            rVisitsBody.innerHTML = '<tr><td colspan="4" class="empty-cell">Awaiting completed sessions...</td></tr>';
        } else {
            rVisitsBody.innerHTML = rVisits.map(v => `
                <tr>
                    <td>${v.ended}</td>
                    <td><strong>${v.table_name}</strong></td>
                    <td>${v.guests}</td>
                    <td>${v.seconds}s</td>
                </tr>
            `).join("");
        }
    } catch (err) {
        console.error("History fetch error:", err);
    }
}

// Time filter buttons
document.querySelectorAll(".time-filter-pills .pill").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".time-filter-pills .pill").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        currentMinutesFilter = parseInt(btn.getAttribute("data-time")) || 5;
        document.getElementById("occ-time-label").textContent = `Last ${btn.textContent.trim()}`;
        fetchHistory();
    });
});

// ==========================================
// TAB 3: SETTINGS (Image 5 & 6)
// ==========================================
async function loadSettings() {
    try {
        const res = await fetch("/settings");
        const data = await res.json();
        if (!data) return;

        const s = data.settings || {};

        // Video source select dropdown
        const select = document.getElementById("set-video-source");
        select.innerHTML = "";
        const available = data.available_videos || ["Cctv-Resturant-Demo.mp4"];
        available.forEach(v => {
            const opt = document.createElement("option");
            opt.value = "videos/" + v;
            opt.textContent = v;
            if (s.video_source && s.video_source.includes(v)) {
                opt.selected = true;
            }
            select.appendChild(opt);
        });

        document.getElementById("set-stream-quality").value = s.stream_quality || 80;
        document.getElementById("set-up-seconds").value = s.up_seconds || 2;
        document.getElementById("set-down-seconds").value = s.down_seconds || 10;
        document.getElementById("set-seats-per-table").value = s.seats_per_table || 4;
        document.getElementById("set-occupy-seconds").value = s.occupy_seconds || 1;
        document.getElementById("set-free-seconds").value = s.free_seconds || 1;
        document.getElementById("set-confidence").value = s.confidence || 0.2;
        document.getElementById("set-pose-confidence").value = s.pose_confidence || 0.3;
    } catch (err) {
        console.error("Error loading settings:", err);
    }
}

document.getElementById("settings-form").addEventListener("submit", async (e) => {
    e.preventDefault();

    const payload = {
        video_source: document.getElementById("set-video-source").value,
        stream_quality: parseInt(document.getElementById("set-stream-quality").value),
        up_seconds: parseInt(document.getElementById("set-up-seconds").value),
        down_seconds: parseInt(document.getElementById("set-down-seconds").value),
        seats_per_table: parseInt(document.getElementById("set-seats-per-table").value),
        occupy_seconds: parseInt(document.getElementById("set-occupy-seconds").value),
        free_seconds: parseInt(document.getElementById("set-free-seconds").value),
        confidence: parseFloat(document.getElementById("set-confidence").value),
        pose_confidence: parseFloat(document.getElementById("set-pose-confidence").value)
    };

    try {
        const res = await fetch("/settings", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const result = await res.json();
        alert("Changes saved and applied immediately!");
    } catch (err) {
        alert("Failed to save settings: " + err);
    }
});

document.getElementById("btn-reset-defaults").addEventListener("click", () => {
    document.getElementById("set-stream-quality").value = 80;
    document.getElementById("set-up-seconds").value = 2;
    document.getElementById("set-down-seconds").value = 10;
    document.getElementById("set-seats-per-table").value = 4;
    document.getElementById("set-occupy-seconds").value = 1;
    document.getElementById("set-free-seconds").value = 1;
    document.getElementById("set-confidence").value = 0.2;
    document.getElementById("set-pose-confidence").value = 0.3;
});

// Format helpers
function formatDuration(sec) {
    if (sec < 60) return `${sec}s`;
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}m ${s}s`;
}

// Init
initCharts();
setInterval(fetchLiveStats, 1000);
fetchLiveStats();
