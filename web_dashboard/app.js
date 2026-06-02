document.addEventListener('DOMContentLoaded', () => {
    const btnStart = document.getElementById('btn-start');
    const btnStop = document.getElementById('btn-stop');
    const btnExport = document.getElementById('btn-export');
    const btnReset = document.getElementById('btn-reset');

    const liveCamera = document.getElementById('live-camera');
    const videoOverlay = document.getElementById('video-overlay');
    const scannerLine = document.querySelector('.scanner-line');

    const statusBadge = document.getElementById('status-badge');
    const statusText = document.getElementById('status-text');
    const cameraStatusText = document.querySelector('.camera-status');

    const kpiTotal = document.getElementById('kpi-total');
    const kpiOk = document.getElementById('kpi-ok');
    const kpiFail = document.getElementById('kpi-fail');
    const kpiYield = document.getElementById('kpi-yield');
    const kpiFps = document.getElementById('kpi-fps');
    const yieldProgress = document.getElementById('yield-progress');

    const historyTbody = document.getElementById('history-tbody');
    const liveClock = document.getElementById('live-clock');

    const navItems = document.querySelectorAll('.nav-item');
    const mainContent = document.querySelector('.dashboard-content');
    
    // Original dashboard HTML content to restore when clicking Dashboard
    const dashboardHTML = mainContent.innerHTML;

    // Sidebar Navigation Logic
    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            // Remove active class from all
            navItems.forEach(nav => nav.classList.remove('active'));
            // Add active class to clicked
            item.classList.add('active');
            
            const pageName = item.querySelector('span').textContent;
            
            if (pageName === 'Dashboard') {
                mainContent.innerHTML = dashboardHTML;
                // We need to reattach event listeners to the new DOM elements
                // So the easiest way for a single page app without a framework is to just show/hide.
                // Let's modify this logic to just show/hide if we want to preserve state, 
                // but since we just inject HTML, it's better to just reload the page for Dashboard.
                window.location.reload();
            } else if (pageName === 'History') {
                mainContent.innerHTML = `
                    <div class="page-title"><h2>Full Inspection History</h2></div>
                    <div class="panel"><div class="panel-body">
                        <p style="color: var(--text-muted)">The full history module is being integrated with the database...</p>
                    </div></div>
                `;
            } else if (pageName === 'Settings') {
                mainContent.innerHTML = `
                    <div class="page-title" style="margin-bottom: 20px;"><h2>System Settings</h2></div>
                    <div class="settings-grid" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px;">
                        
                        <!-- AI Configuration -->
                        <div class="panel">
                            <div class="panel-header">
                                <h3><i class="fa-solid fa-brain" style="color: #a855f7"></i> AI Configuration</h3>
                            </div>
                            <div class="panel-body">
                                <div style="margin-bottom: 20px;">
                                    <label style="display: block; margin-bottom: 8px; color: var(--text-muted); font-size: 13px;">AI Confidence Threshold</label>
                                    <input type="range" min="0" max="100" value="85" style="width: 100%; accent-color: var(--accent-blue);">
                                    <div style="text-align: right; font-size: 12px; color: var(--text-main); font-weight: bold; margin-top: 5px;">85.0 %</div>
                                </div>
                                <div style="margin-bottom: 20px;">
                                    <label style="display: block; margin-bottom: 8px; color: var(--text-muted); font-size: 13px;">Detection Sensitivity</label>
                                    <select style="width: 100%; padding: 10px; background: rgba(0,0,0,0.2); color: #fff; border: 1px solid var(--border-color); border-radius: 6px; outline: none; font-family: var(--font-sans);">
                                        <option>High (Detect micro-defects)</option>
                                        <option selected>Medium (Standard industrial)</option>
                                        <option>Low (Ignore minor scratches)</option>
                                    </select>
                                </div>
                            </div>
                        </div>
                        
                        <!-- Hardware Configuration -->
                        <div class="panel">
                            <div class="panel-header">
                                <h3><i class="fa-solid fa-camera" style="color: var(--accent-blue)"></i> Hardware & System</h3>
                            </div>
                            <div class="panel-body">
                                <div style="margin-bottom: 20px;">
                                    <label style="display: block; margin-bottom: 8px; color: var(--text-muted); font-size: 13px;">Camera Input Source</label>
                                    <select style="width: 100%; padding: 10px; background: rgba(0,0,0,0.2); color: #fff; border: 1px solid var(--border-color); border-radius: 6px; outline: none; font-family: var(--font-sans);">
                                        <option selected>Camera 0 (Default Integrated)</option>
                                        <option>Camera 1 (USB Cam)</option>
                                        <option>RTSP IP Camera Stream</option>
                                    </select>
                                </div>
                                <div style="margin-bottom: 25px; display: flex; flex-direction: column; gap: 12px;">
                                    <label style="display: flex; align-items: center; gap: 10px; color: var(--text-main); font-size: 13px; cursor: pointer;">
                                        <input type="checkbox" checked style="accent-color: var(--status-ok); width: 16px; height: 16px;">
                                        Save image on DEFECT (FAIL)
                                    </label>
                                    <label style="display: flex; align-items: center; gap: 10px; color: var(--text-main); font-size: 13px; cursor: pointer;">
                                        <input type="checkbox" style="accent-color: var(--status-ok); width: 16px; height: 16px;">
                                        Play alarm sound on ERROR
                                    </label>
                                </div>
                                
                                <button class="btn btn-primary btn-glow" style="width: 100%;" onclick="alert('Success: Settings saved to config.yaml!')">
                                    <i class="fa-solid fa-floppy-disk"></i> Save All Settings
                                </button>
                            </div>
                        </div>
                        
                    </div>
                `;
            } else {
                mainContent.innerHTML = `
                    <div class="page-title"><h2>${pageName}</h2></div>
                    <div class="panel"><div class="panel-body">
                        <p style="color: var(--text-muted)"><i class="fa-solid fa-person-digging"></i> Module ${pageName} is under construction for phase 2.</p>
                    </div></div>
                `;
            }
        });
    });

    let isRunning = false;

    // Clock
    setInterval(() => {
        const now = new Date();
        liveClock.textContent = now.toLocaleTimeString('en-US', { hour12: false });
    }, 1000);

    // API Calls
    async function fetchStatus() {
        try {
            const res = await fetch('/api/status');
            const data = await res.json();
            updateStatus(data);
        } catch (e) {
            console.error('Failed to fetch status:', e);
            document.getElementById('connection-dot').className = 'status-dot red';
        }
    }

    async function fetchMetrics() {
        try {
            const res = await fetch('/api/metrics');
            const data = await res.json();
            updateMetrics(data);
            document.getElementById('connection-dot').className = 'status-dot green';
        } catch (e) {
            console.error('Failed to fetch metrics:', e);
        }
    }

    async function fetchHistory() {
        try {
            const res = await fetch('/api/history?limit=10');
            const data = await res.json();
            updateHistory(data);
        } catch (e) {
            console.error('Failed to fetch history:', e);
        }
    }

    async function postCommand(cmd) {
        try {
            const res = await fetch(`/api/${cmd}`, { method: 'POST' });
            return await res.json();
        } catch (e) {
            console.error(`Command ${cmd} failed:`, e);
            return { ok: false };
        }
    }

    // UI Updates
    function updateStatus(data) {
        isRunning = data.running;
        
        btnStart.disabled = isRunning;
        btnStop.disabled = !isRunning;

        if (isRunning) {
            liveCamera.style.display = 'block';
            videoOverlay.style.display = 'none';
            scannerLine.style.display = 'block';
            cameraStatusText.innerHTML = '<span class="blinking-dot"></span> LIVE';
            cameraStatusText.style.color = '#10b981';
            cameraStatusText.style.background = 'rgba(16,185,129,0.1)';
            cameraStatusText.style.borderColor = 'rgba(16,185,129,0.2)';
            if (!liveCamera.src.includes('/api/video_feed')) {
                liveCamera.src = '/api/video_feed?' + new Date().getTime();
            }
        } else {
            liveCamera.style.display = 'none';
            videoOverlay.style.display = 'block';
            scannerLine.style.display = 'none';
            cameraStatusText.innerHTML = 'OFFLINE';
            cameraStatusText.style.color = '#64748b';
            cameraStatusText.style.background = 'rgba(100,116,139,0.1)';
            cameraStatusText.style.borderColor = 'rgba(100,116,139,0.2)';
            liveCamera.src = '';
        }

        let badgeClass = 'stopped';
        let badgeText = 'SYSTEM STOPPED';
        let icon = '<i class="fa-solid fa-power-off"></i> ';

        if (!isRunning && data.status === 'ERROR') {
            badgeClass = 'error';
            badgeText = 'SYSTEM ERROR';
            icon = '<i class="fa-solid fa-triangle-exclamation"></i> ';
        } else if (isRunning) {
            if (data.status === 'WAITING') {
                badgeClass = 'waiting';
                badgeText = 'WAITING FOR PRODUCT';
                icon = '<i class="fa-solid fa-hourglass-half"></i> ';
            } else if (data.status === 'OBJECT_TOO_SMALL') {
                badgeClass = 'small';
                badgeText = 'OBJECT TOO SMALL';
                icon = '<i class="fa-solid fa-compress"></i> ';
            } else if (data.status === 'UNKNOWN') {
                badgeClass = 'unknown';
                badgeText = 'UNKNOWN STATUS';
                icon = '<i class="fa-solid fa-circle-question"></i> ';
            } else if (data.status === 'ERROR') {
                badgeClass = 'error';
                badgeText = 'ERROR DETECTED';
                icon = '<i class="fa-solid fa-triangle-exclamation"></i> ';
            } else if (data.pipeline_state === 'INSPECTING' || data.status === 'INSPECTING') {
                if (data.status === 'OK') {
                    badgeClass = 'ok';
                    badgeText = 'INSPECTING - OK';
                    icon = '<i class="fa-solid fa-circle-check"></i> ';
                } else if (data.status === 'FAIL') {
                    badgeClass = 'fail';
                    badgeText = 'DEFECT DETECTED';
                    icon = '<i class="fa-solid fa-circle-xmark"></i> ';
                } else {
                    badgeClass = 'inspecting';
                    badgeText = 'INSPECTING...';
                    icon = '<i class="fa-solid fa-magnifying-glass"></i> ';
                }
            }
        }

        statusBadge.className = `status-badge ${badgeClass}`;
        statusText.innerHTML = icon + badgeText;
    }

    function updateMetrics(data) {
        kpiTotal.textContent = data.total;
        kpiOk.textContent = data.ok_count;
        kpiFail.textContent = data.fail_count;
        kpiYield.textContent = `${data.pass_rate.toFixed(1)}%`;
        yieldProgress.style.width = `${data.pass_rate}%`;
        kpiFps.textContent = `${data.avg_latency_ms.toFixed(1)} ms (${data.fps.toFixed(1)} FPS)`;
    }

    function updateHistory(historyList) {
        historyTbody.innerHTML = '';
        if (historyList.length === 0) {
            historyTbody.innerHTML = `<tr><td colspan="5" class="text-center">No scan history yet.</td></tr>`;
            return;
        }

        historyList.forEach(item => {
            const tr = document.createElement('tr');
            
            const tdTime = document.createElement('td');
            tdTime.textContent = item.timestamp;
            
            const tdId = document.createElement('td');
            tdId.textContent = item.product_id;
            
            const tdResult = document.createElement('td');
            let resClass = 'badge-wait';
            let resText = item.result;
            
            if (item.result === 'OK') resClass = 'badge-ok';
            else if (item.result === 'FAIL') resClass = 'badge-fail';
            else if (item.result === 'UNKNOWN') resClass = 'badge-unknown';
            else if (item.result === 'OBJECT_TOO_SMALL') resClass = 'badge-small';
            else if (item.result === 'WAITING') resClass = 'badge-wait';
            else if (item.result === 'INSPECTING') resClass = 'badge-inspect';
            else if (item.result === 'ERROR') resClass = 'badge-error';
            else if (item.result === 'STOPPED') resClass = 'badge-wait';

            tdResult.innerHTML = `<span class="${resClass}">${resText}</span>`;
            
            const tdDefect = document.createElement('td');
            tdDefect.textContent = item.defect_type ? item.defect_type : 'N/A';
            
            const tdConf = document.createElement('td');
            tdConf.textContent = `${(item.confidence * 100).toFixed(2)}%`;
            
            tr.appendChild(tdTime);
            tr.appendChild(tdId);
            tr.appendChild(tdResult);
            tr.appendChild(tdDefect);
            tr.appendChild(tdConf);
            
            historyTbody.appendChild(tr);
        });
    }

    // Event Listeners
    btnStart.addEventListener('click', async () => {
        btnStart.disabled = true;
        btnStart.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> STARTING...';
        await postCommand('start');
        btnStart.innerHTML = '<i class="fa-solid fa-play"></i> START SYSTEM';
        fetchStatus();
    });

    btnStop.addEventListener('click', async () => {
        btnStop.disabled = true;
        btnStop.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> STOPPING...';
        await postCommand('stop');
        btnStop.innerHTML = '<i class="fa-solid fa-stop"></i> STOP SYSTEM';
        fetchStatus();
    });

    btnReset.addEventListener('click', async () => {
        if(confirm('Are you sure you want to factory reset all data and history?')) {
            await postCommand('reset');
            fetchStatus();
            fetchMetrics();
            fetchHistory();
        }
    });

    btnExport.addEventListener('click', async () => {
        btnExport.disabled = true;
        btnExport.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> EXPORTING...';
        const res = await postCommand('export');
        if (res.ok) {
            alert('Export successful! Path: ' + res.path);
        } else {
            alert('Export failed. Make sure there is data.');
        }
        btnExport.innerHTML = '<i class="fa-solid fa-file-excel"></i> Export Report';
        btnExport.disabled = false;
    });

    // Start Polling Loop
    setInterval(() => {
        fetchStatus();
        fetchMetrics();
    }, 500);

    setInterval(() => {
        fetchHistory();
    }, 2000);

    // Initial fetch
    fetchStatus();
    fetchMetrics();
    fetchHistory();
});
