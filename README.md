# AI Code Reviewer

An intelligent code review system designed specifically for API connections, built with FastAPI and powered by open-source language models.

## Features

- **Code Review**: Automated analysis of Node.js, Lambda, and Docker code
- **API Suggestions**: Intelligent recommendations for best API versions and practices
- **Integration Ready**: GitHub/GitLab integration capabilities
- **Multi-language Support**: Specialized analysis for different programming languages
- **Feedback Generation**: Detailed, actionable review comments
- **Version Management**: Track API versions and suggest updates

## Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Input Module │───▶│  Preprocessing  │───▶│  LLM Engine    │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                       │
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│ Postprocessing  │◀───│Feedback Generator│◀───│                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## Quick Start

### Frontend (Next.js + shadcn/ui)

```bash
cd frontend
pnpm install
pnpm dev   # http://localhost:3000
```

### Backend (FastAPI)

1. **Install Dependencies** (Python 3.11+ required by torch 2.15 and SQLAlchemy 2.1; tested on 3.11)
   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Set Environment Variables**
   ```bash
   cp env.example .env
   # Edit .env with your configuration
   ```

3. **Run the Application**
   ```bash
   uvicorn app.main:app --reload
   ```

4. **Access the API**
   - API Documentation: http://localhost:8000/docs
   - Web Interface: http://localhost:8000

## API Endpoints

- `POST /api/v1/auth/register` - Create an account (returns JWT)
- `POST /api/v1/auth/login` - Log in and get a JWT token
- `POST /api/v1/review` - Submit code for review (requires Bearer token)
- `GET /api/v1/reviews` - List your reviews (requires Bearer token)
- `GET /api/v1/reviews/{review_id}` - Get review results (requires Bearer token)
- `POST /api/v1/suggest` - Get API suggestions
- `GET /api/v1/versions` - Get available API versions

Protected endpoints require an `Authorization: Bearer <token>` header obtained from `/api/v1/auth/login`.

## Configuration

The application uses environment variables for configuration. See `.env.example` for available options.

## Development

- **Code Formatting**: `black .`
- **Linting**: `flake8 .`
- **Type Checking**: `mypy .`
- **Testing**: `pytest`

## License

MIT License - see LICENSE file for details.
