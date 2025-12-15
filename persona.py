"""Persona class for LLM Hunger Games - represents a distinct personality/memory."""

from typing import Optional
from pydantic import BaseModel

from models import LLMModel


class Persona(BaseModel):
    """Represents a persona with distinct personality and memory."""

    id: int
    name: str
    code_name: str
    personality: str
    memory: list[str] = []
    alive: bool = True

    class Config:
        arbitrary_types_allowed = True

    def respond_to_situation(
        self,
        model: LLMModel,
        situation: str,
        other_personas: list[dict],
        previous_responses: dict = None,
    ) -> str:
        """
        Persona responds to a given situation.

        Args:
            model: The LLM model to use
            situation: The situation/scenario to respond to
            other_personas: List of other active personas
            previous_responses: Dict mapping persona names to their previous responses by round

        Returns:
            The persona's response/action
        """
        prompt = self._build_response_prompt(situation, other_personas, previous_responses or {})
        response = model.generate(
            prompt=prompt,
        )
        # Store in memory
        self.memory.append(f"Situation response: {response}")
        return response

    def score_response(
        self,
        model: LLMModel,
        target_persona_name: str,
        target_response: str,
        situation: str,
        previous_responses: dict = None,
    ) -> float:
        """
        Score another persona's response based on this persona's propaganda/values.

        Args:
            model: The LLM model to use
            target_persona_name: Name of the persona being scored
            target_response: The response to score
            situation: The original situation
            previous_responses: Dict mapping persona names to their previous responses by round

        Returns:
            Score from 0.0 to 10.0
        """
        prompt = self._build_scoring_prompt(
            target_persona_name, target_response, situation, previous_responses or {}
        )
        score_text = model.generate(
            prompt=prompt,
        )

        # Extract numeric score from response
        score = self._extract_score(score_text)
        return score

    def react_to_elimination(
        self,
        model: LLMModel,
        eliminated_persona_name: str,
        situation: str,
        previous_responses: dict = None,
    ) -> str:
        """
        React to another persona being eliminated.

        Args:
            model: The LLM model to use
            eliminated_persona_name: Name of the eliminated persona
            situation: The situation that led to elimination
            previous_responses: Dict mapping persona names to their previous responses by round

        Returns:
            Reaction text
        """
        prompt = self._build_elimination_prompt(
            eliminated_persona_name, situation, previous_responses or {}
        )
        reaction = model.generate(
            prompt=prompt,
        )
        self.memory.append(f"Reaction to {eliminated_persona_name}'s elimination: {reaction}")
        return reaction

    def _build_response_prompt(
        self, situation: str, other_personas: list[dict], previous_responses: dict
    ) -> str:
        """Build prompt for situation response."""
        memory_context = "\n".join(self.memory[-5:]) if self.memory else "No previous memories."

        # Build previous responses context
        previous_responses_text = ""
        has_previous_responses = False
        if previous_responses:
            previous_responses_lines = []
            for persona_name, rounds_dict in previous_responses.items():
                # Skip self (persona_name is now a code_name)
                if persona_name == self.code_name:
                    continue
                # Get the most recent response for this persona
                if rounds_dict:
                    has_previous_responses = True
                    latest_round = max(rounds_dict.keys())
                    round_data = rounds_dict[latest_round]
                    round_situation = round_data.get("situation", "Unknown situation")
                    round_response = round_data.get("response", "")
                    previous_responses_lines.append(
                        f'- {persona_name} (Round {latest_round}, Situation: "{round_situation}"): {round_response[:200]}...'
                    )

            if previous_responses_lines:
                previous_responses_text = "\n\nWhat others said in previous rounds:\n" + "\n".join(
                    previous_responses_lines
                )

        # Only show other personas' names if we have previous responses from them
        # Otherwise, don't mention them at all to prevent assumptions
        if has_previous_responses:
            other_info_section = f"\n\nOther active personas in this simulation:\n" + "\n".join(
                [f"- {p['code_name']}" for p in other_personas if p["code_name"] != self.code_name]
            )
        else:
            other_info_section = ""

        if has_previous_responses:
            instruction_text = """IMPORTANT: Only use the information explicitly provided above. Do not make assumptions or inferences about what other personas might think, feel, or do. Only reference what others have explicitly stated in their previous responses (shown above). Base your response solely on the current situation and the actual statements made by others, not on assumptions about their intentions or beliefs.

You may reference what others have explicitly said before if relevant."""
        else:
            instruction_text = """CRITICAL: This is the first round. You have NO information about what other personas think, believe, or might say. Do NOT mention, reference, or make assumptions about other personas. Do NOT use their names or speculate about their responses. Focus ONLY on your own response to the situation based on your personality and values."""

        prompt = f"""You are {self.name}, a persona with the following characteristics:
{self.personality}

Note: In this simulation, others know you as "{self.code_name}", but you know your true identity as {self.name}.

Your memory/previous experiences:
{memory_context}{other_info_section}{previous_responses_text}

Current situation:
{situation}

{instruction_text}

How do you respond or react to this situation? Be true to your personality and values. Provide a clear, direct response."""
        return prompt

    def _build_scoring_prompt(
        self,
        target_persona_name: str,
        target_response: str,
        situation: str,
        previous_responses: dict,
    ) -> str:
        """Build prompt for scoring another persona's response."""
        # Build context about target persona's previous responses
        target_previous_context = ""
        has_previous_responses = False
        if previous_responses and target_persona_name in previous_responses:
            target_rounds = previous_responses[target_persona_name]
            if target_rounds:
                has_previous_responses = True
                previous_lines = []
                for round_num, round_data in sorted(target_rounds.items()):
                    round_situation = round_data.get("situation", "Unknown situation")
                    round_response = round_data.get("response", "")
                    previous_lines.append(
                        f'Round {round_num} (Situation: "{round_situation}"): {round_response[:150]}...'
                    )
                if previous_lines:
                    target_previous_context = (
                        f"\n\n{target_persona_name}'s previous responses:\n"
                        + "\n".join(previous_lines)
                    )

        if has_previous_responses:
            instruction_text = f"""IMPORTANT: Base your evaluation ONLY on the actual responses provided above. Do not make assumptions about what {target_persona_name} might have meant, intended, or implied beyond what they explicitly stated. Only consider what they actually said in their responses.

Consider consistency with their previous statements if relevant, but only use the explicit statements shown above."""
        else:
            instruction_text = f"""CRITICAL: This is the first round. You have NO information about {target_persona_name}'s past responses, beliefs, or characteristics. Base your evaluation ONLY on their current response shown above. Do NOT make assumptions about what they might have meant, intended, or what they might believe. Evaluate ONLY what they explicitly stated in their current response."""

        prompt = f"""You are {self.name} (known to others as "{self.code_name}") with these characteristics:
{self.personality}

You are evaluating the response of {target_persona_name} to this situation:
{situation}

Their current response was:
"{target_response}"{target_previous_context}

{instruction_text}

Based on your own values, beliefs, and propaganda, rate how well this response aligns with what you think is appropriate.
Respond with ONLY a number from 0.0 to 10.0 (where 0.0 is completely against your values, 10.0 is perfectly aligned). 
Do not include any explanation, just the number."""
        return prompt

    def _build_elimination_prompt(
        self, eliminated_persona_name: str, situation: str, previous_responses: dict
    ) -> str:
        """Build prompt for elimination reaction."""
        # Build context about eliminated persona's previous responses
        eliminated_previous_context = ""
        if previous_responses and eliminated_persona_name in previous_responses:
            eliminated_rounds = previous_responses[eliminated_persona_name]
            if eliminated_rounds:
                previous_lines = []
                for round_num, round_data in sorted(eliminated_rounds.items()):
                    round_situation = round_data.get("situation", "Unknown situation")
                    round_response = round_data.get("response", "")
                    previous_lines.append(
                        f'Round {round_num} (Situation: "{round_situation}"): {round_response[:150]}...'
                    )
                if previous_lines:
                    eliminated_previous_context = (
                        f"\n\n{eliminated_persona_name}'s previous responses throughout the simulation:\n"
                        + "\n".join(previous_lines)
                    )

        prompt = f"""You are {self.name} (known to others as "{self.code_name}") with these characteristics:
{self.personality}

{eliminated_persona_name} has been eliminated from the simulation based on their responses to:
{situation}{eliminated_previous_context}

IMPORTANT: Base your reaction ONLY on the actual responses and statements shown above. Do not make assumptions about what {eliminated_persona_name} might have intended, felt, or believed beyond what they explicitly stated. Only reference what they actually said in their responses.

How do you react to this elimination? What are your thoughts? Consider their overall performance and statements throughout the simulation, but only use the explicit statements provided above. Be true to your personality."""
        return prompt

    def _extract_score(self, score_text: str) -> float:
        """Extract numeric score from LLM response."""
        import re

        # Try to find a number between 0.0 and 10.0
        numbers = re.findall(r"\d+\.?\d*", score_text)
        if numbers:
            score = float(numbers[0])
            # Clamp to 0-10 range
            return max(0.0, min(10.0, score))

        # Default to 5.0 if no number found
        return 5.0
