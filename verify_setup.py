#!/usr/bin/env python3
"""
Setup Verification Script

Checks that all components are properly configured.
"""

import sys
import subprocess
from pathlib import Path
from rich.console import Console
from rich.table import Table

console = Console()


def check_python_version():
    """Check Python version"""
    version = sys.version_info
    if version.major == 3 and version.minor >= 10:
        return True, f"{version.major}.{version.minor}.{version.micro}"
    return False, f"{version.major}.{version.minor}.{version.micro} (need 3.10+)"


def check_docker():
    """Check Docker is available"""
    try:
        result = subprocess.run(
            ["docker", "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0, result.stdout.strip()
    except Exception as e:
        return False, str(e)


def check_docker_compose():
    """Check Docker Compose is available"""
    try:
        result = subprocess.run(
            ["docker", "compose", "version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0, result.stdout.strip()
    except Exception as e:
        return False, str(e)


def check_file_structure():
    """Check all required files exist"""
    required_files = [
        "README.md",
        "requirements.txt",
        "docker/docker-compose.yml",
        "src/domain/models.py",
        "src/activities/ingestion.py",
        "src/workflows/ingestion_workflow.py",
        "workers/main_worker.py",
        "cli/trigger.py",
    ]
    
    missing = []
    for file in required_files:
        if not Path(file).exists():
            missing.append(file)
    
    if missing:
        return False, f"Missing: {', '.join(missing)}"
    return True, f"{len(required_files)} files found"


def check_dependencies():
    """Check Python dependencies"""
    try:
        import temporalio
        import pydantic
        import neo4j
        return True, "All imports successful"
    except ImportError as e:
        return False, str(e)


def main():
    """Run all checks"""
    
    console.print("\n[bold cyan]🔍 Temporal Ingestion Demo - Setup Verification[/bold cyan]\n")
    
    checks = [
        ("Python Version", check_python_version),
        ("Docker", check_docker),
        ("Docker Compose", check_docker_compose),
        ("File Structure", check_file_structure),
        ("Dependencies", check_dependencies),
    ]
    
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Check", style="cyan")
    table.add_column("Status", justify="center")
    table.add_column("Details", style="dim")
    
    all_passed = True
    
    for name, check_fn in checks:
        passed, details = check_fn()
        status = "✅" if passed else "❌"
        table.add_row(name, status, details)
        if not passed:
            all_passed = False
    
    console.print(table)
    console.print()
    
    if all_passed:
        console.print("[bold green]✅ All checks passed![/bold green]")
        console.print("\n[bold]Next steps:[/bold]")
        console.print("  1. make start-infra    # Start Docker services")
        console.print("  2. make worker         # Start Temporal worker")
        console.print("  3. make ingest-sample  # Run sample ingestion")
        console.print()
        return 0
    else:
        console.print("[bold red]❌ Some checks failed[/bold red]")
        console.print("\n[bold]Fix issues:[/bold]")
        console.print("  • Install Python 3.10+")
        console.print("  • Install Docker & Docker Compose")
        console.print("  • Run: pip install -r requirements.txt")
        console.print()
        return 1


if __name__ == "__main__":
    sys.exit(main())
