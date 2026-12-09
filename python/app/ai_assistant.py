import json
import urllib.request
from dataclasses import asdict, dataclass


@dataclass
class AiSuggestion:
    code: str
    title: str
    description: str
    approved: bool = False


class PublishingAssistant:
    """Deterministic QA plus optional Ollama local model assistance."""

    def suggestions(self, xml: str, qa_findings: list[dict], use_ollama: bool = False,
                     model: str = "llama3.2") -> list[dict]:
        suggestions = []
        for finding in qa_findings:
            suggestions.append(AiSuggestion(
                finding["code"],
                f"Review {finding['code'].replace('_', ' ').lower()}",
                finding["message"],
            ))

        if use_ollama:
            prompt = (
                "You are a publishing QA assistant. Return concise JSON suggestions only. "
                "Never modify XML. Findings: " + json.dumps(qa_findings)
            )
            try:
                payload = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
                request = urllib.request.Request(
                    "http://127.0.0.1:11434/api/generate",
                    data=payload,
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(request, timeout=8) as response:
                    result = json.loads(response.read().decode("utf-8"))
                suggestions.append(AiSuggestion(
                    "OLLAMA_RESPONSE", "Local AI review", result.get("response", "")[:2000]
                ))
            except Exception as exc:
                suggestions.append(AiSuggestion(
                    "OLLAMA_UNAVAILABLE", "Local AI unavailable",
                    f"Ollama could not be reached: {exc}",
                ))
        return [asdict(item) for item in suggestions]
