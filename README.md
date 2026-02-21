# FastMail - Secure End-to-End Encrypted Email Service

FastMail is a secure, privacy-focused email service with end-to-end encryption using RSA cryptography.

## 🚀 Quick Start

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Initialize local database
python init_db.py

# Run the development server
python app.py
```

Visit `http://localhost:5000` to access the application.

### Production Deployment (Vercel + Neon PostgreSQL)

**📖 Complete Guide:** See [VERCEL_DEPLOYMENT.md](./VERCEL_DEPLOYMENT.md) for step-by-step instructions.

**Quick Steps:**

1. **Setup Neon Database:**
   ```bash
   # Update .env with your Neon PostgreSQL connection string
   DATABASE_URL=postgresql://user:pass@host.neon.tech/db?sslmode=require
   
   # Initialize database
   python init_neon_db.py
   
   # Verify setup
   python check_db_connection.py
   ```

2. **Deploy to Vercel:**
   ```bash
   # Install Vercel CLI
   npm i -g vercel
   
   # Deploy
   vercel
   ```

3. **Configure Environment Variables** in Vercel dashboard:
   - `DATABASE_URL` → Your Neon connection string
   - `SECRET_KEY` → Generate with: `python -c "import secrets; print(secrets.token_hex(32))"`

## ✨ Features

- 🔐 **End-to-End Encryption**: All emails encrypted with RSA-2048
- 📧 **Full Email Functionality**: Send, receive, organize emails
- 📎 **Encrypted Attachments**: File attachments with encryption
- 🔗 **Link Attachments**: Share links within emails
- ⭐ **Email Organization**: Inbox, Sent, Important, Archive, Bin
- 🔍 **Search**: Find emails by subject or sender
- 👤 **User Management**: Secure registration and authentication
- 📱 **Responsive Design**: Works on all devices

## 🛠️ Technology Stack

- **Backend**: Flask (Python)
- **Database**: PostgreSQL (production) / SQLite (development)
- **Encryption**: RSA-2048 with OAEP padding
- **Deployment**: Vercel (serverless)
- **Authentication**: Session-based with secure password hashing

## 📋 Requirements

See `requirements.txt`:
- Flask 3.0.0
- Flask-SQLAlchemy 3.1.1
- Cryptography 41.0.7
- Werkzeug 3.0.0
- psycopg2-binary 2.9.11
- python-dotenv 1.0.0
- SQLAlchemy 2.0.23

## 🔐 Security Features

1. **End-to-End Encryption**: Messages encrypted client-side before storage
2. **RSA Key Generation**: Unique key pair for each user
3. **Secure Password Storage**: Werkzeug password hashing
4. **Session Security**: Secure session management
5. **HTTPS**: Automatic HTTPS on Vercel deployment

## 📝 Environment Variables

Required for production:

- `DATABASE_URL`: PostgreSQL connection string
- `SECRET_KEY`: Flask secret key for sessions
- `VERCEL`: Set to "1" on Vercel (automatic)

## 🗄️ Database Schema

- **Users**: Email, password, RSA keys, profile
- **Emails**: Encrypted messages, metadata, folders
- **Contacts**: User contact lists
- **Attachments**: Encrypted file attachments

## 📖 Documentation

- [Vercel Deployment Guide](./VERCEL_DEPLOYMENT.md) - Complete deployment instructions
- [Environment Setup](./.env.example) - Environment variables template
- [Deployment Notes](./DEPLOYMENT_NOTES.md) - Technical deployment details

## 🗄️ Neon PostgreSQL Setup

FastMail uses **Neon PostgreSQL** for production databases. Neon offers:
- ✅ Free tier with 0.5 GB storage
- ✅ Serverless PostgreSQL (perfect for Vercel)
- ✅ Automatic backups
- ✅ Branch databases for testing

**Setup Instructions:**

1. Create account at [neon.tech](https://neon.tech)
2. Create new project
3. Copy connection string
4. Update `.env` with `DATABASE_URL`
5. Run `python init_neon_db.py`

See [VERCEL_DEPLOYMENT.md](./VERCEL_DEPLOYMENT.md) for detailed instructions.

## 🚀 Deployment Status

✅ Ready for Vercel deployment with:
- Neon PostgreSQL database support
- Complete database initialization scripts
- Fixed read-only filesystem handling
- Serverless function optimization
- Production-ready configuration

## 📄 License

MIT License - Feel free to use and modify for your projects.

## 🤝 Contributing

This is a personal project, but suggestions and improvements are welcome!

## ⚠️ Important Notes

- **Database**: Use Neon PostgreSQL for production (not SQLite)
- **Security**: Generate and use a strong SECRET_KEY in production
- **First Deploy**: Run `init_neon_db.py` once to create database tables
- **Environment**: Add DATABASE_URL and SECRET_KEY to Vercel environment variables

## 🎯 Project Structure

```
fastmail/
├── app.py                      # Main application
├── requirements.txt            # Python dependencies
├── vercel.json                 # Vercel configuration
├── init_db.py                  # Local SQLite initialization
├── init_neon_db.py            # Neon PostgreSQL initialization
├── check_db_connection.py      # Database health check
├── update_db_schema.py         # Schema migration utility
├── runtime.txt                 # Python version
├── .env                        # Environment variables (gitignored)
├── .env.example                # Environment template
├── VERCEL_DEPLOYMENT.md        # Complete deployment guide
└── DEPLOYMENT_NOTES.md         # Technical notes
```

## 📞 Support

For issues or questions about deployment, check the [deployment guide](./vercel_deployment_guide.md) or review Vercel logs.

---

**Made with ❤️ for secure, private communication**
