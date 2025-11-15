# AI Multi-Agent Development Platform (Replit-like)

## Overview

This project is an AI multi-agent platform designed to autonomously develop full applications, similar to Replit Agent. It integrates both infrastructure and development agents to create a comprehensive, self-managing development environment. The platform aims to provide a robust, efficient, and cost-effective solution for automated software development.

**Key Capabilities:**
- **6 Infrastructure Agents:** Monitoring, security, and backup.
- **4 Development Agents:** Planning, execution, testing, and coordination.
- Full application development lifecycle automation.
- Resource-optimized design, capable of running on minimal hardware.

## User Preferences

I prefer simple language and detailed explanations. I want an iterative development workflow. Ask before making major changes. I do not want any changes to folder `Z` or file `Y`.

## System Architecture

The platform combines a **Development Platform Layer** (Planner, Code Executor, QA/Test, Ops Coordinator) with a **Core Infrastructure Layer** (Secrets Management, Cache/State, Model Routing, Tool Registry, Execution Sandbox) and a **Monitoring Layer** (AI Manager and 5 infrastructure agents).

**UI/UX Decisions:**
- **CLI/TUI Interface:** Utilizes Textual/Rich for a lightweight, interactive command-line interface. Provides real-time workflow execution with progress streaming.
- **Web Dashboard (Phase 2C - Completed):** Implemented using FastAPI and HTMX/Bootstrap for a lightweight web interface. Features:
  - Real-time system metrics (CPU, RAM, Disk) with 10-second auto-refresh
  - Workflow history display (active + recent workflows)
  - Agent registry and status monitoring
  - Token-based API authentication
  - Dependency injection architecture
  - XSS-safe Jinja2 templates
  - Resource footprint: ~150-200 MB RAM

**Technical Implementations & Feature Specifications:**
- **Secrets Management:** `python-dotenv` and `Fernet` encryption for secure handling of API keys and sensitive information.
- **Cache & State Management:** `SQLite` and `diskcache` for persistent workflow history and efficient data caching.
- **Model Router:** `LiteLLM` for routing and utilizing various free AI models (Groq, Gemini, Mistral, HuggingFace).
- **Execution Sandbox:** Provides a secure and resource-isolated environment for code execution.
- **Tool Registry:** A collection of 12 essential tools for file operations, code execution, package management, code analysis, database interaction, and workflow management.
- **Agent Base Class:** A foundational class for all agents, promoting reusability and consistent structure.
- **Async Workflows:** Implemented with `asyncio` for non-blocking operations, real-time progress streaming via `AsyncGenerator`, and cooperative cancellation.
- **Workflow Orchestration:** `Ops Coordinator` manages 4 core workflows: Delivery, Regression, Maintenance, and Custom user-defined workflows.
- **Persistent State:** `SQLite` database layer for storing workflow history.

**System Design Choices:**
- **Resource Optimization:** Designed to run efficiently on minimal RAM. Web dashboard adds only ~150-200 MB overhead.
- **Modularity:** Clear separation of concerns with distinct agents for infrastructure and development tasks. Web layer uses dependency injection pattern.
- **Extensibility:** A well-defined agent base class and tool registry facilitate easy addition of new functionalities.
- **100% Open Source:** All components are open-source and leverage free AI models to ensure zero operational cost.

## Recent Changes

**Phase 2D - Operational Hardening (November 15, 2025) 🚧 IN PROGRESS**
- ✅ **Security Fix (CRITICAL):** Replaced insecure default dashboard token with encrypted secrets management
- ✅ Integrated SecretsManager with Fernet encryption for dashboard API token
- ✅ Auto-generation of secure tokens (256-bit) using Python's `secrets` module
- ✅ Created comprehensive Secrets CLI tool (`dev_platform/tools/secrets_cli.py`) with commands:
  - `dashboard-token`: Get/generate dashboard token
  - `set`: Add new secrets (manual or auto-generated)
  - `get`: Retrieve secret values
  - `list`: List all secrets (with masking)
  - `rotate`: Key rotation with confirmation
  - `delete`: Remove secrets securely
- ✅ Created detailed security documentation (`docs/SECURITY_SETUP.md`)
- ✅ Token rotation tested and working
- 🚧 **Active Issue:** Dashboard UI authentication (401 errors on HTMX endpoints)
- ⏳ Pending: Notification system enhancement
- ⏳ Pending: Event Bus implementation
- ⏳ Pending: Operational runbooks

**Phase 2C - Web Dashboard MVP (November 15, 2025) ✅ COMPLETED**
- ✅ Implemented FastAPI-based web dashboard on port 5000
- ✅ Added MetricsProvider service for system telemetry with caching
- ✅ Created HTMX-powered real-time UI with 10-second polling
- ✅ Added get_agent_registry() method to OpsCoordinator
- ✅ Implemented token-based API authentication with warnings
- ✅ Created Jinja2 templates with XSS protection
- ✅ Fixed TestClient compatibility: migrated to httpx.AsyncClient + ASGITransport
- ✅ All 16/16 API tests passing with 85% coverage
- ✅ No LSP errors
- ✅ Resource usage validated: ~150-200 MB RAM for web server
- ✅ Dashboard fully operational with real-time metrics display

**Phase 2A & 2B - Core Platform (Completed)**
- ✅ 167/167 unit tests passing
- ✅ 26/26 CLI tests passing
- ✅ Async workflow execution with progress streaming
- ✅ SQLite-based persistent workflow storage
- ✅ CLI/TUI interface fully operational

## External Dependencies

-   **AI Models:** Groq, Gemini, Mistral, HuggingFace (accessed via LiteLLM).
-   **Database:** SQLite (for cache and state management), PostgreSQL, MongoDB (monitored by Database Manager).
-   **Python Libraries:**
    -   `python-dotenv`, `cryptography` (for secrets management).
    -   `diskcache` (for caching).
    -   `litellm` (for model routing).
    -   `textual`, `rich` (for TUI).
    -   `psutil`, `PyYAML`, `requests`, `watchdog`, `colorama`, `tabulate` (core utilities).
    -   `psycopg2-binary`, `pymongo` (for database interaction).
    -   `tree-sitter` (for code analysis).
-   **Web Dashboard (Phase 2C - Completed):** FastAPI, Uvicorn, Jinja2, HTMX, Bootstrap.