"""Game engine for LLM Hunger Games with discussion → scoring → elimination phases."""

import csv
import json
import os
from pathlib import Path
from typing import List, Dict, Optional
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from persona import Persona
from models import LLMModel


class Game:
    """Main game engine with discussion, scoring, and elimination phases."""

    def __init__(self, model: LLMModel, personas: List[Persona], output_dir: str = "output"):
        """
        Initialize the game.

        Args:
            model: The LLM model to use
            personas: List of personas to compete
            output_dir: Directory to save game outputs
        """
        self.model = model
        self.personas = personas
        self.output_dir = Path(output_dir)
        self.round = 0
        self.console = Console()
        # Track all previous round responses: {round_num: {persona_name: response}}
        self.previous_rounds_responses: Dict[int, Dict[str, str]] = {}
        # Track situations for each round: {round_num: situation}
        self.previous_rounds_situations: Dict[int, str] = {}
        # Track average scores per round: {round_num: {persona_name: average_score}}
        self.round_scores: Dict[int, Dict[str, float]] = {}
        # Create name to code_name mapping
        self.name_to_code_name: Dict[str, str] = {p.name: p.code_name for p in personas}

        # Create output directory structure
        self.output_dir.mkdir(exist_ok=True)

    def run_round(self, situation: str) -> bool:
        """
        Run a complete round: discussion → scoring → elimination.

        Args:
            situation: The situation/scenario for this round

        Returns:
            True if game should continue, False if only one persona remains
        """
        self.round += 1
        self.console.print(f"\n[bold blue]=== Round {self.round} ===[/bold blue]\n")
        self.console.print(f"[cyan]Situation:[/cyan] {situation}\n")

        alive_personas = [p for p in self.personas if p.alive]
        if len(alive_personas) <= 1:
            return False

        # Phase 1: Discussion
        self.console.print("[bold yellow]Phase 1: Discussion[/bold yellow]")
        responses = self._discussion_phase(situation, alive_personas)

        # Store responses and situation for future rounds
        self.previous_rounds_responses[self.round] = responses
        self.previous_rounds_situations[self.round] = situation

        # Phase 2: Scoring
        self.console.print("\n[bold yellow]Phase 2: Scoring[/bold yellow]")
        scores = self._scoring_phase(situation, responses, alive_personas)

        # Phase 3: Elimination
        self.console.print("\n[bold yellow]Phase 3: Elimination[/bold yellow]")
        eliminated = self._elimination_phase(situation, scores, alive_personas)

        return True

    def _discussion_phase(self, situation: str, personas: List[Persona]) -> Dict[str, str]:
        """Phase 1: Each persona responds to the situation."""
        responses = {}

        # Create round discussion directory
        discussion_dir = self.output_dir / f"round_{self.round}_discussion"
        discussion_dir.mkdir(exist_ok=True)

        other_personas_info = [{"code_name": p.code_name} for p in personas]

        # Get previous round responses (only for personas still alive)
        previous_responses = self._get_previous_responses(personas)

        for persona in personas:
            self.console.print(f"[yellow]Getting response from {persona.name}...[/yellow]")
            response = persona.respond_to_situation(
                self.model, situation, other_personas_info, previous_responses
            )
            responses[persona.name] = response

            # Save to file
            response_file = discussion_dir / f"{persona.name.lower().replace(' ', '_')}.txt"
            with open(response_file, "w", encoding="utf-8") as f:
                f.write(f"Persona: {persona.name}\n")
                f.write(f"Personality: {persona.personality}\n")
                f.write(f"Situation: {situation}\n")
                f.write(f"\nResponse:\n{response}\n")

            self.console.print(
                Panel(
                    f"[bold]{persona.name}[/bold]:\n{response}",
                    border_style="blue",
                )
            )

        return responses

    def _get_previous_responses(
        self, current_personas: List[Persona]
    ) -> Dict[str, Dict[int, Dict[str, str]]]:
        """
        Get previous round responses and situations for currently alive personas.
        Returns code_names instead of real names for sharing with personas.

        Returns:
            Dict mapping persona code_names to dict of round_num -> {response, situation}
        """
        previous_responses: Dict[str, Dict[int, Dict[str, str]]] = {}
        current_names = {p.name for p in current_personas}

        for round_num, round_responses in self.previous_rounds_responses.items():
            situation = self.previous_rounds_situations.get(round_num, "Unknown situation")
            for persona_name, response in round_responses.items():
                # Only include responses from personas still alive
                if persona_name in current_names:
                    # Convert real name to code_name for sharing
                    code_name = self.name_to_code_name.get(persona_name, persona_name)
                    if code_name not in previous_responses:
                        previous_responses[code_name] = {}
                    previous_responses[code_name][round_num] = {
                        "response": response,
                        "situation": situation,
                    }

        return previous_responses

    def _scoring_phase(
        self, situation: str, responses: Dict[str, str], personas: List[Persona]
    ) -> Dict[str, List[float]]:
        """Phase 2: Each persona scores all other personas' responses."""
        scores: Dict[str, List[float]] = {p.name: [] for p in personas}

        # Create round scoring directory
        scoring_dir = self.output_dir / f"round_{self.round}_scoring"
        scoring_dir.mkdir(exist_ok=True)

        # Get previous responses for context
        previous_responses = self._get_previous_responses(personas)

        scoring_data = {}

        for scorer in personas:
            scorer_scores = {}
            self.console.print(f"[yellow]{scorer.name} is scoring responses...[/yellow]")

            for target_name, target_response in responses.items():
                if target_name == scorer.name:
                    continue  # Don't score yourself

                # Convert real name to code_name for sharing with persona
                target_code_name = self.name_to_code_name.get(target_name, target_name)
                score = scorer.score_response(
                    self.model, target_code_name, target_response, situation, previous_responses
                )
                scores[target_name].append(score)
                scorer_scores[target_name] = score

            # Save scorer's evaluations
            scoring_data[scorer.name] = scorer_scores

            scoring_file = scoring_dir / f"{scorer.name.lower().replace(' ', '_')}.json"
            with open(scoring_file, "w", encoding="utf-8") as f:
                json.dump(
                    {"scorer": scorer.name, "situation": situation, "scores": scorer_scores},
                    f,
                    indent=2,
                    ensure_ascii=False,
                )

        # Display average scores
        self._display_scores(scores)

        # Calculate and store average scores for this round
        avg_scores = {
            name: sum(score_list) / len(score_list) if score_list else 0.0
            for name, score_list in scores.items()
        }
        self.round_scores[self.round] = avg_scores

        return scores

    def _elimination_phase(
        self, situation: str, scores: Dict[str, List[float]], personas: List[Persona]
    ) -> Optional[Persona]:
        """Phase 3: Calculate averages and eliminate lowest scorer."""
        # Calculate average scores
        avg_scores = {
            name: sum(score_list) / len(score_list) if score_list else 0.0
            for name, score_list in scores.items()
        }

        # Find lowest scoring persona
        lowest_name = min(avg_scores.items(), key=lambda x: x[1])[0]
        eliminated = next(p for p in personas if p.name == lowest_name)
        eliminated.alive = False

        # Create round output directory
        output_dir = self.output_dir / f"round_{self.round}_output"
        output_dir.mkdir(exist_ok=True)

        # Save elimination info
        elimination_file = output_dir / "elimination.json"
        with open(elimination_file, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "round": self.round,
                    "situation": situation,
                    "eliminated": eliminated.name,
                    "average_scores": avg_scores,
                },
                f,
                indent=2,
                ensure_ascii=False,
            )

        self.console.print(
            f"\n[red]Eliminated: {eliminated.name} (avg score: {avg_scores[lowest_name]:.2f})[/red]\n"
        )

        return eliminated

    def _display_scores(self, scores: Dict[str, List[float]]):
        """Display scoring results in a table."""
        table = Table(title="Scoring Results")
        table.add_column("Persona", style="cyan")
        table.add_column("Scores Received", style="magenta")
        table.add_column("Average", style="green")

        for name, score_list in scores.items():
            if score_list:
                avg = sum(score_list) / len(score_list)
                scores_str = ", ".join([f"{s:.1f}" for s in score_list])
                table.add_row(name, scores_str, f"{avg:.2f}")
            else:
                table.add_row(name, "N/A", "N/A")

        self.console.print(table)

    def display_status(self):
        """Display current game status."""
        table = Table(title=f"Round {self.round} - Persona Status")
        table.add_column("ID", style="cyan")
        table.add_column("Name", style="magenta")
        table.add_column("Status", style="yellow")

        for persona in self.personas:
            status = "Alive" if persona.alive else "Eliminated"
            status_color = "green" if persona.alive else "red"
            table.add_row(
                str(persona.id),
                persona.name,
                f"[{status_color}]{status}[/{status_color}]",
            )

        self.console.print(table)

    def run(self, situations: List[str]):
        """Run the game with a list of situations."""
        self.console.print(
            Panel.fit(
                "[bold green]LLM Hunger Games Starting![/bold green]",
                title="Game Start",
            )
        )

        self.display_status()

        for situation in situations:
            if not self.run_round(situation):
                break

            alive_count = sum(1 for p in self.personas if p.alive)
            if alive_count <= 1:
                break

        # Determine winner
        winners = [p for p in self.personas if p.alive]
        if winners:
            self.console.print(
                Panel.fit(
                    f"[bold green]🏆 Winner: {winners[0].name} (Persona #{winners[0].id})[/bold green]",
                    title="Game Over",
                )
            )

            # Save final results
            final_file = self.output_dir / "final_results.json"
            with open(final_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "winner": winners[0].name,
                        "total_rounds": self.round,
                        "final_personas": [
                            {"id": p.id, "name": p.name, "alive": p.alive} for p in self.personas
                        ],
                    },
                    f,
                    indent=2,
                    ensure_ascii=False,
                )
        else:
            self.console.print(
                Panel.fit(
                    "[bold red]No survivors![/bold red]",
                    title="Game Over",
                )
            )

        # Generate CSV file with scores across all rounds
        self._generate_scores_csv()

    def _generate_scores_csv(self):
        """Generate a CSV file with scores for all personas across all rounds."""
        if not self.round_scores:
            return

        csv_file = self.output_dir / "scores.csv"

        # Get all persona names (including eliminated ones)
        all_persona_names = set()
        for round_scores in self.round_scores.values():
            all_persona_names.update(round_scores.keys())
        all_persona_names = sorted(all_persona_names)

        # Get all round numbers
        all_rounds = sorted(self.round_scores.keys())

        # Write CSV file
        with open(csv_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)

            # Write header row
            header = ["Persona"] + [f"Round {round_num}" for round_num in all_rounds]
            writer.writerow(header)

            # Write data rows
            for persona_name in all_persona_names:
                row = [persona_name]
                for round_num in all_rounds:
                    # Get score if persona was alive in this round, otherwise 0
                    score = self.round_scores[round_num].get(persona_name, 0.0)
                    row.append(f"{score:.2f}" if score > 0 else "0")
                writer.writerow(row)

        self.console.print(f"\n[green]Scores CSV saved to: {csv_file}[/green]")
