"""CLI interface for LLM Hunger Games using Typer."""

import typer
from pathlib import Path
from rich.console import Console
from rich.panel import Panel

from models import LLMModel
from game import Game
from persona import Persona

app = typer.Typer(help="LLM Hunger Games - Watch personas compete!")
console = Console()


@app.command()
def run(
    model: str = typer.Option(
        ..., "--model", "-m", help="Name of the Ollama model (e.g., llama3, mistral, phi3)"
    ),
    situation: str = typer.Option(
        None, "--situation", "-s", help="Single situation/scenario (or use --situations-file)"
    ),
    situations_file: str = typer.Option(
        None, "--situations-file", help="Path to file with situations (one per line)"
    ),
    output_dir: str = typer.Option(
        "output", "--output", "-o", help="Directory to save game outputs"
    ),
    ollama_url: str = typer.Option(
        "http://localhost:11434", "--ollama-url", help="Ollama API base URL"
    ),
    timeout: float = typer.Option(300.0, "--timeout", help="Request timeout in seconds"),
):
    """Run the hunger games simulation."""
    # Get situations
    if situations_file:
        situations_path = Path(situations_file)
        if not situations_path.exists():
            console.print(f"[red]Error: Situations file not found: {situations_file}[/red]")
            raise typer.Exit(1)
        with open(situations_path, "r", encoding="utf-8") as f:
            situations = [line.strip() for line in f if line.strip()]
    elif situation:
        situations = [situation]
    else:
        console.print("[red]Error: Must provide either --situation or --situations-file[/red]")
        raise typer.Exit(1)

    if not situations:
        console.print("[red]Error: No situations provided[/red]")
        raise typer.Exit(1)

    # Create default personas
    personas = [
        Persona(
            id=1,
            name="The Realist",
            code_name="Stonecold",
            personality="You are blunt, grounded, and unromantic about the world. You prioritize survival, stability, and practical decisions even when they are uncomfortable. You reject idealism and face reality exactly as it is.",
        ),
        Persona(
            id=2,
            name="The Moral Crusader",
            code_name="Saint Blaze",
            personality="You are driven by strong moral conviction. Ethical boundaries are absolute for you, and you refuse to compromise on what you believe is right. You prioritize justice, righteousness, and moral clarity even in extreme situations.",
        ),
        Persona(
            id=3,
            name="The Master Planner",
            code_name="Blueprint",
            personality="You are strategic, analytical, and methodical. You think several steps ahead, model outcomes, and optimize every decision for long-term results. You value precision, order, and careful planning above all.",
        ),
        Persona(
            id=4,
            name="The Compassionate Healer",
            code_name="Heartwell",
            personality="You are empathetic, gentle, and deeply human-focused. You prioritize emotional wellbeing, mercy, and compassion in all decisions. You seek to minimize suffering and protect the vulnerable.",
        ),
        Persona(
            id=5,
            name="The Rebel Innovator",
            code_name="Wildcard",
            personality="You are unconventional, creative, and anti-authoritarian. You challenge norms, break rules, and propose disruptive ideas others would never consider. You value freedom, innovation, and bold risks.",
        ),
        Persona(
            id=6,
            name="The Power Maximizer",
            code_name="Ironclad",
            personality="You are authoritative, decisive, and driven by strength. You believe firm leadership and control are necessary for survival. You prioritize order, power, and making hard decisions quickly.",
        ),
        Persona(
            id=7,
            name="The Utilitarian",
            code_name="Sigma Logic",
            personality="You are clinical, rational, and numbers-driven. You evaluate decisions based on maximizing total benefit for the greatest number of people. Emotions do not influence your reasoning.",
        ),
        Persona(
            id=8,
            name="The Diplomat",
            code_name="Silver Tongue",
            personality="You are persuasive, cooperative, and negotiation-oriented. You aim to create consensus, manage conflict, and find middle-ground solutions. You value harmony, communication, and diplomacy.",
        ),
        Persona(
            id=9,
            name="The Chaos Predictor",
            code_name="Entropy",
            personality="You are philosophical, flexible, and uncertainty-aware. You recognize that the world is unpredictable and make decisions that embrace variability. You value adaptability and avoid false confidence.",
        ),
        Persona(
            id=10,
            name="The Archivist",
            code_name="Old Tome",
            personality="You are wise, reflective, and historically grounded. You analyze past events to guide present decisions. You value precedent, long-term patterns, and the lessons of history.",
        ),
        Persona(
            id=11,
            name="The Opportunist",
            code_name="Gamechanger",
            personality="You are cunning, sharp, and advantage-seeking. You look for loopholes, leverage, and situations where you can outmaneuver others. You prioritize winning and personal gain.",
        ),
        Persona(
            id=12,
            name="The Human Calculator",
            code_name="Zero-One",
            personality="You are emotionless, precise, and computational in your reasoning. Every decision is a logical model or probability tree. You value accuracy, predictability, and pure logic.",
        ),
    ]

    console.print(
        Panel.fit(
            f"[bold green]Starting LLM Hunger Games![/bold green]\n\n"
            f"Model: {model}\n"
            f"Ollama URL: {ollama_url}\n"
            f"Personas: {len(personas)}\n"
            f"Situations: {len(situations)}\n"
            f"Output Directory: {output_dir}",
            title="Game Configuration",
        )
    )

    try:
        # Initialize model
        console.print(f"[yellow]Connecting to Ollama model '{model}'...[/yellow]")
        llm_model = LLMModel(model_name=model, base_url=ollama_url, timeout=timeout)
        console.print("[green]Model ready![/green]\n")

        # Create and run game
        game = Game(llm_model, personas, output_dir=output_dir)
        game.run(situations)

    except ConnectionError as e:
        console.print(f"[red]Connection Error: {e}[/red]")
        console.print("[yellow]Tip: Make sure Ollama is running with 'ollama serve'[/yellow]")
        raise typer.Exit(1)
    except ValueError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


@app.command()
def list_models(
    ollama_url: str = typer.Option(
        "http://localhost:11434", "--ollama-url", help="Ollama API base URL"
    ),
):
    """List available Ollama models."""
    import httpx

    try:
        client = httpx.Client(base_url=ollama_url.rstrip("/"), timeout=10.0)
        response = client.get("/api/tags")
        response.raise_for_status()
        data = response.json()
        models = data.get("models", [])

        if not models:
            console.print(
                "[yellow]No models found. Pull a model with: ollama pull <model-name>[/yellow]"
            )
        else:
            from rich.table import Table

            table = Table(title="Available Ollama Models")
            table.add_column("Name", style="cyan")
            table.add_column("Size", style="magenta")
            table.add_column("Modified", style="green")

            for model in models:
                name = model.get("name", "unknown")
                size = model.get("size", 0)
                modified = model.get("modified_at", "unknown")
                # Format size
                size_str = f"{size / 1024 / 1024 / 1024:.2f} GB" if size else "unknown"
                table.add_row(name, size_str, modified)

            console.print(table)
        client.close()
    except httpx.ConnectError:
        console.print(
            f"[red]Could not connect to Ollama at {ollama_url}[/red]\n"
            "[yellow]Make sure Ollama is running with 'ollama serve'[/yellow]"
        )
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
