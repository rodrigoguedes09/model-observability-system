"""Unit tests for drift detection services."""

import pytest
import numpy as np
from app.services.drift_detection import (
    KolmogorovSmirnovTest,
    PopulationStabilityIndex,
    ChiSquareTest,
)


class TestKolmogorovSmirnovTest:
    """Tests for KS test drift detection."""

    def test_no_drift_same_distribution(self):
        """Test that identical distributions show no drift."""
        ks_test = KolmogorovSmirnovTest(threshold=0.05)

        # Generate same distribution
        np.random.seed(42)
        baseline = np.random.normal(0, 1, 1000).tolist()
        production = np.random.normal(0, 1, 1000).tolist()

        result = ks_test.detect_drift(baseline, production)

        assert result.is_drifted == False
        assert result.p_value > 0.05

    def test_drift_different_distribution(self):
        """Test that different distributions show drift."""
        ks_test = KolmogorovSmirnovTest(threshold=0.05)

        # Generate different distributions
        np.random.seed(42)
        baseline = np.random.normal(0, 1, 1000).tolist()
        production = np.random.normal(2, 1, 1000).tolist()  # Shifted mean

        result = ks_test.detect_drift(baseline, production)

        assert result.is_drifted == True
        assert result.p_value < 0.05

    def test_insufficient_samples(self):
        """Test handling of insufficient samples."""
        ks_test = KolmogorovSmirnovTest(threshold=0.05)

        baseline = [1, 2, 3]
        production = [4, 5, 6]

        result = ks_test.detect_drift(baseline, production)

        assert result.is_drifted == False
        assert "Insufficient samples" in result.metadata["error"]


class TestPopulationStabilityIndex:
    """Tests for PSI calculation."""

    def test_psi_no_drift_numerical(self):
        """Test PSI with no drift in numerical data."""
        psi_calc = PopulationStabilityIndex(
            moderate_threshold=0.1, high_threshold=0.25
        )

        np.random.seed(42)
        baseline = np.random.normal(100, 20, 1000).tolist()
        production = np.random.normal(100, 20, 1000).tolist()

        result = psi_calc.detect_drift_numerical(baseline, production)

        assert result.is_drifted == False
        assert result.psi_value < 0.1

    def test_psi_drift_numerical(self):
        """Test PSI with drift in numerical data."""
        psi_calc = PopulationStabilityIndex(
            moderate_threshold=0.1, high_threshold=0.25
        )

        np.random.seed(42)
        baseline = np.random.normal(100, 20, 1000).tolist()
        production = np.random.normal(150, 30, 1000).tolist()  # Shifted

        result = psi_calc.detect_drift_numerical(baseline, production)

        assert result.is_drifted == True
        assert result.psi_value > 0.1

    def test_psi_categorical(self):
        """Test PSI with categorical data."""
        psi_calc = PopulationStabilityIndex(
            moderate_threshold=0.1, high_threshold=0.25
        )

        baseline_dist = {"A": 0.5, "B": 0.3, "C": 0.2}
        production_dist = {"A": 0.3, "B": 0.4, "C": 0.3}  # Shifted

        result = psi_calc.detect_drift_categorical(baseline_dist, production_dist)

        assert result.psi_value > 0


class TestChiSquareTest:
    """Tests for Chi-Square test."""

    def test_chi_square_no_drift(self):
        """Test Chi-Square with no drift."""
        chi_test = ChiSquareTest(threshold=0.05)

        baseline = {"A": 500, "B": 300, "C": 200}
        production = {"A": 510, "B": 290, "C": 200}

        result = chi_test.detect_drift(baseline, production)

        assert result.is_drifted == False
        assert result.p_value > 0.05

    def test_chi_square_drift(self):
        """Test Chi-Square with drift."""
        chi_test = ChiSquareTest(threshold=0.05)

        baseline = {"A": 500, "B": 300, "C": 200}
        production = {"A": 200, "B": 300, "C": 500}  # Significant shift

        result = chi_test.detect_drift(baseline, production)

        assert result.is_drifted == True
        assert result.p_value < 0.05

    def test_insufficient_categories(self):
        """Test handling of insufficient categories."""
        chi_test = ChiSquareTest(threshold=0.05)

        baseline = {"A": 100}
        production = {"A": 100}

        result = chi_test.detect_drift(baseline, production)

        assert result.is_drifted == False
        assert "at least 2 categories" in result.metadata["error"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
