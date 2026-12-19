# Cloud Agentic AI System (SNA Assignment)

A lightweight Agentic AI web application designed for deployment on a cloud Linux VM (Ubuntu 24.04) behind Nginx with PostgreSQL logging, systemd process management, UFW firewall hardening, and automated database backups.

## Features
- **FastAPI Backend + Web UI** served behind Nginx reverse proxy (`:80` -> `127.0.0.1:8000`)
- **Agentic Tool Routing** via Groq (`openai/gpt-oss-20b`) or Gemini (`gemini-2.5-flash`) with deterministic fallback
- **3 Built-in Tools**:
  1. `server_status` — Live CPU, RAM, disk, and load metrics
  2. `save_note` — Stores notes persistently in PostgreSQL (`notes` table)
  3. `math_tool` — Safe AST-based arithmetic evaluation
- **PostgreSQL Audit Logging** (`agent_logs` table storing prompt, tool used, JSON result, and response)
- **Security Practices**: non-root `agenticapp` service user, environment-based secrets (`.env` excluded from Git), internal-only ports (`8000`, `5432`), and automated `pg_dump` backups

## Project Structure
```text
sna-agentic-ai/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI routes & startup DB initialization
│   ├── agent.py             # LLM tool router (Groq / Gemini) + fallback
│   ├── tools.py             # server_status, save_note, math_tool
│   ├── db.py                # PostgreSQL connection & schema management
│   └── templates/index.html # Web dashboard UI
├── deploy/
│   ├── agentic-ai.service   # systemd unit file
│   ├── nginx-agentic.conf   # Nginx reverse proxy config
│   └── backup_db.sh         # PostgreSQL backup script
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Quick Deployment Summary
1. Copy `.env.example` to `/opt/agentic-ai/.env` and set your API key + DB password (`chmod 600 /opt/agentic-ai/.env`).
2. Create Python venv and install `requirements.txt`.
3. Copy `deploy/agentic-ai.service` to `/etc/systemd/system/` and enable with `systemctl enable --now agentic-ai`.
4. Copy `deploy/nginx-agentic.conf` to `/etc/nginx/sites-available/agentic-ai`, symlink to `sites-enabled/`, remove `default`, run `nginx -t && systemctl reload nginx`.
5. Run `sudo /opt/agentic-ai/deploy/backup_db.sh` to create and verify a PostgreSQL dump in `/var/backups/agentic-db/`.
