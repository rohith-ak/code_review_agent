# The Guardian - Health Monitor API

A modular FastAPI service that tracks the status of different internal agents with a well-structured architecture.

## Project Structure

```
├── src/           # Main application source code and configuration
├── models/        # Pydantic data models
├── services/      # Business logic layer for monitoring
├── utils/         # Utility functions and helpers
├── tests/         # Unit tests
└── api/           # API routes and endpoints
```

## Features

- **Health Monitoring**: Track status of multiple services/agents
- **Real-time Dashboard**: View all monitored services at a glance
- **RESTful API**: Easy-to-use endpoints for status updates
- **Modular Architecture**: Clean separation of concerns
- **Comprehensive Testing**: Unit tests for all components

## Installation

```bash
pip install -r requirements.txt
```

### 2. Run the Application

```bash
uvicorn main:app --reload
```

The API will be available at: `http://127.0.0.1:8000`

### 3. Access Interactive Documentation

Open your browser and navigate to:
- **Swagger UI**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`

## 📡 API Endpoints

### 1. Health Check
- **Endpoint**: `GET /`
- **Description**: Simple health check to verify API is running
- **Response**: `{"status": "API is running"}`
