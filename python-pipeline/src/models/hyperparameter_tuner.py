"""
Hyperparameter Tuner for Groundwater Downscaling

This module provides comprehensive hyperparameter optimization capabilities using Optuna,
including multiple optimization strategies, early stopping, and parallel processing.
"""

import logging
import warnings
from typing import Dict, List, Tuple, Optional, Union, Any, Callable
from datetime import datetime, timedelta
import json
import pickle
from pathlib import Path
import multiprocessing as mp

import numpy as np
import pandas as pd
from sklearn.model_selection import cross_val_score, KFold, TimeSeriesSplit
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
import xgboost as xgb
import optuna
from optuna.samplers import TPESampler, RandomSampler, CmaEsSampler, NSGAIISampler
from optuna.pruners import MedianPruner, HyperbandPruner, SuccessiveHalvingPruner
from optuna.integration import XGBoostPruningCallback
import joblib
import warnings

from ..config.pipeline_config import get_config
from ..storage.storage_manager import StorageManager


class HyperparameterTuner:
    """
    Comprehensive hyperparameter optimization for XGBoost models.

    Features:
    - Multiple optimization strategies (Bayesian, TPE, Random Search, CMA-ES, NSGA-II)
    - Early stopping and pruning for efficiency
    - Parallel optimization for faster tuning
    - Multi-objective optimization support
    - Optimization history and analysis
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize hyperparameter tuner.

        Args:
            config: Tuning configuration (uses pipeline config if None)
        """
        self.config = config or get_config()
        self.logger = logging.getLogger('HyperparameterTuner')
        self.storage_manager = StorageManager()

        # Tuning configuration
        self.random_state = self.config.ml.training.random_state
        self.cv_folds = self.config.ml.training.cross_validation_folds

        # Optimization storage
        self.optimization_path = Path(self.config.data.model_path) / "optimization"
        self.optimization_path.mkdir(parents=True, exist_ok=True)

        # Set random seeds
        np.random.seed(self.random_state)

        # Suppress optuna logging
        optuna.logging.set_verbosity(optuna.logging.WARNING)

        self.logger.info("HyperparameterTuner initialized with configuration")

    def optimize_xgboost(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        optimization_config: Optional[Dict] = None,
        study_name: Optional[str] = None,
        n_trials: Optional[int] = None,
        timeout: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Optimize XGBoost hyperparameters using Optuna.

        Args:
            X: Feature matrix
            y: Target variable
            optimization_config: Optimization configuration
            study_name: Name for the optimization study
            n_trials: Number of optimization trials
            timeout: Optimization timeout in seconds

        Returns:
            Dictionary containing optimization results
        """
        self.logger.info("Starting XGBoost hyperparameter optimization...")

        # Default optimization config
        if optimization_config is None:
            optimization_config = {
                'sampler': 'tpe',
                'pruner': 'median',
                'cv_strategy': 'time_series',
                'n_splits': 5,
                'early_stopping': True,
                'multi_objective': False,
                'parallel_jobs': -1,
                'direction': 'minimize'
            }

        # Set defaults for trials and timeout
        if n_trials is None:
            n_trials = min(100, max(20, len(X.columns) * 3))
        if timeout is None:
            timeout = 300  # 5 minutes default

        # Generate study name if not provided
        if study_name is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            study_name = f"xgboost_optimization_{timestamp}"

        # Create optimization study
        study = self._create_optimization_study(
            study_name, optimization_config, n_trials, timeout
        )

        # Run optimization
        start_time = datetime.now()

        try:
            study.optimize(
                lambda trial: self._objective_function(trial, X, y, optimization_config),
                n_trials=n_trials,
                timeout=timeout,
                n_jobs=optimization_config['parallel_jobs']
            )

        except KeyboardInterrupt:
            self.logger.info("Optimization interrupted by user")

        optimization_time = (datetime.now() - start_time).total_seconds()

        # Extract results
        results = self._extract_optimization_results(study, optimization_time)

        # Save optimization results
        self._save_optimization_results(study, results, study_name)

        self.logger.info(f"Optimization completed in {optimization_time:.2f}s")
        self.logger.info(f"Best RMSE: {results['best_score']:.4f}")
        self.logger.info(f"Best parameters: {results['best_params']}")

        return results

    def multi_objective_optimization(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        objectives: List[str] = ['rmse', 'model_complexity'],
        optimization_config: Optional[Dict] = None,
        study_name: Optional[str] = None,
        n_trials: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Perform multi-objective hyperparameter optimization.

        Args:
            X: Feature matrix
            y: Target variable
            objectives: List of objectives to optimize
            optimization_config: Multi-objective optimization configuration
            study_name: Name for the optimization study
            n_trials: Number of optimization trials

        Returns:
            Dictionary containing multi-objective optimization results
        """
        self.logger.info(f"Starting multi-objective optimization for {len(objectives)} objectives...")

        # Default multi-objective config
        if optimization_config is None:
            optimization_config = {
                'sampler': 'nsga2',
                'cv_strategy': 'time_series',
                'n_splits': 5,
                'parallel_jobs': -1,
                'population_size': 50
            }

        if n_trials is None:
            n_trials = min(200, max(50, len(X.columns) * 5))

        # Generate study name
        if study_name is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            study_name = f"multi_objective_{timestamp}"

        # Create multi-objective study
        study = optuna.create_study(
            study_name=study_name,
            directions=['minimize'] * len(objectives),
            sampler=NSGAIISampler(population_size=optimization_config['population_size']),
            storage=f"sqlite:///{self.optimization_path / f'{study_name}.db'}",
            load_if_exists=True
        )

        # Run optimization
        start_time = datetime.now()

        study.optimize(
            lambda trial: self._multi_objective_function(trial, X, y, objectives, optimization_config),
            n_trials=n_trials,
            n_jobs=optimization_config['parallel_jobs']
        )

        optimization_time = (datetime.now() - start_time).total_seconds()

        # Extract Pareto front
        pareto_trials = []
        for trial in study.trials:
            if trial.state == optuna.TrialState.COMPLETE:
                pareto_trials.append({
                    'trial': trial.number,
                    'params': trial.params,
                    'values': trial.values,
                    'datetime': trial.datetime_complete.isoformat()
                })

        # Find Pareto optimal solutions
        pareto_front = self._find_pareto_front(pareto_trials, objectives)

        results = {
            'study_name': study_name,
            'objectives': objectives,
            'n_trials': len(study.trials),
            'optimization_time': optimization_time,
            'pareto_front': pareto_front,
            'all_trials': pareto_trials,
            'best_trials': self._get_best_trials_by_objective(pareto_trials, objectives),
            'optimization_config': optimization_config
        }

        # Save results
        self._save_optimization_results(study, results, study_name)

        self.logger.info(f"Multi-objective optimization completed with {len(pareto_front)} Pareto optimal solutions")

        return results

    def compare_optimization_strategies(
        self,
        X: pd.DataFrame,
        y: pd.Series,
        strategies: List[str] = ['tpe', 'random', 'cmaes'],
        n_trials_per_strategy: int = 50
    ) -> Dict[str, Any]:
        """
        Compare different optimization strategies.

        Args:
            X: Feature matrix
            y: Target variable
            strategies: List of optimization strategies to compare
            n_trials_per_strategy: Number of trials per strategy

        Returns:
            Dictionary containing strategy comparison results
        """
        self.logger.info(f"Comparing {len(strategies)} optimization strategies...")

        comparison_results = {
            'strategies': strategies,
            'results': {},
            'comparison': {},
            'recommendations': []
        }

        for strategy in strategies:
            self.logger.info(f"Testing strategy: {strategy}")

            # Create optimization config for this strategy
            opt_config = {
                'sampler': strategy,
                'pruner': 'median',
                'cv_strategy': 'time_series',
                'n_splits': 5,
                'early_stopping': True
            }

            # Run optimization
            results = self.optimize_xgboost(
                X, y, opt_config,
                study_name=f"strategy_comparison_{strategy}",
                n_trials=n_trials_per_strategy,
                timeout=120  # 2 minutes per strategy
            )

            comparison_results['results'][strategy] = results

        # Compare strategies
        comparison_results['comparison'] = self._compare_strategies(
            comparison_results['results']
        )

        # Generate recommendations
        comparison_results['recommendations'] = self._generate_strategy_recommendations(
            comparison_results['comparison']
        )

        return comparison_results

    def _create_optimization_study(
        self,
        study_name: str,
        optimization_config: Dict,
        n_trials: int,
        timeout: int
    ) -> optuna.Study:
        """Create Optuna study with specified configuration."""
        # Choose sampler
        if optimization_config['sampler'] == 'tpe':
            sampler = TPESampler(seed=self.random_state)
        elif optimization_config['sampler'] == 'random':
            sampler = RandomSampler(seed=self.random_state)
        elif optimization_config['sampler'] == 'cmaes':
            sampler = CmaEsSampler(seed=self.random_state)
        elif optimization_config['sampler'] == 'nsga2':
            sampler = NSGAIISampler(seed=self.random_state)
        else:
            sampler = TPESampler(seed=self.random_state)

        # Choose pruner
        if optimization_config['pruner'] == 'median':
            pruner = MedianPruner(n_startup_trials=5, n_warmup_steps=3)
        elif optimization_config['pruner'] == 'hyperband':
            pruner = HyperbandPruner(min_resource=1, max_resource=n_trials)
        elif optimization_config['pruner'] == 'halving':
            pruner = SuccessiveHalvingPruner(min_resource=1, reduction_factor=4)
        else:
            pruner = MedianPruner(n_startup_trials=5, n_warmup_steps=3)

        # Create study
        study = optuna.create_study(
            study_name=study_name,
            direction=optimization_config['direction'],
            sampler=sampler,
            pruner=pruner,
            storage=f"sqlite:///{self.optimization_path / f'{study_name}.db'}",
            load_if_exists=True
        )

        return study

    def _objective_function(
        self,
        trial: optuna.Trial,
        X: pd.DataFrame,
        y: pd.Series,
        optimization_config: Dict
    ) -> float:
        """Objective function for single-objective optimization."""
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

        # Set up cross-validation
        if optimization_config['cv_strategy'] == 'time_series':
            cv = TimeSeriesSplit(n_splits=optimization_config['n_splits'])
        else:
            cv = KFold(n_splits=optimization_config['n_splits'], shuffle=True, random_state=self.random_state)

        # Set up pruning callback for early stopping
        pruning_callback = None
        if optimization_config['early_stopping']:
            pruning_callback = XGBoostPruningCallback(trial, 'validation_0-rmse')

        # Perform cross-validation
        scores = cross_val_score(
            model, X, y,
            cv=cv,
            scoring='neg_root_mean_squared_error',
            fit_params={'callbacks': [pruning_callback]} if pruning_callback else None
        )

        # Return negative RMSE (since Optuna minimizes)
        return -scores.mean()

    def _multi_objective_function(
        self,
        trial: optuna.Trial,
        X: pd.DataFrame,
        y: pd.Series,
        objectives: List[str],
        optimization_config: Dict
    ) -> List[float]:
        """Objective function for multi-objective optimization."""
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

        # Set up cross-validation
        if optimization_config['cv_strategy'] == 'time_series':
            cv = TimeSeriesSplit(n_splits=optimization_config['n_splits'])
        else:
            cv = KFold(n_splits=optimization_config['n_splits'], shuffle=True, random_state=self.random_state)

        # Perform cross-validation
        scores = cross_val_score(
            model, X, y,
            cv=cv,
            scoring='neg_root_mean_squared_error'
        )

        objective_values = []

        for objective in objectives:
            if objective == 'rmse':
                # Negative RMSE (lower is better)
                objective_values.append(-scores.mean())
            elif objective == 'model_complexity':
                # Model complexity (number of parameters/leaves)
                model_temp = xgb.XGBRegressor(**params)
                model_temp.fit(X, y)
                complexity = model_temp.get_booster().num_trees() * params['max_depth']
                objective_values.append(complexity)
            elif objective == 'training_time':
                # Training time (would need actual timing)
                objective_values.append(params['n_estimators'] * 0.1)  # Proxy
            else:
                # Default to RMSE
                objective_values.append(-scores.mean())

        return objective_values

    def _extract_optimization_results(self, study: optuna.Study, optimization_time: float) -> Dict[str, Any]:
        """Extract comprehensive optimization results."""
        # Best trial
        best_trial = study.best_trial

        # Optimization history
        optimization_history = []
        for trial in study.trials:
            if trial.state == optuna.TrialState.COMPLETE:
                optimization_history.append({
                    'trial': trial.number,
                    'value': trial.value,
                    'params': trial.params,
                    'datetime': trial.datetime_complete.isoformat()
                })

        # Parameter importance
        param_importance = {}
        try:
            importance = optuna.importance.get_param_importances(study)
            param_importance = dict(importance)
        except:
            param_importance = {}

        # Trial statistics
        values = [trial.value for trial in study.trials if trial.value is not None]
        trial_stats = {
            'mean': np.mean(values),
            'std': np.std(values),
            'min': np.min(values),
            'max': np.max(values),
            'median': np.median(values)
        }

        results = {
            'best_trial': best_trial.number,
            'best_score': best_trial.value,
            'best_params': best_trial.params,
            'optimization_time': optimization_time,
            'n_completed_trials': len([t for t in study.trials if t.state == optuna.TrialState.COMPLETE]),
            'n_failed_trials': len([t for t in study.trials if t.state == optuna.TrialState.FAIL]),
            'optimization_history': optimization_history,
            'param_importance': param_importance,
            'trial_statistics': trial_stats,
            'study_name': study.study_name
        }

        return results

    def _find_pareto_front(self, trials: List[Dict], objectives: List[str]) -> List[Dict]:
        """Find Pareto optimal solutions from multi-objective results."""
        if len(trials) == 0:
            return []

        # Extract objective values
        objective_values = np.array([trial['values'] for trial in trials])

        # Find Pareto front (minimize all objectives)
        pareto_mask = np.ones(len(trials), dtype=bool)

        for i, trial_i in enumerate(trials):
            if not pareto_mask[i]:
                continue

            for j, trial_j in enumerate(trials):
                if i != j and pareto_mask[j]:
                    # Check if trial_j dominates trial_i
                    if self._dominates(trial_j['values'], trial_i['values']):
                        pareto_mask[i] = False
                        break

        # Extract Pareto optimal trials
        pareto_trials = [trials[i] for i in range(len(trials)) if pareto_mask[i]]

        return pareto_trials

    def _dominates(self, values1: List[float], values2: List[float]) -> bool:
        """Check if values1 dominates values2 (all objectives better or equal, at least one strictly better)."""
        better_or_equal = all(v1 <= v2 for v1, v2 in zip(values1, values2))
        strictly_better = any(v1 < v2 for v1, v2 in zip(values1, values2))

        return better_or_equal and strictly_better

    def _get_best_trials_by_objective(self, trials: List[Dict], objectives: List[str]) -> Dict[str, Dict]:
        """Get best trials for each objective."""
        best_trials = {}

        for obj_idx, objective in enumerate(objectives):
            # Find trial with best value for this objective
            best_trial = min(trials, key=lambda t: t['values'][obj_idx])

            best_trials[objective] = {
                'trial': best_trial['trial'],
                'values': best_trial['values'],
                'params': best_trial['params']
            }

        return best_trials

    def _compare_strategies(self, strategy_results: Dict[str, Dict]) -> Dict[str, Any]:
        """Compare optimization strategies."""
        comparison = {
            'strategy_performance': {},
            'ranking': {},
            'statistical_significance': {}
        }

        # Compare best scores
        for strategy, results in strategy_results.items():
            best_score = results['best_score']
            optimization_time = results['optimization_time']
            n_trials = results['n_completed_trials']

            comparison['strategy_performance'][strategy] = {
                'best_score': best_score,
                'optimization_time': optimization_time,
                'n_trials': n_trials,
                'efficiency': best_score / optimization_time if optimization_time > 0 else 0
            }

        # Rank strategies by best score
        strategy_scores = [
            (strategy, results['best_score'])
            for strategy, results in strategy_results.items()
        ]
        strategy_scores.sort(key=lambda x: x[1])

        comparison['ranking'] = {
            'by_score': [strategy for strategy, _ in strategy_scores],
            'by_efficiency': sorted(
                comparison['strategy_performance'].keys(),
                key=lambda s: comparison['strategy_performance'][s]['efficiency'],
                reverse=True
            )
        }

        return comparison

    def _generate_strategy_recommendations(self, comparison: Dict) -> List[str]:
        """Generate recommendations for optimization strategy selection."""
        recommendations = []

        if comparison['ranking']['by_score']:
            best_strategy = comparison['ranking']['by_score'][0]
            recommendations.append(f"Best performing strategy: {best_strategy}")

        if comparison['ranking']['by_efficiency']:
            most_efficient = comparison['ranking']['by_efficiency'][0]
            recommendations.append(f"Most efficient strategy: {most_efficient}")

        # Check for significant differences
        scores = [perf['best_score'] for perf in comparison['strategy_performance'].values()]
        if len(scores) > 1 and np.std(scores) / np.mean(scores) < 0.05:
            recommendations.append("All strategies perform similarly. Choose based on computational resources.")

        return recommendations

    def _save_optimization_results(self, study: optuna.Study, results: Dict, study_name: str) -> None:
        """Save optimization results to disk."""
        # Save study object
        study_path = self.optimization_path / f"{study_name}.pkl"
        with open(study_path, 'wb') as f:
            pickle.dump(study, f)

        # Save results summary
        results_path = self.optimization_path / f"{study_name}_results.json"
        with open(results_path, 'w') as f:
            json.dump(results, f, indent=2, default=str)

        self.logger.info(f"Optimization results saved for study: {study_name}")

    def load_optimization_study(self, study_name: str) -> Tuple[optuna.Study, Dict]:
        """Load previous optimization study and results."""
        # Load study
        study_path = self.optimization_path / f"{study_name}.pkl"
        if not study_path.exists():
            raise FileNotFoundError(f"Study {study_name} not found")

        with open(study_path, 'rb') as f:
            study = pickle.load(f)

        # Load results
        results_path = self.optimization_path / f"{study_name}_results.json"
        if results_path.exists():
            with open(results_path, 'r') as f:
                results = json.load(f)
        else:
            results = {}

        self.logger.info(f"Optimization study loaded: {study_name}")

        return study, results

    def plot_optimization_history(self, study: optuna.Study, save_path: Optional[str] = None) -> None:
        """Plot optimization history and parameter importance."""
        try:
            import matplotlib.pyplot as plt

            fig, axes = plt.subplots(2, 2, figsize=(15, 12))

            # Optimization history
            ax1 = axes[0, 0]
            values = [trial.value for trial in study.trials if trial.value is not None]
            ax1.plot(values, 'b-', alpha=0.7)
            ax1.set_title('Optimization History')
            ax1.set_xlabel('Trial')
            ax1.set_ylabel('Objective Value')
            ax1.grid(True, alpha=0.3)

            # Parameter importance
            ax2 = axes[0, 1]
            try:
                importance = optuna.importance.get_param_importances(study)
                params = list(importance.keys())[:10]  # Top 10
                importances = [importance[p] for p in params]
                ax2.barh(params, importances)
                ax2.set_title('Parameter Importance')
                ax2.set_xlabel('Importance')
            except:
                ax2.text(0.5, 0.5, 'No importance data available',
                        ha='center', va='center', transform=ax2.transAxes)

            # Parameter relationships (for best trial)
            ax3 = axes[1, 0]
            if study.best_trial:
                params = study.best_trial.params
                param_names = list(params.keys())[:5]  # First 5 parameters
                param_values = list(params.values())[:5]

                ax3.scatter(param_values, [f"{k}: {v:.3f}" for k, v in zip(param_names, param_values)])
                ax3.set_title('Best Trial Parameters')
                ax3.set_xlabel('Parameter Value')
                ax3.set_ylabel('Parameter')

            # Convergence plot
            ax4 = axes[1, 1]
            if len(values) > 10:
                window_size = min(10, len(values) // 4)
                rolling_best = pd.Series(values).rolling(window=window_size).min()
                ax4.plot(rolling_best, 'r-', label='Rolling Best')
                ax4.axhline(y=study.best_value, color='g', linestyle='--', label='Overall Best')
                ax4.set_title('Convergence Plot')
                ax4.set_xlabel('Trial')
                ax4.set_ylabel('Best Value')
                ax4.legend()
                ax4.grid(True, alpha=0.3)

            plt.tight_layout()

            if save_path:
                plt.savefig(save_path, dpi=300, bbox_inches='tight')
                self.logger.info(f"Optimization plots saved to {save_path}")
            else:
                plt.show()

            plt.close()

        except ImportError:
            self.logger.warning("Matplotlib not available for plotting")
        except Exception as e:
            self.logger.warning(f"Failed to create optimization plots: {e}")

    def get_optimization_statistics(self, study: optuna.Study) -> Dict[str, Any]:
        """Get comprehensive optimization statistics."""
        completed_trials = [t for t in study.trials if t.state == optuna.TrialState.COMPLETE]

        if not completed_trials:
            return {'error': 'No completed trials'}

        values = [t.value for t in completed_trials]

        # Basic statistics
        stats = {
            'n_completed_trials': len(completed_trials),
            'n_total_trials': len(study.trials),
            'best_value': study.best_value,
            'worst_value': max(values),
            'mean_value': np.mean(values),
            'std_value': np.std(values),
            'median_value': np.median(values),
            'convergence_rate': self._calculate_convergence_rate(values)
        }

        # Parameter statistics
        param_stats = {}
        for trial in completed_trials:
            for param_name, param_value in trial.params.items():
                if param_name not in param_stats:
                    param_stats[param_name] = []

                param_stats[param_name].append(param_value)

        # Calculate parameter statistics
        for param_name, param_values in param_stats.items():
            stats[f'param_{param_name}'] = {
                'mean': np.mean(param_values),
                'std': np.std(param_values),
                'min': np.min(param_values),
                'max': np.max(param_values)
            }

        return stats

    def _calculate_convergence_rate(self, values: List[float], window: int = 10) -> float:
        """Calculate convergence rate of optimization."""
        if len(values) < window * 2:
            return 0.0

        # Calculate rolling improvement
        improvements = []
        for i in range(window, len(values)):
            window_best = min(values[i-window:i])
            current_value = values[i]
            improvement = (window_best - current_value) / window_best if window_best != 0 else 0
            improvements.append(improvement)

        # Average improvement rate
        return np.mean(improvements) if improvements else 0.0

    def resume_optimization(
        self,
        study_name: str,
        additional_trials: int = 50,
        timeout: Optional[int] = None
    ) -> Dict[str, Any]:
        """Resume previous optimization study."""
        self.logger.info(f"Resuming optimization study: {study_name}")

        # Load existing study
        study, existing_results = self.load_optimization_study(study_name)

        # Run additional trials
        study.optimize(
            lambda trial: self._objective_function(trial, None, None, {}),  # Would need actual data
            n_trials=additional_trials,
            timeout=timeout
        )

        # Extract updated results
        results = self._extract_optimization_results(study, 0)  # Would need actual timing

        self.logger.info(f"Optimization resumed. New best score: {results['best_score']}")

        return results

    def create_optimization_report(self, study: optuna.Study, save_path: Optional[str] = None) -> str:
        """Create comprehensive optimization report."""
        stats = self.get_optimization_statistics(study)

        # Create report
        report = f"""
# XGBoost Hyperparameter Optimization Report

## Study Information
- Study Name: {study.study_name}
- Number of Trials: {len(study.trials)}
- Best Score: {study.best_value:.4f}
- Optimization Time: {stats.get('optimization_time', 'N/A')}s

## Best Parameters
{json.dumps(study.best_params, indent=2)}

## Parameter Importance
{json.dumps(optuna.importance.get_param_importances(study), indent=2)}

## Statistics
{json.dumps(stats, indent=2)}

## Optimization History
Number of completed trials: {stats['n_completed_trials']}
Convergence rate: {stats['convergence_rate']:.4f}
"""

        if save_path:
            with open(save_path, 'w') as f:
                f.write(report)
            self.logger.info(f"Optimization report saved to {save_path}")
        else:
            print(report)

        return report