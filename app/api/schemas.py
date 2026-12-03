"""
Pydantic request and response schemas for QueryMind FastAPI endpoints (Phase 12).
"""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


# --- Auth ---
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, examples=["admin"])
    password: str = Field(..., min_length=1, examples=["admin123"])


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=100)
    role: Literal["viewer", "analyst"] = "viewer"


class RegisterResponse(BaseModel):
    username: str
    role: str
    full_name: str
    message: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str
    full_name: str


# --- Health & Schema ---
class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    gemini_configured: bool = False
    groq_configured: bool = False
    business_db_connected: bool


class SchemaResponse(BaseModel):
    role: str
    allowed_tables: List[str]
    schema_description: str
    tables: Dict[str, Any]
    relationships: List[Dict[str, str]]


# --- Query, Validate, Execute, Explain ---
class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000, examples=["Show the top 5 customers by purchase amount."])
    conversation_id: Optional[str] = Field(default=None)
    include_explanation: bool = Field(default=True)


class GenerateSQLRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)
    conversation_id: Optional[str] = Field(default=None)


class GenerateSQLResponse(BaseModel):
    question: str
    generated_sql: str
    validated_sql: Optional[str] = None
    is_valid: bool
    rejection_reason: Optional[str] = None
    referenced_tables: List[str] = []
    reasoning: str = ""


class QueryResponse(BaseModel):
    success: bool
    question: str
    sql: Optional[str] = None
    reasoning: str = ""
    columns: List[str] = []
    rows: List[Dict[str, Any]] = []
    row_count: int = 0
    execution_time_ms: float = 0.0
    retry_count: int = 0
    sql_explanation: Optional[Dict[str, Any]] = None
    result_explanation: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class ValidateRequest(BaseModel):
    sql: str = Field(..., min_length=1, examples=["SELECT customer_id, full_name FROM customers LIMIT 5"])


class ValidateResponse(BaseModel):
    is_valid: bool
    validated_sql: Optional[str] = None
    rejection_reason: Optional[str] = None
    referenced_tables: List[str] = []
    limit_applied: Optional[int] = None


class ExecuteRequest(BaseModel):
    sql: str = Field(..., min_length=1, examples=["SELECT customer_id, full_name FROM customers LIMIT 5"])
    question: Optional[str] = Field(default=None)
    conversation_id: Optional[str] = Field(default=None)


class ExecuteResponse(BaseModel):
    success: bool
    validated_sql: Optional[str] = None
    columns: List[str] = []
    rows: List[Dict[str, Any]] = []
    row_count: int = 0
    execution_time_ms: float = 0.0
    error_message: Optional[str] = None


class ExplainRequest(BaseModel):
    mode: Literal["sql", "results"] = "sql"
    sql: Optional[str] = None
    question: Optional[str] = None
    columns: Optional[List[str]] = None
    rows: Optional[List[Dict[str, Any]]] = None


class ExplainResponse(BaseModel):
    mode: str
    explanation: Dict[str, Any]


# --- History & Conversations ---
class HistoryItem(BaseModel):
    log_id: str
    username: str
    role: str
    conversation_id: Optional[str] = None
    question: str
    sql: Optional[str] = None
    success: bool
    row_count: int
    retry_count: int
    execution_time_ms: float
    error_message: Optional[str] = None
    timestamp: str


class ConversationCreateRequest(BaseModel):
    title: str = Field(default="New Conversation", max_length=120)


class ConversationMessage(BaseModel):
    role: str
    content: str
    sql: Optional[str] = None
    timestamp: str


class ConversationSummary(BaseModel):
    conversation_id: str
    username: Optional[str] = None
    title: str
    created_at: str
    updated_at: str
    message_count: int


class ConversationDetail(BaseModel):
    conversation_id: str
    username: str
    title: str
    created_at: str
    updated_at: str
    messages: List[ConversationMessage]


class TableUsageItem(BaseModel):
    table: str
    count: int


class DailyActivityItem(BaseModel):
    date: str
    count: int


class AnalyticsResponse(BaseModel):
    total_queries: int
    successful_queries: int
    failed_queries: int
    success_rate_pct: float
    avg_execution_time_ms: float
    most_frequently_accessed_tables: List[TableUsageItem]
    query_activity_over_time: List[DailyActivityItem]
