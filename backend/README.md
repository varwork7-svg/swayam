# SWAYAM Backend

Emergency response and incident coordination system backend built with FastAPI and PostgreSQL.

## Project Structure

```
backend/
├── app/
│   ├── api/            # API routes and endpoints
│   ├── core/           # Core configuration, security, and exception handling
│   ├── db/             # Database session management and engine configuration
│   ├── models/         # SQLAlchemy ORM models
│   ├── schemas/        # Pydantic validation schemas
│   └── services/       # Business logic and external service integrations
├── tests/              # Test suite
├── .env.example        # Environment variable template
├── .gitignore          # Git ignore specifications
├── requirements.txt    # Project dependencies
└── README.md           # Project documentation
```

## Setup (Phase 1)

1. Activate your virtual environment:
   ```bash
   # Windows
   .\venv\Scripts\activate
   ```

2. Configure environment:
   ```bash
   cp .env.example .env
   ```
