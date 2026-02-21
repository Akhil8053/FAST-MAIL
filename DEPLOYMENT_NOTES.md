# FastMail - Vercel Deployment Files

## Files Added/Modified for Vercel

1. **vercel.json** - Vercel configuration
2. **init_db_production.py** - Production database setup
3. **README.md** - Project documentation
4. **app.py** - Fixed for Vercel compatibility

## Critical Changes Made

### app.py
```python
# Added instance path configuration for Vercel
if os.environ.get('VERCEL'):
    app.instance_path = '/tmp'
```

### Fixed JavaScript Regex Warning
Line 1929: Fixed escape sequence in regex pattern

## Deployment Checklist

Before deploying:
- [ ] Set up PostgreSQL database (Vercel Postgres, Neon, or Supabase)
- [ ] Run `init_db_production.py` with DATABASE_URL set
- [ ] Add environment variables to Vercel:
  - DATABASE_URL
  - SECRET_KEY (generate with: `python -c "import secrets; print(secrets.token_hex(32))"`)

Deploy:
```bash
vercel
```

Or push to GitHub and connect to Vercel.

## Environment Variables

Add these in Vercel Project Settings → Environment Variables:

| Variable | Example | Required |
|----------|---------|----------|
| DATABASE_URL | postgresql://user:pass@host/db | ✅ |
| SECRET_KEY | abc123...xyz789 | ✅ |
| VERCEL | 1 | Auto-set |

## Testing After Deployment

1. Visit your Vercel deployment URL
2. Create a test account
3. Send a test email to yourself
4. Verify encryption is working

## Troubleshooting

See deployment guide for detailed troubleshooting steps.
