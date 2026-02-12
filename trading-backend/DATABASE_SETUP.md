"""
Database Setup Guide for JIBU FX
PostgreSQL Installation and Configuration
"""

# DATABASE SETUP INSTRUCTIONS

## 1. PostgreSQL Installation

### Windows
1. Download PostgreSQL installer from https://www.postgresql.org/download/windows/
2. Run installer, choose password for postgres user
3. Select port 5432 (default)
4. Complete installation

### macOS
```bash
brew install postgresql@15
brew services start postgresql@15
```

### Linux (Ubuntu/Debian)
```bash
sudo apt-get install postgresql postgresql-contrib
sudo service postgresql start
```

## 2. Create Database and User

```sql
-- Connect to PostgreSQL as admin
psql -U postgres

-- Create user
CREATE USER jibu_user WITH PASSWORD 'jibu_password';

-- Create database
CREATE DATABASE jibu_trading OWNER jibu_user;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE jibu_trading TO jibu_user;

-- Connect to database
\c jibu_trading

-- Grant schema privileges
GRANT ALL ON SCHEMA public TO jibu_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO jibu_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO jibu_user;
```

## 3. Configuration

Update `.env` file:
```
DATABASE_URL=postgresql://jibu_user:jibu_password@localhost:5432/jibu_trading
ENV=development
SQL_ECHO=false
```

## 4. Database Initialization

The database tables are automatically created on application startup via:
```python
from config.database import init_db
init_db()
```

## 5. Connection Pooling

Default settings in config/database.py:
- Pool size: 10 connections
- Max overflow: 20 additional connections
- Pool recycle: 3600 seconds (1 hour)
- Connection timeout: enabled

## 6. Verify Database

```bash
# Check connection
psql -U jibu_user -d jibu_trading -c "SELECT 1;"

# List tables
\dt

# Check data
SELECT COUNT(*) FROM trades;
SELECT COUNT(*) FROM signals;
```

## 7. Tables Created

1. **accounts** - Trading accounts
2. **trades** - All trades with full lifecycle
3. **signals** - Strategy signals generated
4. **equity_snapshots** - Equity curve data
5. **strategy_parameters** - Strategy configs
6. **performance_metrics** - Daily/monthly stats
7. **risk_configurations** - Risk management settings
8. **system_logs** - Application logs
9. **market_data** - Candle data for analysis

## 8. Backup & Restore

```bash
# Backup
pg_dump -U jibu_user -d jibu_trading > jibu_backup.sql

# Restore
psql -U jibu_user -d jibu_trading < jibu_backup.sql
```

## 9. Monitoring

Check database size:
```sql
SELECT 
    datname,
    pg_size_pretty(pg_database_size(datname)) AS size
FROM pg_database
WHERE datname = 'jibu_trading';
```

Check active connections:
```sql
SELECT 
    usename,
    application_name,
    state
FROM pg_stat_activity
WHERE datname = 'jibu_trading';
```

## 10. Production Deployment

For production (AWS RDS, Azure Database, etc.):

```
DATABASE_URL=postgresql://user:password@host:5432/jibu_trading?sslmode=require
ENV=production
SQL_ECHO=false
```

Enable SSL:
- Set ENV=production in .env
- SSL mode is automatically added to connection string
