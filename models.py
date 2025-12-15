"""LLM model wrapper for Ollama."""

from typing import Optional
import httpx


class LLMModel:
    """Wrapper around Ollama API for running local LLM models."""

    def __init__(
        self,
        model_name: str,
        base_url: str = "http://localhost:11434",
        timeout: float = 300.0,
    ):
        """
        Initialize the LLM model using Ollama.

        Args:
            model_name: Name of the Ollama model (e.g., "llama3", "mistral", "phi3")
            base_url: Base URL for Ollama API (default: http://localhost:11434)
            timeout: Request timeout in seconds
        """
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.client = httpx.Client(base_url=self.base_url, timeout=timeout)

    def generate(
        self,
        prompt: str,
        stop: Optional[list[str]] = None,
    ) -> str:
        """
        Generate text from a prompt using Ollama.

        Args:
            prompt: Input prompt
            stop: List of stop sequences

        Returns:
            Generated text
        """
        try:
            response = self.client.post(
                "/api/generate",
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "stop": stop or [],
                    },
                },
            )
            response.raise_for_status()
            result = response.json()
            return result.get("response", "").strip()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ValueError(
                    f"Model '{self.model_name}' not found. "
                    f"Make sure you've pulled it with: ollama pull {self.model_name}"
                )
            raise
        except httpx.ConnectError:
            raise ConnectionError(
                f"Could not connect to Ollama at {self.base_url}. "
                "Make sure Ollama is running: ollama serve"
            )

    def __del__(self):
        """Cleanup model resources."""
        if hasattr(self, "client"):
            self.client.close()
