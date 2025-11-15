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
- **CLI/TUI Interface:** Utilizes Textual/Rich for a lightweight, interactive command-line interface. This was prioritized over a heavy web dashboard for immediate resource efficiency.
- **Web Dashboard (Future MVP):** Planned using FastAPI and HTMX/Bootstrap for a lightweight web interface, focusing on telemetry and workflow history.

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
- **Resource Optimization:** Designed to run efficiently on minimal RAM (currently 3.8 GB), with features like a full React dashboard and advanced analytics deferred for future server upgrades.
- **Modularity:** Clear separation of concerns with distinct agents for infrastructure and development tasks.
- **Extensibility:** A well-defined agent base class and tool registry facilitate easy addition of new functionalities.
- **100% Open Source:** All components are open-source and leverage free AI models to ensure zero operational cost.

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
-   **Telemetry (Future):** FastAPI, HTMX, Bootstrap.