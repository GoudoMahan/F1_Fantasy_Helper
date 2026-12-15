"""Pre-lock opening market and rank prior; sources in docs/research/2026/season-comparison.md."""

from dataclasses import dataclass

from app.domain.assets import AssetKind

# Independent of the race results file. Prices in tenths of a million.
DRIVERS = {
    "Max Verstappen": 277, "George Russell": 274, "Lando Norris": 272,
    "Oscar Piastri": 255, "Kimi Antonelli": 232, "Charles Leclerc": 228,
    "Lewis Hamilton": 225, "Isack Hadjar": 151, "Pierre Gasly": 120,
    "Carlos Sainz": 118, "Alexander Albon": 116, "Fernando Alonso": 100,
    "Lance Stroll": 80, "Oliver Bearman": 74, "Esteban Ocon": 73,
    "Nico Hulkenberg": 68, "Liam Lawson": 65, "Gabriel Bortoleto": 64,
    "Arvid Lindblad": 62, "Franco Colapinto": 62, "Sergio Perez": 60,
    "Valtteri Bottas": 59,
}
TEAMS = {
    "Mercedes": 293, "McLaren": 289, "Red Bull Racing": 282, "Ferrari": 233,
    "Alpine": 125, "Williams": 120, "Aston Martin": 103, "Haas F1 Team": 74,
    "Audi": 66, "Racing Bulls": 63, "Cadillac": 60,
}

# Sorted mean fantasy scores, not championship points. 2025 rounds 1–5 and 8–15.
PRIORS = {
    AssetKind.DRIVER: (
        34.2308, 31.4615, 23.1538, 22.6923, 16.1538, 14.4615, 11.1538,
        10.1538, 9.6154, 8.6154, 8, 5.9231, 4.3846, 4.0769, 3.7692,
        3.2308, 2.0769, 0.7692, 0.375, 0, -0.9231,
    ),
    AssetKind.CONSTRUCTOR: (
        82.0769, 46.7692, 44.4615, 37.2308, 22.0769, 18, 17.7692, 16.9231, 13.3077, 4.6923,
    ),
}
VOLATILITY = {AssetKind.DRIVER: 12.2986, AssetKind.CONSTRUCTOR: 17.978}


@dataclass(frozen=True)
class Call:
    kind: AssetKind
    price: int
    expected: float
    risk: float
    direction: int | None
    p10: float
    p90: float


def opening() -> dict[str, Call]:
    calls = {}
    for kind, market in ((AssetKind.DRIVER, DRIVERS), (AssetKind.CONSTRUCTOR, TEAMS)):
        scores = PRIORS[kind]
        values = sorted(market.values(), reverse=True)
        for name, price in market.items():
            rank = values.index(price) + (values.count(price) - 1) / 2
            x = rank * (len(scores) - 1) / (len(values) - 1)
            low = int(x)
            nxt = min(low + 1, len(scores) - 1)
            score = round(scores[low] + (scores[nxt] - scores[low]) * (x - low), 2)
            sigma = VOLATILITY[kind]
            width = sigma * 1.28155
            calls[name] = Call(
                kind, price, score, 0.15 * sigma, None, score - width, score + width,
            )
    return calls
