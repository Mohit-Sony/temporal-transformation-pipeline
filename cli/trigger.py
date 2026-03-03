#!/usr/bin/env python3
"""
CLI Tool: Trigger Ingestion

Entry point for starting document ingestion workflows.
"""

import asyncio
import logging
from pathlib import Path
from uuid import uuid4
import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from temporalio.client import Client

from src.config.settings import settings
from src.workflows.ingestion_workflow import FullIngestionWorkflow
from src.workflows.entity_ingestion_workflow import EntityIngestionWorkflow
from src.workflows.human_data_ingestion_workflow import HumanDataIngestionWorkflow
from src.domain.models import IngestionResult

console = Console()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@click.group()
def cli():
    """Temporal Ingestion Pipeline CLI"""
    pass


@cli.command()
@click.option(
    '--document',
    '-d',
    required=False,
    help='Path to document file or document text'
)
@click.option(
    '--document-id',
    '-i',
    default=None,
    help='Custom document ID (auto-generated if not provided)'
)
@click.option(
    '--gdrive-file-id',
    '-g',
    default=None,
    help='Google Drive file ID to ingest'
)
@click.option(
    '--wait/--no-wait',
    default=True,
    help='Wait for workflow to complete'
)
def ingest(document: str, document_id: str, gdrive_file_id: str, wait: bool):
    """
    Trigger document ingestion workflow.

    Examples:

        # Ingest from file
        python cli/trigger.py ingest -d /path/to/document.txt

        # Ingest with custom ID
        python cli/trigger.py ingest -d document.txt -i my-doc-001

        # Ingest inline text (short)
        python cli/trigger.py ingest -d "This is a test document about AI."

        # Ingest from Google Drive
        python cli/trigger.py ingest -g 1ABC...XYZ -i my-doc-001
    """
    if not document and not gdrive_file_id:
        console.print("[bold red]❌ Error: Must provide either --document or --gdrive-file-id")
        return

    asyncio.run(_run_ingestion(document, document_id, wait, gdrive_file_id))


async def _run_ingestion(document: str, document_id: str, wait: bool, gdrive_file_id: str = None):
    """Execute the ingestion workflow"""

    # Load document content
    if gdrive_file_id:
        # Download from Google Drive
        console.print(f"☁️  Downloading from Google Drive: {gdrive_file_id}")

        from src.services.storage import storage

        if settings.storage_type != "google_drive":
            console.print("[bold red]❌ Error: STORAGE_TYPE must be 'google_drive' in .env")
            return

        try:
            # Get file metadata
            metadata = storage.gdrive.get_file_metadata(gdrive_file_id)
            file_name = metadata.get('name', 'unknown')
            console.print(f"📄 File: {file_name}")

            # Download content
            content_bytes = storage.gdrive.download_file_content(gdrive_file_id)
            raw_text = content_bytes.decode('utf-8')

            doc_id = document_id or Path(file_name).stem

        except Exception as e:
            console.print(f"[bold red]❌ Error downloading from Google Drive: {e}")
            return

    elif Path(document).is_file():
        console.print(f"📄 Loading document from: {document}")
        raw_text = Path(document).read_text()
        doc_id = document_id or Path(document).stem
    else:
        console.print("📝 Using inline text")
        raw_text = document
        doc_id = document_id or f"doc_{uuid4().hex[:8]}"

    console.print(f"🆔 Document ID: {doc_id}")
    console.print(f"📊 Text length: {len(raw_text)} characters")
    
    # Connect to Temporal
    with console.status("[bold green]Connecting to Temporal..."):
        client = await Client.connect(
            f"{settings.temporal_host}:{settings.temporal_port}",
            namespace=settings.temporal_namespace,
        )
    
    console.print("✅ Connected to Temporal")
    
    # Start workflow
    workflow_id = f"ingestion_{doc_id}_{uuid4().hex[:8]}"
    
    console.print(f"🚀 Starting workflow: {workflow_id}")
    
    handle = await client.start_workflow(
        FullIngestionWorkflow.run,
        args=[doc_id, raw_text],
        id=workflow_id,
        task_queue=settings.temporal_task_queue,
    )
    
    console.print(Panel(
        f"Workflow started!\n\n"
        f"Workflow ID: {workflow_id}\n"
        f"Temporal UI: http://{settings.temporal_host}:8233/namespaces/{settings.temporal_namespace}/workflows/{workflow_id}",
        title="✅ Workflow Started",
        border_style="green"
    ))
    
    if wait:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Processing document...", total=None)
            
            try:
                result = await handle.result()
                progress.remove_task(task)
                
                # Display results
                _display_results(result)
                
            except Exception as e:
                progress.remove_task(task)
                console.print(f"[bold red]❌ Workflow failed: {e}")
    else:
        console.print("\n💡 Use --wait to wait for completion")


def _display_results(result: IngestionResult):
    """Display ingestion results"""
    
    status_emoji = {
        "COMPLETED": "✅",
        "FAILED": "❌",
        "PROCESSING": "⏳"
    }
    
    emoji = status_emoji.get(result.status.value, "❓")
    
    stats = f"""
Status: {emoji} {result.status.value}
Chunks Processed: {result.chunks_processed}
Entities Extracted: {result.entities_extracted}
Relations Extracted: {result.relations_extracted}
Duration: {(result.completed_at - result.started_at).total_seconds():.2f}s
"""
    
    if result.errors:
        stats += f"\nErrors:\n  • " + "\n  • ".join(result.errors)
    
    console.print(Panel(
        stats.strip(),
        title=f"📊 Ingestion Results",
        border_style="green" if result.status.value == "COMPLETED" else "red"
    ))


@cli.command()
@click.option(
    '--workflow-id',
    '-w',
    required=True,
    help='Workflow ID to query'
)
def status(workflow_id: str):
    """
    Check status of a running workflow.
    """
    asyncio.run(_check_status(workflow_id))


async def _check_status(workflow_id: str):
    """Check workflow status"""
    
    client = await Client.connect(
        f"{settings.temporal_host}:{settings.temporal_port}",
        namespace=settings.temporal_namespace,
    )
    
    handle = client.get_workflow_handle(workflow_id)
    
    try:
        result = await handle.result()
        _display_results(result)
    except Exception as e:
        console.print(f"[yellow]⏳ Workflow still running or not found: {e}")


@cli.command()
def sample():
    """
    Ingest a sample document for testing.
    """
    sample_text = """
    In 1969, Neil Armstrong became the first person to walk on the Moon.
    The Apollo 11 mission was launched by NASA from Cape Canaveral, Florida.
    Armstrong, along with Buzz Aldrin and Michael Collins, made history.
    The famous words "That's one small step for man, one giant leap for mankind"
    were spoken as Armstrong stepped onto the lunar surface.
    This event occurred during the Cold War space race between the United States
    and the Soviet Union.
    """

    asyncio.run(_run_ingestion(sample_text.strip(), "sample_apollo11", True))


@cli.command()
@click.option(
    '--file',
    '-f',
    required=True,
    type=click.Path(exists=True),
    help='Path to Wikipedia entity JSON file'
)
@click.option(
    '--wait/--no-wait',
    default=True,
    help='Wait for workflow to complete'
)
def ingest_entity(file: str, wait: bool):
    """
    Ingest Wikipedia entity from JSON file (Step 1 only).

    This command parses the Wikipedia entity JSON and stores it in PostgreSQL.

    Example:
        python cli/trigger.py ingest-entity -f wikipedia_data/human/Q42666530.json
    """
    asyncio.run(_run_entity_ingestion(file, wait))


async def _run_entity_ingestion(file_path: str, wait: bool):
    """Execute the entity ingestion workflow"""

    console.print(f"📄 Loading Wikipedia entity from: {file_path}")

    # Extract QID from filename or path
    file_name = Path(file_path).stem  # e.g., "Q42666530"

    console.print(f"🆔 Entity: {file_name}")

    # Connect to Temporal
    with console.status("[bold green]Connecting to Temporal..."):
        client = await Client.connect(
            f"{settings.temporal_host}:{settings.temporal_port}",
            namespace=settings.temporal_namespace,
        )

    console.print("✅ Connected to Temporal")

    # Start workflow
    workflow_id = f"entity_ingestion_{file_name}_{uuid4().hex[:8]}"

    console.print(f"🚀 Starting entity ingestion workflow: {workflow_id}")

    handle = await client.start_workflow(
        EntityIngestionWorkflow.run,
        args=[file_path],
        id=workflow_id,
        task_queue=settings.temporal_task_queue,
    )

    console.print(Panel(
        f"Workflow started!\n\n"
        f"Workflow ID: {workflow_id}\n"
        f"Temporal UI: http://{settings.temporal_host}:8233/namespaces/{settings.temporal_namespace}/workflows/{workflow_id}",
        title="✅ Workflow Started",
        border_style="green"
    ))

    if wait:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Processing entity (Step 1: Parse & Store)...", total=None)

            try:
                result = await handle.result()
                progress.remove_task(task)

                # Display results
                _display_entity_results(result)

            except Exception as e:
                progress.remove_task(task)
                console.print(f"[bold red]❌ Workflow failed: {e}")
    else:
        console.print("\n💡 Use --wait to wait for completion")


def _display_entity_results(result: dict):
    """Display entity ingestion results"""

    status_emoji = {
        "STEP_1_COMPLETED": "✅",
        "FAILED": "❌",
    }

    emoji = status_emoji.get(result["status"], "❓")

    stats = f"""
Status: {emoji} {result['status']}
Entity ID: {result.get('entity_id', 'N/A')}
Wikidata QID: {result.get('qid', 'N/A')}
Title: {result.get('title', 'N/A')}
Type: {result.get('entity_type', 'N/A')}
Steps Completed: {', '.join(result.get('steps_completed', []))}
"""

    if result.get('errors'):
        stats += f"\nErrors:\n  • " + "\n  • ".join(result['errors'])

    console.print(Panel(
        stats.strip(),
        title=f"📊 Entity Ingestion Results (Step 1)",
        border_style="green" if result['status'] == "STEP_1_COMPLETED" else "red"
    ))


@cli.command()
@click.option(
    '--file',
    '-d',
    required=True,
    type=click.Path(exists=True),
    help='Path to Wikipedia person entity JSON file'
)
@click.option(
    '--wait/--no-wait',
    default=True,
    help='Wait for workflow to complete'
)
def human(file: str, wait: bool):
    """
    Ingest human/person entity from Wikipedia JSON file.

    This command processes person entities through:
    - Step 1: Parse JSON and save to raw_entities table
    - Step 2: Extract person-specific data and save to persons table

    Example:
        python cli/trigger.py human -d wikipedia_data/human/Q62567020.json
    """
    asyncio.run(_run_human_ingestion(file, wait))


async def _run_human_ingestion(file_path: str, wait: bool):
    """Execute the human data ingestion workflow"""

    console.print(f"👤 Loading human entity from: {file_path}")

    # Extract QID from filename or path
    file_name = Path(file_path).stem  # e.g., "Q62567020"

    console.print(f"🆔 Entity: {file_name}")

    # Connect to Temporal
    with console.status("[bold green]Connecting to Temporal..."):
        client = await Client.connect(
            f"{settings.temporal_host}:{settings.temporal_port}",
            namespace=settings.temporal_namespace,
        )

    console.print("✅ Connected to Temporal")

    # Start workflow
    workflow_id = f"human_ingestion_{file_name}_{uuid4().hex[:8]}"

    console.print(f"🚀 Starting human data ingestion workflow: {workflow_id}")

    handle = await client.start_workflow(
        HumanDataIngestionWorkflow.run,
        args=[file_path],
        id=workflow_id,
        task_queue=settings.temporal_task_queue,
    )

    console.print(Panel(
        f"Workflow started!\n\n"
        f"Workflow ID: {workflow_id}\n"
        f"Temporal UI: http://{settings.temporal_host}:8233/namespaces/{settings.temporal_namespace}/workflows/{workflow_id}",
        title="✅ Workflow Started",
        border_style="green"
    ))

    if wait:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Processing person entity (Steps 1-2)...", total=None)

            try:
                result = await handle.result()
                progress.remove_task(task)

                # Display results
                _display_human_results(result)

            except Exception as e:
                progress.remove_task(task)
                console.print(f"[bold red]❌ Workflow failed: {e}")
    else:
        console.print("\n💡 Use --wait to wait for completion")


def _display_human_results(result: dict):
    """Display human data ingestion results"""

    status_emoji = {
        "PERSON_DATA_EXTRACTED": "✅",
        "FAILED": "❌",
    }

    emoji = status_emoji.get(result["status"], "❓")

    stats = f"""
Status: {emoji} {result['status']}
Entity ID: {result.get('entity_id', 'N/A')}
Wikidata QID: {result.get('qid', 'N/A')}
Name: {result.get('title', 'N/A')}
Type: {result.get('entity_type', 'N/A')}
Person Type: {result.get('person_type', 'N/A')}
Gender: {result.get('gender', 'N/A')}
Era: {result.get('era', 'N/A')}
Steps Completed: {', '.join(result.get('steps_completed', []))}
"""

    if result.get('errors'):
        stats += f"\nErrors:\n  • " + "\n  • ".join(result['errors'])

    console.print(Panel(
        stats.strip(),
        title=f"📊 Human Data Ingestion Results",
        border_style="green" if result['status'] == "PERSON_DATA_EXTRACTED" else "red"
    ))


if __name__ == "__main__":
    cli()
