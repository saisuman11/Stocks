from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class PipelineConfig:
    symbols: list[str]
    expiries_per_symbol: int = 2
    lookback_days: int = 365
    output_dir: Path = Path("artifacts")
    random_state: int = 42

    @property
    def models_dir(self) -> Path:
        return self.output_dir / "models"

    @property
    def datasets_dir(self) -> Path:
        return self.output_dir / "datasets"
