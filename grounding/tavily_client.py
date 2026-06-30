"""Tavily live-web grounding. Returns a list of {title, url, content} results.

Degrades gracefully: no key or any error -> [] (the caller then marks the card
ungrounded, which the scorecard treats as a follow-up rather than a closed loop).
"""
import config


def search(query: str, max_results: int = 5) -> list:
    if not config.TAVILY_API_KEY:
        return []
    try:
        from tavily import TavilyClient

        client = TavilyClient(api_key=config.TAVILY_API_KEY)
        resp = client.search(
            query=query, max_results=max_results, search_depth="advanced"
        )
        return resp.get("results", []) or []
    except Exception:
        return []


def format_results(results: list, max_chars: int = 600) -> str:
    """Compact, citation-friendly context block for the model."""
    lines = []
    for i, r in enumerate(results, 1):
        title = r.get("title", "").strip()
        url = r.get("url", "").strip()
        content = (r.get("content", "") or "").strip().replace("\n", " ")
        lines.append(f"[{i}] {title}\n    URL: {url}\n    {content[:max_chars]}")
    return "\n".join(lines)


def primary_source(results: list) -> str:
    """A single inline source string for the card."""
    if not results:
        return ""
    top = results[0].get("url", "").strip()
    extra = len(results) - 1
    return top + (f"  (+{extra} more live source{'s' if extra != 1 else ''})" if extra > 0 else "")
