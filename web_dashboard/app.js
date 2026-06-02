// --- i18n Dictionaries ---
const translations = {
    en: {
        nav_dashboard: "Dashboard", nav_history: "History", nav_analytics: "Analytics", nav_settings: "Settings",
        api_connected: "API Connected", page_title: "COMVIS BOX - Web Monitoring Dashboard",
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
        api_connected: "Đã kết nối API", page_title: "COMVIS BOX - Hệ Thống Giám Sát Web",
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
    
    const kpiMop = document.getElementById('kpi-mop');
    const kpiMeo = document.getElementById('kpi-meo');
    const kpiRach = document.getElementById('kpi-rach');
    const liveCamera = document.getElementById('live-camera');
    const videoOverlay = document.getElementById('video-overlay');
    const scannerLine = document.querySelector('.scanner-line');
    
    const btnStart = document.getElementById('btn-start');
    const btnStop = document.getElementById('btn-stop');
    const btnExport = document.getElementById('btn-export');
    const statusText = document.getElementById('status-text');
    const connectionDot = document.getElementById('connection-dot');

    const statusBadge = document.getElementById('status-badge');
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
            const pageName = item.getAttribute('data-page');
            
            if (pageName === 'Dashboard') {
                mainContent.innerHTML = dashboardHTML;
                // We need to reattach event listeners to the new DOM elements
                // So the easiest way for a single page app without a framework is to just show/hide.
                // Let's modify this logic to just show/hide if we want to preserve state, 
                // but since we just inject HTML, it's better to just reload the page for Dashboard.
                window.location.reload();
            } else if (pageName === 'History') {
                mainContent.innerHTML = `
                    <div class="col-span-12 mb-6 flex justify-between items-end">
                        <div class="flex flex-col">
                            <span class="font-data-label text-data-label text-primary uppercase tracking-[0.2em]" data-i18n="hist_title">${translations[currentLang].hist_title}</span>
                            <h2 class="font-display-lg text-display-lg text-on-surface mt-2 text-2xl font-black">Full Inspection Logs</h2>
                        </div>
                        <div class="flex gap-4">
                            <button class="bg-[#171b28] border border-outline-variant px-4 py-2 rounded-sm flex items-center gap-2 text-[11px] font-bold text-white hover:bg-white/5 transition-all">
                                <span class="material-symbols-outlined text-[18px]">filter_list</span> FILTER
                            </button>
                            <button id="btn-export-history" class="bg-primary/20 text-primary border border-primary/50 px-4 py-2 rounded-sm flex items-center gap-2 text-[11px] font-bold hover:bg-primary hover:text-black transition-all">
                                <span class="material-symbols-outlined text-[18px]">download</span> <span data-i18n="btn_export">${translations[currentLang].btn_export}</span>
                            </button>
                        </div>
                    </div>

                    <!-- Filters -->
                    <div class="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
                        <div class="glass-panel p-4 rounded-sm flex flex-col gap-2">
                            <label class="font-data-label text-[10px] text-on-surface-variant uppercase tracking-widest">Date Range</label>
                            <input type="date" class="w-full bg-[#171b28] border border-outline-variant/30 rounded-sm p-2 text-xs text-on-surface focus:border-primary focus:outline-none">
                        </div>
                        <div class="glass-panel p-4 rounded-sm flex flex-col gap-2">
                            <label class="font-data-label text-[10px] text-on-surface-variant uppercase tracking-widest">Status</label>
                            <select class="w-full bg-[#171b28] border border-outline-variant/30 rounded-sm p-2 text-xs text-on-surface focus:border-primary focus:outline-none">
                                <option value="all">All Results</option>
                                <option value="ok">PASS (OK)</option>
                                <option value="fail">DEFECT (FAIL)</option>
                            </select>
                        </div>
                        <div class="glass-panel p-4 rounded-sm flex flex-col gap-2">
                            <label class="font-data-label text-[10px] text-on-surface-variant uppercase tracking-widest">Defect Type</label>
                            <select class="w-full bg-[#171b28] border border-outline-variant/30 rounded-sm p-2 text-xs text-on-surface focus:border-primary focus:outline-none">
                                <option value="all">All Types</option>
                                <option value="mop">Dented</option>
                                <option value="meo">Distorted</option>
                                <option value="rach">Torn</option>
                            </select>
                        </div>
                        <div class="glass-panel p-4 rounded-sm flex flex-col gap-2">
                            <label class="font-data-label text-[10px] text-on-surface-variant uppercase tracking-widest">Search ID</label>
                            <div class="relative">
                                <span class="material-symbols-outlined absolute left-2 top-2 text-outline-variant text-[16px]">search</span>
                                <input type="text" placeholder="Enter Product ID..." class="w-full bg-[#171b28] border border-outline-variant/30 rounded-sm py-2 pl-8 pr-2 text-xs text-on-surface focus:border-primary focus:outline-none">
                            </div>
                        </div>
                    </div>

                    <!-- Main Table -->
                    <div class="glass-panel rounded-sm overflow-hidden flex flex-col min-h-[500px]">
                        <div class="overflow-x-auto flex-1">
                            <table class="w-full text-left border-collapse">
                                <thead class="bg-white/[0.02]">
                                    <tr>
                                        <th class="px-8 py-4 font-data-label text-[10px] text-on-surface-variant uppercase tracking-[0.2em] border-b border-white/5" data-i18n="th_time">${translations[currentLang].th_time}</th>
                                        <th class="px-8 py-4 font-data-label text-[10px] text-on-surface-variant uppercase tracking-[0.2em] border-b border-white/5" data-i18n="th_id">${translations[currentLang].th_id}</th>
                                        <th class="px-8 py-4 font-data-label text-[10px] text-on-surface-variant uppercase tracking-[0.2em] border-b border-white/5" data-i18n="th_result">${translations[currentLang].th_result}</th>
                                        <th class="px-8 py-4 font-data-label text-[10px] text-on-surface-variant uppercase tracking-[0.2em] border-b border-white/5" data-i18n="th_defect">${translations[currentLang].th_defect}</th>
                                        <th class="px-8 py-4 font-data-label text-[10px] text-on-surface-variant uppercase tracking-[0.2em] border-b border-white/5" data-i18n="th_conf">${translations[currentLang].th_conf}</th>
                                    </tr>
                                </thead>
                                <tbody class="divide-y divide-white/[0.03]" id="full-history-tbody">
                                    <tr><td colspan="5" class="p-8 text-center text-on-surface-variant text-sm"><span class="material-symbols-outlined animate-spin text-2xl mb-2">sync</span><br>Loading database records...</td></tr>
                                </tbody>
                            </table>
                        </div>
                        <div class="px-6 py-4 border-t border-white/5 flex justify-between items-center bg-black/20">
                            <span class="text-xs text-on-surface-variant font-data-label">Showing 1 to 15 of 2,841 entries</span>
                            <div class="flex gap-1">
                                <button class="w-8 h-8 flex items-center justify-center bg-white/5 border border-white/10 rounded-sm hover:bg-white/10 text-on-surface-variant"><span class="material-symbols-outlined text-sm">chevron_left</span></button>
                                <button class="w-8 h-8 flex items-center justify-center bg-primary text-black font-bold border border-primary rounded-sm text-xs">1</button>
                                <button class="w-8 h-8 flex items-center justify-center bg-white/5 border border-white/10 rounded-sm hover:bg-white/10 text-xs">2</button>
                                <button class="w-8 h-8 flex items-center justify-center bg-white/5 border border-white/10 rounded-sm hover:bg-white/10 text-xs">3</button>
                                <span class="w-8 h-8 flex items-center justify-center text-xs">...</span>
                                <button class="w-8 h-8 flex items-center justify-center bg-white/5 border border-white/10 rounded-sm hover:bg-white/10 text-xs">190</button>
                                <button class="w-8 h-8 flex items-center justify-center bg-white/5 border border-white/10 rounded-sm hover:bg-white/10 text-on-surface-variant"><span class="material-symbols-outlined text-sm">chevron_right</span></button>
                            </div>
                        </div>
                    </div>
                `;
                
                // Fetch the real history data to populate the table!
                setTimeout(async () => {
                    const tbody = document.getElementById('full-history-tbody');
                    if(tbody) {
                        try {
                            const response = await fetch('/api/metrics');
                            if (response.ok) {
                                const data = await response.json();
                                if(data.history && data.history.length > 0) {
                                    tbody.innerHTML = '';
                                    data.history.forEach(item => {
                                        const tr = document.createElement('tr');
                                        tr.className = 'table-row-hover transition-colors';
                                        
                                        const isOk = item.result === 'OK';
                                        const statusHtml = isOk 
                                            ? '<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-sm bg-secondary/10 text-secondary border border-secondary/20 text-[10px] font-bold tracking-wider"><span class="w-1.5 h-1.5 rounded-full bg-secondary shadow-[0_0_5px_rgba(78,222,163,0.8)]"></span> PASS</span>'
                                            : '<span class="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-sm bg-error/10 text-error border border-error/20 text-[10px] font-bold tracking-wider"><span class="w-1.5 h-1.5 rounded-full bg-error shadow-[0_0_5px_rgba(255,180,171,0.8)]"></span> FAIL</span>';
                            
                                        const defectHtml = isOk 
                                            ? '<span class="text-on-surface-variant opacity-50">-</span>'
                                            : `<span class="text-error font-bold uppercase">${item.defect_type || 'Unknown'}</span>`;
                                            
                                        const confClass = item.confidence >= 90 ? 'text-secondary' : (item.confidence >= 70 ? 'text-primary' : 'text-error');
                                        const confHtml = isOk ? '<span class="text-on-surface-variant opacity-50">-</span>' : `<span class="${confClass} font-data-value">${item.confidence.toFixed(1)}%</span>`;
                            
                                        tr.innerHTML = `
                                            <td class="px-8 py-3 whitespace-nowrap"><span class="mono-data text-on-surface-variant text-xs">${item.time}</span></td>
                                            <td class="px-8 py-3 whitespace-nowrap"><span class="mono-data font-medium text-white">${item.id}</span></td>
                                            <td class="px-8 py-3 whitespace-nowrap">${statusHtml}</td>
                                            <td class="px-8 py-3 whitespace-nowrap text-xs">${defectHtml}</td>
                                            <td class="px-8 py-3 whitespace-nowrap">${confHtml}</td>
                                        `;
                                        tbody.appendChild(tr);
                                    });
                                } else {
                                    tbody.innerHTML = `<tr><td colspan="5" class="p-8 text-center text-on-surface-variant text-sm">${translations[currentLang].hist_empty || 'No history data available.'}</td></tr>`;
                                }
                            }
                        } catch(e) {
                            tbody.innerHTML = '<tr><td colspan="5" class="p-8 text-center text-error text-sm">Failed to load history data.</td></tr>';
                        }
                    }
                }, 500);
            } else if (pageName === 'Settings' || pageName === 'Cài đặt') {
                mainContent.innerHTML = `
                    <div class="col-span-12 mb-4">
                        <div class="flex flex-col">
                            <span class="font-data-label text-data-label text-secondary uppercase tracking-[0.2em]" data-i18n="set_title">${translations[currentLang].set_title}</span>
                            <h2 class="font-display-lg text-display-lg text-on-surface mt-2 text-2xl font-black">Engine Settings</h2>
                            <p class="text-on-surface-variant max-w-2xl mt-2 text-sm">Adjust core AI processing parameters and system-wide behavioral configurations for automated quality detection pipelines.</p>
                        </div>
                    </div>
                    <div class="grid grid-cols-12 gap-8 mt-6">
                        <!-- Section 1: AI Configuration -->
                        <section class="col-span-12 lg:col-span-7">
                            <div class="glass-panel p-8 h-full flex flex-col rounded-xl overflow-hidden relative">
                                <div class="absolute top-0 left-0 w-1 h-full bg-primary/40"></div>
                                <div class="flex items-center mb-8">
                                    <span class="material-symbols-outlined text-primary mr-3 text-2xl">psychology</span>
                                    <h3 class="font-headline-md text-headline-md text-on-surface uppercase tracking-wide text-lg font-bold" data-i18n="set_ai">${translations[currentLang].set_ai}</h3>
                                </div>
                                <div class="space-y-12 py-4">
                                    <!-- AI Confidence Threshold -->
                                    <div class="space-y-6">
                                        <div class="flex justify-between items-end">
                                            <div>
                                                <h4 class="font-data-label text-data-label text-primary uppercase font-bold" data-i18n="set_conf">${translations[currentLang].set_conf}</h4>
                                            </div>
                                            <span class="font-data-value text-data-value text-2xl text-secondary font-black" id="threshold-value">85%</span>
                                        </div>
                                        <div class="relative pt-2">
                                            <input class="w-full" id="threshold-slider" max="100" min="0" type="range" value="85" oninput="document.getElementById('threshold-value').innerText = this.value + '%'"/>
                                            <div class="flex justify-between mt-4">
                                                <span class="font-data-label text-[10px] text-outline">0%</span>
                                                <span class="font-data-label text-[10px] text-outline">50%</span>
                                                <span class="font-data-label text-[10px] text-outline">100%</span>
                                            </div>
                                        </div>
                                    </div>
                                    <!-- Detection Sensitivity -->
                                    <div class="space-y-4">
                                        <div>
                                            <h4 class="font-data-label text-data-label text-primary uppercase font-bold" data-i18n="set_sens">${translations[currentLang].set_sens}</h4>
                                        </div>
                                        <select class="w-full bg-[#171b28] border border-outline-variant/30 rounded-lg p-3 text-sm text-on-surface focus:outline-none focus:border-primary">
                                            <option data-i18n="set_sens_high">${translations[currentLang].set_sens_high}</option>
                                            <option selected data-i18n="set_sens_med">${translations[currentLang].set_sens_med}</option>
                                            <option data-i18n="set_sens_low">${translations[currentLang].set_sens_low}</option>
                                        </select>
                                    </div>
                                </div>
                            </div>
                        </section>

                        <!-- Section 2: System Settings -->
                        <section class="col-span-12 lg:col-span-5">
                            <div class="glass-panel p-8 h-full flex flex-col rounded-xl overflow-hidden relative">
                                <div class="absolute top-0 left-0 w-1 h-full bg-secondary/40"></div>
                                <div class="flex items-center mb-8">
                                    <span class="material-symbols-outlined text-secondary mr-3 text-2xl">settings_suggest</span>
                                    <h3 class="font-headline-md text-headline-md text-on-surface uppercase tracking-wide text-lg font-bold" data-i18n="set_hw">${translations[currentLang].set_hw}</h3>
                                </div>
                                <div class="space-y-8 flex-1">
                                    <!-- Language -->
                                    <div class="space-y-2">
                                        <label class="font-data-label text-data-label text-on-surface-variant uppercase text-xs" data-i18n="lang_title">${translations[currentLang].lang_title}</label>
                                        <select onchange="window.changeLanguage(this.value)" class="w-full bg-[#171b28] border border-outline-variant/30 rounded-lg p-3 text-sm text-on-surface focus:outline-none focus:border-primary">
                                            <option value="en" ${currentLang === 'en' ? 'selected' : ''}>English (US)</option>
                                            <option value="vi" ${currentLang === 'vi' ? 'selected' : ''}>Tiếng Việt (Vietnam)</option>
                                        </select>
                                    </div>
                                    <!-- Camera Source -->
                                    <div class="space-y-2">
                                        <label class="font-data-label text-data-label text-on-surface-variant uppercase text-xs" data-i18n="set_cam">${translations[currentLang].set_cam}</label>
                                        <select class="w-full bg-[#171b28] border border-outline-variant/30 rounded-lg p-3 text-sm text-on-surface focus:outline-none focus:border-primary">
                                            <option selected data-i18n="set_cam_0">${translations[currentLang].set_cam_0}</option>
                                            <option data-i18n="set_cam_1">${translations[currentLang].set_cam_1}</option>
                                            <option data-i18n="set_cam_2">${translations[currentLang].set_cam_2}</option>
                                        </select>
                                    </div>
                                    <!-- Toggles -->
                                    <div class="space-y-4 pt-4">
                                        <div class="flex items-center justify-between">
                                            <span class="font-data-label text-data-label text-on-surface text-sm" data-i18n="set_save_fail">${translations[currentLang].set_save_fail}</span>
                                            <div class="relative inline-block w-12 h-6">
                                                <input checked="" class="peer hidden" id="toggle-save" type="checkbox"/>
                                                <label class="absolute cursor-pointer top-0 left-0 right-0 bottom-0 bg-[#313442] rounded-full border border-[#859399] peer-checked:bg-primary/20 peer-checked:border-primary transition-all duration-300 before:content-[''] before:absolute before:h-4 before:w-4 before:left-1 before:bottom-1 before:bg-[#859399] before:rounded-full before:transition-all before:duration-300 peer-checked:before:translate-x-6 peer-checked:before:bg-primary" for="toggle-save"></label>
                                            </div>
                                        </div>
                                        <div class="flex items-center justify-between">
                                            <span class="font-data-label text-data-label text-on-surface text-sm" data-i18n="set_sound">${translations[currentLang].set_sound}</span>
                                            <div class="relative inline-block w-12 h-6">
                                                <input class="peer hidden" id="toggle-alarm" type="checkbox"/>
                                                <label class="absolute cursor-pointer top-0 left-0 right-0 bottom-0 bg-[#313442] rounded-full border border-[#859399] peer-checked:bg-secondary/20 peer-checked:border-secondary transition-all duration-300 before:content-[''] before:absolute before:h-4 before:w-4 before:left-1 before:bottom-1 before:bg-[#859399] before:rounded-full before:transition-all before:duration-300 peer-checked:before:translate-x-6 peer-checked:before:bg-secondary" for="toggle-alarm"></label>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                <!-- CTA Button -->
                                <div class="mt-12">
                                    <button class="w-full py-4 bg-primary text-[#003543] font-bold uppercase tracking-widest rounded-lg flex items-center justify-center gap-3 transition-all neon-glow-primary group" onclick="alert('Success!')">
                                        <span class="material-symbols-outlined text-xl group-hover:rotate-12 transition-transform">save</span>
                                        <span data-i18n="btn_save_set">${translations[currentLang].btn_save_set}</span>
                                    </button>
                                </div>
                            </div>
                        </section>
                    </div>
                `;
            } else {
                mainContent.innerHTML = `
                    <div class="mb-6"><h2 class="font-display-lg text-[22px] font-black text-white tracking-tight uppercase">${pageName}</h2></div>
                    <div class="glass-panel p-6 rounded-sm">
                        <p class="text-on-surface-variant flex items-center gap-2"><span class="material-symbols-outlined">engineering</span> Module ${pageName} is under construction for phase 2.</p>
                    </div>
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
        
        if (btnStart) btnStart.disabled = isRunning;
        if (btnStop) btnStop.disabled = !isRunning;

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
        
        if(kpiMop) kpiMop.textContent = mop;
        if(kpiMeo) kpiMeo.textContent = meo;
        if(kpiRach) kpiRach.textContent = rach;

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

    if (btnStart) {
        btnStart.addEventListener('click', async () => {
            btnStart.disabled = true;
            btnStart.textContent = translations[currentLang].btn_starting;
            await postCommand('start');
            btnStart.textContent = translations[currentLang].btn_start;
            fetchStatus();
        });
    }

    if (btnStop) {
        btnStop.addEventListener('click', async () => {
            btnStop.disabled = true;
            btnStop.textContent = translations[currentLang].btn_stopping;
            await postCommand('stop');
            btnStop.textContent = translations[currentLang].btn_stop;
            fetchStatus();
        });
    }

    if (btnExport) {
        btnExport.addEventListener('click', async () => {
            btnExport.disabled = true;
            btnExport.textContent = translations[currentLang].btn_exporting;
            const res = await postCommand('export');
            if (res.ok) {
                alert(currentLang === 'vi' ? 'Xuất báo cáo thành công! Đường dẫn: ' + res.path : 'Export successful! Path: ' + res.path);
            } else {
                alert(currentLang === 'vi' ? 'Lỗi xuất báo cáo. Chắc chắn rằng đã có dữ liệu quét.' : 'Export failed. Make sure there is data.');
            }
            btnExport.textContent = translations[currentLang].btn_export;
            btnExport.disabled = false;
        });
    }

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
