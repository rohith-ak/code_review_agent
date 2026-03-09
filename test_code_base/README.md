# 🛡️ The Guardian - Health Monitor API

A lightweight FastAPI service that tracks the status of different internal agents (e.g., Data Analytics Agent, Ticket Triaging Agent).

## 📋 Features

- **Service Status Tracking**: Monitor multiple services with real-time status updates
- **In-Memory Storage**: Fast, lightweight storage (no database required)
- **Automatic Documentation**: Interactive API docs at `/docs` (Swagger UI)
- **Validation**: Built-in Pydantic validation to ensure data integrity

## 🚀 Setup Instructions

### 1. Install Dependencies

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

### 2. Update Service Status
- **Endpoint**: `POST /status`
- **Description**: Create or update a service status
- **Request Body**:
```json
{
  "service_name": "Data Analytics Agent",
  "status": "online",
  "last_ping": "2026-03-09T12:00:00",
  "average_latency": 45.5
}
```

### 3. Get Specific Service Status
- **Endpoint**: `GET /status/{service_name}`
- **Description**: Retrieve the latest status for a specific service
- **Response**: ServiceStatus object or 404 if not found

### 4. Dashboard
- **Endpoint**: `GET /dashboard`
- **Description**: Returns a list of all services currently being monitored
- **Response**: Array of ServiceStatus objects

## 🔍 ServiceStatus Model

```python
{
  "service_name": str,           # Name of the service/agent
  "status": str,                 # Status: "online", "offline", "maintenance"
  "last_ping": datetime,         # Last time the service checked in
  "average_latency": float       # Average latency in ms (must be >= 0)
}
```

## ✅ Validation Rules

- `average_latency` must be a non-negative number (>= 0)
- All fields are required
- `last_ping` must be a valid ISO 8601 datetime string

## 🧪 Testing the API

### Using the Interactive Docs (`/docs`)

1. Navigate to `http://127.0.0.1:8000/docs`
2. Click on any endpoint to expand it
3. Click "Try it out"
4. Fill in the required parameters
5. Click "Execute" to send the request

### Using cURL

**Health Check:**
```bash
curl http://127.0.0.1:8000/
```

**Add a Service Status:**
```bash
curl -X POST "http://127.0.0.1:8000/status" \
  -H "Content-Type: application/json" \
  -d '{
    "service_name": "Data Analytics Agent",
    "status": "online",
    "last_ping": "2026-03-09T12:00:00",
    "average_latency": 45.5
  }'
```

**Get Service Status:**
```bash
curl http://127.0.0.1:8000/status/Data%20Analytics%20Agent
```

**View Dashboard:**
```bash
curl http://127.0.0.1:8000/dashboard
```

## 📝 Example Workflow

1. Start the server: `uvicorn main:app --reload`
2. Add services to monitor:
   - POST to `/status` with Data Analytics Agent status
   - POST to `/status` with Ticket Triaging Agent status
3. Check individual service: GET `/status/Data Analytics Agent`
4. View all services: GET `/dashboard`

## 🛠️ Technologies Used

- **FastAPI**: Modern, fast web framework for building APIs
- **Pydantic**: Data validation using Python type annotations
- **Uvicorn**: ASGI server for running the application

## 📌 Notes

- This is an in-memory implementation - all data is lost when the server restarts
- For production use, consider adding a persistent database
- Service names are case-sensitive
