from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURE_COLUMNS, TARGET_COLUMN


class OptionModelTrainer:
    def __init__(self, random_state: int = 42):
        self.random_state = random_state

    def train_for_type(self, frame: pd.DataFrame, option_type: str) -> tuple[Pipeline, float]:
        subset = frame[frame["option_type"] == option_type].copy()
        if subset.empty:
            raise ValueError(f"No rows found for option_type={option_type}")

        x = subset[FEATURE_COLUMNS]
        y = subset[TARGET_COLUMN]

        x_train, x_test, y_train, y_test = train_test_split(
            x, y, test_size=0.2, random_state=self.random_state
        )

        preprocessor = ColumnTransformer(
            transformers=[("scale", StandardScaler(), FEATURE_COLUMNS)],
            remainder="drop",
        )

        model = RandomForestRegressor(
            n_estimators=300,
            max_depth=10,
            random_state=self.random_state,
            n_jobs=-1,
        )

        pipeline = Pipeline(
            steps=[
                ("preprocessor", preprocessor),
                ("model", model),
            ]
        )

        pipeline.fit(x_train, y_train)
        predictions = pipeline.predict(x_test)
        mae = mean_absolute_error(y_test, predictions)
        return pipeline, mae

    @staticmethod
    def save_model(model: Pipeline, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, path)

    @staticmethod
    def load_model(path: Path) -> Pipeline:
        return joblib.load(path)
