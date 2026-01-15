# Quick Start Guide

## Prerequisites

- Python 3.11+
- Docker Desktop (recommended)
- Git

## Option 1: Quick Start with Docker (Recommended)

### 1. Clone and Navigate

```bash
git clone https://github.com/yourusername/model-observability-system.git
cd model-observability-system
```

### 2. Start All Services

```bash
docker-compose up -d
```

This will start:
- PostgreSQL database (port 5432)
- Redis cache (port 6379)
- FastAPI application (port 8000)
- Celery worker (background tasks)

### 3. Verify Services

```bash
# Check health
curl http://localhost:8000/health

# View API documentation
open http://localhost:8000/docs  # or visit in browser
```

### 4. Run Demo

```bash
# Install Python dependencies for demo script
pip install requests numpy

# Run demo
python examples/demo.py
```

### 5. Explore

- **API Documentation**: http://localhost:8000/docs
- **Metrics**: http://localhost:8000/metrics
- **Health Check**: http://localhost:8000/health

---

## Option 2: Local Development Setup

### 1. Setup Python Environment

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Mac/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Setup Environment Variables

```bash
# Copy example env file
copy .env.example .env  # Windows
# cp .env.example .env  # Mac/Linux

# Edit .env with your database/redis configuration
```

### 3. Start PostgreSQL and Redis

```bash
# Using Docker
docker run -d -p 5432:5432 -e POSTGRES_USER=ml_obs_user -e POSTGRES_PASSWORD=secure_password -e POSTGRES_DB=ml_observability postgres:15-alpine

docker run -d -p 6379:6379 redis:7-alpine
```

### 4. Run Database Migrations

```bash
alembic upgrade head
```

### 5. Start Application

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 6. (Optional) Start Background Worker

```bash
# In a separate terminal
celery -A app.tasks worker --loglevel=info
```

---

## Basic Usage

### 1. Register a Baseline

```python
import requests

response = requests.post(
    "http://localhost:8000/api/v1/baselines",
    json={
        "model_id": "my_model_v1",
        "version": "1.0.0",
        "features": {
            "feature1": {
                "type": "numerical",
                "mean": 100.0,
                "std": 15.0,
                "min": 50.0,
                "max": 150.0,
                "sample_data": [95, 100, 105, 98, 102]  # Add more samples
            }
        }
    }
)
print(response.json())
```

### 2. Log Predictions

```python
response = requests.post(
    "http://localhost:8000/api/v1/predictions",
    json={
        "model_id": "my_model_v1",
        "features": {"feature1": 105.0},
        "prediction": 1,
        "ground_truth": None  # Will be added later
    }
)
print(response.json())
```

### 3. Check Drift Status

```python
response = requests.get(
    "http://localhost:8000/api/v1/drift/my_model_v1?window_hours=24"
)
print(response.json())
```

### 4. Monitor Performance

```python
response = requests.get(
    "http://localhost:8000/api/v1/performance/my_model_v1?window_hours=24"
)
print(response.json())
```

### 5. Check Alerts

```python
response = requests.get(
    "http://localhost:8000/api/v1/alerts?model_id=my_model_v1"
)
print(response.json())
```

---

## Troubleshooting

### Port Already in Use

```bash
# Check what's using port 8000
netstat -ano | findstr :8000  # Windows
lsof -i :8000                  # Mac/Linux

# Change API port in .env or docker-compose.yml
API_PORT=8001
```

### Database Connection Error

```bash
# Check PostgreSQL is running
docker ps | grep postgres

# View PostgreSQL logs
docker logs ml_obs_postgres

# Verify connection string in .env
DATABASE_URL=postgresql://ml_obs_user:secure_password@localhost:5432/ml_observability
```

### Redis Connection Error

```bash
# Check Redis is running
docker ps | grep redis

# Test Redis connection
docker exec -it ml_obs_redis redis-cli ping
# Should return: PONG
```

### Migration Errors

```bash
# Reset database (WARNING: deletes all data)
alembic downgrade base
alembic upgrade head

# Or recreate Docker volumes
docker-compose down -v
docker-compose up -d
```

---

## Next Steps

1. **Read the Documentation**: Check [README.md](README.md) for architecture details
2. **Run Tests**: `pytest tests/ -v`
3. **Customize Configuration**: Edit `.env` file
4. **Deploy to Production**: See deployment guides in README
5. **Integrate Your Models**: Start sending prediction logs from your ML models

---

## Development Commands

```bash
# Run tests
make test

# Format code
make format

# Lint code
make lint

# View logs
make docker-logs

# Database shell
make db-shell

# Redis shell
make redis-shell
```

For more commands: `make help`

---

## Support

- **Documentation**: [README.md](README.md)
- **Issues**: https://github.com/yourusername/model-observability-system/issues
- **Contributing**: [CONTRIBUTING.md](CONTRIBUTING.md)

---

**Happy Monitoring! 🚀**
