# 🚀 FastMail - Vercel Deployment Guide

Complete step-by-step guide to deploy FastMail with Neon PostgreSQL on Vercel.

---

## 📋 Prerequisites

- [x] Vercel account (free tier works)
- [x] Neon PostgreSQL database (free tier available at [neon.tech](https://neon.tech))
- [x] Git repository with your FastMail code
- [x] Python 3.9+ for local testing

---

## 🗄️ Step 1: Setup Neon PostgreSQL Database

### 1.1 Create Neon Database

1. Go to [neon.tech](https://neon.tech) and sign up/login
2. Click **"Create Project"**
3. Choose a project name (e.g., "fastmail-production")
4. Select region (choose closest to your users)
5. Click **"Create Project"**

### 1.2 Get Connection String

1. In your Neon dashboard, find **"Connection Details"**
2. Copy the **"Connection string"** - it looks like:
   ```
   postgresql://neondb_owner:npg_xxxxx@ep-xxxx.aws.neon.tech/neondb?sslmode=require
   ```
3. **Important:** Remove `&channel_binding=require` if present in the URL

### 1.3 Initialize Database Locally

1. **Update `.env` file** with your Neon connection string:
   ```bash
   DATABASE_URL=postgresql://neondb_owner:YOUR_PASSWORD@YOUR_HOST.neon.tech/neondb?sslmode=require
   SECRET_KEY=your-secret-key-here
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Test database connection:**
   ```bash
   python check_db_connection.py
   ```
   
   You should see warnings about missing tables - this is expected!

4. **Initialize database tables:**
   ```bash
   python init_neon_db.py
   ```
   
   This creates all required tables: `users`, `emails`, `contacts`, `attachments`

5. **Verify setup:**
   ```bash
   python check_db_connection.py
   ```
   
   Now you should see ✅ for all tables!

---

## 🔐 Step 2: Generate Secret Key

Generate a secure secret key for production:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Copy the output - you'll need this for Vercel environment variables.

---

## ☁️ Step 3: Deploy to Vercel

### 3.1 Install Vercel CLI (Optional)

```bash
npm install -g vercel
```

### 3.2 Deploy via Vercel Dashboard (Recommended)

1. Go to [vercel.com](https://vercel.com) and login
2. Click **"Add New Project"**
3. Import your Git repository
4. Configure project:
   - **Framework Preset:** Other
   - **Build Command:** (leave empty)
   - **Output Directory:** (leave empty)
   - **Install Command:** `pip install -r requirements.txt`

### 3.3 Add Environment Variables

In Vercel project settings → **Environment Variables**, add:

| Variable Name | Value | Environment |
|--------------|-------|-------------|
| `DATABASE_URL` | Your Neon connection string | Production, Preview, Development |
| `SECRET_KEY` | Your generated secret key | Production, Preview, Development |

**Example:**
```
DATABASE_URL=postgresql://neondb_owner:npg_bQLlk37ODNMd@ep-snowy-glade-aiwc6w9a-pooler.c-4.us-east-1.aws.neon.tech/neondb?sslmode=require
SECRET_KEY=8f3c7d9a2b5e1f4a6c8d0e2b4a6c8d0e2b4a6c8d0e2b4a6c8d0e2b4a6c8d0e
```

### 3.4 Deploy

1. Click **"Deploy"**
2. Wait for deployment to complete (usually 1-2 minutes)
3. Vercel will provide a deployment URL (e.g., `https://your-app.vercel.app`)

---

## ✅ Step 4: Test Your Deployment

### 4.1 Access Your Application

1. Visit your Vercel deployment URL
2. You should see the FastMail login page

### 4.2 Create Test Account

1. Click **"Create an account"**
2. Enter:
   - Username: `testuser`
   - Display Name: `Test User`
   - Password: `Test@123456!` (must meet password requirements)
3. Click **"Create Account"**

### 4.3 Test Email Functionality

1. **Login** with your test account
2. **Send yourself an email:**
   - Click Compose (✏️)
   - To: `testuser@fastmail.com`
   - Subject: `Test Email`
   - Body: `Hello, this is a test!`
   - Click Send
3. **Check inbox** - you should see the email
4. **Verify encryption** - check Neon database console to confirm data is encrypted

---

## 🔧 Troubleshooting

### Database Connection Errors

**Error:** `connection failed`
- ✅ Verify `DATABASE_URL` is correctly set in Vercel environment variables
- ✅ Ensure no `&channel_binding=require` in connection string
- ✅ Check Neon database is active in Neon dashboard

**Error:** `relation "users" does not exist`
- ✅ Run `python init_neon_db.py` locally to create tables
- ✅ Verify tables exist using `python check_db_connection.py`

### Vercel Deployment Errors

**Error:** `Build failed`
- ✅ Check `requirements.txt` includes all dependencies
- ✅ Verify `vercel.json` is properly configured
- ✅ Check Vercel build logs for specific errors

**Error:** `ModuleNotFoundError`
- ✅ Ensure all imports are in `requirements.txt`
- ✅ Redeploy after updating requirements

### Application Errors

**Error:** `500 Internal Server Error`
- ✅ Check Vercel function logs
- ✅ Verify environment variables are set
- ✅ Test database connection with `check_db_connection.py`

**Error:** `Session errors`
- ✅ Verify `SECRET_KEY` is set in Vercel
- ✅ Ensure `SECRET_KEY` is the same across all deployments

---

## 🔄 Step 5: Updating Your Deployment

### Update Code

1. Push changes to your Git repository
2. Vercel automatically redeploys on every push to main branch

### Update Environment Variables

1. Go to Vercel dashboard → Your project → Settings → Environment Variables
2. Edit or add variables
3. Redeploy for changes to take effect

### Database Migrations

If you need to update database schema:

1. **Run migration script locally:**
   ```bash
   python update_db_schema.py
   ```

2. **Or manually via Neon console:**
   - Login to Neon dashboard
   - Open SQL Editor
   - Run your migration SQL

---

## 📊 Monitoring

### Vercel Analytics

- View deployment logs in Vercel dashboard
- Monitor function execution times
- Track errors and warnings

### Neon Database

- Monitor database size in Neon dashboard
- View query performance
- Set up alerts for storage limits

---

## 🔒 Security Best Practices

1. **Never commit secrets:**
   - ✅ `.env` is in `.gitignore`
   - ✅ Use Vercel environment variables

2. **Rotate secrets regularly:**
   - ✅ Generate new `SECRET_KEY` periodically
   - ✅ Update in Vercel settings

3. **Use strong database passwords:**
   - ✅ Neon auto-generates secure passwords
   - ✅ Never share connection strings publicly

4. **Enable SSL:**
   - ✅ `sslmode=require` in DATABASE_URL
   - ✅ Vercel uses HTTPS by default

---

## 📝 Environment Variables Reference

### Required Variables

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | Neon PostgreSQL connection string | `postgresql://user:pass@host/db?sslmode=require` |
| `SECRET_KEY` | Flask session secret (32+ chars) | `abc123...xyz789` |

### Auto-Set by Vercel

| Variable | Description | Value |
|----------|-------------|-------|
| `VERCEL` | Indicates Vercel environment | `1` |
| `FLASK_APP` | Flask application entry point | `app.py` |

---

## 🎉 Success!

Your FastMail application is now deployed and running on Vercel with Neon PostgreSQL! 

### Next Steps

- **Add custom domain** in Vercel settings
- **Invite users** to create accounts
- **Monitor usage** in Vercel and Neon dashboards
- **Set up backups** via Neon (available in paid tier)

### Need Help?

- 📖 [Vercel Documentation](https://vercel.com/docs)
- 📖 [Neon Documentation](https://neon.tech/docs)
- 🐛 Check application logs in Vercel dashboard
- 💬 Review this guide for troubleshooting steps

---

**Happy Emailing! 📧**
