let eventSource = null;
let orderHistory = [];
let consecutiveRrrIncreases = 0;
let lastRrr = 0.0;
let isRainDelay = false;
let timeoutHideTimer = null;
let isTimeoutActive = false;

// DOM Elements
const statRuns = document.getElementById("stat-runs");
const statOvers = document.getElementById("stat-overs");
const statRrr = document.getElementById("stat-rrr");
const commentaryText = document.getElementById("commentary-text");
const timeoutAlert = document.getElementById("timeout-alert");
const superOverBody = document.getElementById("super-over-body");
const tickerList = document.getElementById("ticker-list");
const btnRainDelay = document.getElementById("btn-rain-delay");
const btnReset = document.getElementById("btn-reset");
const delayBadge = document.getElementById("delay-badge");



function initEventSource() {
    if (eventSource) {
        eventSource.close();
    }
    
    eventSource = new EventSource("/api/stream");
    
    eventSource.onmessage = function(event) {
        const data = JSON.parse(event.data);
        
        if (data.status === "DONE") {
            eventSource.close();
            const doneItem = document.createElement("div");
            doneItem.className = "ticker-item text-center text-muted";
            doneItem.innerText = "Match Finished! All orders processed.";
            tickerList.prepend(doneItem);
            return;
        }
        
        // Remove placeholder if present
        const placeholder = tickerList.querySelector(".ticker-placeholder");
        if (placeholder) {
            placeholder.remove();
        }
        
        // Add to history
        orderHistory.push(data);
        
        // Calculate cumulative metrics
        const totalItems = orderHistory.reduce((sum, order) => sum + order.items, 0);
        const cumulativeRrr = totalItems / 12.0;
        
        // Update main stats
        statRuns.innerText = totalItems;
        statOvers.innerText = "12.0";
        statRrr.innerText = cumulativeRrr.toFixed(2);
        
        // Update commentary
        commentaryText.innerText = data.commentary;
        
        // Track RRR changes for Strategic Timeout using individual order's RRR
        const currentRrr = data.rrr;
        if (currentRrr > lastRrr) {
            consecutiveRrrIncreases++;
        } else {
            consecutiveRrrIncreases = 0;
        }
        lastRrr = currentRrr;
        
        if (consecutiveRrrIncreases >= 3) {
            if (!isTimeoutActive) {
                isTimeoutActive = true;
                timeoutAlert.classList.remove("hidden");
                if (timeoutHideTimer) clearTimeout(timeoutHideTimer);
                timeoutHideTimer = setTimeout(() => {
                    timeoutAlert.classList.add("hidden");
                    isTimeoutActive = false;
                }, 8000);
            }
        }
        
        // Append to ticker list
        const tickerItem = document.createElement("div");
        tickerItem.className = "ticker-item";
        tickerItem.innerHTML = `
            <div class="ticker-left">
                <span class="ticker-id">${data.order_id}</span>
                <span class="ticker-details">Region: <strong>${data.region}</strong> | items: ${data.items} | SLA: ${data.hours_remaining.toFixed(1)} hrs</span>
            </div>
            <div class="ticker-right">
                <span class="ticker-rrr">RRR: ${data.rrr.toFixed(2)}</span>
                <span class="status-badge status-${data.status.toLowerCase()}">${data.status}</span>
            </div>
        `;
        tickerList.prepend(tickerItem);
        
        // Update Super Over table (top 6 highest priority/runs)
        updateSuperOverTable();
    };
    
    eventSource.onerror = function() {
        console.log("Stream closed or lost connection.");
    };
}

function updateSuperOverTable() {
    // Sort logic for Super Over: Express > High > Standard > Low, then runs (items) descending
    const priorityWeight = { "Express": 4, "High": 3, "Standard": 2, "Low": 1 };
    
    const sorted = [...orderHistory].sort((a, b) => {
        const weightA = priorityWeight[a.priority] || 0;
        const weightB = priorityWeight[b.priority] || 0;
        if (weightB !== weightA) {
            return weightB - weightA;
        }
        return b.items - a.items;
    });
    
    const top6 = sorted.slice(0, 6);
    
    if (top6.length === 0) {
        superOverBody.innerHTML = `
            <tr>
                <td colspan="6" class="text-center text-muted">No high-priority shipments in the queue.</td>
            </tr>
        `;
        return;
    }
    
    superOverBody.innerHTML = top6.map(order => `
        <tr>
            <td><strong>${order.order_id}</strong></td>
            <td>${order.region}</td>
            <td class="text-neon-green">${order.items}</td>
            <td class="text-neon-yellow">${order.hours_remaining.toFixed(1)}</td>
            <td><span class="status-badge status-${order.priority.toLowerCase()}">${order.priority}</span></td>
            <td><span class="status-badge status-${order.status.toLowerCase()}">${order.status}</span></td>
        </tr>
    `).join("");
}

// Controls handlers
btnRainDelay.addEventListener("click", async () => {
    if (!isRainDelay) {
        // Pause and trigger SLA adjustments
        const res = await fetch("/api/pause", { method: "POST" });
        const data = await res.json();
        isRainDelay = true;
        btnRainDelay.innerText = "☀️ Resume Match Play";
        btnRainDelay.className = "btn btn-warning";
        delayBadge.innerText = "🌧️ RAIN DELAY (COVERS ON)";
        delayBadge.className = "badge badge-warning";
        
        // Close current stream connection
        if (eventSource) {
            eventSource.close();
        }
    } else {
        // Resume simulation
        await fetch("/api/resume", { method: "POST" });
        isRainDelay = false;
        btnRainDelay.innerText = "🌧️ Rain Delay (Pause & Reset SLA)";
        btnRainDelay.className = "btn btn-warning";
        delayBadge.innerText = "PLAY ACTIVE";
        delayBadge.className = "badge badge-normal";
        
        // Re-establish EventSource stream
        initEventSource();
    }
});

btnReset.addEventListener("click", async () => {
    if (confirm("Are you sure you want to reset the simulation?")) {
        await fetch("/api/reset", { method: "POST" });
        orderHistory = [];
        consecutiveRrrIncreases = 0;
        lastRrr = 0.0;
        isRainDelay = false;
        
        statRuns.innerText = "0";
        statOvers.innerText = "0.0";
        statRrr.innerText = "0.00";
        commentaryText.innerText = "Awaiting the first ball of the match... Standby for high-energy T20 insights!";
        if (timeoutHideTimer) {
            clearTimeout(timeoutHideTimer);
            timeoutHideTimer = null;
        }
        isTimeoutActive = false;
        timeoutAlert.classList.add("hidden");
        
        superOverBody.innerHTML = `
            <tr>
                <td colspan="6" class="text-center text-muted">No high-priority shipments in the queue.</td>
            </tr>
        `;
        tickerList.innerHTML = `<div class="ticker-placeholder">Awaiting events stream...</div>`;
        
        btnRainDelay.innerText = "🌧️ Rain Delay (Pause & Reset SLA)";
        btnRainDelay.className = "btn btn-warning";
        delayBadge.innerText = "PLAY ACTIVE";
        delayBadge.className = "badge badge-normal";


        
        initEventSource();
    }
});

// Load existing history first (if any) then init stream
async function loadInitialData() {
    try {
        const res = await fetch("/api/history");
        const data = await res.json();
        orderHistory = data;
        
        if (orderHistory.length > 0) {
            const placeholder = tickerList.querySelector(".ticker-placeholder");
            if (placeholder) {
                placeholder.remove();
            }
            
            // Populate stats with cumulative metrics
            const totalItems = orderHistory.reduce((sum, order) => sum + order.items, 0);
            const cumulativeRrr = totalItems / 12.0;
            
            statRuns.innerText = totalItems;
            statOvers.innerText = "12.0";
            statRrr.innerText = cumulativeRrr.toFixed(2);
            
            const lastEvent = orderHistory[orderHistory.length - 1];
            commentaryText.innerText = lastEvent.commentary;
            
            // Populate list
            orderHistory.forEach(event => {
                const tickerItem = document.createElement("div");
                tickerItem.className = "ticker-item";
                tickerItem.innerHTML = `
                    <div class="ticker-left">
                        <span class="ticker-id">${event.order_id}</span>
                        <span class="ticker-details">Region: <strong>${event.region}</strong> | items: ${event.items} | SLA: ${event.hours_remaining.toFixed(1)} hrs</span>
                    </div>
                    <div class="ticker-right">
                        <span class="ticker-rrr">RRR: ${event.rrr.toFixed(2)}</span>
                        <span class="status-badge status-${event.status.toLowerCase()}">${event.status}</span>
                    </div>
                `;
                tickerList.prepend(tickerItem);
            });
            
            updateSuperOverTable();
        }
    } catch (e) {
        console.error("Failed to load initial history:", e);
    }
    initEventSource();
}

// Start application
loadInitialData();


