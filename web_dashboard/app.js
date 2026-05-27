document.addEventListener('DOMContentLoaded', () => {
    const btnStart = document.getElementById('btn-start');
    const btnStop = document.getElementById('btn-stop');
    const btnExport = document.getElementById('btn-export');
    const btnReset = document.getElementById('btn-reset');

    const liveCamera = document.getElementById('live-camera');
    const videoOverlay = document.getElementById('video-overlay');

    const statusBadge = document.getElementById('status-badge');
    const statusText = document.getElementById('status-text');

    const kpiTotal = document.getElementById('kpi-total');
    const kpiOk = document.getElementById('kpi-ok');
    const kpiFail = document.getElementById('kpi-fail');
    const kpiYield = document.getElementById('kpi-yield');
    const kpiFps = document.getElementById('kpi-fps');

    const historyTbody = document.getElementById('history-tbody');

    let isRunning = false;
    let pollInterval = null;

    // API Calls
    async function fetchStatus() {
        try {
            const res = await fetch('/api/status');
            const data = await res.json();
            updateStatus(data);
        } catch (e) {
            console.error('Failed to fetch status:', e);
        }
    }

    async function fetchMetrics() {
        try {
            const res = await fetch('/api/metrics');
            const data = await res.json();
            updateMetrics(data);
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
            if (!liveCamera.src.includes('/api/video_feed')) {
                // cache buster to force reload image
                liveCamera.src = '/api/video_feed?' + new Date().getTime();
            }
        } else {
            liveCamera.style.display = 'none';
            videoOverlay.style.display = 'block';
            liveCamera.src = '';
        }

        let badgeClass = 'stopped';
        let badgeText = 'SYSTEM STOPPED';

        if (isRunning) {
            if (data.status === 'WAITING') {
                badgeClass = 'waiting';
                badgeText = 'WAITING FOR PRODUCT';
            } else if (data.status === 'OBJECT_TOO_SMALL') {
                badgeClass = 'waiting';
                badgeText = 'OBJECT TOO SMALL';
            } else if (data.pipeline_state === 'INSPECTING') {
                if (data.status === 'OK') {
                    badgeClass = 'ok';
                    badgeText = 'INSPECTING - OK';
                } else if (data.status === 'FAIL') {
                    badgeClass = 'fail';
                    badgeText = 'DEFECT DETECTED';
                } else {
                    badgeClass = 'inspecting';
                    badgeText = 'INSPECTING...';
                }
            }
        }

        statusBadge.className = `status-badge ${badgeClass}`;
        statusText.textContent = badgeText;
    }

    function updateMetrics(data) {
        kpiTotal.textContent = data.total;
        kpiOk.textContent = data.ok_count;
        kpiFail.textContent = data.fail_count;
        kpiYield.textContent = `${data.pass_rate.toFixed(1)}%`;
        kpiFps.textContent = `${data.avg_latency_ms.toFixed(1)} ms (${data.fps.toFixed(1)} FPS)`;
    }

    function updateHistory(historyList) {
        historyTbody.innerHTML = '';
        if (historyList.length === 0) {
            historyTbody.innerHTML = `<tr><td colspan="4" style="text-align: center; color: var(--text-muted);">No scan history yet.</td></tr>`;
            return;
        }

        historyList.forEach(item => {
            const tr = document.createElement('tr');
            
            const tdTime = document.createElement('td');
            tdTime.textContent = item.timestamp;
            
            const tdId = document.createElement('td');
            tdId.textContent = item.product_id;
            
            const tdResult = document.createElement('td');
            const isOk = item.result === 'OK';
            tdResult.textContent = isOk ? '✅ OK' : '🚨 FAIL';
            tdResult.className = isOk ? 'res-ok' : 'res-fail';
            
            const tdConf = document.createElement('td');
            tdConf.textContent = `${(item.confidence * 100).toFixed(2)}%`;
            
            tr.appendChild(tdTime);
            tr.appendChild(tdId);
            tr.appendChild(tdResult);
            tr.appendChild(tdConf);
            
            historyTbody.appendChild(tr);
        });
    }

    // Event Listeners
    btnStart.addEventListener('click', async () => {
        btnStart.disabled = true;
        await postCommand('start');
        fetchStatus();
    });

    btnStop.addEventListener('click', async () => {
        btnStop.disabled = true;
        await postCommand('stop');
        fetchStatus();
    });

    btnReset.addEventListener('click', async () => {
        if(confirm('Are you sure you want to reset all data and history?')) {
            await postCommand('reset');
            fetchStatus();
            fetchMetrics();
            fetchHistory();
        }
    });

    btnExport.addEventListener('click', async () => {
        btnExport.disabled = true;
        btnExport.innerHTML = 'EXPORTING...';
        const res = await postCommand('export');
        if (res.ok) {
            alert('Export successful! Path: ' + res.path);
        } else {
            alert('Export failed. Make sure there is data.');
        }
        btnExport.innerHTML = '<svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"></path></svg> EXPORT EXCEL';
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
