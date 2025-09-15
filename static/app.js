class DatabaseChatApp {
    constructor() {
        this.chatMessages = document.getElementById('chatMessages');
        this.messageInput = document.getElementById('messageInput');
        this.sendButton = document.getElementById('sendButton');
        this.clearChatButton = document.getElementById('clearChat');
        this.loadingModal = new bootstrap.Modal(document.getElementById('loadingModal'));

        this.apiBaseUrl = window.location.protocol === 'file:' ? 'http://localhost:5000' : '';

        this.initializeEventListeners();
    }

    initializeEventListeners() {
        // Send message on button click
        this.sendButton.addEventListener('click', () => this.sendMessage());

        // Send message on Enter key
        this.messageInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        // Clear chat history
        this.clearChatButton.addEventListener('click', () => this.clearChat());
    }

    async sendMessage() {
        const message = this.messageInput.value.trim();
        if (!message) return;

        this.setInputEnabled(false);
        this.addMessage(message, 'user');
        this.messageInput.value = '';
        this.loadingModal.show();

        try {
            const response = await fetch(`${this.apiBaseUrl}/api/chat`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message })
            });

            const data = await response.json();
            if (response.ok) {
                this.addQueryResponse(data);
            } else {
                this.addErrorMessage(data);
            }
        } catch (error) {
            console.error('Chat request failed:', error);
            this.addErrorMessage({
                error: 'Failed to communicate with server. Please check your connection.',
                type: 'network_error'
            });
        } finally {
            this.loadingModal.hide();
            this.setInputEnabled(true);
            this.messageInput.focus();
        }
    }

    addMessage(text, sender) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${sender}-message fade-in`;

        const avatar = sender === 'user' ? 'fas fa-user' : 'fas fa-robot';

        messageDiv.innerHTML = `
            <div class="message-avatar"><i class="${avatar}"></i></div>
            <div class="message-content"><div class="message-text">${this.escapeHtml(text)}</div></div>
        `;

        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    addQueryResponse(data) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant-message fade-in';

        let contentHtml = `
            <div class="message-avatar"><i class="fas fa-robot"></i></div>
            <div class="message-content"><div class="message-text">
        `;
        if (data.answer) {
            // contentHtml += `
            //     <div class="ai-answer mb-2">
            //         <i class="fas fa-comment-dots me-2"></i> ${this.escapeHtml(data.answer)}
            //     </div>
            // `;
                contentHtml += `
        <div class="ai-answer mb-2">
            <i class="fas fa-comment-dots me-2"></i>
            <div class="markdown-body">${marked.parse(data.answer)}</div>
        </div>
    `;
        }


        if (data.sql_query) {
            // contentHtml += `
            //     <div class="query-container">
            //         <div class="query-header"><i class="fas fa-code me-2"></i>Generated SQL Query</div>
            //         <div class="query-content">${this.escapeHtml(data.sql_query)}</div>
            // `;

            if (data.chart_metadata) {
                contentHtml += this.createChartFromMetadata(data.chart_metadata);
            }

            contentHtml += `
                <button class="btn btn-sm btn-outline-primary mt-2" onclick="downloadCSV('${btoa(data.sql_query)}')">
                    <i class="fas fa-file-csv me-1"></i> Download CSV
                </button>
            </div>`;
        }

        if (data.results && data.results.length > 0) {
            contentHtml += this.formatResults(data);
        } else {
            contentHtml += '<div class="alert alert-info mt-3 mb-0">No results found for your question.</div>';
        }

        contentHtml += `</div></div>`;
        messageDiv.innerHTML = contentHtml;
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    formatResults(data) {
        const { results, columns } = data;

        let html = `
            <div class="results-container">
                <div class="results-header">
                    <span><i class="fas fa-table me-2"></i>Query Results</span>
                </div>
        `;

        // if (this.shouldShowChart(results, columns)) {
        //     html += this.createChart(results, columns);
        // }
        html += this.createTable(results, columns);
        html += '</div>';

        return html;
    }

    shouldShowChart(results, columns) {
        if (columns.length === 2 && results.length > 1 && results.length <= 20) {
            const firstRow = results[0];
            const values = Object.values(firstRow);
            return typeof values[1] === 'number' || !isNaN(parseFloat(values[1]));
        }
        return false;
    }

    createChartFromMetadata(metadata) {
        const chartId = `chart_${Date.now()}`;
        setTimeout(() => {
            const ctx = document.getElementById(chartId);
            if (ctx) {
                new Chart(ctx, {
                    type: metadata.type || 'bar',
                    data: {
                        labels: metadata.x,
                        datasets: [{
                            label: metadata.y_label,
                            data: metadata.y,
                            backgroundColor: 'rgba(54, 162, 235, 0.5)',
                            borderColor: 'rgba(54, 162, 235, 1)',
                            borderWidth: 1
                        }]
                    },
                    options: { responsive: true, maintainAspectRatio: false }
                });
            }
        }, 100);
        return `<div class="chart-container"><canvas id="${chartId}" width="400" height="200"></canvas></div>`;
    }

    createChart(results, columns) {
        const chartId = `chart_${Date.now()}`;
        const labels = results.map(row => row[columns[0]]);
        const values = results.map(row => parseFloat(row[columns[1]]) || 0);

        setTimeout(() => {
            const ctx = document.getElementById(chartId);
            if (ctx) {
                new Chart(ctx, {
                    type: 'bar',
                    data: {
                        labels,
                        datasets: [{
                            label: columns[1],
                            data: values,
                            backgroundColor: 'rgba(54, 162, 235, 0.5)',
                            borderColor: 'rgba(54, 162, 235, 1)',
                            borderWidth: 1
                        }]
                    },
                    options: { responsive: true, maintainAspectRatio: false }
                });
            }
        }, 100);

        return `<div class="chart-container"><canvas id="${chartId}" width="400" height="200"></canvas></div>`;
    }

    createTable(results, columns) {
        let tableHtml = `
            <div class="table-container">
                <table class="table table-striped table-hover"><thead><tr>
        `;
        columns.forEach(column => tableHtml += `<th>${this.escapeHtml(column)}</th>`);
        tableHtml += `</tr></thead><tbody>`;

        const displayResults = results.slice(0, 100);
        displayResults.forEach(row => {
            tableHtml += '<tr>';
            columns.forEach(column => {
                const value = row[column];
                const displayValue = value === null ? '<em class="text-muted">NULL</em>' : this.escapeHtml(String(value));
                tableHtml += `<td>${displayValue}</td>`;
            });
            tableHtml += '</tr>';
        });

        tableHtml += `</tbody></table></div>`;
        if (results.length > 100) {
            tableHtml += `<div class="alert alert-info mt-2 mb-0">Showing first 100 rows of ${results.length} total results.</div>`;
        }
        return tableHtml;
    }

    addErrorMessage(data) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'message assistant-message fade-in';
        messageDiv.innerHTML = `
            <div class="message-avatar"><i class="fas fa-robot"></i></div>
            <div class="message-content"><div class="message-text">
                <div class="error-message">
                    <i class="fas fa-exclamation-triangle me-2"></i>${this.escapeHtml(data.error)}
                </div>
            </div></div>
        `;
        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
    }

    clearChat() {
        this.chatMessages.innerHTML = '';
    }

    setInputEnabled(enabled) {
        this.messageInput.disabled = !enabled;
        this.sendButton.disabled = !enabled;
        this.sendButton.innerHTML = enabled
            ? '<i class="fas fa-paper-plane"></i>'
            : '<i class="fas fa-spinner fa-spin"></i>';
    }

    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// CSV Download Helper (outside the class)
async function downloadCSV(encodedQuery) {
    const sql_query = atob(encodedQuery);
    const response = await fetch('/api/export-csv', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sql_query })
    });

    if (response.ok) {
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'results.csv';
        a.click();
        window.URL.revokeObjectURL(url);
    } else {
        alert('Failed to download CSV');
    }
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    new DatabaseChatApp();
});
