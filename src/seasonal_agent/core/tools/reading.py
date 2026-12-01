"""Articles riders wrote and approved, and what is being debated now."""

from .base import Category, Discipline, Language, Limit, backend, guard, mcp

_CARD = "id title summary category lang resort author publishedAt approvals"


@mcp.tool()
@guard
async def search_articles(
    query: str | None = None,
    category: Category | None = None,
    lang: Language | None = None,
    limit: Limit = 5,
) -> dict:
    """Approved articles. `query` is matched in the title and text, so use one or two words in
    the language people would write in; try Uzbek, Russian and English if nothing is found."""
    q = f"""query($q: String, $c: String, $l: String, $n: Int!) {{
      articles(q: $q, category: $c, lang: $l, limit: $n) {{ total items {{ {_CARD} }} }} }}"""
    return (await backend().graphql(q, q=query, c=category, l=lang, n=limit))["articles"]


@mcp.tool()
@guard
async def read_article(article_id: int) -> dict | str:
    """One article or debate in full, with its votes and source."""
    q = f"""query($id: Int!) {{ article(id: $id) {{
      {_CARD} status rejections needed debateEndsAt text sourceUrl }} }}"""
    return (await backend().graphql(q, id=article_id))["article"] or "No such article."


@mcp.tool()
@guard
async def debates(limit: Limit = 5) -> list:
    """Submissions people are voting on now. Not yet facts: say so."""
    q = """query($n: Int!) { debates(limit: $n) {
      id title summary category approvals rejections needed debateEndsAt } }"""
    return (await backend().graphql(q, n=limit))["debates"]


@mcp.tool()
@guard
async def similar_content(text: str) -> list:
    """Articles and debates that resemble a text: is this already on Seasonal?"""
    q = "query($t: String!) { similarContent(text: $t) { id title summary status } }"
    return (await backend().graphql(q, t=text))["similarContent"]


@mcp.tool()
@guard
async def gear_checklist(discipline: Discipline | None = None) -> list:
    """What to wear and take, what beginners should rent, and how to choose it."""
    q = "query($d: String) { gear(discipline: $d) { name need how tip disciplines } }"
    return (await backend().graphql(q, d=discipline))["gear"]
