# Teacher Agent

An AI-powered Japanese language teaching system that extracts content from PDF lesson materials and provides intelligent explanations powered by OpenAI.

## Overview

Teacher Agent is a microservices-based application designed to help students learn Japanese by analyzing PDF lessons and answering questions about them. It combines:

- **API Service**: A FastAPI-based REST API that handles lesson requests
- **MCP Service**: A Model Context Protocol server that safely manages file system and PDF operations
- **Cloudflare Tunnel**: Optional public exposure through Cloudflare

## Architecture

### Components

#### API Service (`api/`)
- **Framework**: FastAPI
- **Port**: 3000
- **Purpose**: Main REST API for lesson teaching
- **Key Features**:
  - API key authentication (Bearer token)
  - PDF lesson extraction via MCP
  - AI-powered explanations using OpenAI
  - List available PDFs in categories
  - Graceful fallback when OpenAI is unavailable

#### MCP Service (`mcp/`)
- **Framework**: FastAPI (Model Context Protocol)
- **Port**: 3333
- **Purpose**: Secure file system and PDF operations
- **Tools**:
  - `fs.list`: List files/folders under the safe data directory
  - `pdf.read_text`: Extract text from PDF files
- **Security**: Path traversal protection via `SAFE_BASE` validation

#### Cloudflare Tunnel
- Provides optional public access to the API
- Configured via `/srv/data/cloudflared/config.yml`

## API Endpoints

### `/teacher/lesson` (POST)
Teaches a lesson by extracting PDF content and answering a student's question.

**Request:**
```json
{
  "level": "n4",
  "category": "n4_lessons",
  "pdf": "Japanese_Language_1.pdf",
  "lesson": 1,
  "question": "Explain the grammar rules in this lesson with examples"
}
```

**Response:**
```json
{
  "level": "n4",
  "category": "n4_lessons",
  "pdf": "Japanese_Language_1.pdf",
  "lesson": 1,
  "question": "Explain the grammar rules...",
  "answer": "AI-generated explanation..."
}
```

### `/teacher/list` (GET)
Lists available PDFs in a category.

**Parameters:**
- `category` (required): Category folder name (e.g., `n4_lessons`)

**Response:**
```json
{
  "category": "n4_lessons",
  "pdfs": ["Japanese_Language_1.pdf", "Japanese_Language_2.pdf"]
}
```

### `/health` (GET)
Health check endpoint.

**Response:**
```json
{
  "status": "ok"
}
```

## Authentication

All endpoints (except `/health`) require Bearer token authentication:

```bash
curl -H "Authorization: Bearer YOUR_API_KEY" http://localhost:3000/teacher/list?category=n4_lessons
```

## Setup & Installation

### Prerequisites
- Docker & Docker Compose
- Japanese PDF lesson files in `/srv/data/japanese_pdfs`
- OpenAI API key (optional - system has graceful fallback)

### Environment Configuration

Set these environment variables in `docker-compose.yml`:

- `MCP_URL`: URL to MCP service (default: `http://mcp:3333`)
- `API_KEY`: Bearer token for API authentication
- `OPENAI_API_KEY`: OpenAI API key (optional)
- `OPENAI_MODEL`: OpenAI model name (default: `gpt-4o-mini`)

### Running the Application

```bash
docker-compose up -d
```

Services will be available at:
- API: `http://localhost:3000`
- MCP: `http://localhost:3333`
- Health Check: `http://localhost:3000/health`

## Directory Structure

```
/srv/data/
├── japanese_pdfs/          # PDF lesson files
│   ├── n4_lessons/
│   ├── n4_kanji/
│   ├── n3_lessons/
│   └── ...
└── cloudflared/            # Cloudflare tunnel config
    └── config.yml
```

## Dependencies

### API Service
- `fastapi`: Web framework
- `uvicorn[standard]`: ASGI server
- `requests`: HTTP client for MCP calls
- `pydantic`: Data validation
- `openai`: OpenAI API client

### MCP Service
- `fastapi`: Web framework
- `uvicorn`: ASGI server
- `pydantic`: Data validation
- `pypdf`: PDF text extraction

## Security Features

- **Path Traversal Protection**: MCP validates all file paths against `SAFE_BASE`
- **API Key Authentication**: Bearer token required for all sensitive endpoints
- **Safe PDF Handling**: Only `.pdf` files within designated directory are accessible
- **Read-Only Data Volumes**: Japanese PDFs mounted as read-only in docker-compose

## Error Handling

- **OpenAI Unavailable**: System falls back to raw PDF text extraction
- **Rate Limiting**: Graceful handling of OpenAI quota limits
- **Invalid PDFs**: Returns 500 error with details
- **Unauthorized Access**: Returns 401 error

## Usage Example

### Get available lessons
```bash
curl -H "Authorization: Bearer YOUR_API_KEY" \
  "http://localhost:3000/teacher/list?category=n4_lessons"
```

### Request a lesson explanation
```bash
curl -X POST -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "level": "n4",
    "category": "n4_lessons",
    "pdf": "Japanese_Language_1.pdf",
    "lesson": 1,
    "question": "Explain the grammar rules with examples"
  }' \
  http://localhost:3000/teacher/lesson
```

## OpenAPI Documentation

Full OpenAPI 3.1.0 specification available in `openapi-schema.json`

## License

Copyright © 2026 Ren Sepulveda. All rights reserved.

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Contact

For issues or questions, contact: Teacher Agent
