<#
.SYNOPSIS
    ReplyPilot Windows PowerShell Development Helper Script

.DESCRIPTION
    Provides unified single-command workflows for local development, container management,
    testing, linting, database migrations, and seeding on Windows machines.

.EXAMPLE
    .\dev.ps1 dev
    .\dev.ps1 test
    .\dev.ps1 seed
    .\dev.ps1 lint
#>

param(
    [Parameter(Position = 0)]
    [ValidateSet("help", "dev", "dev-build", "build", "stop", "down", "clean", "logs", "ps", "test", "test-unit", "lint", "format", "migrate", "seed", "install")]
    [string]$Command = "help",

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemainingArgs
)

function Write-Header([string]$text) {
    Write-Host "`n>>> $text" -ForegroundColor Cyan
}

function Write-Success([string]$text) {
    Write-Host "[SUCCESS] $text" -ForegroundColor Green
}

function Write-WarningMsg([string]$text) {
    Write-Host "[WARNING] $text" -ForegroundColor Yellow
}

function Write-ErrorMsg([string]$text) {
    Write-Host "[ERROR] $text" -ForegroundColor Red
}

function Test-DockerAvailable {
    $dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
    if (-not $dockerCmd) {
        Write-ErrorMsg "Docker is not found in PATH. Please install or launch Docker Desktop to run containerized services."
        return $false
    }
    return $true
}

switch ($Command) {
    "help" {
        Write-Host "ReplyPilot - PowerShell Development Automation Script" -ForegroundColor Green
        Write-Host "======================================================" -ForegroundColor Green
        Write-Host "Usage: .\dev.ps1 <command>`n"
        Write-Host "Available Commands:"
        Write-Host "  dev         Start all containers in Docker Compose (Postgres, Redis, API, Worker, Beat, Web)" -ForegroundColor Yellow
        Write-Host "  dev-build   Rebuild containers and start all services in Docker Compose" -ForegroundColor Yellow
        Write-Host "  build       Build all Docker container images" -ForegroundColor Yellow
        Write-Host "  stop        Stop all running containers" -ForegroundColor Yellow
        Write-Host "  down        Stop and remove all containers and networks" -ForegroundColor Yellow
        Write-Host "  clean       Stop and remove containers, networks, and persistent data volumes" -ForegroundColor Yellow
        Write-Host "  logs        Tail real-time logs from all running containers" -ForegroundColor Yellow
        Write-Host "  ps          List status of active Docker Compose containers" -ForegroundColor Yellow
        Write-Host "  test        Run full test suite with pytest" -ForegroundColor Yellow
        Write-Host "  test-unit   Run unit tests only" -ForegroundColor Yellow
        Write-Host "  lint        Run Ruff and Mypy code checkers" -ForegroundColor Yellow
        Write-Host "  format      Run Ruff auto-formatter" -ForegroundColor Yellow
        Write-Host "  migrate     Execute database migrations" -ForegroundColor Yellow
        Write-Host "  seed        Seed database with mock agencies, tenants, locations & reviews" -ForegroundColor Yellow
        Write-Host "  install     Install monorepo packages in editable mode into current Python venv" -ForegroundColor Yellow
    }

    "dev" {
        Write-Header "Starting ReplyPilot Docker Compose environment..."
        if (Test-DockerAvailable) {
            docker compose up -d
            Write-Success "Services started. Use '.\dev.ps1 logs' to monitor output."
        }
    }

    "dev-build" {
        Write-Header "Rebuilding and starting ReplyPilot Docker Compose environment..."
        if (Test-DockerAvailable) {
            docker compose up -d --build
            Write-Success "Services rebuilt and started."
        }
    }

    "build" {
        Write-Header "Building Docker Compose images..."
        if (Test-DockerAvailable) {
            docker compose build
            Write-Success "Docker images built successfully."
        }
    }

    "stop" {
        Write-Header "Stopping Docker containers..."
        if (Test-DockerAvailable) {
            docker compose stop
            Write-Success "Containers stopped."
        }
    }

    "down" {
        Write-Header "Removing Docker containers and networks..."
        if (Test-DockerAvailable) {
            docker compose down
            Write-Success "Containers and networks removed."
        }
    }

    "clean" {
        Write-Header "Cleaning up all containers, networks, and persistent data volumes..."
        if (Test-DockerAvailable) {
            docker compose down -v
            Write-Success "Docker Compose volumes and containers wiped clean."
        }
    }

    "logs" {
        Write-Header "Tailing Docker Compose logs (Ctrl+C to stop)..."
        if (Test-DockerAvailable) {
            docker compose logs -f
        }
    }

    "ps" {
        Write-Header "Listing Docker Compose services..."
        if (Test-DockerAvailable) {
            docker compose ps
        }
    }

    "test" {
        Write-Header "Executing test suite with pytest..."
        pytest -v --tb=short $RemainingArgs
    }

    "test-unit" {
        Write-Header "Executing unit test suite..."
        pytest -v -m unit $RemainingArgs
    }

    "lint" {
        Write-Header "Running Ruff linter..."
        ruff check .
        Write-Header "Running Mypy static type checker..."
        mypy --config-file pyproject.toml packages apps
    }

    "format" {
        Write-Header "Formatting codebase with Ruff..."
        ruff format .
    }

    "migrate" {
        Write-Header "Applying database migrations..."
        if (Test-DockerAvailable) {
            docker compose exec api alembic -c apps/api/alembic.ini upgrade head
        } else {
            alembic upgrade head
        }
    }

    "seed" {
        Write-Header "Seeding database..."
        if (Get-Command docker -ErrorAction SilentlyContinue) {
            try {
                docker compose exec api python scripts/seed.py
            } catch {
                python scripts/seed.py
            }
        } else {
            python scripts/seed.py
        }
        Write-Success "Database seeding finished."
    }

    "install" {
        Write-Header "Installing monorepo packages in editable mode..."
        python -m pip install --upgrade pip
        pip install -e ./packages/google
        pip install -e ./packages/ai
        pip install -e ./apps/api[test]
        pip install -e ./apps/worker
        if (Test-Path requirements-dev.txt) {
            pip install -r requirements-dev.txt
        }
        Write-Success "All packages and dependencies installed."
    }
}
