"""
Example script demonstrating how to use the ML Observability System.

This script shows:
1. Registering a baseline
2. Logging predictions
3. Checking drift status
4. Monitoring performance
"""

import requests
import time
import numpy as np
from datetime import datetime

# API base URL
BASE_URL = "http://localhost:8000/api/v1"

# Model configuration
MODEL_ID = "fraud_detector_v2"
MODEL_VERSION = "v2.1.0"


def register_baseline():
    """Register baseline distribution for the model."""
    print("📊 Registering baseline distribution...")

    # Generate synthetic baseline data
    np.random.seed(42)
    transaction_amounts = np.random.lognormal(4.5, 1.2, 1000)

    baseline_data = {
        "model_id": MODEL_ID,
        "version": MODEL_VERSION,
        "features": {
            "transaction_amount": {
                "type": "numerical",
                "mean": float(np.mean(transaction_amounts)),
                "std": float(np.std(transaction_amounts)),
                "min": float(np.min(transaction_amounts)),
                "max": float(np.max(transaction_amounts)),
                "quantiles": {
                    "0.25": float(np.percentile(transaction_amounts, 25)),
                    "0.5": float(np.percentile(transaction_amounts, 50)),
                    "0.75": float(np.percentile(transaction_amounts, 75)),
                },
                "sample_data": transaction_amounts.tolist(),
            },
            "merchant_category": {
                "type": "categorical",
                "categories": {
                    "retail": 0.35,
                    "food": 0.25,
                    "online": 0.20,
                    "travel": 0.15,
                    "other": 0.05,
                },
                "total_count": 1000,
            },
            "user_age": {
                "type": "numerical",
                "mean": 35.5,
                "std": 12.3,
                "min": 18.0,
                "max": 80.0,
                "sample_data": np.random.normal(35.5, 12.3, 1000).tolist(),
            },
        },
    }

    response = requests.post(f"{BASE_URL}/baselines", json=baseline_data)

    if response.status_code in [200, 201]:
        print("✅ Baseline registered successfully")
        print(f"   Version: {response.json()['version']}")
        print(f"   Features: {response.json()['feature_count']}")
    else:
        print(f"❌ Failed to register baseline: {response.text}")

    return response.status_code in [200, 201]


def log_predictions(n_predictions=100, drift=False):
    """Log predictions to the system."""
    print(f"\n📝 Logging {n_predictions} predictions (drift={drift})...")

    categories = ["retail", "food", "online", "travel", "other"]
    category_probs = [0.35, 0.25, 0.20, 0.15, 0.05]

    if drift:
        # Introduce drift: shift distributions
        print("   ⚠️  Introducing drift in data...")
        amount_mean, amount_std = 6.0, 1.5  # Higher amounts
        age_mean, age_std = 45.0, 10.0  # Older users
        category_probs = [0.10, 0.15, 0.50, 0.20, 0.05]  # More online
    else:
        amount_mean, amount_std = 4.5, 1.2
        age_mean, age_std = 35.5, 12.3

    success_count = 0
    for i in range(n_predictions):
        # Generate synthetic prediction data
        features = {
            "transaction_amount": float(np.random.lognormal(amount_mean, amount_std)),
            "merchant_category": np.random.choice(categories, p=category_probs),
            "user_age": float(np.random.normal(age_mean, age_std)),
            "account_age_days": int(np.random.uniform(30, 2000)),
        }

        # Simulate prediction (0 = legitimate, 1 = fraud)
        prediction = int(features["transaction_amount"] > 500)

        # Occasionally add ground truth (with some delay)
        ground_truth = prediction if np.random.random() > 0.3 else None

        prediction_data = {
            "model_id": MODEL_ID,
            "features": features,
            "prediction": prediction,
            "ground_truth": ground_truth,
        }

        response = requests.post(f"{BASE_URL}/predictions", json=prediction_data)

        if response.status_code in [200, 201]:
            success_count += 1

        # Small delay to simulate realistic traffic
        time.sleep(0.01)

    print(f"✅ Successfully logged {success_count}/{n_predictions} predictions")


def check_drift_status():
    """Check current drift status."""
    print("\n🔍 Checking drift status...")

    response = requests.get(f"{BASE_URL}/drift/{MODEL_ID}?window_hours=1")

    if response.status_code == 200:
        data = response.json()
        print(f"\n{'='*60}")
        print(f"Drift Status for {data['model_id']}")
        print(f"{'='*60}")
        print(f"Has Drift: {data['has_drift']}")
        print(f"Timestamp: {data['timestamp']}\n")

        for feature in data["features"]:
            print(f"Feature: {feature['feature_name']}")
            print(f"  Test Type: {feature['test_type']}")
            print(f"  Statistic: {feature['statistic']:.4f}")

            if feature['p_value'] is not None:
                print(f"  P-value: {feature['p_value']:.4f}")

            if feature['psi_value'] is not None:
                print(f"  PSI: {feature['psi_value']:.4f}")

            print(f"  Drifted: {feature['is_drifted']}")
            print(f"  Severity: {feature['drift_severity']}")
            print(f"  Sample Size: {feature['sample_size']}\n")

    elif response.status_code == 400:
        print(f"⚠️  {response.json()['detail']}")
    else:
        print(f"❌ Failed to check drift: {response.text}")


def check_performance():
    """Check model performance metrics."""
    print("\n📈 Checking performance metrics...")

    response = requests.get(f"{BASE_URL}/performance/{MODEL_ID}?window_hours=1")

    if response.status_code == 200:
        data = response.json()
        print(f"\n{'='*60}")
        print(f"Performance Metrics for {data['model_id']}")
        print(f"{'='*60}")
        print(f"Window: {data['window_start']} to {data['window_end']}")
        print(f"Sample Count: {data['sample_count']}\n")

        for metric_name, metric_value in data["metrics"].items():
            print(f"  {metric_name}: {metric_value:.4f}")

    elif response.status_code == 404:
        print(f"⚠️  {response.json()['detail']}")
    else:
        print(f"❌ Failed to check performance: {response.text}")


def check_alerts():
    """Check active alerts."""
    print("\n🚨 Checking active alerts...")

    response = requests.get(f"{BASE_URL}/alerts?model_id={MODEL_ID}")

    if response.status_code == 200:
        alerts = response.json()

        if not alerts:
            print("✅ No active alerts")
        else:
            print(f"\n{'='*60}")
            print(f"Active Alerts ({len(alerts)})")
            print(f"{'='*60}\n")

            for alert in alerts:
                print(f"Alert #{alert['id']}")
                print(f"  Type: {alert['alert_type']}")
                print(f"  Severity: {alert['severity']}")
                print(f"  Title: {alert['title']}")
                print(f"  Message: {alert['message']}")
                print(f"  Created: {alert['created_at']}")
                print(f"  Acknowledged: {alert['is_acknowledged']}\n")
    else:
        print(f"❌ Failed to check alerts: {response.text}")


def main():
    """Run the complete demo."""
    print("\n" + "="*60)
    print("ML Observability System - Demo Script")
    print("="*60 + "\n")

    # Step 1: Register baseline
    if not register_baseline():
        print("\n⚠️  Baseline registration failed. Exiting.")
        return

    # Step 2: Log normal predictions
    log_predictions(n_predictions=150, drift=False)

    # Wait a bit for processing
    time.sleep(2)

    # Step 3: Check drift (should be low/no drift)
    check_drift_status()

    # Step 4: Check performance
    check_performance()

    # Step 5: Introduce drift
    print("\n" + "="*60)
    print("Introducing Data Drift...")
    print("="*60)

    log_predictions(n_predictions=150, drift=True)

    # Wait for processing
    time.sleep(2)

    # Step 6: Check drift again (should detect drift)
    check_drift_status()

    # Step 7: Check alerts
    check_alerts()

    print("\n" + "="*60)
    print("Demo Complete!")
    print("="*60)
    print("\n💡 Next steps:")
    print("   - View the dashboard: http://localhost:8000/docs")
    print("   - Check Prometheus metrics: http://localhost:8000/metrics")
    print("   - Review alerts in the database")


if __name__ == "__main__":
    # Check if API is running
    try:
        response = requests.get("http://localhost:8000/health")
        if response.status_code == 200:
            main()
        else:
            print("❌ API health check failed. Is the server running?")
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to API. Please start the server:")
        print("   docker-compose up -d")
        print("   OR")
        print("   uvicorn app.main:app --reload")
