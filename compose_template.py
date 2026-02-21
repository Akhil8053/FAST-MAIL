# This file contains the enhanced compose template with file upload support
# Import this into app.py to replace COMPOSE_TEMPLATE

ENHANCED_COMPOSE_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FastMail - Compose</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif; background: linear-gradient(135deg, #e0e7ff 0%, #e9d5ff 100%); min-height: 100vh; }
        .container { display: flex; min-height: 100vh; max-width: 1400px; margin: 0 auto; padding: 20px; gap: 20px; }
        .compose-area { flex: 1; background: white; border-radius: 15px; padding: 30px; box-shadow: 0 4px 20px rgba(0,0,0,0.08); }
        .compose-header { display: flex; align-items: center; gap: 15px; margin-bottom: 30px; padding-bottom: 20px; border-bottom: 1px solid #e0e0e0; }
        .compose-title { font-size: 24px; font-weight: 600; color: #333; }
        .input-field { width: 100%; padding: 15px; margin-bottom: 20px; border: none; border-bottom: 1px solid #e0e0e0; font-size: 15px; color: #333; background: transparent; }
        .input-field:focus { outline: none; border-bottom-color: #667eea; }
        .input-field::placeholder { color: #ccc; }
        #messageBody { min-height: 250px; border: 1px solid #e0e0e0; border-radius: 10px; padding: 15px; resize: vertical; font-family: inherit; }
        .attachment-section { margin-top: 20px; padding-top: 20px; border-top: 1px solid #e0e0e0; }
        .attachment-controls { display: flex; gap: 10px; margin-bottom: 15px; flex-wrap: wrap; }
        .attach-btn { padding: 10px 20px; background: #f5f5ff; color: #667eea; border: 1px solid #667eea; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 14px; display: flex; align-items: center; gap: 8px; transition: all 0.2s; }
        .attach-btn:hover { background: #667eea; color: white; }
        #fileInput { display: none; }
        .attachments-list { margin-top: 15px; display: flex; flex-wrap: wrap; gap: 10px; }
        .attachment-item { display: flex; align-items: center; gap: 10px; padding: 10px 15px; background: #f5f5ff; border-radius: 8px; border: 1px solid #e0e7ff; }
        .attachment-icon { font-size: 20px; }
        .attachment-info { flex: 1; }
        .attachment-name { font-size: 14px; color: #333; font-weight: 500; }
        .attachment-size { font-size: 12px; color: #999; }
        .remove-attachment { cursor: pointer; color: #ef4444; font-size: 20px; padding: 0 5px; font-weight: bold; }
        .remove-attachment:hover { color: #dc2626; }
        .drag-drop-area { border: 2px dashed #667eea; border-radius: 10px; padding: 30px; text-align: center; margin-top: 15px; background: #f5f5ff; cursor: pointer; transition: all 0.3s; }
        .drag-drop-area.dragover { background: #e0e7ff; border-color: #764ba2; }
        .drag-drop-area:hover { background: #e8ecff; }
        .send-actions { display: flex; gap: 15px; margin-top: 20px; }
        .send-btn { padding: 12px 40px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; border-radius: 10px; font-size: 16px; font-weight: 600; cursor: pointer; transition: transform 0.2s; display: flex; align-items: center; gap: 8px; }
        .send-btn:hover { transform: translateY(-2px); box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4); }
        .sidebar-right { width: 250px; background: white; border-radius: 15px; padding: 25px; box-shadow: 0 4px 20px rgba(0,0,0,0.08); }
        .folder-item { display: flex; align-items: center; gap: 12px; padding: 12px 15px; border-radius: 10px; cursor: pointer; transition: all 0.2s; margin-bottom: 8px; color: #666; }
        .folder-item:hover { background: #f5f5ff; }
        .back-btn { padding: 10px 20px; background: #f5f5ff; color: #667eea; border: none; border-radius: 8px; cursor: pointer; font-weight: 600; }
        .success-message, .error-message { padding: 15px; border-radius: 10px; margin-top: 20px; display: none; }
       .success-message { background: #10b981; color: white; }
        .error-message { background: #ef4444; color: white; }
        .modal { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 1000; align-items: center; justify-content: center; }
        .modal-content { background: white; padding: 30px; border-radius: 15px; width: 500px; max-width: 90%; }
        .modal-header { font-size: 20px; font-weight: 600; margin-bottom: 20px; color: #333; }
        .modal-input { width: 100%; padding: 12px; border: 1px solid #e0e0e0; border-radius: 8px; margin-bottom: 15px; font-size: 14px; }
        .modal-actions { display: flex; gap: 10px; justify-content: flex-end; }
        .modal-btn { padding: 10px 20px; border: none; border-radius: 8px; cursor: pointer; font-weight: 600; }
        .modal-btn-primary { background: #667eea; color: white; }
        .modal-btn-secondary { background: #e0e0e0; color: #666; }
    </style>
</head>
<body>
    <div class="container">
        <div class="compose-area">
            <div class="compose-header">
                <span style="font-size: 30px;">✉</span>
                <span class="compose-title">Compose Email</span>
            </div>
            
            <input type="email" class="input-field" id="toField" placeholder="To (Recipient Email)" autofocus>
            <input type="text" class="input-field" id="subjectField" placeholder="Subject">
            <textarea class="input-field" id="messageBody" placeholder="Write your message here..."></textarea>
            
            <div class="attachment-section">
                <div class="attachment-controls">
                    <button class="attach-btn" onclick="document.getElementById('fileInput').click()">
                        <span>📎</span> <span>Attach Files</span>
                    </button>
                    <button class="attach-btn" onclick="showLinkModal()">
                        <span>🔗</span> <span>Add Link</span>
                    </button>
                </div>
                
                <input type="file" id="fileInput" multiple accept="*/*">
                
                <div class="drag-drop-area" id="dropZone" onclick="document.getElementById('fileInput').click()">
                    <div style="font-size: 40px; margin-bottom: 10px;">📁</div>
                    <div style="color: #667eea; font-weight: 600; margin-bottom: 5px;">Drop files here or click to browse</div>
                    <div style="color: #999; font-size: 13px;">Support for images, documents, PDFs, and all file types</div>
                </div>
                
                <div class="attachments-list" id="attachmentsList"></div>
            </div>
            
            <div class="send-actions">
                <button class="send-btn" onclick="sendEmail()">
                    <span>📤</span> <span>Send Email</span>
                </button>
                <button class="back-btn" onclick="window.location.href='/inbox'">Cancel</button>
            </div>
            
            <div class="success-message" id="successMessage"></div>
            <div class="error-message" id="errorMessage"></div>
        </div>
        
        <div class="sidebar-right">
            <div style="font-weight: 600; margin-bottom: 20px; color: #333;">📧 Folders</div>
            <div class="folder-item" onclick="location.href='/inbox'"><span>📥</span><span>Inbox</span></div>
            <div class="folder-item" onclick="location.href='/inbox'"><span>⭐</span><span>Important</span></div>
            <div class="folder-item" onclick="location.href='/inbox'"><span>📤</span><span>Sent</span></div>
            <div class="folder-item" onclick="location.href='/inbox'"><span>📦</span><span>Archived</span></div>
            <div class="folder-item" onclick="location.href='/inbox'"><span>🗑</span><span>Bin</span></div>
            <button class="back-btn" style="width: 100%; margin-top: 30px;" onclick="location.href='/inbox'">← Back to Inbox</button>
        </div>
    </div>
    
    <div class="modal" id="linkModal">
        <div class="modal-content">
            <div class="modal-header">Add Link Attachment</div>
            <input type="text" class="modal-input" id="linkName" placeholder="Link Name (e.g., 'Project Documentation')">
            <input type="url" class="modal-input" id="linkUrl" placeholder="https://example.com">
            <div class="modal-actions">
                <button class="modal-btn modal-btn-secondary" onclick="closeLinkModal()">Cancel</button>
                <button class="modal-btn modal-btn-primary" onclick="addLink()">Add Link</button>
            </div>
        </div>
    </div>
    
    <script>
        let attachments = [];
        
        document.getElementById('fileInput').addEventListener('change', function(e) {
            handleFiles(e.target.files);
        });
        
        const dropZone = document.getElementById('dropZone');
        dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('dragover'); });
        dropZone.addEventListener('dragleave', () => { dropZone.classList.remove('dragover'); });
        dropZone.addEventListener('drop', (e) => { e.preventDefault(); dropZone.classList.remove('dragover'); handleFiles(e.dataTransfer.files); });
        
        function handleFiles(files) {
            for (let file of files) {
                const fileData = { type: 'file', name: file.name, size: formatFileSize(file.size), rawSize: file.size, icon: getFileIcon(file.name) };
                
                if (file.type.startsWith('image/')) {
                    const reader = new FileReader();
                    reader.onload = function(e) {
                        fileData.preview = e.target.result;
                        fileData.dataUrl = e.target.result;
                        attachments.push(fileData);
                        renderAttachments();
                    };
                    reader.readAsDataURL(file);
                } else {
                    attachments.push(fileData);
                }
            }
            renderAttachments();
            document.getElementById('fileInput').value = '';
        }
        
        function formatFileSize(bytes) {
            if (bytes === 0) return '0 Bytes';
            const k = 1024;
            const sizes = ['Bytes', 'KB', 'MB', 'GB'];
            const i = Math.floor(Math.log(bytes) / Math.log(k));
            return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
        }
        
        function getFileIcon(filename) {
            const ext = filename.split('.').pop().toLowerCase();
            const icons = { 'pdf': '📄', 'doc': '📝', 'docx': '📝', 'xls': '📊', 'xlsx': '📊', 'ppt': '📊', 'pptx': '📊', 'zip': '🗜', 'rar': '🗜', 'jpg': '🖼', 'jpeg': '🖼', 'png': '🖼', 'gif': '🖼', 'webp': '🖼', 'svg': '🖼', 'mp4': '🎬', 'avi': '🎬', 'mov': '🎬', 'mp3': '🎵', 'wav': '🎵', 'txt': '📃', 'md': '📃', 'csv': '📊' };
            return icons[ext] || '📎';
        }
        
        function showLinkModal() { document.getElementById('linkModal').style.display = 'flex'; }
        function closeLinkModal() { document.getElementById('linkModal').style.display = 'none'; document.getElementById('linkName').value = ''; document.getElementById('linkUrl').value = ''; }
        
        function addLink() {
            const name = document.getElementById('linkName').value || 'Link';
            const url = document.getElementById('linkUrl').value;
            if (!url) { alert('Please enter a URL'); return; }
            attachments.push({ type: 'link', name: name, url: url, icon: '🔗' });
            renderAttachments();
            closeLinkModal();
        }
        
        function removeAttachment(index) { attachments.splice(index, 1); renderAttachments(); }
        
        function renderAttachments() {
            const list = document.getElementById('attachmentsList');
            if (attachments.length === 0) { list.innerHTML = ''; return; }
            list.innerHTML = attachments.map((att, index) => `
                <div class="attachment-item">
                    <span class="attachment-icon">${att.icon}</span>
                    <div class="attachment-info">
                        <div class="attachment-name">${att.name}</div>
                        ${att.size ? `<div class="attachment-size">${att.size}</div>` : ''}
                        ${att.url ? `<div class="attachment-size" style="word-break: break-all;">${att.url.substring(0, 40)}${att.url.length > 40 ? '...' : ''}</div>` : ''}
                    </div>
                    <span class="remove-attachment" onclick="removeAttachment(${index})">×</span>
                </div>
            `).join('');
        }
        
        async function sendEmail() {
            const to = document.getElementById('toField').value.trim();
            const subject = document.getElementById('subjectField').value.trim();
            const body = document.getElementById('messageBody').value.trim();
            
            if (!to) { showError('Please enter recipient email address'); return; }
            if (!body) { showError('Please write a message'); return; }
           
            try {
                const response = await fetch('/api/send', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ to: to, subject: subject || '(No Subject)', body: body, attachments: attachments })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showSuccess('Email sent successfully! 🎉');
                    setTimeout(() => { window.location.href = '/inbox'; }, 1500);
                } else {
                    showError(data.message || 'Failed to send email');
                }
            } catch (error) {
                showError('An error occurred while sending the email');
                console.error(error);
            }
        }
        
        function showSuccess(message) { const el = document.getElementById('successMessage'); el.textContent = message; el.style.display = 'block'; document.getElementById('errorMessage').style.display = 'none'; }
        function showError(message) { const el = document.getElementById('errorMessage'); el.textContent = message; el.style.display = 'block'; document.getElementById('successMessage').style.display = 'none'; }
        
        document.getElementById('linkModal').addEventListener('click', function(e) { if (e.target === this) closeLinkModal(); });
    </script>
</body>
</html>
'''
