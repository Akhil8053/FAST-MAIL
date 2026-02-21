from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.backends import default_backend
from datetime import datetime, timedelta
from functools import wraps
import os
import base64
import json
import re

app = Flask(__name__)
# Configure instance path for Vercel (use /tmp for serverless read-only filesystem)
if os.environ.get('VERCEL'):
    app.instance_path = '/tmp'
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'fastmail-super-secret-key-change-in-production')
db_url = os.environ.get('DATABASE_URL', 'sqlite:///fastmail.db')
# Handle both postgres:// and postgresql:// schemes
if db_url.startswith('postgres://'):
    db_url = db_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)

db = SQLAlchemy(app)

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    public_key = db.Column(db.Text, nullable=False)
    private_key = db.Column(db.Text, nullable=False)
    display_name = db.Column(db.String(255))
    avatar_url = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    sent_emails = db.relationship('Email', foreign_keys='Email.sender_id', backref='sender', lazy='dynamic')

class Email(db.Model):
    __tablename__ = 'emails'
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    sender_email = db.Column(db.String(255), nullable=False)
    recipient_email = db.Column(db.String(255), nullable=False)
    subject = db.Column(db.String(500))
    encrypted_body = db.Column(db.Text, nullable=False)
    encrypted_body_sender = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, default=False)
    is_starred = db.Column(db.Boolean, default=False)
    folder = db.Column(db.String(50), default='inbox')
    thread_id = db.Column(db.Integer)
    parent_email_id = db.Column(db.Integer, db.ForeignKey('emails.id'))
    is_draft = db.Column(db.Boolean, default=False)
    sender_folder = db.Column(db.String(50), default='sent')

class Contact(db.Model):
    __tablename__ = 'contacts'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    contact_email = db.Column(db.String(255), nullable=False)
    contact_name = db.Column(db.String(255))
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

class Attachment(db.Model):
    __tablename__ = 'attachments'
    id = db.Column(db.Integer, primary_key=True)
    email_id = db.Column(db.Integer, db.ForeignKey('emails.id'), nullable=False)
    filename = db.Column(db.String(500), nullable=False)
    encrypted_data = db.Column(db.Text, nullable=False)  # Base64 encrypted file data
    file_size = db.Column(db.String(50))  # Human readable size like "2.5 MB"
    mime_type = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


def generate_rsa_keys():
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
        backend=default_backend()
    )
    public_key = private_key.public_key()
    
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    ).decode('utf-8')
    
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode('utf-8')
    
    return private_pem, public_pem

def encrypt_message(message, public_key_pem):
    public_key = serialization.load_pem_public_key(
        public_key_pem.encode('utf-8'),
        backend=default_backend()
    )
    
    message_bytes = message.encode('utf-8')
    max_chunk_size = 190
    encrypted_chunks = []
    
    for i in range(0, len(message_bytes), max_chunk_size):
        chunk = message_bytes[i:i + max_chunk_size]
        encrypted_chunk = public_key.encrypt(
            chunk,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        encrypted_chunks.append(base64.b64encode(encrypted_chunk).decode('utf-8'))
    
    return json.dumps(encrypted_chunks)

def decrypt_message(encrypted_message, private_key_pem):
    try:
        private_key = serialization.load_pem_private_key(
            private_key_pem.encode('utf-8'),
            password=None,
            backend=default_backend()
        )
        
        encrypted_chunks = json.loads(encrypted_message)
        decrypted_chunks = []
        
        for encrypted_chunk in encrypted_chunks:
            encrypted_bytes = base64.b64decode(encrypted_chunk)
            decrypted_chunk = private_key.decrypt(
                encrypted_bytes,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
            decrypted_chunks.append(decrypted_chunk)
        
        return b''.join(decrypted_chunks).decode('utf-8')
    except Exception as e:
        return f"[Decryption Error: {str(e)}]"

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('inbox'))
    return redirect(url_for('login'))

@app.route('/login')
def login():
    return render_template_string(LOGIN_TEMPLATE)

@app.route('/inbox')
@login_required
def inbox():
    return render_template_string(INBOX_TEMPLATE)

@app.route('/compose')
@login_required
def compose():
    return render_template_string(COMPOSE_TEMPLATE)

@app.route('/read/<int:email_id>')
@login_required
def read_email(email_id):
    return render_template_string(READ_EMAIL_TEMPLATE)

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    display_name = data.get('display_name', email.split('@')[0])
    
    if not email or not password:
        return jsonify({'success': False, 'message': 'Email and password required'}), 400
    
    # Password Strength Validation
    if len(password) < 8:
        return jsonify({'success': False, 'message': 'Password must be at least 8 characters long'}), 400
    if not re.search(r"[A-Z]", password):
        return jsonify({'success': False, 'message': 'Password must contain at least one uppercase letter'}), 400
    if not re.search(r"[a-z]", password):
        return jsonify({'success': False, 'message': 'Password must contain at least one lowercase letter'}), 400
    if not re.search(r"[0-9]", password):
        return jsonify({'success': False, 'message': 'Password must contain at least one number'}), 400
    if not re.search(r"[^A-Za-z0-9]", password):
        return jsonify({'success': False, 'message': 'Password must contain at least one special character'}), 400
    
    if User.query.filter_by(email=email).first():
        return jsonify({'success': False, 'message': 'Email already registered'}), 400
    
    private_key, public_key = generate_rsa_keys()
    password_hash = generate_password_hash(password)
    
    user = User(
        email=email,
        password_hash=password_hash,
        public_key=public_key,
        private_key=private_key,
        display_name=display_name
    )
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Registration successful', 'user_id': user.id})

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    
    user = User.query.filter_by(email=email).first()
    
    if user and check_password_hash(user.password_hash, password):
        session['user_id'] = user.id
        session['user_email'] = user.email
        session.permanent = True
        return jsonify({'success': True, 'message': 'Login successful'})
    
    return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True, 'message': 'Logged out'})

@app.route('/api/user/profile', methods=['GET'])
@login_required
def get_profile():
    user = db.session.get(User, session['user_id'])
    return jsonify({
        'email': user.email,
        'display_name': user.display_name,
        'avatar_url': user.avatar_url,
        'created_at': user.created_at.isoformat()
    })

@app.route('/api/user/regenerate-keys', methods=['POST'])
@login_required
def regenerate_keys():
    user = User.query.get(session['user_id'])
    private_key, public_key = generate_rsa_keys()
    user.private_key = private_key
    user.public_key = public_key
    db.session.commit()
    return jsonify({'success': True, 'message': 'Keys regenerated successfully'})

@app.route('/api/send', methods=['POST'])
@login_required
def send_email():
    data = request.get_json()
    recipient_email = data.get('to')
    subject = data.get('subject', '(No Subject)')
    body = data.get('body', '')
    attachments = data.get('attachments', [])
    
    if not recipient_email:
        return jsonify({'success': False, 'message': 'Please enter recipient email address'}), 400
    
    sender = db.session.get(User, session['user_id'])
    recipient = User.query.filter_by(email=recipient_email).first()
    
    if not recipient:
        return jsonify({
            'success': False, 
            'message': f'User "{recipient_email}" is not registered in FastMail. Both sender and recipient must have FastMail accounts.'
        }), 404
    
    # Prepare email body with attachments
    full_body = body
    if attachments:
        full_body += "\n\n--- Attachments ---\n"
        for att in attachments:
            if att.get('type') == 'link':
                full_body += f"🔗 {att.get('name', 'Link')}: {att.get('url')}\n"
            elif att.get('type') == 'file':
                full_body += f"📎 {att.get('name')} ({att.get('size', 'unknown size')})\n"
    
    encrypted_body_recipient = encrypt_message(full_body, recipient.public_key)
    encrypted_body_sender = encrypt_message(full_body, sender.public_key)
    
    email = Email(
        sender_id=sender.id,
        sender_email=sender.email,
        recipient_email=recipient_email,
        subject=subject,
        encrypted_body=encrypted_body_recipient,
        encrypted_body_sender=encrypted_body_sender,
        folder='inbox'
    )
    
    db.session.add(email)
    db.session.commit()
    
    # Store file attachments separately with encryption
    for att in attachments:
        if att.get('type') == 'file' and att.get('dataUrl'):
            # Encrypt the base64 file data for both sender and recipient
            encrypted_data_recipient = encrypt_message(att.get('dataUrl'), recipient.public_key)
            
            # Create attachment record
            attachment = Attachment(
                email_id=email.id,
                filename=att.get('name', 'unknown'),
                encrypted_data=encrypted_data_recipient,
                file_size=att.get('size', ''),
                mime_type=att.get('dataUrl', '').split(':')[1].split(';')[0] if ':' in att.get('dataUrl', '') else 'application/octet-stream'
            )
            db.session.add(attachment)
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Email sent successfully', 'email_id': email.id})


@app.route('/api/emails', methods=['GET'])
@login_required
def get_emails():
    folder = request.args.get('folder', 'inbox')
    user_email = session['user_email']
    
    if folder == 'sent':
        # Send folder shows emails sent by user, excluding those they moved to bin
        emails = Email.query.filter_by(sender_email=user_email, is_draft=False, sender_folder='sent').order_by(Email.timestamp.desc()).all()
    elif folder == 'important':
        # Important folder shows received emails that are starred, excluding bin
        emails = Email.query.filter_by(recipient_email=user_email, is_starred=True, is_draft=False, folder='inbox').order_by(Email.timestamp.desc()).all()
    elif folder == 'bin':
        # Show both received and sent emails that are in bin (independent states)
        emails = Email.query.filter(
            ((Email.recipient_email == user_email) & (Email.folder == 'bin')) | 
            ((Email.sender_email == user_email) & (Email.sender_folder == 'bin'))
        ).order_by(Email.timestamp.desc()).all()
    else:
        # Default (inbox, archived) shows received emails in that folder
        emails = Email.query.filter_by(recipient_email=user_email, folder=folder, is_draft=False).order_by(Email.timestamp.desc()).all()
    
    email_list = []
    for email in emails:
        email_list.append({
            'id': email.id,
            'sender_email': email.sender_email,
            'recipient_email': email.recipient_email,
            'subject': email.subject,
            'timestamp': email.timestamp.isoformat(),
            'is_read': email.is_read,
            'is_starred': email.is_starred,
            'folder': email.folder
        })
    
    return jsonify({'success': True, 'emails': email_list})

@app.route('/api/email/<int:email_id>', methods=['GET'])
@login_required
def get_email_detail(email_id):
    email = Email.query.get_or_404(email_id)
    user = User.query.get(session['user_id'])
    user_email = session['user_email']
    
    if email.recipient_email == user_email:
        decrypted_body = decrypt_message(email.encrypted_body, user.private_key)
        email.is_read = True
        db.session.commit()
    elif email.sender_email == user_email and email.encrypted_body_sender:
        decrypted_body = decrypt_message(email.encrypted_body_sender, user.private_key)
    else:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    # Get attachments for this email
    attachments = Attachment.query.filter_by(email_id=email.id).all()
    attachment_list = [{
        'id': att.id,
        'filename': att.filename,
        'file_size': att.file_size,
        'mime_type': att.mime_type
    } for att in attachments]
    
    return jsonify({
        'success': True,
        'email': {
            'id': email.id,
            'sender_email': email.sender_email,
            'recipient_email': email.recipient_email,
            'subject': email.subject,
            'body': decrypted_body,
            'timestamp': email.timestamp.isoformat(),
            'is_read': email.is_read,
            'is_starred': email.is_starred,
            'folder': email.folder,
            'attachments': attachment_list
        }
    })




@app.route('/api/email/<int:email_id>/attachment/<int:attachment_id>/download', methods=['GET'])
@login_required
def download_attachment(email_id, attachment_id):
    email = Email.query.get_or_404(email_id)
    user = User.query.get(session['user_id'])
    user_email = session['user_email']
    
    # Verify user has access to this email
    if email.recipient_email != user_email and email.sender_email != user_email:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    # Get the attachment
    attachment = Attachment.query.filter_by(id=attachment_id, email_id=email_id).first_or_404()
    
    # Decrypt the file data (returns a data URL like "data:image/png;base64,...")
    decrypted_data_url = decrypt_message(attachment.encrypted_data, user.private_key)
    
    # Check if decryption failed
    if decrypted_data_url.startswith('[Decryption Error'):
        return jsonify({'success': False, 'message': 'Failed to decrypt file'}), 500
    
    # Parse the data URL to extract the base64 data
    try:
        # Data URL format: data:[<mediatype>][;base64],<data>
        if ',' in decrypted_data_url:
            header, base64_data = decrypted_data_url.split(',', 1)
            # Decode base64 to get raw file bytes
            file_bytes = base64.b64decode(base64_data)
        else:
            return jsonify({'success': False, 'message': 'Invalid file data format'}), 500
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error processing file: {str(e)}'}), 500
    
    # Return the file data as a downloadable response
    from flask import make_response
    response = make_response(file_bytes)
    response.headers['Content-Type'] = attachment.mime_type or 'application/octet-stream'
    response.headers['Content-Disposition'] = f'attachment; filename="{attachment.filename}"'
    return response



@app.route('/api/email/<int:email_id>/star', methods=['POST'])

@login_required
def toggle_star(email_id):
    email = Email.query.get_or_404(email_id)
    email.is_starred = not email.is_starred
    db.session.commit()
    return jsonify({'success': True, 'is_starred': email.is_starred})

@app.route('/api/email/<int:email_id>/move', methods=['POST'])
@login_required
def move_email(email_id):
    data = request.get_json()
    folder = data.get('folder')
    email = Email.query.get_or_404(email_id)
    email.folder = folder
    db.session.commit()
    return jsonify({'success': True, 'message': f'Email moved to {folder}'})

@app.route('/api/email/<int:email_id>', methods=['DELETE'])
@login_required
def delete_email(email_id):
    email = Email.query.get_or_404(email_id)
    user_email = session['user_email']
    
    if email.sender_email == user_email:
        email.sender_folder = 'bin'
    if email.recipient_email == user_email:
        email.folder = 'bin'
        
    db.session.commit()
    return jsonify({'success': True, 'message': 'Email moved to bin'})

@app.route('/api/email/<int:email_id>/delete-permanently', methods=['DELETE'])
@login_required
def delete_email_permanently(email_id):
    email = Email.query.get_or_404(email_id)
    user_email = session['user_email']
    
    # Verify user has access to this email
    if email.recipient_email != user_email and email.sender_email != user_email:
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    # Allow permanent deletion from any folder (User request)
    # The 'if email.folder != bin' check is removed.
    
    # Delete all attachments associated with this email
    Attachment.query.filter_by(email_id=email_id).delete()
    
    # Delete the email itself
    db.session.delete(email)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Email permanently deleted'})

@app.route('/api/search', methods=['GET'])
@login_required
def search_emails():
    query = request.args.get('q', '')
    user_email = session['user_email']
    
    emails = Email.query.filter(
        (Email.recipient_email == user_email) | (Email.sender_email == user_email),
        (Email.subject.ilike(f'%{query}%')) | (Email.sender_email.ilike(f'%{query}%'))
    ).order_by(Email.timestamp.desc()).all()
    
    email_list = []
    for email in emails:
        email_list.append({
            'id': email.id,
            'sender_email': email.sender_email,
            'subject': email.subject,
            'timestamp': email.timestamp.isoformat(),
            'is_read': email.is_read,
            'is_starred': email.is_starred
        })
    
    return jsonify({'success': True, 'emails': email_list})

@app.route('/api/folders/counts', methods=['GET'])
@login_required
def get_folder_counts():
    user_email = session['user_email']
    
    counts = {
        'inbox': Email.query.filter_by(recipient_email=user_email, folder='inbox', is_draft=False).count(),
        'important': Email.query.filter_by(recipient_email=user_email, is_starred=True, is_draft=False, folder='inbox').count(),
        'sent': Email.query.filter_by(sender_email=user_email, is_draft=False, sender_folder='sent').count(),
        'archived': Email.query.filter_by(recipient_email=user_email, folder='archived', is_draft=False).count(),
        'bin': Email.query.filter(
            ((Email.recipient_email == user_email) & (Email.folder == 'bin')) | 
            ((Email.sender_email == user_email) & (Email.sender_folder == 'bin'))
        ).count(),
        'drafts': Email.query.filter_by(sender_email=user_email, is_draft=True).count()
    }
    
    return jsonify({'success': True, 'counts': counts})

LOGIN_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FastMail - Login</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            position: relative;
            overflow: hidden;
        }
        
        .mail-icon-bg {
            position: absolute;
            font-size: 150px;
            opacity: 0.1;
            color: white;
        }
        
        .mail-icon-1 { top: 10%; right: 10%; }
        .mail-icon-2 { bottom: 10%; left: 10%; }
        
        .login-container {
            background: white;
            padding: 50px 40px;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            width: 400px;
            text-align: center;
            position: relative;
            z-index: 1;
        }
        
        .mail-icon {
            font-size: 60px;
            margin-bottom: 20px;
        }
        
        h1 {
            color: #333;
            font-size: 28px;
            margin-bottom: 40px;
            font-weight: 600;
        }
        
        .input-group {
            margin-bottom: 25px;
            text-align: left;
        }
        
        label {
            display: block;
            color: #555;
            font-size: 14px;
            margin-bottom: 8px;
            font-weight: 500;
        }
        
        input {
            width: 100%;
            padding: 12px 15px;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            font-size: 15px;
            transition: all 0.3s;
            background: #fafafa;
        }
        
        input:focus {
            outline: none;
            border-color: #667eea;
            background: white;
        }
        
        .password-wrapper {
            position: relative;
        }
        
        .password-toggle {
            position: absolute;
            right: 15px;
            top: 50%;
            transform: translateY(-50%);
            cursor: pointer;
            color: #999;
            font-size: 18px;
        }
        
        .login-btn {
            width: 100%;
            padding: 14px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 8px;
            font-size: 16px;
            font-weight: 600;
            cursor: pointer;
            user-select: none;
            transition: transform 0.2s;
            margin-top: 10px;
        }
        
        .login-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
        }
        
        .create-account {
            margin-top: 20px;
            color: #667eea;
            text-decoration: none;
            font-size: 14px;
            display: inline-block;
            cursor: pointer;
            user-select: none;
        }
        
        .create-account:hover {
            text-decoration: underline;
        }
        
        .error-message {
            color: #e74c3c;
            font-size: 13px;
            margin-top: 10px;
            display: none;
        }
        
        .register-form {
            display: none;
        }
    </style>
</head>
<body>
    <div class="mail-icon-bg mail-icon-1">✉</div>
    <div class="mail-icon-bg mail-icon-2">✉</div>
    
    <div class="login-container">
        <div class="mail-icon">📧</div>
        <h1>Mail Service</h1>
        
        <div id="loginForm" class="login-form">
            <div class="input-group">
                <label>Username or Email</label>
                <input type="text" id="loginEmail" placeholder="buddy or buddy@fastmail.com">
            </div>
            
            <div class="input-group">
                <label>Password</label>
                <div class="password-wrapper">
                    <input type="password" id="loginPassword" placeholder="Password">
                    <span class="password-toggle" onclick="togglePassword('loginPassword')">👁</span>
                </div>
            </div>
            
            <button class="login-btn" onclick="login()">Log In</button>
            <div class="error-message" id="loginError"></div>
            <a class="create-account" onclick="showRegister()">Create an account</a>
        </div>
        
        <div id="registerForm" class="register-form">
            <div class="input-group">
                <label>Create your own address</label>
                <div style="position: relative;">
                    <input type="text" id="registerUsername" placeholder="buddy" style="padding-right: 135px;">
                    <span style="position: absolute; right: 15px; top: 50%; transform: translateY(-50%); color: #999; pointer-events: none;">@fastmail.com</span>
                </div>
                <div style="font-size: 12px; color: #999; margin-top: 5px;">Your email will be: <span id="previewEmail">username@fastmail.com</span></div>
            </div>
            
            <div class="input-group">
                <label>Display Name</label>
                <input type="text" id="displayName" placeholder="Your Name">
            </div>
            
            <div class="input-group">
                <label>Password</label>
                <div class="password-wrapper">
                    <input type="password" id="registerPassword" placeholder="Password">
                    <span class="password-toggle" onclick="togglePassword('registerPassword')">👁</span>
                </div>
                <div style="margin-top: 5px;">
                    <div style="height: 5px; background: #e0e0e0; border-radius: 3px; overflow: hidden;">
                        <div id="passwordStrengthBar" style="height: 100%; width: 0%; background: #e74c3c; transition: all 0.3s;"></div>
                    </div>
                    <div id="passwordStrengthText" style="font-size: 12px; margin-top: 3px; text-align: right;"></div>
                </div>
            </div>
            
            <button class="login-btn" onclick="register()">Create Account</button>
            <div class="error-message" id="registerError"></div>
            <a class="create-account" onclick="showLogin()">Already have an account? Log in</a>
        </div>
    </div>
    
    <script>
        function togglePassword(id) {
            const input = document.getElementById(id);
            input.type = input.type === 'password' ? 'text' : 'password';
        }
        
        function showRegister() {
            document.getElementById('loginForm').style.display = 'none';
            document.getElementById('registerForm').style.display = 'block';
        }
        
        function showLogin() {
            document.getElementById('registerForm').style.display = 'none';
            document.getElementById('loginForm').style.display = 'block';
        }
        
        async function login() {
            let email = document.getElementById('loginEmail').value.trim();
            const password = document.getElementById('loginPassword').value;
            
            // Auto-append @fastmail.com if user only entered username
            if (!email.includes('@')) {
                email = `${email}@fastmail.com`;
            }
            
            try {
                const response = await fetch('/api/login', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({email, password})
                });
                
                const data = await response.json();
                
                if (data.success) {
                    window.location.href = '/inbox';
                } else {
                    document.getElementById('loginError').textContent = data.message;
                    document.getElementById('loginError').style.display = 'block';
                }
            } catch (error) {
                document.getElementById('loginError').textContent = 'An error occurred';
                document.getElementById('loginError').style.display = 'block';
            }
        }
        
        document.getElementById('registerUsername').addEventListener('input', function(e) {
            const username = e.target.value;
            document.getElementById('previewEmail').textContent = username ? `${username}@fastmail.com` : 'username@fastmail.com';
        });
        
        async function register() {
            const username = document.getElementById('registerUsername').value.trim();
            if (!username) {
                document.getElementById('registerError').textContent = 'Please enter a username';
                document.getElementById('registerError').style.display = 'block';
                return;
            }
            const email = `${username}@fastmail.com`;
            const password = document.getElementById('registerPassword').value;
            const display_name = document.getElementById('displayName').value || username;
            
            try {
                const response = await fetch('/api/register', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({email, password, display_name})
                });
                
                const data = await response.json();
                
                if (data.success) {
                    alert('Account created successfully! Your encryption keys have been generated. You can now log in.');
                    showLogin();
                } else {
                    document.getElementById('registerError').textContent = data.message;
                    document.getElementById('registerError').style.display = 'block';
                }
            } catch (error) {
                document.getElementById('registerError').textContent = 'An error occurred';
                document.getElementById('registerError').style.display = 'block';
            }
        }

        // Password Strength Meter Logic
        document.getElementById('registerPassword').addEventListener('input', function(e) {
            const password = e.target.value;
            const strengthBar = document.getElementById('passwordStrengthBar');
            const strengthText = document.getElementById('passwordStrengthText');
            
            if (!strengthBar || !strengthText) return; 

            let strength = 0;
            if (password.length >= 8) strength++;
            if (password.length >= 12) strength++;
            if (/[A-Z]/.test(password)) strength++;
            if (/[0-9]/.test(password)) strength++;
            if (/[^A-Za-z0-9]/.test(password)) strength++;

            // 0-1: Weak, 2-3: Medium, 4-5: Strong
            let color = '#e74c3c'; // Red
            let text = 'Weak';
            let width = '33%';

            if (password.length === 0) {
                width = '0%';
                text = '';
            } else if (strength < 2) {
                color = '#e74c3c';
                text = 'Weak';
                width = '33%';
            } else if (strength < 4) {
                color = '#f1c40f'; // Yellow
                text = 'Medium';
                width = '66%';
            } else {
                color = '#2ecc71'; // Green
                text = 'Strong';
                width = '100%';
            }

            strengthBar.style.width = width;
            strengthBar.style.backgroundColor = color;
            strengthText.textContent = text;
            strengthText.style.color = color;
        });
        
        document.getElementById('loginEmail').addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                document.getElementById('loginPassword').focus();
            }
        });
        
        document.getElementById('loginPassword').addEventListener('keypress', function(e) {
            if (e.key === 'Enter') login();
        });
        
        document.getElementById('registerPassword').addEventListener('keypress', function(e) {
            if (e.key === 'Enter') register();
        });
    </script>
</body>
</html>
'''

INBOX_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FastMail - Inbox</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #e0e7ff 0%, #e9d5ff 100%);
            min-height: 100vh;
        }
        
        .container {
            display: flex;
            min-height: 100vh;
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
            gap: 20px;
        }
        
        .sidebar-left {
            width: 320px;
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.08);
        }
        
        .user-profile {
            display: flex;
            align-items: center;
            gap: 15px;
            margin-bottom: 25px;
        }
        
        .avatar {
            width: 50px;
            height: 50px;
            border-radius: 50%;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-size: 20px;
            font-weight: 600;
        }
        
        .search-box {
            position: relative;
            margin-bottom: 25px;
        }
        
        .search-box input {
            width: 100%;
            padding: 12px 15px 12px 40px;
            border: 1px solid #e0e0e0;
            border-radius: 10px;
            background: #f5f5ff;
            font-size: 14px;
        }
        
        .search-icon {
            position: absolute;
            left: 12px;
            top: 50%;
            transform: translateY(-50%);
            color: #999;
        }
        
        .inbox-header {
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 15px;
            font-size: 18px;
            color: #333;
        }
        
        .email-list {
            flex: 1;
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.08);
            overflow-y: auto;
        }
        
        .email-item {
            display: flex;
            align-items: center;
            gap: 15px;
            padding: 15px;
            border-radius: 10px;
            cursor: pointer;
            user-select: none;
            transition: all 0.2s;
            margin-bottom: 10px;
            border-left: 3px solid transparent;
        }
        
        .email-item:hover {
            background: #f5f5ff;
        }
        
        .email-item.unread {
            background: #f0f4ff;
            border-left-color: #667eea;
        }
        
        .email-avatar {
            width: 45px;
            height: 45px;
            border-radius: 50%;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: 600;
            flex-shrink: 0;
        }
        
        .email-content {
            flex: 1;
            min-width: 0;
        }
        
        .email-sender {
            font-weight: 600;
            color: #333;
            margin-bottom: 5px;
        }
        
        .email-subject {
            color: #666;
            font-size: 14px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        
        .email-time {
            color: #999;
            font-size: 12px;
            flex-shrink: 0;
        }
        
        .unread-dot {
            width: 10px;
            height: 10px;
            background: #667eea;
            border-radius: 50%;
            flex-shrink: 0;
        }
        
        .sidebar-right {
            width: 250px;
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.08);
        }
        
        .folder-item {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 12px 15px;
            border-radius: 10px;
            cursor: pointer;
            user-select: none;
            transition: all 0.2s;
            margin-bottom: 8px;
            color: #666;
        }
        
        .folder-item:hover {
            background: #f5f5ff;
        }
        
        .folder-item.active {
            background: #e0e7ff;
            color: #667eea;
            font-weight: 600;
        }
        
        .folder-icon {
            font-size: 18px;
        }
        
        .folder-count {
            margin-left: auto;
            background: #e0e7ff;
            color: #667eea;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 600;
        }
        
        .new-btn {
            position: fixed;
            bottom: 40px;
            right: 40px;
            width: 60px;
            height: 60px;
            border-radius: 50%;
            background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%);
            color: white;
            border: none;
            font-size: 24px;
            cursor: pointer;
            user-select: none;
            box-shadow: 0 8px 25px rgba(239, 68, 68, 0.4);
            transition: transform 0.2s;
        }
        
        .new-btn:hover {
            transform: scale(1.1);
        }
        
        .header-title {
            font-size: 32px;
            font-weight: 300;
            color: #333;
            margin-bottom: 20px;
        }
        
        .logout-btn {
            margin-top: 20px;
            padding: 10px;
            background: #f5f5ff;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            user-select: none;
            width: 100%;
            color: #667eea;
            font-weight: 600;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="sidebar-left">
            <div class="user-profile">
                <div class="avatar" id="userAvatar">U</div>
                <div>
                    <div style="font-weight: 600; color: #333;" id="userName">User</div>
                    <div style="font-size: 12px; color: #999;" id="userEmail"></div>
                </div>
            </div>
            
            <div class="search-box">
                <span class="search-icon">🔍</span>
                <input type="text" placeholder="Search mail" id="searchInput">
            </div>
            
            <div class="inbox-header">
                <span>📥</span>
                <span>Inbox</span>
                <span id="inboxCount" style="margin-left: auto; color: #999;">0</span>
            </div>
            
            <button class="logout-btn" onclick="logout()">Logout</button>
        </div>
        
        <div class="email-list">
            <h2 class="header-title">Inbox</h2>
            <div id="emailContainer">
                <div style="text-align: center; padding: 50px; color: #999;">
                    Loading emails...
                </div>
            </div>
        </div>
        
        <div class="sidebar-right">
            <div style="font-weight: 600; margin-bottom: 20px; color: #333;">📧 Mail Service</div>
            
            <div class="folder-item active" onclick="loadFolder('inbox')">
                <span class="folder-icon">📥</span>
                <span>Inbox</span>
                <span class="folder-count" id="count-inbox">0</span>
            </div>
            
            <div class="folder-item" onclick="loadFolder('important')">
                <span class="folder-icon">⭐</span>
                <span>Important</span>
                <span class="folder-count" id="count-important">0</span>
            </div>
            
            <div class="folder-item" onclick="loadFolder('sent')">
                <span class="folder-icon">📤</span>
                <span>Sent</span>
                <span class="folder-count" id="count-sent">0</span>
            </div>
            
            <div class="folder-item" onclick="loadFolder('archived')">
                <span class="folder-icon">📦</span>
                <span>Archived</span>
                <span class="folder-count" id="count-archived">0</span>
            </div>
            
            <div class="folder-item" onclick="loadFolder('bin')">
                <span class="folder-icon">🗑</span>
                <span>Bin</span>
                <span class="folder-count" id="count-bin">0</span>
            </div>
        </div>
    </div>
    
    <button class="new-btn" onclick="window.location.href='/compose'">+</button>
    
    <script>
        let currentFolder = 'inbox';
        
        async function loadProfile() {
            const response = await fetch('/api/user/profile');
            const data = await response.json();
            document.getElementById('userName').textContent = data.display_name;
            document.getElementById('userEmail').textContent = data.email;
            document.getElementById('userAvatar').textContent = data.display_name.charAt(0).toUpperCase();
        }
        
        async function loadEmails(folder = 'inbox') {
            currentFolder = folder;
            const response = await fetch(`/api/emails?folder=${folder}`);
            const data = await response.json();
            
            const container = document.getElementById('emailContainer');
            
            if (data.emails.length === 0) {
                container.innerHTML = '<div style="text-align: center; padding: 50px; color: #999;">No emails in this folder</div>';
                return;
            }
            
            container.innerHTML = data.emails.map(email => `
                <div class="email-item ${!email.is_read ? 'unread' : ''}" onclick="openEmail(${email.id})">
                    ${!email.is_read ? '<div class="unread-dot"></div>' : '<div style="width: 10px;"></div>'}
                    <div class="email-avatar">${email.sender_email.charAt(0).toUpperCase()}</div>
                    <div class="email-content">
                        <div class="email-sender">${email.sender_email.split('@')[0]}</div>
                        <div class="email-subject">${email.subject}</div>
                    </div>
                    <div class="email-time">${formatTime(email.timestamp)}</div>
                </div>
            `).join('');
        }
        
        async function loadFolderCounts() {
            const response = await fetch('/api/folders/counts');
            const data = await response.json();
            
            if (data.success) {
                Object.keys(data.counts).forEach(folder => {
                    const element = document.getElementById(`count-${folder}`);
                    if (element) {
                        element.textContent = data.counts[folder];
                    }
                });
                document.getElementById('inboxCount').textContent = data.counts.inbox;
            }
        }
        
        function loadFolder(folder) {
            document.querySelectorAll('.folder-item').forEach(item => item.classList.remove('active'));
            event.target.closest('.folder-item').classList.add('active');
            loadEmails(folder);
        }
        
        function openEmail(id) {
            window.location.href = `/read/${id}`;
        }
        
        function formatTime(timestamp) {
            const date = new Date(timestamp);
            const now = new Date();
            const diff = now - date;
            
            if (diff < 24 * 60 * 60 * 1000) {
                return date.toLocaleTimeString('en-US', {hour: '2-digit', minute: '2-digit'});
            }
            return date.toLocaleDateString('en-US', {month: 'short', day: 'numeric'});
        }
        
        async function logout() {
            await fetch('/api/logout', {method: 'POST'});
            window.location.href = '/login';
        }
        
        document.getElementById('searchInput').addEventListener('input', async (e) => {
            if (e.target.value.length > 2) {
                const response = await fetch(`/api/search?q=${e.target.value}`);
                const data = await response.json();
                
                const container = document.getElementById('emailContainer');
                container.innerHTML = data.emails.map(email => `
                    <div class="email-item ${!email.is_read ? 'unread' : ''}" onclick="openEmail(${email.id})">
                        ${!email.is_read ? '<div class="unread-dot"></div>' : '<div style="width: 10px;"></div>'}
                        <div class="email-avatar">${email.sender_email.charAt(0).toUpperCase()}</div>
                        <div class="email-content">
                            <div class="email-sender">${email.sender_email.split('@')[0]}</div>
                            <div class="email-subject">${email.subject}</div>
                        </div>
                        <div class="email-time">${formatTime(email.timestamp)}</div>
                    </div>
                `).join('');
            } else if (e.target.value.length === 0) {
                loadEmails(currentFolder);
            }
        });
        
        loadProfile();
        loadEmails();
        loadFolderCounts();
        setInterval(loadFolderCounts, 30000);
    </script>
</body>
</html>
'''

COMPOSE_TEMPLATE = '''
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
        .compose-header { display: flex; align-items: center; gap: 15px; margin-bottom: 30px; padding-bottom: 20px; border-bottom: 1px solid #e0e0e0; user-select: none; cursor: default; }
        .compose-title { font-size: 24px; font-weight: 600; color: #333; }
        .input-field { width: 100%; padding: 15px; margin-bottom: 20px; border: none; border-bottom: 1px solid #e0e0e0; font-size: 15px; color: #333; background: transparent; }
        .input-field:focus { outline: none; border-bottom-color: #667eea; }
        .input-field::placeholder { color: #ccc; }
        #messageBody { min-height: 250px; border: 1px solid #e0e0e0; border-radius: 10px; padding: 15px; resize: vertical; font-family: inherit; }
        .attachment-section { margin-top: 20px; padding-top: 20px; border-top: 1px solid #e0e0e0; }
        .attachment-controls { display: flex; gap: 10px; margin-bottom: 15px; flex-wrap: wrap; }
        .attach-btn { padding: 10px 20px; background: #f5f5ff; color: #667eea; border: 1px solid #667eea; border-radius: 8px; cursor: pointer; user-select: none; font-weight: 600; font-size: 14px; display: flex; align-items: center; gap: 8px; transition: all 0.2s; }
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
        .send-btn { padding: 12px 40px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; border-radius: 10px; font-size: 16px; font-weight: 600; cursor: pointer; user-select: none; transition: transform 0.2s; display: flex; align-items: center; gap: 8px; }
        .send-btn:hover { transform: translateY(-2px); box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4); }
        .sidebar-right { width: 250px; background: white; border-radius: 15px; padding: 25px; box-shadow: 0 4px 20px rgba(0,0,0,0.08); }
        .folder-item { display: flex; align-items: center; gap: 12px; padding: 12px 15px; border-radius: 10px; cursor: pointer; user-select: none; transition: all 0.2s; margin-bottom: 8px; color: #666; }
        .folder-item:hover { background: #f5f5ff; }
        .back-btn { padding: 10px 20px; background: #f5f5ff; color: #667eea; border: none; border-radius: 8px; cursor: pointer; user-select: none; font-weight: 600; }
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
            
            
            <div style="margin-bottom: 20px;">
                <input type="text" class="input-field" id="toField" placeholder="To: username or email (e.g., buddy or buddy@fastmail.com)" autofocus style="margin-bottom: 5px;">
                <div style="font-size: 12px; color: #999; padding-left: 15px;">💡 Tip: You can enter just the username (e.g., "buddy") or full email</div>
            </div>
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
                
                // Read ALL files as data URLs (not just images) so they can be stored in the database
                const reader = new FileReader();
                reader.onload = function(e) {
                    if (file.type.startsWith('image/')) {
                        fileData.preview = e.target.result;
                    }
                    fileData.dataUrl = e.target.result;
                    attachments.push(fileData);
                    renderAttachments();
                };
                reader.readAsDataURL(file);
            }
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
            let to = document.getElementById('toField').value.trim();
            const subject = document.getElementById('subjectField').value.trim();
            const body = document.getElementById('messageBody').value.trim();
            
            if (!to) { showError('Please enter recipient username or email address'); return; }
            
            // Auto-append @fastmail.com if user only entered username
            if (!to.includes('@')) {
                to = `${to}@fastmail.com`;
                document.getElementById('toField').value = to; // Update the field to show full email
            }
            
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
        
        // Check if this is a reply (data from sessionStorage)
        window.addEventListener('DOMContentLoaded', function() {
            const replyTo = sessionStorage.getItem('replyTo');
            const replySubject = sessionStorage.getItem('replySubject');
            
            if (replyTo) {
                document.getElementById('toField').value = replyTo;
                sessionStorage.removeItem('replyTo');
            }
            
            if (replySubject) {
                document.getElementById('subjectField').value = replySubject;
                sessionStorage.removeItem('replySubject');
            }
        });
    </script>
</body>
</html>
'''

READ_EMAIL_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FastMail - Read Email</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: linear-gradient(135deg, #e0e7ff 0%, #e9d5ff 100%);
            min-height: 100vh;
        }
        
        .container {
            display: flex;
            min-height: 100vh;
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
            gap: 20px;
        }
        
        .email-content {
            flex: 1;
            background: white;
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.08);
        }
        
        .header {
            font-size: 32px;
            font-weight: 300;
            color: #333;
            margin-bottom: 30px;
        }
        
        .email-card {
            background: #fafafa;
            border-radius: 15px;
            padding: 25px;
            margin-bottom: 20px;
        }
        
        .email-header {
            display: flex;
            align-items: center;
            gap: 15px;
            margin-bottom: 20px;
            padding-bottom: 15px;
            border-bottom: 1px solid #e0e0e0;
        }
        
        .sender-avatar {
            width: 50px;
            height: 50px;
            border-radius: 50%;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: 600;
            font-size: 20px;
        }
        
        .sender-info {
            flex: 1;
        }
        
        .sender-name {
            font-weight: 600;
            color: #333;
            margin-bottom: 5px;
        }
        
        .sender-email {
            color: #666;
            font-size: 14px;
        }
        
        .email-date {
            color: #999;
            font-size: 14px;
        }
        
        .email-subject {
            font-size: 24px;
            font-weight: 600;
            color: #333;
            margin-bottom: 20px;
        }
        
        .email-body {
            color: #555;
            line-height: 1.8;
            font-size: 15px;
            white-space: pre-wrap;
        }
        
        .actions {
            display: flex;
            gap: 15px;
            margin-top: 25px;
        }
        
        .action-btn {
            padding: 10px 25px;
            border: none;
            border-radius: 10px;
            cursor: pointer;
            user-select: none;
            font-weight: 600;
            transition: transform 0.2s;
        }
        
        .reply-btn {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
        }
        
        .star-btn {
            background: #fef3c7;
            color: #f59e0b;
        }
        
        .archive-btn {
            background: #e0e0e0;
            color: #666;
        }
        
        .action-btn:hover {
            transform: translateY(-2px);
        }
        
        .sidebar-right {
            width: 250px;
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.08);
        }
        
        .folder-item {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 12px 15px;
            border-radius: 10px;
            cursor: pointer;
            user-select: none;
            transition: all 0.2s;
            margin-bottom: 8px;
            color: #666;
        }
        
        .folder-item:hover {
            background: #f5f5ff;
        }
        
        .folder-item.active {
            background: #e0e7ff;
            color: #667eea;
            font-weight: 600;
        }
        
        .back-btn {
            padding: 10px 20px;
            background: #f5f5ff;
            color: #667eea;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            user-select: none;
            font-weight: 600;
            margin-bottom: 20px;
        }
        
        .attachments-section {
            margin-top: 25px;
            padding-top: 20px;
            border-top: 1px solid #e0e0e0;
        }
        
        .attachments-header {
            font-weight: 600;
            color: #333;
            margin-bottom: 15px;
            font-size: 14px;
        }
        
        .attachment-item {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 12px 15px;
            background: #f5f5ff;
            border-radius: 8px;
            margin-bottom: 10px;
            border: 1px solid #e0e7ff;
            transition: all 0.2s;
        }
        
        .attachment-item:hover {
            background: #e8ecff;
            cursor: pointer;
        }
        
        .attachment-icon {
            font-size: 24px;
        }
        
        .attachment-info {
            flex: 1;
        }
        
        .attachment-name {
            font-weight: 500;
            color: #333;
            font-size: 14px;
        }
        
        .attachment-meta {
            color: #999;
            font-size: 12px;
            margin-top: 2px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="email-content">
            <button class="back-btn" onclick="window.location.href='/inbox'">← Back to Inbox</button>
            <h1 class="header">Read Email</h1>
            
            <div class="email-card" id="emailCard">
                <div style="text-align: center; padding: 50px; color: #999;">
                    Loading email...
                </div>
            </div>
        </div>
        
        <div class="sidebar-right">
            <div style="font-weight: 600; margin-bottom: 20px; color: #333;">📧 Mail Service</div>
            
            <div class="folder-item" onclick="window.location.href='/inbox'">
                <span>📥</span>
                <span>Inbox</span>
            </div>
            
            <div class="folder-item" onclick="window.location.href='/inbox'">
                <span>⭐</span>
                <span>Important</span>
            </div>
            
            <div class="folder-item" onclick="window.location.href='/inbox'">
                <span>📤</span>
                <span>Sent</span>
            </div>
            
            <div class="folder-item" onclick="window.location.href='/inbox'">
                <span>📦</span>
                <span>Archived</span>
            </div>
            
            <div class="folder-item" onclick="window.location.href='/inbox'">
                <span>🗑</span>
                <span>Bin</span>
            </div>
        </div>
    </div>
    
    <script>
        console.log('=== EMAIL DETAIL PAGE SCRIPT LOADED ===');
        console.log('Script version: 2.0 - with error handling');
        
        const emailId = window.location.pathname.split('/').pop();
        console.log('Email ID from URL:', emailId);
        
        // Helper function to escape HTML special characters
        function escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
        
        async function loadEmail() {
            try {
                // Show that JavaScript is executing
                document.getElementById('emailCard').innerHTML = '<div style="padding: 30px; color: #3b82f6;">JavaScript is running... Fetching email ' + emailId + '</div>';
                
                console.log('Fetching email:', emailId);
                const response = await fetch(`/api/email/${emailId}`);
                console.log('Response status:', response.status);
                
                const data = await response.json();
                console.log('Response data:', data);
                
                if (!data.success) {
                    console.error('Failed to load email:', data.message);
                    document.getElementById('emailCard').innerHTML = '<div style="padding: 30px; color: #ef4444;">Failed to load email: ' + (data.message || 'Unknown error') + '</div>';
                    return;
                }
                
                const email = data.email;
                const date = new Date(email.timestamp);
                
                
                // Parse attachments from email body (for display text)
                let bodyContent = email.body || '';
                let attachmentsHTML = '';
                const attachmentMarker = '--- Attachments ---';
                let linkAttachments = [];
                
                // Parse link attachments from body
                if (bodyContent && typeof bodyContent === 'string' && bodyContent.includes(attachmentMarker)) {
                    const parts = bodyContent.split(attachmentMarker);
                    bodyContent = parts[0].trim();
                    
                    // Extract links from attachment section
                    const attachmentText = parts[1] || '';
                    const linkRegex = /🔗\\s*([^:]+):\\s*(.+)/gm;
                    let match;
                    while ((match = linkRegex.exec(attachmentText)) !== null) {
                        linkAttachments.push({
                            type: 'link',
                            name: match[1].trim(),
                            url: match[2].trim()
                        });
                    }
                }
                
                // Build attachments HTML from API response data (files) and parsed links
                const fileAttachments = email.attachments || [];
                const hasAttachments = fileAttachments.length > 0 || linkAttachments.length > 0;
                
                if (hasAttachments) {
                    attachmentsHTML = '<div class="attachments-section"><div class="attachments-header">📎 Attachments</div>';
                    
                    // Add file attachments with download functionality
                    fileAttachments.forEach(att => {
                        attachmentsHTML += 
                            '<div class="attachment-item" style="cursor: pointer;" onclick="downloadAttachment(' + emailId + ', ' + att.id + ')">' +
                                '<div class="attachment-icon">📎</div>' +
                                '<div class="attachment-info">' +
                                    '<div class="attachment-name">' + escapeHtml(att.filename) + '</div>' +
                                    '<div class="attachment-meta">' + escapeHtml(att.file_size) + ' • Click to download</div>' +
                                '</div>' +
                                '<div style="margin-left: auto; font-size: 20px; color: #667eea;">⬇</div>' +
                            '</div>';
                    });
                    
                    // Add link attachments
                    linkAttachments.forEach(att => {
                        attachmentsHTML += 
                            '<div class="attachment-item" style="cursor: pointer;" data-url="' + escapeHtml(att.url) + '">' +
                                '<div class="attachment-icon">🔗</div>' +
                                '<div class="attachment-info">' +
                                    '<div class="attachment-name">' + escapeHtml(att.name) + '</div>' +
                                    '<div class="attachment-meta" style="word-break: break-all;">' + escapeHtml(att.url.substring(0, 50)) + (att.url.length > 50 ? '...' : '') + '</div>' +
                                '</div>' +
                                '<div style="margin-left: auto; font-size: 20px; color: #667eea;">↗</div>' +
                            '</div>';
                    });
                    
                    attachmentsHTML += '</div>';
                }


                
                console.log('Rendering email...');
                document.getElementById('emailCard').innerHTML = 
                    '<div class="email-header">' +
                        '<div class="sender-avatar">' + escapeHtml(email.sender_email.charAt(0).toUpperCase()) + '</div>' +
                        '<div class="sender-info">' +
                            '<div class="sender-name">' + escapeHtml(email.sender_email.split('@')[0]) + '</div>' +
                            '<div class="sender-email">' + escapeHtml(email.sender_email) + '</div>' +
                        '</div>' +
                        '<div class="email-date">' + date.toLocaleString('en-US', {
                            month: 'short',
                            day: 'numeric',
                            year: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit'
                        }) + '</div>' +
                    '</div>' +
                    '<div class="email-subject">' + escapeHtml(email.subject) + '</div>' +
                    '<div class="email-body">' + escapeHtml(bodyContent) + '</div>' +
                    attachmentsHTML +
                    '<div class="actions">' +
                        '<button class="action-btn reply-btn" onclick="reply()">↩ Reply</button>' +
                        '<button class="action-btn star-btn" onclick="toggleStar(' + email.id + ', ' + email.is_starred + ')">' +
                            (email.is_starred ? '⭐ Starred' : '☆ Star') +
                        '</button>' +
                        '<button class="action-btn archive-btn" onclick="archive(' + email.id + ')">📦 Archive</button>' +
                        (email.folder === 'bin' 
                            ? '<button class="action-btn archive-btn" onclick="restoreEmail(' + email.id + ')">↩ Restore</button>' +
                              '<button class="action-btn archive-btn" style="background: #ef4444; color: white;" onclick="deletePermanently(' + email.id + ')">🗑 Delete Permanently</button>'
                            : '<button class="action-btn archive-btn" onclick="deleteEmail(' + email.id + ')">🗑 Move to Bin</button>' +
                              '<button class="action-btn archive-btn" style="background: #ef4444; color: white;" onclick="deletePermanently(' + email.id + ')">🗑 Delete Permanently</button>'
                        ) +
                    '</div>';
                
                console.log('Email rendered successfully');
                
                // Add click handlers for link attachments
                document.querySelectorAll('.attachment-item[data-url]').forEach(item => {
                    item.addEventListener('click', function() {
                        window.open(this.getAttribute('data-url'), '_blank');
                    });
                });
            } catch (error) {
                console.error('Error loading email:', error);
                document.getElementById('emailCard').innerHTML = '<div style="padding: 30px; color: #ef4444;">Error loading email: ' + error.message + '<br><br>Check browser console for details.</div>';
            }
        }
        
        async function reply() {
            // Get current email data to pre-fill reply
            try {
                const response = await fetch(`/api/email/${emailId}`);
                const data = await response.json();
                if (data.success) {
                    const email = data.email;
                    // Store reply data in session storage for compose page to use
                    sessionStorage.setItem('replyTo', email.sender_email);
                    sessionStorage.setItem('replySubject', 'Re: ' + email.subject);
                }
            } catch (error) {
                console.error('Error preparing reply:', error);
            }
            window.location.href = '/compose';
        }
        
        async function toggleStar(id, isStarred) {
            await fetch(`/api/email/${id}/star`, {method: 'POST'});
            loadEmail();
        }
        
        async function archive(id) {
            await fetch(`/api/email/${id}/move`, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({folder: 'archived'})
            });
            window.location.href = '/inbox';
        }
        
        async function deleteEmail(id) {
            if (confirm('Move this email to bin?')) {
                await fetch(`/api/email/${id}`, {method: 'DELETE'});
                window.location.href = '/inbox';
            }
        }
        
        async function restoreEmail(id) {
            if (confirm('Restore this email to inbox?')) {
                await fetch(`/api/email/${id}/move`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({folder: 'inbox'})
                });
                window.location.href = '/inbox';
            }
        }
        
        async function deletePermanently(id) {
            if (confirm('Are you sure you want to permanently delete this email? This action cannot be undone!')) {
                try {
                    const response = await fetch(`/api/email/${id}/delete-permanently`, {method: 'DELETE'});
                    const data = await response.json();
                    if (data.success) {
                        alert('Email permanently deleted');
                        window.location.href = '/inbox';
                    } else {
                        alert('Error: ' + data.message);
                    }
                } catch (error) {
                    console.error('Error deleting email:', error);
                    alert('Failed to delete email');
                }
            }
        }
        
        function downloadAttachment(emailId, attachmentId) {
            // Open download URL in new window to trigger download
            window.open(`/api/email/${emailId}/attachment/${attachmentId}/download`, '_blank');
        }
        
        loadEmail();
    </script>
</body>
</html>
'''

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
