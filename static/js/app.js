/**
 * 医嘱计费时空矛盾检测器 - 前端交互逻辑
 * Task 11: 完整实现 Web 界面 JavaScript 交互
 */

// API 基础路径
const API_BASE = '/api';

// 状态管理
const state = {
    summary: {},
    results: [],
    depts: [],
    currentPage: 1,
    pageSize: 100,  // 改为100条/页，提升大数据量加载效率
    totalPages: 1,
    filters: {
        conflict_type: '',
        severity: '',
        dept_code: '',
        start_date: '',
        end_date: ''
    },
    // 报告页状态
    reportPage: 1,
    reportPageSize: 100,
    // 详情页状态
    detailData: null,
    // 加载状态
    isLoading: false,
    isLoadingDetail: false
};

// ============== API 调用 ==============

async function apiGet(endpoint, params = {}) {
    const url = new URL(API_BASE + endpoint, window.location.origin);
    Object.entries(params).forEach(([k, v]) => {
        if (v !== '' && v !== null && v !== undefined) {
            url.searchParams.append(k, v);
        }
    });
    const res = await fetch(url);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
}

async function apiPost(endpoint, data) {
    const res = await fetch(API_BASE + endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data)
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
}

// ============== UI 更新函数 ==============

function updateStats(data) {
    const info = data.data_info || {};
    document.getElementById('orders-count').textContent = info.orders_count || 0;
    document.getElementById('charges-count').textContent = info.charges_count || 0;
    document.getElementById('nursing-count').textContent = info.nursing_records_count || 0;
    document.getElementById('conflicts-count').textContent = info.conflicts_found || 0;
}

function updateConflictStats(summary) {
    const total = summary.total || 0;
    const types = ['T1', 'T2', 'T3', 'T4', 'T5'];

    types.forEach(type => {
        const data = summary[type] || { count: 0 };
        const countEl = document.getElementById(`${type.toLowerCase()}-count`);
        const barEl = document.getElementById(`${type.toLowerCase()}-bar`);
        if (countEl) countEl.textContent = data.count;
        if (barEl && total > 0) {
            barEl.style.width = `${(data.count / total * 100).toFixed(1)}%`;
        }
    });
}

function renderLedgerTable(data, page = 1) {
    const tbody = document.getElementById('ledger-body');
    if (!tbody) return;

    if (!data || data.length === 0) {
        tbody.innerHTML = `<tr class="empty-row"><td colspan="8" class="empty-message">暂无矛盾记录</td></tr>`;
        return;
    }

    const start = (page - 1) * state.pageSize;
    const end = start + state.pageSize;
    const pageData = data.slice(start, end);

    tbody.innerHTML = pageData.map((item, idx) => `
        <tr data-id="${item.order_no || idx}">
            <td>${start + idx + 1}</td>
            <td><span class="type-badge ${item.conflict_type}">${item.conflict_type}</span></td>
            <td>${item.description || ''}</td>
            <td class="severity-${item.severity}">${item.severity === 'high' ? '高危' : item.severity === 'medium' ? '中危' : '低危'}</td>
            <td>${item.patient_id || ''}</td>
            <td>${item.dept_name || item.dept_code || ''}</td>
            <td>${formatTime(item.charge_time)}</td>
            <td><button class="btn-detail" onclick="showDetail('${item.order_no || idx}')">详情</button></td>
        </tr>
    `).join('');
}

function updatePagination(total, page = 1) {
    state.totalPages = Math.ceil(total / state.pageSize) || 1;
    state.currentPage = page;

    const pageInfo = document.getElementById('page-info');
    const btnPrev = document.getElementById('btn-prev');
    const btnNext = document.getElementById('btn-next');

    if (pageInfo) pageInfo.textContent = `第 ${page} 页，共 ${state.totalPages} 页`;
    if (btnPrev) btnPrev.disabled = page <= 1;
    if (btnNext) btnNext.disabled = page >= state.totalPages;
}

function formatTime(dt) {
    if (!dt) return '-';
    if (typeof dt === 'string') {
        return dt.slice(0, 19).replace('T', ' ');
    }
    return String(dt).slice(0, 19);
}

// ============== 加载状态指示器 ==============

function showLoading() {
    state.isLoading = true;
    const overlay = document.getElementById('loading-overlay');
    if (overlay) {
        overlay.style.display = 'flex';
    }
}

function hideLoading() {
    state.isLoading = false;
    const overlay = document.getElementById('loading-overlay');
    if (overlay) {
        overlay.style.display = 'none';
    }
}

function showDetailLoading() {
    state.isLoadingDetail = true;
    const detailLoading = document.getElementById('detail-loading');
    if (detailLoading) {
        detailLoading.style.display = 'flex';
    }
    const recordsContent = document.getElementById('records-content');
    if (recordsContent) {
        recordsContent.style.display = 'none';
    }
}

function hideDetailLoading() {
    state.isLoadingDetail = false;
    const detailLoading = document.getElementById('detail-loading');
    if (detailLoading) {
        detailLoading.style.display = 'none';
    }
    const recordsContent = document.getElementById('records-content');
    if (recordsContent) {
        recordsContent.style.display = 'block';
    }
}

// ============== 报告页功能 ==============

async function loadReportSummary() {
    try {
        const res = await apiGet('/summary');
        if (res.success) {
            const summary = res.summary;
            const types = ['T1', 'T2', 'T3', 'T4', 'T5'];
            types.forEach(type => {
                const data = summary[type] || { count: 0 };
                const el = document.getElementById(`summary-${type.toLowerCase()}`);
                if (el) el.textContent = data.count;
            });
            const totalEl = document.getElementById('summary-total');
            if (totalEl) totalEl.textContent = summary.total || 0;
        }
    } catch (e) {
        console.error('加载报告汇总失败:', e);
    }
}

async function loadReportDepts() {
    try {
        const res = await apiGet('/results', { page_size: 1000 });
        if (res.success && res.data) {
            // 按科室分组
            const deptMap = {};
            res.data.forEach(item => {
                const dept = item.dept_name || item.dept_code || '未知';
                if (!deptMap[dept]) deptMap[dept] = { name: dept, count: 0 };
                deptMap[dept].count++;
            });

            const tbody = document.getElementById('dept-tbody');
            if (tbody) {
                const depts = Object.values(deptMap).sort((a, b) => b.count - a.count);
                const total = depts.reduce((sum, d) => sum + d.count, 0);

                if (depts.length === 0) {
                    tbody.innerHTML = `<tr class="empty-row"><td colspan="4" class="empty-message">暂无数据</td></tr>`;
                } else {
                    tbody.innerHTML = depts.map((dept, idx) => `
                        <tr>
                            <td>${idx + 1}</td>
                            <td>${dept.name}</td>
                            <td>${dept.count}</td>
                            <td>${total > 0 ? (dept.count / total * 100).toFixed(1) : 0}%</td>
                        </tr>
                    `).join('');
                }
            }
        }
    } catch (e) {
        console.error('加载科室数据失败:', e);
    }
}

async function loadReportTime() {
    try {
        const res = await apiGet('/results', { page_size: 1000 });
        if (res.success && res.data) {
            // 按小时分组
            const hourMap = {};
            res.data.forEach(item => {
                if (!item.charge_time) return;
                const hour = new Date(item.charge_time).getHours();
                const label = `${hour.toString().padStart(2, '0')}:00-${(hour + 1).toString().padStart(2, '0')}:00`;
                if (!hourMap[label]) hourMap[label] = { label, count: 0 };
                hourMap[label].count++;
            });

            const tbody = document.getElementById('time-tbody');
            if (tbody) {
                const hours = Object.values(hourMap).sort((a, b) => a.label.localeCompare(b.label));
                const total = hours.reduce((sum, h) => sum + h.count, 0);

                if (hours.length === 0) {
                    tbody.innerHTML = `<tr class="empty-row"><td colspan="3" class="empty-message">暂无数据</td></tr>`;
                } else {
                    tbody.innerHTML = hours.map(h => `
                        <tr>
                            <td>${h.label}</td>
                            <td>${h.count}</td>
                            <td>${total > 0 ? (h.count / total * 100).toFixed(1) : 0}%</td>
                        </tr>
                    `).join('');
                }
            }
        }
    } catch (e) {
        console.error('加载时段数据失败:', e);
    }
}

async function loadReportLedger(page = 1) {
    try {
        showLoading();
        const res = await apiGet('/results', {
            page: page,
            page_size: state.reportPageSize
        });

        if (res.success) {
            const tbody = document.getElementById('ledger-body-report');
            if (tbody) {
                if (!res.data || res.data.length === 0) {
                    tbody.innerHTML = `<tr class="empty-row"><td colspan="8" class="empty-message">暂无数据</td></tr>`;
                } else {
                    const start = (page - 1) * state.reportPageSize;
                    tbody.innerHTML = res.data.map((item, idx) => `
                        <tr data-id="${item.order_no || idx}">
                            <td>${start + idx + 1}</td>
                            <td><span class="type-badge ${item.conflict_type}">${item.conflict_type}</span></td>
                            <td>${item.description || ''}</td>
                            <td class="severity-${item.severity}">${item.severity === 'high' ? '高危' : item.severity === 'medium' ? '中危' : '低危'}</td>
                            <td>${item.patient_id || ''}</td>
                            <td>${item.dept_name || item.dept_code || ''}</td>
                            <td>${formatTime(item.charge_time)}</td>
                            <td><button class="btn-detail" onclick="showDetail('${item.order_no || idx}')">详情</button></td>
                        </tr>
                    `).join('');
                }
            }

            // 更新分页
            const totalPages = res.pagination.total_pages || 1;
            const pageInfo = document.getElementById('page-info-report');
            const btnPrev = document.getElementById('btn-prev-report');
            const btnNext = document.getElementById('btn-next-report');

            if (pageInfo) pageInfo.textContent = `第 ${page} 页，共 ${totalPages} 页`;
            if (btnPrev) btnPrev.disabled = page <= 1;
            if (btnNext) btnNext.disabled = page >= totalPages;
        }
    } catch (e) {
        console.error('加载报告明细失败:', e);
    } finally {
        hideLoading();
    }
}

function initReportPage() {
    loadReportSummary();
    loadReportDepts();
    loadReportTime();
    loadReportLedger();

    // 刷新按钮
    const btnRefresh = document.getElementById('btn-refresh');
    if (btnRefresh) {
        btnRefresh.addEventListener('click', () => {
            loadReportSummary();
            loadReportDepts();
            loadReportTime();
            loadReportLedger(state.reportPage);
        });
    }

    // 导出报告按钮
    const btnExportReport = document.getElementById('btn-export-report');
    if (btnExportReport) {
        btnExportReport.addEventListener('click', () => exportData('md'));
    }

    // 报告页分页
    const btnPrevReport = document.getElementById('btn-prev-report');
    if (btnPrevReport) {
        btnPrevReport.addEventListener('click', () => {
            if (state.reportPage > 1) {
                state.reportPage--;
                loadReportLedger(state.reportPage);
            }
        });
    }

    const btnNextReport = document.getElementById('btn-next-report');
    if (btnNextReport) {
        btnNextReport.addEventListener('click', () => {
            state.reportPage++;
            loadReportLedger(state.reportPage);
        });
    }

    // Tab 切换时加载对应数据
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tab = btn.dataset.tab;
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.style.display = 'none');
            btn.classList.add('active');
            const content = document.getElementById(`tab-${tab}`);
            if (content) content.style.display = 'block';

            // 切换到对应 tab 时加载数据
            if (tab === 'dept') loadReportDepts();
            if (tab === 'time') loadReportTime();
            if (tab === 'ledger') loadReportLedger(state.reportPage);
        });
    });
}

// ============== 详情页功能 ==============

async function loadDetailPage() {
    const detailContent = document.getElementById('detail-content');
    if (!detailContent) return;

    // 从 URL 获取 order_no
    const params = new URLSearchParams(window.location.search);
    const orderNo = params.get('order_no');

    if (!orderNo) {
        document.getElementById('loading').style.display = 'none';
        return;
    }

    try {
        // 调用 API 获取详情
        const res = await apiGet('/results', {
            order_no: orderNo,
            page_size: 1
        });

        if (res.success && res.data && res.data.length > 0) {
            const data = res.data[0];
            state.detailData = data;
            renderDetailPage(data);

            // 加载原始记录
            loadRelatedRecords(data);
        } else {
            document.getElementById('loading').style.display = 'none';
        }
    } catch (e) {
        console.error('加载详情失败:', e);
        document.getElementById('loading').style.display = 'none';
    }
}

async function loadRelatedRecords(data) {
    try {
        showDetailLoading();  // 显示详情加载状态（懒加载）
        const res = await apiGet('/related-records', {
            order_no: data.order_no,
            patient_id: data.patient_id,
            visit_id: data.visit_id,
            item_code: data.item_code,
            charge_time: data.charge_time
        });

        if (res.success) {
            // 渲染医嘱记录
            const orderJson = document.getElementById('order-json');
            if (orderJson && res.order_record) {
                orderJson.textContent = JSON.stringify(res.order_record, null, 2);
            }

            // 渲染计费记录
            const chargeJson = document.getElementById('charge-json');
            if (chargeJson && res.charge_record) {
                chargeJson.textContent = JSON.stringify(res.charge_record, null, 2);
            }

            // 渲染护理记录
            const nursingItem = document.getElementById('nursing-record-item');
            const nursingJson = document.getElementById('nursing-json');
            if (nursingItem && nursingJson) {
                if (res.nursing_records && res.nursing_records.length > 0) {
                    nursingItem.style.display = 'block';
                    nursingJson.textContent = JSON.stringify(res.nursing_records, null, 2);
                } else {
                    nursingItem.style.display = 'none';
                }
            }
        }
    } catch (e) {
        console.error('加载原始记录失败:', e);
    } finally {
        hideDetailLoading();  // 隐藏详情加载状态
    }
}

function renderDetailPage(data) {
    // 隐藏加载动画
    const loading = document.getElementById('loading');
    if (loading) loading.style.display = 'none';

    // 基本信息
    const typeBadge = document.getElementById('detail-type');
    if (typeBadge) {
        typeBadge.textContent = data.conflict_type || '-';
        typeBadge.className = `detail-value conflict-type-badge ${data.conflict_type}`;
    }

    const severityBadge = document.getElementById('detail-severity');
    if (severityBadge) {
        severityBadge.textContent = data.severity === 'high' ? '高危' : data.severity === 'medium' ? '中危' : '低危';
        severityBadge.className = `detail-value severity-badge ${data.severity}`;
    }

    document.getElementById('detail-patient').textContent = data.patient_id || '-';
    document.getElementById('detail-visit').textContent = data.visit_id || '-';
    document.getElementById('detail-order').textContent = data.order_no || '-';
    document.getElementById('detail-dept').textContent = data.dept_name || data.dept_code || '-';
    document.getElementById('detail-description').textContent = data.description || '-';

    // 显示详情卡片
    const detailCard = document.getElementById('detail-card');
    if (detailCard) detailCard.style.display = 'block';

    // 时间线
    document.getElementById('timeline-order').textContent = formatTime(data.order_time);
    document.getElementById('timeline-nursing').textContent = formatTime(data.execute_time);
    document.getElementById('timeline-charge').textContent = formatTime(data.charge_time);

    // 显示时间线警告
    const timelineCard = document.getElementById('timeline-card');
    const timelineWarning = document.getElementById('timeline-warning');
    const timelineWarningText = document.getElementById('timeline-warning-text');
    if (timelineCard) timelineCard.style.display = 'block';

    // 根据矛盾类型显示不同的警告
    const conflictType = data.conflict_type;
    let warningText = '';
    if (conflictType === 'T1') {
        warningText = '计费时间早于医嘱开立时间，疑似提前计费或医嘱录入延迟';
    } else if (conflictType === 'T2') {
        warningText = '计费时间早于护理执行时间，疑似计费与执行不同步';
    } else if (conflictType === 'T3') {
        warningText = '医嘱取消后仍有计费记录，疑似取消操作未同步';
    } else if (conflictType === 'T4') {
        warningText = '同一患者同一项目24小时内重复计费';
    } else if (conflictType === 'T5') {
        warningText = '计费项目与医嘱项目不一致，请核对';
    }

    if (warningText && timelineWarning && timelineWarningText) {
        timelineWarningText.textContent = warningText;
        timelineWarning.style.display = 'flex';
    }

    // 原始记录卡片（数据将由 loadRelatedRecords 填充）
    const recordsCard = document.getElementById('records-card');
    if (recordsCard) recordsCard.style.display = 'block';

    // 初始化手风琴
    initAccordion();

    // 操作卡片 - 加载保存的状态和备注
    const actionsCard = document.getElementById('actions-card');
    if (actionsCard) actionsCard.style.display = 'block';

    const statusSelect = document.getElementById('detail-status');
    const notesTextarea = document.getElementById('detail-notes');

    // 从 localStorage 加载保存的状态
    const savedData = loadSavedDetail(data.order_no);
    if (savedData && statusSelect) {
        statusSelect.value = savedData.status || 'pending';
    }
    if (savedData && notesTextarea) {
        notesTextarea.value = savedData.notes || '';
    }

    // 绑定保存按钮
    const btnSave = document.getElementById('btn-save-detail');
    if (btnSave) {
        btnSave.addEventListener('click', saveDetail);
    }
}

function initAccordion() {
    document.querySelectorAll('.accordion-header').forEach(header => {
        header.addEventListener('click', () => {
            const targetId = header.dataset.target;
            const content = document.getElementById(targetId);
            const icon = header.querySelector('.accordion-icon');

            if (content) {
                const isOpen = content.classList.contains('open');
                // 关闭所有
                document.querySelectorAll('.accordion-content').forEach(c => c.classList.remove('open'));
                document.querySelectorAll('.accordion-icon').forEach(i => i.textContent = '▸');
                // 打开当前
                if (!isOpen) {
                    content.classList.add('open');
                    if (icon) icon.textContent = '▾';
                }
            }
        });
    });
}

async function saveDetail() {
    const statusSelect = document.getElementById('detail-status');
    const notesTextarea = document.getElementById('detail-notes');

    if (!statusSelect || !notesTextarea) return;

    const status = statusSelect.value;
    const notes = notesTextarea.value;
    const orderNo = state.detailData?.order_no;

    if (!orderNo) {
        alert('错误：无法保存，缺少医嘱编号');
        return;
    }

    // 保存到 localStorage
    const key = `conflict_detail_${orderNo}`;
    const data = {
        status,
        notes,
        savedAt: new Date().toISOString(),
        orderNo: orderNo
    };
    localStorage.setItem(key, JSON.stringify(data));

    // 显示保存成功提示
    const btn = document.getElementById('btn-save-detail');
    if (btn) {
        const originalText = btn.textContent;
        btn.textContent = '已保存！';
        btn.disabled = true;
        setTimeout(() => {
            btn.textContent = originalText;
            btn.disabled = false;
        }, 1500);
    }
}

function loadSavedDetail(orderNo) {
    if (!orderNo) return null;
    try {
        const key = `conflict_detail_${orderNo}`;
        const data = localStorage.getItem(key);
        if (data) {
            return JSON.parse(data);
        }
    } catch (e) {
        console.error('加载保存的详情失败:', e);
    }
    return null;
}

function initDetailPage() {
    loadDetailPage();

    // 返回按钮
    const btnBack = document.getElementById('btn-back');
    if (btnBack) {
        btnBack.addEventListener('click', () => {
            window.history.back();
        });
    }
}

// ============== 事件处理 ==============

async function loadInitialData() {
    try {
        // 获取汇总数据
        const summaryRes = await apiGet('/summary');
        if (summaryRes.success) {
            state.summary = summaryRes.summary;
            updateConflictStats(state.summary);
        }

        // 获取科室列表
        const deptsRes = await apiGet('/depts');
        if (deptsRes.success) {
            state.depts = deptsRes.depts || [];
            populateDeptSelect(state.depts);
        }

        // 获取数据信息
        const infoRes = await apiGet('/info');
        if (infoRes.success) {
            updateStats({ data_info: infoRes.data_info });
        }
    } catch (e) {
        console.error('加载初始数据失败:', e);
    }
}

function populateDeptSelect(depts) {
    const select = document.getElementById('filter-dept');
    if (!select) return;

    // 保留第一个"全部科室"选项
    const firstOption = select.options[0];
    select.innerHTML = '';
    select.appendChild(firstOption);

    depts.forEach(dept => {
        const opt = document.createElement('option');
        opt.value = dept.code;
        opt.textContent = `${dept.name} (${dept.count})`;
        select.appendChild(opt);
    });
}

async function runDetection() {
    const progressSection = document.getElementById('progress-section');
    const progressFill = document.getElementById('progress-fill');
    const progressText = document.getElementById('progress-text');
    const btnDetect = document.getElementById('btn-detect');

    if (!btnDetect) return;

    progressSection.style.display = 'block';
    btnDetect.disabled = true;
    let pollingInterval = null;

    try {
        // 开始轮询进度
        pollingInterval = setInterval(async () => {
            try {
                const progressRes = await apiGet('/progress');
                if (progressRes.success) {
                    const { stage, progress, message, error } = progressRes;
                    progressFill.style.width = `${progress}%`;
                    progressText.textContent = message || `进度 ${progress}%`;

                    if (stage === 'error') {
                        progressText.textContent = '检测失败: ' + (error || '未知错误');
                        clearInterval(pollingInterval);
                    } else if (stage === 'complete') {
                        progressText.textContent = '检测完成！';
                        clearInterval(pollingInterval);
                    }
                }
            } catch (e) {
                console.error('获取进度失败:', e);
            }
        }, 200);  // 每200ms轮询一次

        // 触发检测
        const res = await apiGet('/detect', { reload_data: 'true' });

        // 等待最后一次进度更新
        await new Promise(resolve => setTimeout(resolve, 300));

        if (res.success) {
            state.summary = res.summary;
            updateConflictStats(res.summary);
            updateStats(res);

            // 重新加载结果
            await loadResults();
        }

        setTimeout(() => {
            progressSection.style.display = 'none';
            progressFill.style.width = '0%';
        }, 1500);
    } catch (e) {
        console.error('检测失败:', e);
        progressText.textContent = '检测失败: ' + e.message;
    } finally {
        btnDetect.disabled = false;
        if (pollingInterval) clearInterval(pollingInterval);
    }
}

async function loadResults() {
    try {
        showLoading();
        const res = await apiGet('/results', {
            conflict_type: state.filters.conflict_type,
            severity: state.filters.severity,
            dept_code: state.filters.dept_code,
            start_date: state.filters.start_date,
            end_date: state.filters.end_date,
            page: state.currentPage,
            page_size: state.pageSize
        });

        if (res.success) {
            state.results = res.data || [];
            updatePagination(res.pagination.total, res.pagination.page);
            renderLedgerTable(state.results, state.currentPage);
        }
    } catch (e) {
        console.error('加载结果失败:', e);
    } finally {
        hideLoading();
    }
}

function applyFilters() {
    state.filters.conflict_type = document.getElementById('filter-type')?.value || '';
    state.filters.severity = document.getElementById('filter-severity')?.value || '';
    state.filters.dept_code = document.getElementById('filter-dept')?.value || '';
    state.filters.start_date = document.getElementById('filter-start-date')?.value || '';
    state.filters.end_date = document.getElementById('filter-end-date')?.value || '';
    state.currentPage = 1;
    loadResults();
}

function resetFilters() {
    state.filters = { conflict_type: '', severity: '', dept_code: '', start_date: '', end_date: '' };
    const typeSelect = document.getElementById('filter-type');
    const severitySelect = document.getElementById('filter-severity');
    const deptSelect = document.getElementById('filter-dept');
    const startDateInput = document.getElementById('filter-start-date');
    const endDateInput = document.getElementById('filter-end-date');
    if (typeSelect) typeSelect.value = '';
    if (severitySelect) severitySelect.value = '';
    if (deptSelect) deptSelect.value = '';
    if (startDateInput) startDateInput.value = '';
    if (endDateInput) endDateInput.value = '';
    state.currentPage = 1;
    loadResults();
}

function showDetail(orderNo) {
    // 跳转到详情页
    window.location.href = `/detail?order_no=${encodeURIComponent(orderNo)}`;
}

// ============== 保存功能 ==============

async function saveDetection() {
    try {
        const btn = document.getElementById('btn-save');
        if (btn) {
            btn.disabled = true;
            const originalText = btn.innerHTML;
            btn.innerHTML = '<span class="btn-icon">&#8634;</span> 保存中...';

            const res = await apiGet('/save', {});

            if (res.success) {
                btn.innerHTML = '<span class="btn-icon">&#10003;</span> 已保存！';
                setTimeout(() => {
                    btn.innerHTML = originalText;
                    btn.disabled = false;
                }, 2000);
            } else {
                btn.innerHTML = originalText;
                btn.disabled = false;
                alert('保存失败: ' + res.error);
            }
        }
    } catch (e) {
        console.error('保存失败:', e);
        alert('保存失败: ' + e.message);
        const btn = document.getElementById('btn-save');
        if (btn) {
            btn.disabled = false;
        }
    }
}

// ============== 导出功能 ==============

function toggleExportMenu() {
    const menu = document.getElementById('export-menu');
    if (!menu) return;
    menu.style.display = menu.style.display === 'none' ? 'block' : 'none';
}

async function exportData(format) {
    const menu = document.getElementById('export-menu');
    if (menu) menu.style.display = 'none';

    const params = { format, ...state.filters };
    window.location.href = `${API_BASE}/export?${new URLSearchParams(params)}`;
}

// ============== 页面检测与初始化 ==============

function initPage() {
    // 检测页面类型并初始化
    if (document.getElementById('detail-content')) {
        // 详情页
        initDetailPage();
    } else if (document.getElementById('summary-cards')) {
        // 报告页
        initReportPage();
    } else {
        // 首页
        loadInitialData();

        // 绑定事件
        const btnDetect = document.getElementById('btn-detect');
        if (btnDetect) btnDetect.addEventListener('click', runDetection);

        const btnSave = document.getElementById('btn-save');
        if (btnSave) btnSave.addEventListener('click', saveDetection);

        const btnExport = document.getElementById('btn-export');
        if (btnExport) btnExport.addEventListener('click', toggleExportMenu);

        const btnApply = document.getElementById('btn-apply-filter');
        if (btnApply) btnApply.addEventListener('click', applyFilters);

        const btnReset = document.getElementById('btn-reset-filter');
        if (btnReset) btnReset.addEventListener('click', resetFilters);

        const btnPrev = document.getElementById('btn-prev');
        if (btnPrev) btnPrev.addEventListener('click', () => {
            if (state.currentPage > 1) {
                state.currentPage--;
                loadResults();
            }
        });

        const btnNext = document.getElementById('btn-next');
        if (btnNext) btnNext.addEventListener('click', () => {
            if (state.currentPage < state.totalPages) {
                state.currentPage++;
                loadResults();
            }
        });
    }

    // 导出菜单项（所有页面）
    document.querySelectorAll('[data-format]').forEach(item => {
        item.addEventListener('click', () => exportData(item.dataset.format));
    });

    // 点击外部关闭导出菜单
    document.addEventListener('click', (e) => {
        const menu = document.getElementById('export-menu');
        const btn = document.getElementById('btn-export');
        if (menu && btn && !menu.contains(e.target) && !btn.contains(e.target)) {
            menu.style.display = 'none';
        }
    });
}

// ============== 初始化 ==============

document.addEventListener('DOMContentLoaded', initPage);
