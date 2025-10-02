"""
XGBoost Model Trainer for Groundwater Downscaling

This module provides comprehensive XGBoost model training capabilities for groundwater prediction,
including cross-validation, hyperparameter optimization, and model evaluation.
"""

import os
import logging
import warnings
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Union, Any, Callable
from datetime import datetime, timedelta
import json
import pickle
import hashlib

import numpy as np
import pandas as pd
from sklearn.model_selection import (
    KFold, TimeSeriesSplit, cross_val_score,
    train_test_split, GridSearchCV, RandomizedSearchCV
)
from sklearn.metrics import (
    mean_squared_error, mean_absolute_error, r2_score,
    mean_absolute_percentage_error, explained_variance_score
)
from sklearn.preprocessing import StandardScaler, RobustScaler
from sklearn.feature_selection import SelectFromModel, RFE, SelectKBest, f_regression
import xgboost as xgb
import optuna
from optuna.samplers import TPESampler, RandomSampler
from optuna.pruners import MedianPruner, HyperbandPruner
import joblib
import matplotlib.pyplot as plt
import seaborn as sns

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager
from ..validation.data_validator import DataValidator


class ModelTrainer:
    """
    Comprehensive XGBoost model trainer for groundwater downscaling.

    Features:
    - Multiple cross-validation strategies
    - Optuna-based hyperparameter optimization
    - Feature selection and engineering
    - Model evaluation and comparison
    - Memory-efficient training for large datasets
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize model trainer.

        Args:
            config: Training configuration (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('ModelTrainer')
        self.storage_manager = StorageManager()
        self.data_validator = DataValidator()

        # Training configuration
        self.random_state = self.config.ml.training.random_state
        self.test_size = self.config.ml.training.test_size
        self.validation_size = self.config.ml.training.validation_size
        self.cv_folds = self.config.ml.training.cross_validation_folds

        # Model storage path
        self.model_path = Path(self.config.data.model_path) / "xgboost_models"
        self.model_path.mkdir(parents=True, exist_ok=True)

        # Set random seeds for reproducibility
        np.random.seed(self.random_state)
        optuna.logging.set_verbosity(optuna.logging.WARNING)

        self.logger.info("ModelTrainer initialized with configuration")

    def prepare_training_data(
        self,
        features: pd.DataFrame,
        targets: pd.Series,
        feature_names: Optional[List[str]] = None,
        validate_data: bool = True
    ) -> Dict[str, Any]:
        """
        Prepare data for model training.

        Args:
            features: Feature matrix
            targets: Target variable
            feature_names: List of feature names for validation
            validate_data: Whether to validate input data

        Returns:
            Dictionary containing prepared datasets and metadata
        """
        self.logger.info("Preparing training data...")

        # Validate input data
        if validate_data:
            self._validate_training_data(features, targets)

        # Handle missing values
        features_clean, targets_clean = self._handle_missing_values(features, targets)

        # Feature scaling
        scaler = StandardScaler()
        features_scaled = pd.DataFrame(
            scaler.fit_transform(features_clean),
            columns=features_clean.columns,
            index=features_clean.index
        )

        # Split data: train/validation/test
        datasets = self._split_temporal_data(features_scaled, targets_clean)

        # Feature selection
        if feature_names:
            selected_features = self._select_features(
                datasets['X_train'], datasets['y_train'], feature_names
            )
            datasets = self._apply_feature_selection(datasets, selected_features)

        # Store preprocessing metadata
        preprocessing_metadata = {
            'scaler': scaler,
            'original_shape': features.shape,
            'scaled_shape': features_scaled.shape,
            'missing_values_handled': features.shape != features_clean.shape,
            'feature_selection_applied': feature_names is not None,
            'split_info': {
                'train_size': len(datasets['X_train']),
                'val_size': len(datasets['X_val']),
                'test_size': len(datasets['X_test']),
                'total_size': len(features_clean)
            }
        }

        self.logger.info(f"Data prepared: {preprocessing_metadata['split_info']}")

        return {
            'datasets': datasets,
            'metadata': preprocessing_metadata,
            'feature_names': datasets['X_train'].columns.tolist()
        }

    def train_xgboost_model(
        self,
        prepared_data: Dict[str, Any],
        model_config: Optional[Dict] = None,
        optimize_hyperparameters: bool = True,
        cv_strategy: str = 'time_series'
    ) -> Dict[str, Any]:
        """
        Train XGBoost model with optional hyperparameter optimization.

        Args:
            prepared_data: Output from prepare_training_data
            model_config: Base model configuration
            optimize_hyperparameters: Whether to run hyperparameter optimization
            cv_strategy: Cross-validation strategy ('kfold', 'time_series', 'both')

        Returns:
            Dictionary containing trained model and training metadata
        """
        self.logger.info("Training XGBoost model...")

        datasets = prepared_data['datasets']
        metadata = prepared_data['metadata']

        # Default model configuration
        if model_config is None:
            model_config = self.config.ml.models[0].params if self.config.ml.models else {
                'n_estimators': 100,
                'max_depth': 6,
                'learning_rate': 0.1,
                'subsample': 0.8,
                'colsample_bytree': 0.8,
                'random_state': self.random_state
            }

        # Hyperparameter optimization
        best_params = model_config.copy()
        optimization_results = None

        if optimize_hyperparameters:
            self.logger.info("Running hyperparameter optimization...")
            optimization_results = self._optimize_hyperparameters(
                datasets['X_train'], datasets['y_train'],
                model_config, cv_strategy
            )
            best_params.update(optimization_results['best_params'])

        # Train final model
        self.logger.info("Training final model with best parameters...")

        # Prepare evaluation datasets
        eval_set = [(datasets['X_train'], datasets['y_train']),
                   (datasets['X_val'], datasets['y_val'])]

        # Initialize model with best parameters
        model = xgb.XGBRegressor(
            **best_params,
            early_stopping_rounds=50,
            eval_metric=['rmse', 'mae'],
            verbose=False
        )

        # Train model
        model.fit(
            datasets['X_train'], datasets['y_train'],
            eval_set=eval_set,
            verbose=False
        )

        # Model evaluation
        train_metrics = self._evaluate_model(model, datasets['X_train'], datasets['y_train'], 'train')
        val_metrics = self._evaluate_model(model, datasets['X_val'], datasets['y_val'], 'validation')
        test_metrics = self._evaluate_model(model, datasets['X_test'], datasets['y_test'], 'test')

        # Cross-validation scores
        cv_scores = self._perform_cross_validation(
            model, datasets['X_train'], datasets['y_train'], cv_strategy
        )

        # Feature importance
        feature_importance = self._get_feature_importance(model, datasets['X_train'])

        # Training metadata
        training_metadata = {
            'model_type': 'XGBoost',
            'training_date': datetime.now().isoformat(),
            'best_params': best_params,
            'optimization_results': optimization_results,
            'cv_strategy': cv_strategy,
            'cv_scores': cv_scores,
            'feature_importance': feature_importance,
            'preprocessing_metadata': metadata,
            'model_config': model_config,
            'random_state': self.random_state
        }

        # Create model artifact
        model_artifact = {
            'model': model,
            'scaler': metadata['scaler'],
            'feature_names': prepared_data['feature_names'],
            'training_metadata': training_metadata,
            'performance_metrics': {
                'train': train_metrics,
                'validation': val_metrics,
                'test': test_metrics,
                'cv_mean': np.mean(cv_scores),
                'cv_std': np.std(cv_scores)
            }
        }

        self.logger.info("Model training completed successfully")
        self.logger.info(f"Train RMSE: {train_metrics['rmse']:.4f}, "
                        f"Val RMSE: {val_metrics['rmse']:.4f}, "
                        f"Test RMSE: {test_metrics['rmse']:.4f}")

        return model_artifact

    def _validate_training_data(self, features: pd.DataFrame, targets: pd.Series) -> None:
        """Validate input training data."""
        if features.empty or targets.empty:
            raise ValueError("Features and targets cannot be empty")

        if len(features) != len(targets):
            raise ValueError(f"Features ({len(features)}) and targets ({len(targets)}) must have same length")

        if features.isnull().sum().sum() > 0:
            warnings.warn(f"Features contain {features.isnull().sum().sum()} missing values")

        if targets.isnull().sum() > 0:
            warnings.warn(f"Targets contain {targets.isnull().sum()} missing values")

    def _handle_missing_values(self, features: pd.DataFrame, targets: pd.Series) -> Tuple[pd.DataFrame, pd.Series]:
        """Handle missing values in features and targets."""
        # Remove rows with missing targets
        valid_targets = targets.dropna()
        features_clean = features.loc[valid_targets.index]

        # For features, use forward fill then interpolation for remaining missing values
        features_clean = features_clean.fillna(method='ffill').interpolate(method='linear')

        # Remove any remaining missing values
        valid_idx = ~(features_clean.isnull().any(axis=1))
        features_clean = features_clean[valid_idx]
        targets_clean = valid_targets[valid_idx]

        if len(features_clean) < len(features) * 0.8:  # Lost more than 20% of data
            warnings.warn(f"Lost {len(features) - len(features_clean)} rows due to missing values")

        return features_clean, targets_clean

    def _split_temporal_data(self, features: pd.DataFrame, targets: pd.Series) -> Dict[str, Any]:
        """Split data into train/validation/test sets with temporal ordering."""
        n_total = len(features)
        n_test = int(n_total * self.test_size)
        n_val = int(n_total * self.validation_size)
        n_train = n_total - n_test - n_val

        # Ensure minimum sizes
        n_train = max(n_train, 100)
        n_val = max(n_val, 50)
        n_test = max(n_test, 50)

        # Adjust if total exceeds original size
        if n_train + n_val + n_test > n_total:
            n_test = n_total - n_train - n_val

        # Split data (assuming temporal order is preserved in index)
        X_train = features.iloc[:n_train]
        X_val = features.iloc[n_train:n_train + n_val]
        X_test = features.iloc[n_train + n_val:]

        y_train = targets.iloc[:n_train]
        y_val = targets.iloc[n_train:n_train + n_val]
        y_test = targets.iloc[n_train + n_val:]

        return {
            'X_train': X_train, 'y_train': y_train,
            'X_val': X_val, 'y_val': y_val,
            'X_test': X_test, 'y_test': y_test
        }

    def _select_features(self, X_train: pd.DataFrame, y_train: pd.Series, feature_names: List[str]) -> List[str]:
        """Select most important features."""
        self.logger.info("Performing feature selection...")

        # Correlation-based selection
        correlation_scores = {}
        for feature in feature_names:
            if feature in X_train.columns:
                corr = abs(X_train[feature].corr(y_train))
                correlation_scores[feature] = corr

        # Select top features by correlation
        sorted_features = sorted(correlation_scores.items(), key=lambda x: x[1], reverse=True)
        n_select = min(len(feature_names) // 2, 50)  # Select top 50% or 50 features, whichever is smaller

        selected_features = [feat for feat, _ in sorted_features[:n_select]]

        self.logger.info(f"Selected {len(selected_features)} features from {len(feature_names)}")
        return selected_features

    def _apply_feature_selection(self, datasets: Dict[str, Any], selected_features: List[str]) -> Dict[str, Any]:
        """Apply feature selection to all datasets."""
        for key in ['X_train', 'X_val', 'X_test']:
            available_features = [f for f in selected_features if f in datasets[key].columns]
            datasets[key] = datasets[key][available_features]

        return datasets

    def _optimize_hyperparameters(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        base_config: Dict,
        cv_strategy: str
    ) -> Dict[str, Any]:
        """Optimize hyperparameters using Optuna."""
        def objective(trial):
            # Define hyperparameter search space
            params = {
                'n_estimators': trial.suggest_int('n_estimators', 50, 500),
                'max_depth': trial.suggest_int('max_depth', 3, 12),
                'learning_rate': trial.suggest_float('learning_rate', 0.01, 0.3, log=True),
                'subsample': trial.suggest_float('subsample', 0.6, 1.0),
                'colsample_bytree': trial.suggest_float('colsample_bytree', 0.6, 1.0),
                'min_child_weight': trial.suggest_int('min_child_weight', 1, 10),
                'reg_alpha': trial.suggest_float('reg_alpha', 0, 1.0),
                'reg_lambda': trial.suggest_float('reg_lambda', 0, 1.0),
                'random_state': self.random_state
            }

            # Create model
            model = xgb.XGBRegressor(**params)

            # Cross-validation
            if cv_strategy == 'time_series':
                cv = TimeSeriesSplit(n_splits=min(5, len(X_train) // 100))
            else:
                cv = KFold(n_splits=min(5, len(X_train) // 100), shuffle=True, random_state=self.random_state)

            scores = cross_val_score(
                model, X_train, y_train,
                cv=cv, scoring='neg_root_mean_squared_error',
                n_jobs=-1
            )

            return -scores.mean()  # Minimize negative RMSE

        # Create study
        study = optuna.create_study(
            direction='minimize',
            sampler=TPESampler(seed=self.random_state),
            pruner=MedianPruner(n_startup_trials=10, n_warmup_steps=5)
        )

        # Optimize
        n_trials = min(100, max(20, len(X_train.columns) * 3))
        study.optimize(objective, n_trials=n_trials, timeout=300)  # 5 minute timeout

        return {
            'best_params': study.best_params,
            'best_score': study.best_value,
            'n_trials': len(study.trials),
            'study': study
        }

    def _evaluate_model(self, model: xgb.XGBRegressor, X: pd.DataFrame, y: pd.Series, dataset_name: str) -> Dict[str, float]:
        """Evaluate model performance on given dataset."""
        predictions = model.predict(X)

        metrics = {
            'rmse': np.sqrt(mean_squared_error(y, predictions)),
            'mae': mean_absolute_error(y, predictions),
            'r2': r2_score(y, predictions),
            'mape': mean_absolute_percentage_error(y, predictions),
            'explained_variance': explained_variance_score(y, predictions),
            'dataset': dataset_name,
            'n_samples': len(y)
        }

        return metrics

    def _perform_cross_validation(
        self,
        model: xgb.XGBRegressor,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        cv_strategy: str
    ) -> List[float]:
        """Perform cross-validation and return scores."""
        if cv_strategy == 'time_series':
            cv = TimeSeriesSplit(n_splits=min(self.cv_folds, len(X_train) // 100))
        else:
            cv = KFold(n_splits=self.cv_folds, shuffle=True, random_state=self.random_state)

        scores = cross_val_score(
            model, X_train, y_train,
            cv=cv, scoring='neg_root_mean_squared_error',
            n_jobs=-1
        )

        return -scores  # Convert back to positive RMSE

    def _get_feature_importance(self, model: xgb.XGBRegressor, X_train: pd.DataFrame) -> Dict[str, Any]:
        """Get feature importance from trained model."""
        importance_dict = {
            'gain': dict(zip(X_train.columns, model.feature_importances_)),
            'split': dict(zip(X_train.columns, model.get_booster().get_score(importance_type='weight').values())),
            'cover': dict(zip(X_train.columns, model.get_booster().get_score(importance_type='cover').values()))
        }

        # Normalize importance scores
        for imp_type in importance_dict:
            total = sum(importance_dict[imp_type].values())
            if total > 0:
                importance_dict[imp_type] = {
                    k: v/total for k, v in importance_dict[imp_type].items()
                }

        return importance_dict

    def save_model(self, model_artifact: Dict[str, Any], model_name: str, version: Optional[str] = None) -> str:
        """
        Save trained model to disk.

        Args:
            model_artifact: Model artifact from train_xgboost_model
            model_name: Name for the saved model
            version: Version string (auto-generated if None)

        Returns:
            Path to saved model
        """
        if version is None:
            version = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Create model filename
        model_filename = f"{model_name}_v{version}.pkl"
        model_path = self.model_path / model_filename

        # Add version to metadata
        model_artifact['training_metadata']['version'] = version
        model_artifact['training_metadata']['model_name'] = model_name

        # Save model
        with open(model_path, 'wb') as f:
            pickle.dump(model_artifact, f)

        # Save metadata separately for easy access
        metadata_path = model_path.with_suffix('.json')
        with open(metadata_path, 'w') as f:
            json.dump(model_artifact['training_metadata'], f, indent=2, default=str)

        self.logger.info(f"Model saved to {model_path}")
        return str(model_path)

    def load_model(self, model_path: str) -> Dict[str, Any]:
        """
        Load trained model from disk.

        Args:
            model_path: Path to saved model

        Returns:
            Loaded model artifact
        """
        with open(model_path, 'rb') as f:
            model_artifact = pickle.load(f)

        self.logger.info(f"Model loaded from {model_path}")
        return model_artifact

    def compare_models(self, model_artifacts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Compare multiple trained models.

        Args:
            model_artifacts: List of model artifacts to compare

        Returns:
            Comparison results
        """
        comparison = {
            'models': [],
            'performance_summary': {},
            'best_model': None,
            'recommendations': []
        }

        best_val_rmse = float('inf')
        best_model_idx = 0

        for i, artifact in enumerate(model_artifacts):
            model_info = {
                'index': i,
                'model_name': artifact['training_metadata'].get('model_name', f'Model_{i}'),
                'version': artifact['training_metadata'].get('version', 'unknown'),
                'training_date': artifact['training_metadata'].get('training_date', 'unknown'),
                'performance': artifact['performance_metrics']
            }

            comparison['models'].append(model_info)

            # Track best model
            val_rmse = artifact['performance_metrics']['validation']['rmse']
            if val_rmse < best_val_rmse:
                best_val_rmse = val_rmse
                best_model_idx = i

        comparison['best_model'] = comparison['models'][best_model_idx]

        # Generate recommendations
        if len(model_artifacts) > 1:
            val_rmses = [m['performance']['validation']['rmse'] for m in comparison['models']]
            if np.std(val_rmses) < 0.01:  # Very similar performance
                comparison['recommendations'].append("Models have very similar performance. Consider ensemble methods.")
            else:
                comparison['recommendations'].append(f"Model {best_model_idx} shows best validation performance.")

        return comparison

    def plot_training_results(self, model_artifact: Dict[str, Any], save_path: Optional[str] = None) -> None:
        """
        Plot training results and feature importance.

        Args:
            model_artifact: Model artifact from training
            save_path: Path to save plots (None for display only)
        """
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))

        # Performance comparison
        metrics = ['rmse', 'mae', 'r2']
        datasets = ['train', 'validation', 'test']

        performance_data = []
        for dataset in datasets:
            for metric in metrics:
                performance_data.append({
                    'Dataset': dataset.capitalize(),
                    'Metric': metric.upper(),
                    'Value': model_artifact['performance_metrics'][dataset][metric]
                })

        df_perf = pd.DataFrame(performance_data)

        # Plot 1: Performance metrics
        for i, metric in enumerate(metrics):
            ax = axes[0, i]
            metric_data = df_perf[df_perf['Metric'] == metric.upper()]
            bars = ax.bar(metric_data['Dataset'], metric_data['Value'])
            ax.set_title(f'{metric.upper()} by Dataset')
            ax.set_ylabel(metric.upper())

            # Add value labels on bars
            for bar in bars:
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height,
                       f'{height:.4f}', ha='center', va='bottom')

        # Plot 2: Feature importance (top 10)
        ax = axes[1, 0]
        feature_imp = model_artifact['training_metadata']['feature_importance']['gain']
        top_features = dict(sorted(feature_imp.items(), key=lambda x: x[1], reverse=True)[:10])

        ax.barh(list(top_features.keys()), list(top_features.values()))
        ax.set_title('Top 10 Feature Importance (Gain)')
        ax.set_xlabel('Importance')

        # Plot 3: Learning curves (if available)
        ax = axes[1, 1]
        if hasattr(model_artifact['model'], 'evals_result_'):
            results = model_artifact['model'].evals_result_
            if results:
                train_rmse = results['validation_0']['rmse']
                val_rmse = results['validation_1']['rmse']

                ax.plot(train_rmse, label='Train RMSE')
                ax.plot(val_rmse, label='Validation RMSE')
                ax.set_title('Training Curves')
                ax.set_xlabel('Iteration')
                ax.set_ylabel('RMSE')
                ax.legend()
                ax.grid(True, alpha=0.3)

        plt.tight_layout()

        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            self.logger.info(f"Training plots saved to {save_path}")
        else:
            plt.show()

        plt.close()