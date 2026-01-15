"""Statistical drift detection implementations."""

from typing import List, Tuple, Optional, Dict, Any
import numpy as np
from scipy import stats
from dataclasses import dataclass


@dataclass
class DriftTestResult:
    """Result of a drift detection test."""

    is_drifted: bool
    statistic: float
    p_value: Optional[float] = None
    psi_value: Optional[float] = None
    severity: str = "low"  # 'low', 'moderate', 'high'
    metadata: Optional[Dict[str, Any]] = None


class KolmogorovSmirnovTest:
    """
    Kolmogorov-Smirnov test for numerical feature drift detection.
    
    Compares cumulative distribution functions (CDFs) between
    baseline and production data.
    """

    def __init__(self, threshold: float = 0.05):
        """
        Initialize KS test.
        
        Args:
            threshold: p-value threshold for drift detection (default: 0.05)
        """
        self.threshold = threshold

    def detect_drift(
        self, baseline_data: List[float], production_data: List[float]
    ) -> DriftTestResult:
        """
        Perform KS test to detect drift.
        
        Args:
            baseline_data: Training/baseline data samples
            production_data: Production data samples
            
        Returns:
            DriftTestResult with test statistics and drift status
        """
        if len(baseline_data) < 10 or len(production_data) < 10:
            return DriftTestResult(
                is_drifted=False,
                statistic=0.0,
                p_value=1.0,
                severity="low",
                metadata={"error": "Insufficient samples for KS test (min: 10)"},
            )

        # Perform two-sample KS test
        statistic, p_value = stats.ks_2samp(baseline_data, production_data)

        # Determine if drift occurred
        is_drifted = p_value < self.threshold

        # Determine severity based on p-value
        if p_value >= 0.05:
            severity = "low"
        elif p_value >= 0.01:
            severity = "moderate"
        else:
            severity = "high"

        return DriftTestResult(
            is_drifted=is_drifted,
            statistic=float(statistic),
            p_value=float(p_value),
            severity=severity,
            metadata={
                "baseline_samples": len(baseline_data),
                "production_samples": len(production_data),
                "threshold": self.threshold,
            },
        )


class PopulationStabilityIndex:
    """
    Population Stability Index (PSI) for feature drift detection.
    
    Measures distribution shift using binned data. Works for both
    numerical and categorical features.
    """

    def __init__(
        self,
        moderate_threshold: float = 0.1,
        high_threshold: float = 0.25,
        n_bins: int = 10,
    ):
        """
        Initialize PSI calculator.
        
        Args:
            moderate_threshold: PSI threshold for moderate drift (default: 0.1)
            high_threshold: PSI threshold for high drift (default: 0.25)
            n_bins: Number of bins for numerical features (default: 10)
        """
        self.moderate_threshold = moderate_threshold
        self.high_threshold = high_threshold
        self.n_bins = n_bins

    def detect_drift_numerical(
        self, baseline_data: List[float], production_data: List[float]
    ) -> DriftTestResult:
        """
        Calculate PSI for numerical features.
        
        Args:
            baseline_data: Baseline data samples
            production_data: Production data samples
            
        Returns:
            DriftTestResult with PSI value and drift status
        """
        if len(baseline_data) < 20 or len(production_data) < 20:
            return DriftTestResult(
                is_drifted=False,
                statistic=0.0,
                psi_value=0.0,
                severity="low",
                metadata={"error": "Insufficient samples for PSI (min: 20)"},
            )

        # Create bins based on baseline data
        _, bin_edges = np.histogram(baseline_data, bins=self.n_bins)

        # Get frequency distributions
        baseline_freq, _ = np.histogram(baseline_data, bins=bin_edges)
        production_freq, _ = np.histogram(production_data, bins=bin_edges)

        # Convert to proportions (add small epsilon to avoid division by zero)
        epsilon = 1e-6
        baseline_prop = (baseline_freq + epsilon) / (len(baseline_data) + epsilon * self.n_bins)
        production_prop = (production_freq + epsilon) / (len(production_data) + epsilon * self.n_bins)

        # Calculate PSI
        psi = np.sum((production_prop - baseline_prop) * np.log(production_prop / baseline_prop))

        # Determine drift severity
        is_drifted = psi >= self.moderate_threshold
        if psi < self.moderate_threshold:
            severity = "low"
        elif psi < self.high_threshold:
            severity = "moderate"
        else:
            severity = "high"

        return DriftTestResult(
            is_drifted=is_drifted,
            statistic=float(psi),
            psi_value=float(psi),
            severity=severity,
            metadata={
                "baseline_samples": len(baseline_data),
                "production_samples": len(production_data),
                "n_bins": self.n_bins,
                "moderate_threshold": self.moderate_threshold,
                "high_threshold": self.high_threshold,
            },
        )

    def detect_drift_categorical(
        self,
        baseline_distribution: Dict[str, float],
        production_distribution: Dict[str, float],
    ) -> DriftTestResult:
        """
        Calculate PSI for categorical features.
        
        Args:
            baseline_distribution: Baseline category proportions
            production_distribution: Production category proportions
            
        Returns:
            DriftTestResult with PSI value and drift status
        """
        # Get all categories
        all_categories = set(baseline_distribution.keys()) | set(
            production_distribution.keys()
        )

        # Add small epsilon to avoid division by zero
        epsilon = 1e-6

        psi = 0.0
        for category in all_categories:
            baseline_prop = baseline_distribution.get(category, 0.0) + epsilon
            production_prop = production_distribution.get(category, 0.0) + epsilon

            psi += (production_prop - baseline_prop) * np.log(
                production_prop / baseline_prop
            )

        # Determine drift severity
        is_drifted = psi >= self.moderate_threshold
        if psi < self.moderate_threshold:
            severity = "low"
        elif psi < self.high_threshold:
            severity = "moderate"
        else:
            severity = "high"

        return DriftTestResult(
            is_drifted=is_drifted,
            statistic=float(psi),
            psi_value=float(psi),
            severity=severity,
            metadata={
                "n_categories": len(all_categories),
                "moderate_threshold": self.moderate_threshold,
                "high_threshold": self.high_threshold,
            },
        )


class ChiSquareTest:
    """
    Chi-Square test for categorical feature drift detection.
    
    Tests whether observed category frequencies differ significantly
    from expected frequencies.
    """

    def __init__(self, threshold: float = 0.05):
        """
        Initialize Chi-Square test.
        
        Args:
            threshold: p-value threshold for drift detection (default: 0.05)
        """
        self.threshold = threshold

    def detect_drift(
        self,
        baseline_distribution: Dict[str, int],
        production_distribution: Dict[str, int],
    ) -> DriftTestResult:
        """
        Perform Chi-Square test for categorical drift.
        
        Args:
            baseline_distribution: Baseline category counts
            production_distribution: Production category counts
            
        Returns:
            DriftTestResult with test statistics and drift status
        """
        # Get all categories
        all_categories = sorted(
            set(baseline_distribution.keys()) | set(production_distribution.keys())
        )

        if len(all_categories) < 2:
            return DriftTestResult(
                is_drifted=False,
                statistic=0.0,
                p_value=1.0,
                severity="low",
                metadata={"error": "Need at least 2 categories for Chi-Square test"},
            )

        # Create frequency arrays
        baseline_freq = np.array(
            [baseline_distribution.get(cat, 0) for cat in all_categories]
        )
        production_freq = np.array(
            [production_distribution.get(cat, 0) for cat in all_categories]
        )

        # Check for sufficient samples
        if baseline_freq.sum() < 20 or production_freq.sum() < 20:
            return DriftTestResult(
                is_drifted=False,
                statistic=0.0,
                p_value=1.0,
                severity="low",
                metadata={"error": "Insufficient samples for Chi-Square test (min: 20)"},
            )

        # Perform Chi-Square test
        chi2_stat, p_value, dof, expected = stats.chi2_contingency(
            np.array([baseline_freq, production_freq])
        )

        # Determine if drift occurred
        is_drifted = p_value < self.threshold

        # Determine severity based on p-value
        if p_value >= 0.05:
            severity = "low"
        elif p_value >= 0.01:
            severity = "moderate"
        else:
            severity = "high"

        return DriftTestResult(
            is_drifted=is_drifted,
            statistic=float(chi2_stat),
            p_value=float(p_value),
            severity=severity,
            metadata={
                "n_categories": len(all_categories),
                "degrees_of_freedom": int(dof),
                "baseline_samples": int(baseline_freq.sum()),
                "production_samples": int(production_freq.sum()),
                "threshold": self.threshold,
            },
        )
