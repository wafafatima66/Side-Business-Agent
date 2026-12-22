"""Agents planned for later phases. Each returns a clear 'not built yet' result so the graph runs end to end."""


def _planned(phase: str, what: str):
    def run(business: str, **_) -> dict:
        return {"llm": None, "summary": f"Planned for {phase}: {what}", "items": []}

    return run


video = _planned("Phase 2", "weekly Fun Factory MP4 with the animate skill")
strategy = _planned("Phase 3", "read the metrics and suggest next week's topics")
