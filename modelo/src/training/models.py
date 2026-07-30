"""
training/models.py
Definición y configuración de todos los modelos ML del proyecto.
XGBoost, LightGBM, RandomForest, CatBoost, Ensemble y LSTM opcional.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from loguru import logger

from src.utils.helpers import load_config


# ─────────────────────────────────────────────────────────────
# FACTORY DE MODELOS
# ─────────────────────────────────────────────────────────────

def build_xgboost_model(config: Dict, horizon: int = 7) -> Any:
    """Construye un modelo XGBoost para el horizonte dado."""
    from xgboost import XGBRegressor

    cfg = config.get("models", {}).get("xgboost", {})
    seed = config.get("project", {}).get("seed", 42)

    model = XGBRegressor(
        n_estimators=cfg.get("n_estimators", 500),
        max_depth=cfg.get("max_depth", 6),
        learning_rate=cfg.get("learning_rate", 0.05),
        subsample=cfg.get("subsample", 0.8),
        colsample_bytree=cfg.get("colsample_bytree", 0.8),
        reg_alpha=cfg.get("reg_alpha", 0.1),
        reg_lambda=cfg.get("reg_lambda", 1.0),
        min_child_weight=cfg.get("min_child_weight", 5),
        tree_method=cfg.get("tree_method", "hist"),
        early_stopping_rounds=cfg.get("early_stopping_rounds", 50),
        random_state=seed,
        n_jobs=-1,
        verbosity=0,
    )
    logger.debug(f"XGBoost model construido (horizonte={horizon}d)")
    return model


def build_lightgbm_model(config: Dict, horizon: int = 7) -> Any:
    """Construye un modelo LightGBM para el horizonte dado."""
    from lightgbm import LGBMRegressor

    cfg = config.get("models", {}).get("lightgbm", {})
    seed = config.get("project", {}).get("seed", 42)

    model = LGBMRegressor(
        n_estimators=cfg.get("n_estimators", 500),
        max_depth=cfg.get("max_depth", 6),
        learning_rate=cfg.get("learning_rate", 0.05),
        num_leaves=cfg.get("num_leaves", 31),
        subsample=cfg.get("subsample", 0.8),
        colsample_bytree=cfg.get("colsample_bytree", 0.8),
        reg_alpha=cfg.get("reg_alpha", 0.1),
        reg_lambda=cfg.get("reg_lambda", 1.0),
        min_child_samples=cfg.get("min_child_samples", 20),
        random_state=seed,
        n_jobs=-1,
        verbose=-1,
    )
    logger.debug(f"LightGBM model construido (horizonte={horizon}d)")
    return model


def build_random_forest_model(config: Dict, horizon: int = 7) -> Any:
    """Construye un modelo Random Forest para el horizonte dado."""
    from sklearn.ensemble import RandomForestRegressor

    cfg = config.get("models", {}).get("random_forest", {})
    seed = config.get("project", {}).get("seed", 42)

    model = RandomForestRegressor(
        n_estimators=cfg.get("n_estimators", 300),
        max_depth=cfg.get("max_depth", 12),
        min_samples_split=cfg.get("min_samples_split", 10),
        min_samples_leaf=cfg.get("min_samples_leaf", 5),
        max_features=cfg.get("max_features", 0.7),
        n_jobs=-1,
        random_state=seed,
    )
    logger.debug(f"RandomForest model construido (horizonte={horizon}d)")
    return model


def build_catboost_model(config: Dict, horizon: int = 7) -> Any:
    """Construye un modelo CatBoost para el horizonte dado."""
    from catboost import CatBoostRegressor

    cfg = config.get("models", {}).get("catboost", {})
    seed = config.get("project", {}).get("seed", 42)

    model = CatBoostRegressor(
        iterations=cfg.get("iterations", 500),
        depth=cfg.get("depth", 6),
        learning_rate=cfg.get("learning_rate", 0.05),
        l2_leaf_reg=cfg.get("l2_leaf_reg", 3.0),
        random_seed=seed,
        verbose=cfg.get("verbose", 0),
        allow_writing_files=False,
    )
    logger.debug(f"CatBoost model construido (horizonte={horizon}d)")
    return model


# ─────────────────────────────────────────────────────────────
# MODELO LSTM (OPCIONAL)
# ─────────────────────────────────────────────────────────────

class LSTMModel:
    """
    Modelo LSTM para series temporales de humedad del suelo.
    Wrapper que integra con la API de sklearn para compatibilidad.
    """

    def __init__(
        self,
        input_size: int,
        hidden_size: int = 128,
        num_layers: int = 2,
        dropout: float = 0.2,
        sequence_length: int = 60,
        batch_size: int = 64,
        epochs: int = 100,
        learning_rate: float = 0.001,
        device: str = "auto",
    ):
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.dropout = dropout
        self.sequence_length = sequence_length
        self.batch_size = batch_size
        self.epochs = epochs
        self.learning_rate = learning_rate
        self.model_ = None
        self.scaler_X_ = None
        self.scaler_y_ = None

        if device == "auto":
            import torch
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device

        logger.info(f"LSTM configurado — device: {self.device}")

    def _build_network(self):
        """Construye la red LSTM."""
        import torch
        import torch.nn as nn

        class LSTMNet(nn.Module):
            def __init__(self, input_size, hidden_size, num_layers, dropout):
                super().__init__()
                self.lstm = nn.LSTM(
                    input_size=input_size,
                    hidden_size=hidden_size,
                    num_layers=num_layers,
                    dropout=dropout if num_layers > 1 else 0,
                    batch_first=True,
                )
                self.dropout = nn.Dropout(dropout)
                self.fc1 = nn.Linear(hidden_size, 64)
                self.fc2 = nn.Linear(64, 1)
                self.relu = nn.ReLU()

            def forward(self, x):
                out, _ = self.lstm(x)
                out = out[:, -1, :]  # último timestep
                out = self.dropout(out)
                out = self.relu(self.fc1(out))
                out = self.fc2(out)
                return out.squeeze()

        return LSTMNet(
            self.input_size, self.hidden_size, self.num_layers, self.dropout
        ).to(self.device)

    def _create_sequences(
        self, X: np.ndarray, y: Optional[np.ndarray] = None
    ) -> Tuple:
        """Crea secuencias de longitud fija para LSTM."""
        import torch

        sequences_X = []
        sequences_y = []

        for i in range(len(X) - self.sequence_length):
            seq = X[i: i + self.sequence_length]
            sequences_X.append(seq)
            if y is not None:
                sequences_y.append(y[i + self.sequence_length])

        X_seq = torch.FloatTensor(np.array(sequences_X)).to(self.device)
        if y is not None:
            y_seq = torch.FloatTensor(np.array(sequences_y)).to(self.device)
            return X_seq, y_seq
        return X_seq, None

    def fit(
        self,
        X: np.ndarray,
        y: np.ndarray,
        X_val: Optional[np.ndarray] = None,
        y_val: Optional[np.ndarray] = None,
        sample_weight: Optional[np.ndarray] = None,
    ) -> "LSTMModel":
        """Entrena el modelo LSTM."""
        import torch
        import torch.nn as nn
        from sklearn.preprocessing import StandardScaler

        logger.info(f"Entrenando LSTM: {self.epochs} épocas, seq_len={self.sequence_length}")

        # Scaling
        self.scaler_X_ = StandardScaler()
        self.scaler_y_ = StandardScaler()
        X_scaled = self.scaler_X_.fit_transform(X)
        y_scaled = self.scaler_y_.fit_transform(y.reshape(-1, 1)).ravel()

        # Crear secuencias
        X_seq, y_seq = self._create_sequences(X_scaled, y_scaled)

        # Modelo y optimizador
        self.model_ = self._build_network()
        optimizer = torch.optim.Adam(self.model_.parameters(), lr=self.learning_rate)
        criterion = nn.MSELoss()
        scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
            optimizer, patience=10, factor=0.5, verbose=False
        )

        # Dataset
        from torch.utils.data import TensorDataset, DataLoader
        dataset = TensorDataset(X_seq, y_seq)
        dataloader = DataLoader(dataset, batch_size=self.batch_size, shuffle=False)

        # Entrenamiento
        best_loss = float("inf")
        patience_counter = 0
        patience = 20

        for epoch in range(self.epochs):
            self.model_.train()
            epoch_loss = 0

            for batch_X, batch_y in dataloader:
                optimizer.zero_grad()
                predictions = self.model_(batch_X)
                loss = criterion(predictions, batch_y)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model_.parameters(), 1.0)
                optimizer.step()
                epoch_loss += loss.item()

            avg_loss = epoch_loss / len(dataloader)
            scheduler.step(avg_loss)

            # Early stopping
            if avg_loss < best_loss:
                best_loss = avg_loss
                patience_counter = 0
            else:
                patience_counter += 1

            if patience_counter >= patience:
                logger.info(f"Early stopping en época {epoch + 1}")
                break

            if (epoch + 1) % 10 == 0:
                logger.debug(f"LSTM Época {epoch + 1}/{self.epochs} — Loss: {avg_loss:.4f}")

        logger.info(f"LSTM entrenado — mejor loss: {best_loss:.4f}")
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Genera predicciones."""
        import torch

        if self.model_ is None:
            raise RuntimeError("Llama a fit() primero.")

        X_scaled = self.scaler_X_.transform(X)
        X_seq, _ = self._create_sequences(X_scaled)

        self.model_.eval()
        with torch.no_grad():
            predictions_scaled = self.model_(X_seq).cpu().numpy()

        # Rellenar primeras observaciones sin secuencia
        pad = np.full(self.sequence_length, np.nan)
        predictions_scaled = np.concatenate([pad, predictions_scaled])

        predictions = self.scaler_y_.inverse_transform(
            predictions_scaled.reshape(-1, 1)
        ).ravel()

        # Forward fill los NaN del padding
        mask = np.isnan(predictions)
        if mask.any():
            first_valid = np.argmin(mask[mask.argmin():]) + mask.argmin()
            predictions[:first_valid] = predictions[first_valid]

        return predictions


# ─────────────────────────────────────────────────────────────
# ENSEMBLE
# ─────────────────────────────────────────────────────────────

class WeightedEnsemble:
    """
    Ensemble ponderado de modelos.
    Los pesos se determinan por el rendimiento en validación.
    """

    def __init__(
        self,
        models: Dict[str, Any],
        weights: Optional[Dict[str, float]] = None,
    ):
        """
        Args:
            models: Diccionario {nombre: modelo_entrenado}.
            weights: Pesos opcionales {nombre: peso}. Si None, pesos iguales.
        """
        self.models = models
        if weights is None:
            n = len(models)
            self.weights = {name: 1.0 / n for name in models}
        else:
            total = sum(weights.values())
            self.weights = {k: v / total for k, v in weights.items()}
        logger.info(f"Ensemble con {len(models)} modelos: {list(models.keys())}")

    def predict(self, X: np.ndarray) -> np.ndarray:
        """Predicción como promedio ponderado."""
        predictions = {}
        for name, model in self.models.items():
            try:
                predictions[name] = model.predict(X)
            except Exception as e:
                logger.warning(f"Error en predicción de {name}: {e}")

        if not predictions:
            raise RuntimeError("Ningún modelo del ensemble pudo hacer predicciones.")

        # Promedio ponderado
        ensemble_pred = np.zeros(len(list(predictions.values())[0]))
        for name, pred in predictions.items():
            w = self.weights.get(name, 1.0 / len(predictions))
            ensemble_pred += w * pred

        return ensemble_pred

    def update_weights_from_rmse(self, rmse_scores: Dict[str, float]) -> None:
        """
        Actualiza pesos inversamente proporcionales al RMSE.
        Mejor modelo (menor RMSE) → mayor peso.

        Args:
            rmse_scores: Diccionario {nombre: rmse}.
        """
        inverse_rmse = {k: 1.0 / (v + 1e-10) for k, v in rmse_scores.items()}
        total = sum(inverse_rmse.values())
        self.weights = {k: v / total for k, v in inverse_rmse.items()}

        logger.info("Pesos del ensemble actualizados:")
        for name, w in sorted(self.weights.items(), key=lambda x: -x[1]):
            logger.info(f"  {name}: {w:.3f}")

    def get_individual_predictions(self, X: np.ndarray) -> Dict[str, np.ndarray]:
        """Retorna predicciones individuales de cada modelo."""
        return {name: model.predict(X) for name, model in self.models.items()}


# ─────────────────────────────────────────────────────────────
# CLASIFICADOR DE ESTADO DEL CULTIVO
# ─────────────────────────────────────────────────────────────

class CropStateClassifier:
    """
    Clasifica el estado del cultivo en categorías de riego.
    Usa umbrales físicos y predicciones de humedad.
    """

    IRRIGATION_CLASSES = {
        0: "ahorro",
        1: "equilibrio",
        2: "normal",
        3: "intensivo",
    }

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or load_config()
        thresholds = self.config["irrigation"]["thresholds"]
        self.threshold_ahorro = thresholds["ahorro"]       # > este = ahorro
        self.threshold_equil = thresholds["equilibrio"]    # > este = equilibrio
        self.threshold_normal = thresholds["normal"]       # > este = normal
        # < threshold_normal = intensivo

        # Clasificador de ML (opcional, para aprender de datos históricos)
        from sklearn.ensemble import GradientBoostingClassifier
        self.ml_classifier = GradientBoostingClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.05,
            random_state=42,
        )
        self.ml_fitted = False

    def humidity_to_class(self, humidity_mm: Union[float, np.ndarray]) -> np.ndarray:
        """
        Convierte humedad del suelo a clase de riego usando umbrales físicos.

        Args:
            humidity_mm: Humedad en mm (escalar o array).

        Returns:
            Array de clases enteras.
        """
        h = np.atleast_1d(np.asarray(humidity_mm, dtype=float))
        classes = np.full(len(h), 3, dtype=int)  # default: intensivo
        classes[h > self.threshold_normal] = 2    # normal
        classes[h > self.threshold_equil] = 1     # equilibrio
        classes[h > self.threshold_ahorro] = 0    # ahorro
        return classes

    def predict_irrigation_class(
        self,
        humidity_array: np.ndarray,
        extra_features: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """
        Predice la clase de riego. Si hay clasificador ML ajustado, lo combina.

        Args:
            humidity_array: Array de humedad (principal predictor).
            extra_features: Features adicionales para el clasificador ML.

        Returns:
            Array de clases de riego (0-3).
        """
        # Método basado en umbrales (siempre disponible)
        threshold_classes = self.humidity_to_class(humidity_array)

        # Si hay clasificador ML y features adicionales
        if self.ml_fitted and extra_features is not None:
            ml_classes = self.ml_classifier.predict(extra_features)
            # Combinar: 70% ML, 30% umbrales físicos
            # Conversión a probabilidades para votación suave
            combined = np.round(0.7 * ml_classes + 0.3 * threshold_classes).astype(int)
            combined = np.clip(combined, 0, 3)
            return combined

        return threshold_classes

    def class_to_name(self, class_idx: Union[int, np.ndarray]) -> Union[str, List[str]]:
        """Convierte índice de clase a nombre."""
        if np.isscalar(class_idx):
            return self.IRRIGATION_CLASSES.get(int(class_idx), "desconocido")
        return [self.IRRIGATION_CLASSES.get(int(c), "desconocido") for c in class_idx]

    def fit_ml_classifier(
        self,
        X: np.ndarray,
        humidity: np.ndarray,
    ) -> "CropStateClassifier":
        """Entrena el clasificador ML con datos históricos."""
        y_classes = self.humidity_to_class(humidity)
        self.ml_classifier.fit(X, y_classes)
        self.ml_fitted = True
        logger.info("Clasificador ML de estado del cultivo entrenado.")
        return self


# ─────────────────────────────────────────────────────────────
# FACTORY PRINCIPAL
# ─────────────────────────────────────────────────────────────

def build_model(model_name: str, config: Dict, horizon: int = 7) -> Any:
    """
    Factory function para construir cualquier modelo por nombre.

    Args:
        model_name: Nombre del modelo ('xgboost', 'lightgbm', etc.).
        config: Configuración del proyecto.
        horizon: Horizonte de predicción en días.

    Returns:
        Modelo instanciado.
    """
    builders = {
        "xgboost": build_xgboost_model,
        "lightgbm": build_lightgbm_model,
        "random_forest": build_random_forest_model,
        "catboost": build_catboost_model,
    }

    if model_name not in builders:
        raise ValueError(
            f"Modelo '{model_name}' no reconocido. "
            f"Disponibles: {list(builders.keys())}"
        )

    return builders[model_name](config, horizon)


if __name__ == "__main__":
    from src.utils.logger import setup_logger
    setup_logger()

    config = load_config()

    # Test factory
    for name in ["xgboost", "lightgbm", "random_forest", "catboost"]:
        model = build_model(name, config)
        logger.info(f"✅ {name}: {type(model).__name__}")

    # Test clasificador
    clf = CropStateClassifier(config)
    humidities = np.array([45, 55, 65, 80])
    classes = clf.humidity_to_class(humidities)
    names = clf.class_to_name(classes)
    for h, c, n in zip(humidities, classes, names):
        print(f"  {h}mm → clase {c} ({n})")
