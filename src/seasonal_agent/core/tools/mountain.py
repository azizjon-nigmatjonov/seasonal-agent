"""What is happening and where to go."""

from .base import Level, PlaceKind, backend, guard, mcp


@mcp.tool()
@guard
async def mountain_today(resort: str = "amirsoy") -> dict:
    """What matters before leaving home: live alerts (closures, weather, road) with how many
    people confirmed them, shared rides and meetups, fresh news, and the resort's phone and hours.
    Start here for "is Amirsoy open?" or "should I go today?". An unconfirmed alert is one
    person's report. No alert does NOT mean the resort is open: give the resort's phone."""
    q = """query($resort: String!) { mountainToday(resort: $resort) {
      alerts { title text severity status confirmations needed createdAt expiresAt }
      meetups { id kind title startsAt seatsLeft shareUzs }
      news { id title summary publishedAt }
      resort } }"""
    return (await backend().graphql(q, resort=resort))["mountainToday"]


@mcp.tool()
@guard
async def trails(level: Level | None = None, resort: str = "amirsoy") -> list:
    """The resort's numbered trails: colour (green easiest, blue, red hardest), length, height
    difference and average gradient. The number is a name, not a difficulty score."""
    q = """query($resort: String!, $level: String) { trails(resort: $resort, level: $level) {
      number name level lengthM dropM gradientPct desc note } }"""
    return (await backend().graphql(q, resort=resort, level=level))["trails"]


@mcp.tool()
@guard
async def prices(resort: str = "amirsoy") -> dict | str:
    """Official prices: ski pass, rental, ski academy lessons, parking, with the season they are
    from. Always pass on the season and the warning."""
    data = await backend().graphql("query($r: String!) { prices(resort: $r) }", r=resort)
    return data["prices"] or f"No prices collected for {resort}."


@mcp.tool()
@guard
async def resort_info(resort: str = "amirsoy") -> dict | str:
    """Facts about a resort (amirsoy, chimgan, beldersay): height, lifts, phones, hours, webcams,
    how to get there."""
    data = await backend().graphql("query($r: String!) { resort(slug: $r) }", r=resort)
    return data["resort"] or f"{resort} is not in the guide."


@mcp.tool()
@guard
async def places(kind: PlaceKind | None = None) -> list:
    """Shops and rentals in Uzbekistan: where to rent, buy or repair gear, with contacts."""
    q = """query($kind: String) { places(kind: $kind) {
      name kinds where area about phone telegram instagram website hours } }"""
    return (await backend().graphql(q, kind=kind))["places"]


@mcp.tool()
@guard
async def communities() -> list:
    """Telegram and Instagram channels and chats of skiers, snowboarders, shops and resorts."""
    q = "{ channels { network handle name type members about url } }"
    return (await backend().graphql(q))["channels"]
