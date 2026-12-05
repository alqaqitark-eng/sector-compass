"""Static configuration: sector map, scope rules and runtime settings (from environment)."""
import os
from dataclasses import dataclass, field

# Sector name -> Coingecko category ids. A token can sit in several sectors.
SECTORS = {
    "AI & agents": ["artificial-intelligence", "ai-agents", "ai-applications"],
    "DePIN": ["depin"],
    "Payments": ["payment-solutions"],
    "Gaming": ["gaming", "on-chain-gaming"],
    "Infrastructure": ["infrastructure", "oracle", "privacy"],
    "Social & creators": ["socialfi", "decentralized-social-media-desoc"],
}

# All-chain Coingecko category used as the "everywhere" benchmark for each sector (narrative signal).
GLOBAL_BENCHMARK = {
    "AI & agents": "artificial-intelligence",
    "DePIN": "depin",
    "Payments": "payment-solutions",
    "Gaming": "gaming",
    "Infrastructure": "infrastructure",
    "Social & creators": "socialfi",
}

# Out of scope BY DESIGN. Tokens in these categories are removed before any number is computed:
# interest / yield / lending, liquid staking, wagering and prediction markets, leveraged derivatives,
# insurance, meme tokens and meme launchpads, tokenized securities, treasuries, credit and deposits.
EXCLUDED = [
    "gambling", "prediction-markets", "prediction-market-tools", "lending-borrowing",
    "liquid-staking", "liquid-staking-tokens", "liquid-staking-governance-tokens",
    "yield-aggregator", "yield-farming", "yield-optimizer", "yield-bearing-tokens",
    "yield-bearing-stablecoins", "yield-tokenization", "yield-tokenization-product",
    "fixed-interest", "decentralized-derivatives", "decentralized-perpetuals",
    "decentralized-options", "leveraged-token", "insurance", "midas-liquid-yield-tokens",
    "solana-meme-coins", "ai-meme-coins", "pump-fun", "pump-fun-creator",
    "tokenized-stock", "tokenized-pre-ipo-stocks", "xstocks-ecosystem", "prestocks-ecosystem", "openstock-ecosystem",
    "tokenized-exchange-traded-funds-etfs", "tokenized-exchange-traded-product-etps", "tokenized-closed-end-funds-cefs",
    "tokenized-treasuries", "tokenized-t-bills", "tokenized-money-market-fund-mmfs", "tokenized-credit",
    "tokenized-private-credit", "tokenized-bank-deposit", "tokenized-non-us-government-securities",
    "us-treasury-backed-stablecoin", "trading-card-rwa-platform",
]
# Individual tokens removed after manual review (meme launchpad token; lending / yield-staking models).
EXCLUDED_IDS = {"pump-fun", "credible-finance", "access-protocol", "solayer"}  # solayer: restaking
# Name / id screen for tokens Coingecko has not categorised yet: staking and yield receipts,
# perp-LP and lending receipts, prize-savings, and bridged / wrapped copies of other chains' assets
# (not Solana projects). Applied to "id + name", case-insensitive.
EXCLUDED_PATTERNS = [
    r"stak(ed|ing)", r"yield", r"perp", r"\blend", r"\bborrow", r"\bprize\b", r"liquidity[- ]provider",
    r"strategy[- ]token", r"\bbridged\b", r"\bwrapped\b", r"sollet",
]
STABLE_CATEGORY = "stablecoins"
BASE_IDS = {"solana", "wrapped-solana"}
ECOSYSTEM_CATEGORY = "solana-ecosystem"


@dataclass
class Settings:
    api_key: str = field(default_factory=lambda: os.environ.get("COINGECKO_API_KEY", "").strip())
    plan: str = field(default_factory=lambda: os.environ.get("COINGECKO_PLAN", "demo").strip().lower())
    max_pages: int = field(default_factory=lambda: int(os.environ.get("CG_MAX_PAGES", "4")))
    cache_ttl: int = field(default_factory=lambda: int(os.environ.get("CG_CACHE_TTL", "21600")))
    solana_only: bool = field(default_factory=lambda: os.environ.get("SOLANA_ONLY", "1") != "0")
    history_days: int = field(default_factory=lambda: int(os.environ.get("HISTORY_DAYS", "120")))
    constituents_per_sector: int = field(default_factory=lambda: int(os.environ.get("CONSTITUENTS", "8")))
    budget: int = field(default_factory=lambda: int(os.environ.get("CG_BUDGET", "0")))  # seconds, 0 = no limit

    @property
    def pause(self) -> float:
        env = os.environ.get("CG_PAUSE")
        return float(env) if env else (0.25 if self.api_key else 6.0)

    @property
    def base_url(self) -> str:
        if self.api_key and self.plan == "pro":
            return "https://pro-api.coingecko.com/api/v3"
        return "https://api.coingecko.com/api/v3"

    @property
    def headers(self) -> dict:
        if not self.api_key:
            return {}
        return {"x-cg-pro-api-key" if self.plan == "pro" else "x-cg-demo-api-key": self.api_key}
