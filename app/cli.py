import logging
from pathlib import Path
from typing import Optional
import typer
from rich.console import Console
from rich.table import Table
from app.config import Settings
from app.parser import load_all
from app.store import build_store
from app.search import SearchEngine
from app.graph import build_pyvis_graph

app = typer.Typer()
console = Console()

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)


@app.command()
def index(
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Index all service description files and build the knowledge store."""
    settings = Settings(data_dir=data_dir, db_path=db_path)
    specs = load_all(settings.data_dir)

    if not specs:
        console.print("[red]No service files found[/red]")
        return

    console.print(f"[cyan]Indexing {len(specs)} services...[/cyan]")
    try:
        build_store(specs, settings)
        console.print("[green]Knowledge store indexed successfully[/green]")
    except Exception as e:
        console.print(f"[red]Indexing failed: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def search(
    query: str = typer.Argument(..., help="Search query"),
    limit: int = typer.Option(10, help="Number of results to return"),
    entity_type: Optional[str] = typer.Option(None, help="Filter by entity type (service, route, listener, job, publish, call)"),
    team: Optional[str] = typer.Option(None, help="Filter by team"),
    service: Optional[str] = typer.Option(None, help="Filter by service name"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Search services and related entities semantically."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        results = engine.semantic_search(query, limit, entity_type, team, service)

        if not results:
            console.print("[yellow]No results found[/yellow]")
            return

        table = Table(title="Search Results")
        table.add_column("Type", style="cyan")
        table.add_column("Service", style="magenta")
        table.add_column("Text", style="green")
        table.add_column("Score", style="yellow")

        for result in results:
            table.add_row(result.entity_type, result.service_name, result.text[:60], f"{result.score:.2f}")

        console.print(table)
    except Exception as e:
        console.print(f"[red]Search failed: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def show(
    service_name: str = typer.Argument(..., help="Service name"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Display full service specification."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        spec = engine.get_service_spec(service_name)

        console.print(f"\n[bold cyan]{spec.name}[/bold cyan]")
        console.print(f"Team: {spec.team} | Language: {spec.language}")
        console.print(f"Description: {spec.description}")
        console.print(f"Repo: {spec.repo}\n")

        if spec.inbound.http_routes:
            console.print("[bold]HTTP Routes (Inbound):[/bold]")
            for route in spec.inbound.http_routes:
                console.print(f"  {route.method} {route.path} - {route.description}")

        if spec.inbound.kafka_listeners:
            console.print("[bold]Kafka Listeners (Inbound):[/bold]")
            for listener in spec.inbound.kafka_listeners:
                console.print(f"  {listener.topic} - {listener.description}")

        if spec.inbound.cron_jobs:
            console.print("[bold]Cron Jobs:[/bold]")
            for job in spec.inbound.cron_jobs:
                console.print(f"  {job.name} ({job.schedule}) - {job.description}")

        if spec.outbound.kafka_publishes:
            console.print("[bold]Kafka Publishes (Outbound):[/bold]")
            for pub in spec.outbound.kafka_publishes:
                consumers = ", ".join(pub.consumers) if pub.consumers else "none"
                console.print(f"  {pub.topic} → {consumers}")

        if spec.outbound.rest_calls:
            console.print("[bold]REST Calls (Outbound):[/bold]")
            for call in spec.outbound.rest_calls:
                console.print(f"  {call.target}: {', '.join(call.paths)}")

        console.print()
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def list_services(
    team: Optional[str] = typer.Option(None, help="Filter by team"),
    language: Optional[str] = typer.Option(None, help="Filter by language"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """List all services."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        services = engine.list_services(team, language)

        if not services:
            console.print("[yellow]No services found[/yellow]")
            return

        table = Table(title="Services")
        table.add_column("Name", style="cyan")
        table.add_column("Team", style="magenta")
        table.add_column("Language", style="green")
        table.add_column("Description", style="yellow")

        for svc in services:
            table.add_row(svc.name, svc.team, svc.language, svc.description[:50])

        console.print(table)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def who_consumes(
    topic: str = typer.Argument(..., help="Kafka topic name"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Find services that consume a Kafka topic."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        consumers = engine.who_consumes(topic)
        console.print(f"[cyan]Services consuming '{topic}':[/cyan]")
        for consumer in consumers:
            console.print(f"  • {consumer}")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def who_produces(
    topic: str = typer.Argument(..., help="Kafka topic name"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Find services that produce a Kafka topic."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        producers = engine.who_produces(topic)
        console.print(f"[cyan]Services producing '{topic}':[/cyan]")
        for producer in producers:
            console.print(f"  • {producer}")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def depends_on(
    service_name: str = typer.Argument(..., help="Service name"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Show what a service depends on."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        deps = engine.what_depends_on(service_name)

        console.print(f"\n[cyan]{service_name} dependencies:[/cyan]\n")
        if deps["calls"]:
            console.print("[bold]Calls:[/bold]")
            for call in deps["calls"]:
                console.print(f"  • {call}")

        if deps["publishes"]:
            console.print("[bold]Publishes to:[/bold]")
            for topic in deps["publishes"]:
                console.print(f"  • {topic}")

        if deps["listens_to"]:
            console.print("[bold]Listens to:[/bold]")
            for topic in deps["listens_to"]:
                console.print(f"  • {topic}")

        console.print()
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def called_by(
    service_name: str = typer.Argument(..., help="Service name"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Show what services call this service."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        callers = engine.what_calls_service(service_name)

        console.print(f"[cyan]Services calling '{service_name}':[/cyan]")
        for caller in callers:
            console.print(f"  • {caller}")

        if not callers:
            console.print("  (none)")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def path(
    from_service: str = typer.Argument(..., help="Starting service"),
    to_service: str = typer.Argument(..., help="Destination service"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Find dependency path between two services."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        route = engine.dependency_path(from_service, to_service)

        if not route:
            console.print(f"[yellow]No path found from '{from_service}' to '{to_service}'[/yellow]")
        else:
            console.print(f"[cyan]Path from {from_service} to {to_service}:[/cyan]")
            console.print(" → ".join(route))
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def impact(
    service_name: str = typer.Argument(..., help="Service name"),
    depth: int = typer.Option(2, help="Depth of impact analysis"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Analyze downstream impact of a service."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        impacted = engine.downstream_impact(service_name, depth)

        console.print(f"[cyan]Downstream impact of '{service_name}' (depth={depth}):[/cyan]")
        for svc in impacted:
            console.print(f"  • {svc}")

        if not impacted:
            console.print("  (no downstream impact)")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def team(
    team_name: str = typer.Argument(..., help="Team name"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """List all services owned by a team."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        services = engine.services_by_team(team_name)

        console.print(f"[cyan]Services owned by team '{team_name}':[/cyan]")
        for svc in services:
            console.print(f"  • {svc}")

        if not services:
            console.print("  (none)")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def graph(
    service_name: str = typer.Argument(..., help="Service name"),
    depth: int = typer.Option(2, help="Depth of dependency graph"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Generate a Mermaid diagram of service dependencies."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        mermaid_diagram = engine.mermaid_graph(service_name, depth)
        console.print(mermaid_diagram)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def cycles(
    service_name: str = typer.Argument(..., help="Service name"),
    depth: int = typer.Option(2, help="Depth to search for cycles"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Detect cyclic dependencies around a service and show Mermaid diagrams."""
    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        cycles_found = engine.find_cycles(service_name, depth)

        if not cycles_found:
            console.print(f"[green]✓ No cycles detected around '{service_name}' (depth={depth})[/green]")
            return

        console.print(f"[yellow]⚠ Found {len(cycles_found)} cycle(s) around '{service_name}':[/yellow]\n")

        for i, (cycle, mermaid_diagram) in enumerate(cycles_found, 1):
            cycle_str = " → ".join(cycle) + " → " + cycle[0]
            console.print(f"[red]Cycle {i}: {cycle_str}[/red]\n")
            console.print(mermaid_diagram)
            console.print()

        console.print(f"[yellow]⚠ Circular dependencies can cause:[/yellow]")
        console.print("  • Deployment ordering issues")
        console.print("  • Cascading failures")
        console.print("  • Data consistency problems")
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


@app.command()
def visualize(
    service_name: Optional[str] = typer.Argument(None, help="Service name to focus on (omit for full graph)"),
    depth: int = typer.Option(2, help="Depth of graph traversal from the focal service"),
    output: Path = typer.Option(Path("./graph.html"), help="Output HTML file path"),
    no_open: bool = typer.Option(False, "--no-open", help="Do not open the browser automatically"),
    data_dir: Path = typer.Option(Path("./data/services"), help="Directory containing service descriptions"),
    db_path: Path = typer.Option(Path("./.cache"), help="Path to LanceDB database"),
):
    """Generate an interactive Pyvis graph and open it in the browser."""
    import webbrowser
    from app.config import Settings

    settings = Settings(data_dir=data_dir, db_path=db_path)

    try:
        engine = SearchEngine(settings)
        net = build_pyvis_graph(
            engine.graph,
            service_name=service_name,
            depth=depth if service_name else None,
        )
        net.save_graph(str(output))
        console.print(f"[green]Graph saved to {output}[/green]")
        if not no_open:
            webbrowser.open(output.resolve().as_uri())
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
