"""Application configuration settings using pydantic-settings."""

from typing import List, Union
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration parameters for the application."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Project metadata
    PROJECT_NAME: str = "Smart EV Battery Intelligence API"
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    # Security & JWT Authentication
    SECRET_KEY: str = Field(
        default="smart-ev-dev-secret-change-in-production-32chars",
        description="Secret key for JWT signing and credential encryption",
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # HiveMQ Cloud Default Configuration (Backend-only)
    HIVEMQ_HOST: str = Field(default="", description="HiveMQ Cloud broker hostname")
    HIVEMQ_PORT: int = Field(default=8883, description="HiveMQ Cloud TLS MQTT port")
    HIVEMQ_USERNAME: str = Field(default="", description="HiveMQ Cloud username")
    HIVEMQ_PASSWORD: str = Field(default="", description="HiveMQ Cloud password")
    HIVEMQ_BASE_TOPIC: str = Field(default="bajacar/motor/", description="Base MQTT topic for buggy telemetry")
    HIVEMQ_USE_TLS: bool = Field(default=True, description="Enable TLS for HiveMQ Cloud")
    MAX_UPLOAD_SIZE_MB: int = 25

    # Agentic AI (Pit-Crew Thermal Triage Agent)
    AGENT_AUTO_TRIAGE_ENABLED: bool = True
    AGENT_TRIAGE_COOLDOWN_SECONDS: int = 90
    GROQ_API_KEY: str = Field(default="", description="Optional Groq API key (LLaMA 3.3 70B) for agent reasoning")
    GROQ_MODEL: str = Field(default="llama-3.3-70b-versatile", description="Groq LLM model")
    GEMINI_API_KEY: str = Field(default="", description="Optional Gemini API key for agent reasoning")
    OPENAI_API_KEY: str = Field(default="", description="Optional OpenAI API key for agent reasoning")
    AGENT_LLM_MODEL: str = Field(default="gemini-2.0-flash", description="Preferred Gemini model when key is configured")

    # API Server configuration
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    BACKEND_CORS_ORIGINS: Union[str, List[str]] = ["*"]

    # Database configuration
    # By default, points to PostgreSQL via psycopg driver, configurable via DATABASE_URL
    DATABASE_URL: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/smart_ev_battery",
        description="Database connection string",
    )

    # Ingestion constraints
    MAX_BATCH_SIZE: int = 500

    # MQTT Ingestion Service configuration
    MQTT_ENABLED: bool = Field(default=False, description="Enable MQTT telemetry listener")
    MQTT_BROKER_HOST: str = Field(default="localhost", description="MQTT Broker Host")
    MQTT_BROKER_PORT: int = Field(default=1883, description="MQTT Broker Port")
    MQTT_USERNAME: str = Field(default="", description="MQTT Broker Username")
    MQTT_PASSWORD: str = Field(default="", description="MQTT Broker Password")
    MQTT_CLIENT_ID: str = Field(default="smart_ev_backend", description="MQTT Client ID")
    MQTT_TOPIC: str = Field(default="smart-ev/telemetry/+", description="MQTT Subscription Topic")
    MQTT_QOS: int = Field(default=1, description="MQTT Quality of Service (0, 1, or 2)")
    MQTT_KEEPALIVE: int = Field(default=60, description="MQTT Keepalive interval in seconds")

    # MQTT Reliability, Security & Freshness Policies
    MQTT_REQUIRE_ENROLLMENT: bool = Field(
        default=True,
        description="Only accept telemetry from explicitly registered vehicle profiles",
    )
    MQTT_MAX_FUTURE_SECONDS: float = Field(
        default=60.0,
        description="Maximum allowed future timestamp drift in seconds for live telemetry",
    )
    MQTT_MAX_AGE_SECONDS: float = Field(
        default=86400.0,
        description="Maximum allowed age in seconds (24h default) for live telemetry before rejection",
    )
    MQTT_QUEUE_MAXSIZE: int = Field(
        default=1000,
        description="Maximum in-memory bounded queue size for asynchronous MQTT processing",
    )

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return v
        return ["*"]


settings = Settings()
