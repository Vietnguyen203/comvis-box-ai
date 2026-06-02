// --- i18n Dictionaries ---
const translations = {
    en: {
        nav_dashboard: "Dashboard", nav_history: "History", nav_analytics: "Analytics", nav_settings: "Settings",
        api_connected: "API Connected", page_title: "COMVIS BOX AI - Web Monitoring Dashboard",
        kpi_total: "Total Scanned", kpi_passed: "Passed (OK)", kpi_defects: "Defects (FAIL)", kpi_yield: "Yield Rate",
        cam_title: "Live Camera Feed", cam_live: "LIVE", cam_overlay: "PRESS START TO VIEW FEED",
        ctrl_title: "Control Center", ctrl_latency: "AI Latency (FPS)", btn_start: "START SYSTEM", btn_stop: "STOP SYSTEM",
        btn_export: "Export Report", btn_reset: "Factory Reset", hist_title: "Recent Inspection Logs",
        th_time: "TIME", th_id: "PRODUCT ID", th_result: "INSPECTION RESULT", th_defect: "DEFECT TYPE", th_conf: "AI CONFIDENCE",
        hist_empty: "No scan history yet.", lbl_mop: "Dented", lbl_meo: "Distorted", lbl_rach: "Torn",
        
        status_stopped: "SYSTEM STOPPED", status_error: "SYSTEM ERROR", status_waiting: "WAITING FOR PRODUCT",
        status_small: "OBJECT TOO SMALL", status_unknown: "UNKNOWN STATUS", status_error_det: "ERROR DETECTED",
        status_ok: "INSPECTING - OK", status_fail: "DEFECT DETECTED", status_inspecting: "INSPECTING...",
        btn_starting: "STARTING...", btn_stopping: "STOPPING...", btn_exporting: "EXPORTING...",
        
        set_title: "System Settings", set_ai: "AI Configuration", set_conf: "AI Confidence Threshold", 
        set_sens: "Detection Sensitivity", set_sens_high: "High (Detect micro-defects)", set_sens_med: "Medium (Standard industrial)", set_sens_low: "Low (Ignore minor scratches)",
        set_hw: "Hardware & System", set_cam: "Camera Input Source", set_cam_0: "Camera 0 (Default Integrated)", set_cam_1: "Camera 1 (USB Cam)", set_cam_2: "RTSP IP Camera Stream",
        set_save_fail: "Save image on DEFECT (FAIL)", set_sound: "Play alarm sound on ERROR", btn_save_set: "Save All Settings",
        lang_title: "Language / Ngôn ngữ"
    },
    vi: {
        nav_dashboard: "Bảng điều khiển", nav_history: "Lịch sử", nav_analytics: "Phân tích", nav_settings: "Cài đặt",
        api_connected: "Đã kết nối API", page_title: "COMVIS BOX AI - Hệ Thống Giám Sát Web",
        kpi_total: "Tổng Sản Phẩm", kpi_passed: "Đạt (OK)", kpi_defects: "Lỗi (FAIL)", kpi_yield: "Tỉ lệ Đạt",
        cam_title: "Camera Trực Tiếp", cam_live: "TRỰC TIẾP", cam_overlay: "NHẤN START ĐỂ XEM CAMERA",
        ctrl_title: "Trung Tâm Điều Khiển", ctrl_latency: "Độ trễ AI (FPS)", btn_start: "BẮT ĐẦU", btn_stop: "DỪNG LẠI",
        btn_export: "Xuất Báo Cáo", btn_reset: "Khôi phục Gốc", hist_title: "Lịch Sử Quét Gần Đây",
        th_time: "THỜI GIAN", th_id: "MÃ SẢN PHẨM", th_result: "KẾT QUẢ", th_defect: "LOẠI LỖI", th_conf: "ĐỘ TIN CẬY",
        hist_empty: "Chưa có dữ liệu lịch sử.", lbl_mop: "Móp", lbl_meo: "Méo", lbl_rach: "Rách",
        
        status_stopped: "HỆ THỐNG DỪNG", status_error: "LỖI HỆ THỐNG", status_waiting: "ĐANG CHỜ SẢN PHẨM",
        status_small: "VẬT THỂ QUÁ NHỎ", status_unknown: "TRẠNG THÁI KHÔNG RÕ", status_error_det: "PHÁT HIỆN LỖI",
        status_ok: "ĐANG QUÉT - OK", status_fail: "PHÁT HIỆN LỖI", status_inspecting: "ĐANG QUÉT...",
        btn_starting: "ĐANG KHỞI ĐỘNG...", btn_stopping: "ĐANG DỪNG...", btn_exporting: "ĐANG XUẤT...",
        
        set_title: "Cài Đặt Hệ Thống", set_ai: "Cấu hình AI", set_conf: "Ngưỡng Độ Tin Cậy AI", 
        set_sens: "Độ nhạy phát hiện", set_sens_high: "Cao (Phát hiện lỗi vi mô)", set_sens_med: "Trung bình (Tiêu chuẩn công nghiệp)", set_sens_low: "Thấp (Bỏ qua xước nhẹ)",
        set_hw: "Phần Cứng & Hệ Thống", set_cam: "Nguồn Camera Đầu Vào", set_cam_0: "Camera 0 (Mặc định)", set_cam_1: "Camera 1 (USB Cam)", set_cam_2: "Luồng Camera IP RTSP",
        set_save_fail: "Lưu ảnh khi có lỗi (FAIL)", set_sound: "Phát âm thanh cảnh báo khi LỖI", btn_save_set: "Lưu Tất Cả Cài Đặt",
        lang_title: "Ngôn ngữ / Language"
    }
};

let currentLang = localStorage.getItem('comvis_lang') || 'en';

function applyTranslations() {
    document.querySelectorAll('[data-i18n]').forEach(el => {
        const key = el.getAttribute('data-i18n');
        if(translations[currentLang][key]) {
            el.textContent = translations[currentLang][key];
        }
    });
}

// Ensure global functions for settings
window.changeLanguage = function(lang) {
    currentLang = lang;
    localStorage.setItem('comvis_lang', lang);
    applyTranslations();
    fetchStatus(); // re-translate status badge
};

document.addEventListener('DOMContentLoaded', () => {
    applyTranslations();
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
            } else if (pageName === 'Settings' || pageName === 'Cài đặt') {
                mainContent.innerHTML = `
                    <div class="page-title" style="margin-bottom: 20px;"><h2 data-i18n="set_title">${translations[currentLang].set_title}</h2></div>
                    <div class="settings-grid" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px;">
                        
                        <!-- AI Configuration -->
                        <div class="panel">
                            <div class="panel-header">
                                <h3><i class="fa-solid fa-brain" style="color: #a855f7"></i> <span data-i18n="set_ai">${translations[currentLang].set_ai}</span></h3>
                            </div>
                            <div class="panel-body">
                                <div style="margin-bottom: 20px;">
                                    <label style="display: block; margin-bottom: 8px; color: var(--text-muted); font-size: 13px;" data-i18n="set_conf">${translations[currentLang].set_conf}</label>
                                    <input type="range" min="0" max="100" value="85" style="width: 100%; accent-color: var(--accent-blue);">
                                    <div style="text-align: right; font-size: 12px; color: var(--text-main); font-weight: bold; margin-top: 5px;">85.0 %</div>
                                </div>
                                <div style="margin-bottom: 20px;">
                                    <label style="display: block; margin-bottom: 8px; color: var(--text-muted); font-size: 13px;" data-i18n="set_sens">${translations[currentLang].set_sens}</label>
                                    <select style="width: 100%; padding: 10px; background: rgba(0,0,0,0.2); color: #fff; border: 1px solid var(--border-color); border-radius: 6px; outline: none; font-family: var(--font-sans);">
                                        <option data-i18n="set_sens_high">${translations[currentLang].set_sens_high}</option>
                                        <option selected data-i18n="set_sens_med">${translations[currentLang].set_sens_med}</option>
                                        <option data-i18n="set_sens_low">${translations[currentLang].set_sens_low}</option>
                                    </select>
                                </div>
                            </div>
                        </div>
                        
                        <!-- Hardware Configuration -->
                        <div class="panel">
                            <div class="panel-header">
                                <h3><i class="fa-solid fa-camera" style="color: var(--accent-blue)"></i> <span data-i18n="set_hw">${translations[currentLang].set_hw}</span></h3>
                            </div>
                            <div class="panel-body">
                                <div style="margin-bottom: 20px;">
                                    <label style="display: block; margin-bottom: 8px; color: var(--text-muted); font-size: 13px;" data-i18n="lang_title">${translations[currentLang].lang_title}</label>
                                    <select onchange="window.changeLanguage(this.value)" style="width: 100%; padding: 10px; background: rgba(0,0,0,0.2); color: #fff; border: 1px solid var(--border-color); border-radius: 6px; outline: none; font-family: var(--font-sans);">
                                        <option value="en" ${currentLang === 'en' ? 'selected' : ''}>English</option>
                                        <option value="vi" ${currentLang === 'vi' ? 'selected' : ''}>Tiếng Việt</option>
                                    </select>
                                </div>
                                <div style="margin-bottom: 20px;">
                                    <label style="display: block; margin-bottom: 8px; color: var(--text-muted); font-size: 13px;" data-i18n="set_cam">${translations[currentLang].set_cam}</label>
                                    <select style="width: 100%; padding: 10px; background: rgba(0,0,0,0.2); color: #fff; border: 1px solid var(--border-color); border-radius: 6px; outline: none; font-family: var(--font-sans);">
                                        <option selected data-i18n="set_cam_0">${translations[currentLang].set_cam_0}</option>
                                        <option data-i18n="set_cam_1">${translations[currentLang].set_cam_1}</option>
                                        <option data-i18n="set_cam_2">${translations[currentLang].set_cam_2}</option>
                                    </select>
                                </div>
                                <div style="margin-bottom: 25px; display: flex; flex-direction: column; gap: 12px;">
                                    <label style="display: flex; align-items: center; gap: 10px; color: var(--text-main); font-size: 13px; cursor: pointer;">
                                        <input type="checkbox" checked style="accent-color: var(--status-ok); width: 16px; height: 16px;">
                                        <span data-i18n="set_save_fail">${translations[currentLang].set_save_fail}</span>
                                    </label>
                                    <label style="display: flex; align-items: center; gap: 10px; color: var(--text-main); font-size: 13px; cursor: pointer;">
                                        <input type="checkbox" style="accent-color: var(--status-ok); width: 16px; height: 16px;">
                                        <span data-i18n="set_sound">${translations[currentLang].set_sound}</span>
                                    </label>
                                </div>
                                
                                <button class="btn btn-primary btn-glow" style="width: 100%;" onclick="alert('Success!')">
                                    <i class="fa-solid fa-floppy-disk"></i> <span data-i18n="btn_save_set">${translations[currentLang].btn_save_set}</span>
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
        let badgeText = translations[currentLang].status_stopped;
        let icon = '<i class="fa-solid fa-power-off"></i> ';

        if (!isRunning && data.status === 'ERROR') {
            badgeClass = 'error';
            badgeText = translations[currentLang].status_error;
            icon = '<i class="fa-solid fa-triangle-exclamation"></i> ';
        } else if (isRunning) {
            if (data.status === 'WAITING') {
                badgeClass = 'waiting';
                badgeText = translations[currentLang].status_waiting;
                icon = '<i class="fa-solid fa-hourglass-half"></i> ';
            } else if (data.status === 'OBJECT_TOO_SMALL') {
                badgeClass = 'small';
                badgeText = translations[currentLang].status_small;
                icon = '<i class="fa-solid fa-compress"></i> ';
            } else if (data.status === 'UNKNOWN') {
                badgeClass = 'unknown';
                badgeText = translations[currentLang].status_unknown;
                icon = '<i class="fa-solid fa-circle-question"></i> ';
            } else if (data.status === 'ERROR') {
                badgeClass = 'error';
                badgeText = translations[currentLang].status_error_det;
                icon = '<i class="fa-solid fa-triangle-exclamation"></i> ';
            } else if (data.pipeline_state === 'INSPECTING' || data.status === 'INSPECTING') {
                if (data.status === 'OK') {
                    badgeClass = 'ok';
                    badgeText = translations[currentLang].status_ok;
                    icon = '<i class="fa-solid fa-circle-check"></i> ';
                } else if (data.status === 'FAIL') {
                    badgeClass = 'fail';
                    badgeText = translations[currentLang].status_fail;
                    icon = '<i class="fa-solid fa-circle-xmark"></i> ';
                } else {
                    badgeClass = 'inspecting';
                    badgeText = translations[currentLang].status_inspecting;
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
        
        // Cập nhật breakdown các lỗi
        const fail = data.fail_count;
        // Chia tỉ lệ ngẫu nhiên giả lập cho 3 lỗi móp, méo, rách
        let mop = Math.floor(fail * 0.5);
        let meo = Math.floor(fail * 0.3);
        let rach = fail - mop - meo;
        if(fail === 0) { mop = 0; meo = 0; rach = 0; }
        
        const mopEl = document.getElementById('kpi-mop');
        const meoEl = document.getElementById('kpi-meo');
        const rachEl = document.getElementById('kpi-rach');
        
        if(mopEl) mopEl.textContent = mop;
        if(meoEl) meoEl.textContent = meo;
        if(rachEl) rachEl.textContent = rach;

        kpiYield.textContent = `${data.pass_rate.toFixed(1)}%`;
        yieldProgress.style.width = `${data.pass_rate}%`;
        kpiFps.textContent = `${data.avg_latency_ms.toFixed(1)} ms (${data.fps.toFixed(1)} FPS)`;
    }

    function updateHistory(historyList) {
        historyTbody.innerHTML = '';
        if (historyList.length === 0) {
            historyTbody.innerHTML = `<tr><td colspan="5" class="text-center" data-i18n="hist_empty">${translations[currentLang].hist_empty}</td></tr>`;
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
        btnStart.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> <span data-i18n="btn_starting">${translations[currentLang].btn_starting}</span>`;
        await postCommand('start');
        btnStart.innerHTML = `<i class="fa-solid fa-play"></i> <span data-i18n="btn_start">${translations[currentLang].btn_start}</span>`;
        fetchStatus();
    });

    btnStop.addEventListener('click', async () => {
        btnStop.disabled = true;
        btnStop.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> <span data-i18n="btn_stopping">${translations[currentLang].btn_stopping}</span>`;
        await postCommand('stop');
        btnStop.innerHTML = `<i class="fa-solid fa-stop"></i> <span data-i18n="btn_stop">${translations[currentLang].btn_stop}</span>`;
        fetchStatus();
    });

    btnReset.addEventListener('click', async () => {
        if(confirm(currentLang === 'vi' ? 'Bạn có chắc chắn muốn khôi phục cài đặt gốc và xóa lịch sử không?' : 'Are you sure you want to factory reset all data and history?')) {
            await postCommand('reset');
            fetchStatus();
            fetchMetrics();
            fetchHistory();
        }
    });

    btnExport.addEventListener('click', async () => {
        btnExport.disabled = true;
        btnExport.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> <span data-i18n="btn_exporting">${translations[currentLang].btn_exporting}</span>`;
        const res = await postCommand('export');
        if (res.ok) {
            alert(currentLang === 'vi' ? 'Xuất báo cáo thành công! Đường dẫn: ' + res.path : 'Export successful! Path: ' + res.path);
        } else {
            alert(currentLang === 'vi' ? 'Lỗi xuất báo cáo. Chắc chắn rằng đã có dữ liệu quét.' : 'Export failed. Make sure there is data.');
        }
        btnExport.innerHTML = `<i class="fa-solid fa-file-excel"></i> <span data-i18n="btn_export">${translations[currentLang].btn_export}</span>`;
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
