"""Official source connectors routing strictly through M5 POST /fetch."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote_plus

import httpx

from backend.scouts.schemas import RawScoutItem
from backend.shared.config import BaseServiceSettings, get_settings
from backend.shared.logging import debug_log


class M5ProxyClient:
    """Thin wrapper routing every scout HTTP fetch exclusively via M5 Tool Layer."""

    def __init__(
        self,
        *,
        settings: BaseServiceSettings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._http = http_client

    @property
    def settings(self) -> BaseServiceSettings:
        return self._settings

    async def fetch_via_m5(
        self,
        url: str,
        *,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        endpoint = f"{self._settings.m5_tools_url.rstrip('/')}/fetch"
        body: dict[str, Any] = {
            "url": url,
            "method": method,
            "headers": headers or {},
            "check_robots": True,
        }
        if json_body is not None:
            body["json_body"] = json_body
        if self._http is not None:
            resp = await self._http.post(endpoint, json=body, timeout=20.0)
        else:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(endpoint, json=body)
        resp.raise_for_status()
        payload = resp.json()
        if not payload.get("success"):
            raise RuntimeError(payload.get("message", "M5 fetch failed"))
        return payload["data"]


async def scout_hackernews(
    proxy: M5ProxyClient,
    *,
    query: str,
    limit: int,
) -> list[RawScoutItem]:
    """Fetch Show HN / Ask HN items concurrently via official Hacker News Firebase API."""
    now_iso = datetime.now(UTC).isoformat()
    stories_data = await proxy.fetch_via_m5(
        "https://hacker-news.firebaseio.com/v0/showstories.json"
    )
    ids = (stories_data.get("json_data") or [])[:limit]
    items: list[RawScoutItem] = []
    q_low = query.strip().lower()
    sem = asyncio.Semaphore(5)

    async def _fetch_story(story_id: Any) -> tuple[Any, dict[str, Any]]:
        async with sem:
            data = await proxy.fetch_via_m5(
                f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json"
            )
            return story_id, data

    responses = await asyncio.gather(
        *[_fetch_story(sid) for sid in ids],
        return_exceptions=True,
    )

    for sid, res in zip(ids, responses, strict=False):
        if isinstance(res, BaseException):
            debug_log(
                "M4_SCOUTS",
                "HN_ITEM_ERR",
                "Skipped failed HackerNews story fetch",
                debug=proxy.settings.debug,
                story_id=sid,
                error=str(res),
            )
            continue
        story_id, item_data = res
        obj = item_data.get("json_data") or {}
        title = str(obj.get("title") or "").strip()
        text = str(obj.get("text") or "").strip()
        combined = f"{title}. {text}".strip()
        if q_low and q_low not in combined.lower():
            continue
        if not title:
            continue
        ts = obj.get("time")
        pub_iso = (
            datetime.fromtimestamp(int(ts), tz=UTC).date().isoformat()
            if ts is not None
            else None
        )
        items.append(
            RawScoutItem(
                external_id=f"hn_{story_id}",
                platform="hackernews",
                title=title,
                summary=title,
                url=str(obj.get("url") or f"https://news.ycombinator.com/item?id={story_id}"),
                published_at=pub_iso,
                fetched_at=now_iso,
                raw_text=combined,
                niche_hints=["startup", "devtools"],
                stage="launched",
            )
        )
    debug_log(
        "M4_SCOUTS",
        "HN_DONE",
        "Completed concurrent HackerNews scout",
        debug=proxy.settings.debug,
        candidate_ids=len(ids),
        matched=len(items),
    )
    return items


async def scout_github(
    proxy: M5ProxyClient,
    *,
    query: str,
    limit: int,
) -> list[RawScoutItem]:
    """Fetch public repositories via official GitHub REST API (authenticated when token set)."""
    now_iso = datetime.now(UTC).isoformat()
    search_q = quote_plus(query.strip() or "(developer OR devops OR saas OR tooling) stars:>50")
    url = f"https://api.github.com/search/repositories?q={search_q}&sort=stars&per_page={limit}"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    gh_token = proxy.settings.github_token.strip()
    if gh_token:
        headers["Authorization"] = f"Bearer {gh_token}"
    res = await proxy.fetch_via_m5(url, headers=headers)
    repos = (res.get("json_data") or {}).get("items") or []
    items: list[RawScoutItem] = []
    for repo in repos[:limit]:
        name = str(repo.get("full_name") or repo.get("name") or "").strip()
        desc = str(repo.get("description") or "").strip()
        if not name:
            continue
        topics = [str(t) for t in (repo.get("topics") or [])[:5]]
        pub_raw = str(repo.get("created_at") or "")[:10] or None
        items.append(
            RawScoutItem(
                external_id=f"gh_{repo.get('id', name)}",
                platform="github",
                title=name,
                summary=desc or name,
                url=str(repo.get("html_url") or f"https://github.com/{name}"),
                published_at=pub_raw,
                fetched_at=now_iso,
                raw_text=f"{name}: {desc}. Topics: {', '.join(topics)}",
                niche_hints=topics or ["opensource"],
                stage="launched",
            )
        )
    return items


async def scout_reddit(
    proxy: M5ProxyClient,
    *,
    query: str,
    limit: int,
) -> list[RawScoutItem]:
    """Fetch community problem/idea posts via Reddit public JSON API through M5."""
    now_iso = datetime.now(UTC).isoformat()
    q_part = quote_plus(query.strip() or "startup idea pain problem")
    url = (
        f"https://www.reddit.com/r/SaaS+startups+sideproject/search.json"
        f"?q={q_part}&restrict_sr=1&sort=new&limit={limit}"
    )
    res = await proxy.fetch_via_m5(url)
    children = ((res.get("json_data") or {}).get("data") or {}).get("children") or []
    items: list[RawScoutItem] = []
    for child in children[:limit]:
        post = child.get("data") or {}
        title = str(post.get("title") or "").strip()
        selftext = str(post.get("selftext") or "").strip()
        if not title:
            continue
        permalink = str(post.get("permalink") or "")
        created_utc = post.get("created_utc")
        pub_iso = (
            datetime.fromtimestamp(float(created_utc), tz=UTC).date().isoformat()
            if created_utc is not None
            else None
        )
        items.append(
            RawScoutItem(
                external_id=f"rd_{post.get('id', len(items))}",
                platform="reddit",
                title=title,
                summary=title,
                url=f"https://www.reddit.com{permalink}" if permalink else str(post.get("url", "")),
                published_at=pub_iso,
                fetched_at=now_iso,
                raw_text=f"{title}. {selftext}".strip(),
                niche_hints=[str(post.get("subreddit") or "saas").lower()],
            )
        )
    return items


async def scout_yc_directory(
    proxy: M5ProxyClient,
    *,
    query: str,
    limit: int,
    max_pages: int = 5,
) -> list[RawScoutItem]:
    """Fetch public Y Combinator directory JSON snapshot across pages via M5 allow-list."""
    now_iso = datetime.now(UTC).isoformat()
    items: list[RawScoutItem] = []
    seen_ids: set[str] = set()
    q_low = query.strip().lower()
    pages_fetched = 0

    for page in range(1, max_pages + 1):
        res = await proxy.fetch_via_m5(f"https://api.ycombinator.com/v0.1/companies?page={page}")
        pages_fetched += 1
        data = res.get("json_data") or {}
        companies = data.get("companies") or []
        if not companies:
            break
        for comp in companies:
            name = str(comp.get("name") or "").strip()
            one_liner = str(comp.get("oneLiner") or comp.get("description") or "").strip()
            long_desc = str(comp.get("longDescription") or "").strip()
            industries = [str(ind) for ind in (comp.get("industries") or [])[:4] if ind]
            combined = f"{name}. {one_liner}. {long_desc}".strip(" .")
            if q_low and q_low not in combined.lower():
                continue
            if not name:
                continue
            ext_id = f"yc_{comp.get('id', name.lower())}"
            if ext_id in seen_ids:
                continue
            seen_ids.add(ext_id)
            niche_hints = [str(t).lower() for t in ((comp.get("tags") or []) + industries)[:4]]
            items.append(
                RawScoutItem(
                    external_id=ext_id,
                    platform="yc_directory",
                    title=name,
                    summary=one_liner or name,
                    url=str(comp.get("url") or f"https://www.ycombinator.com/companies/{name}"),
                    published_at=None,
                    fetched_at=now_iso,
                    raw_text=combined,
                    niche_hints=niche_hints or ["startup"],
                    stage=str(comp.get("status") or "launched").lower(),
                )
            )
            if len(items) >= limit:
                break
        if len(items) >= limit or not data.get("nextPage"):
            break

    debug_log(
        "M4_SCOUTS",
        "YC_DONE",
        "Completed paginated YC directory scout",
        debug=proxy.settings.debug,
        pages=pages_fetched,
        matched=len(items),
    )
    return items


async def scout_producthunt(
    proxy: M5ProxyClient,
    *,
    query: str,
    limit: int,
) -> list[RawScoutItem]:
    """Fetch official Product Hunt GraphQL API v2 launches (soft-skips if unconfigured)."""
    token = proxy.settings.producthunt_token.strip()
    if not token:
        debug_log(
            "M4_SCOUTS",
            "PH_SKIP",
            "PRODUCTHUNT_TOKEN unconfigured; skipping Product Hunt connector cleanly",
            debug=proxy.settings.debug,
        )
        return []

    now_iso = datetime.now(UTC).isoformat()
    gql_query = (
        "query($first: Int!) { "
        "posts(first: $first, order: VOTES) { "
        "edges { node { id name tagline description url createdAt "
        "topics(first: 4) { edges { node { name } } } } } "
        "} }"
    )
    res = await proxy.fetch_via_m5(
        "https://api.producthunt.com/v2/api/graphql",
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        json_body={"query": gql_query, "variables": {"first": min(50, max(limit * 2, limit))}},
    )
    edges = (((res.get("json_data") or {}).get("data") or {}).get("posts") or {}).get("edges") or []
    items: list[RawScoutItem] = []
    q_low = query.strip().lower()
    for edge in edges:
        node = (edge or {}).get("node") or {}
        name = str(node.get("name") or "").strip()
        tagline = str(node.get("tagline") or "").strip()
        desc = str(node.get("description") or "").strip()
        combined = f"{name}. {tagline}. {desc}".strip()
        if q_low and q_low not in combined.lower():
            continue
        if not name:
            continue
        topics = [
            str(((t or {}).get("node") or {}).get("name") or "").lower()
            for t in ((node.get("topics") or {}).get("edges") or [])
        ]
        topics = [t for t in topics if t]
        pub_raw = str(node.get("createdAt") or "")[:10] or None
        items.append(
            RawScoutItem(
                external_id=f"ph_{node.get('id', name.lower())}",
                platform="producthunt",
                title=name,
                summary=tagline or name,
                url=str(node.get("url") or "https://www.producthunt.com"),
                published_at=pub_raw,
                fetched_at=now_iso,
                raw_text=combined,
                niche_hints=topics[:4] or ["startup"],
                stage="launched",
            )
        )
        if len(items) >= limit:
            break
    return items


CONNECTOR_REGISTRY = {
    "hn": scout_hackernews,
    "hackernews": scout_hackernews,
    "github": scout_github,
    "reddit": scout_reddit,
    "yc": scout_yc_directory,
    "yc_directory": scout_yc_directory,
    "producthunt": scout_producthunt,
    "ph": scout_producthunt,
}
