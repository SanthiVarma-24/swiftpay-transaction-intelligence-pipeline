
"""
Centralized configuration loader for the SwiftPay pipeline.

Reads simulation parameters from a YAML configuration file.
"""

from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent

CONFIG_PATH = PROJECT_ROOT / "config" / "simulation.yaml"


def validate_config(config: dict) -> None:

    review_threshold = config["risk_events"]["review_threshold"]
    block_threshold = config["risk_events"]["block_threshold"]

    if type(review_threshold) is not int or type(block_threshold) is not int:

        raise TypeError(
            "Review and block thresholds must be integers"
        )

    if not 0 <= review_threshold < block_threshold <= 100:

        raise ValueError(
            f"Invalid risk thresholds: review={review_threshold}, "
            f"block={block_threshold}"
        )        

def load_config() -> dict:
    """
    Load the simulation configuration.

    Returns:
        Dictionary containing simulation settings.

    Raises:
        FileNotFoundError: If the configuration file is missing.
        ValueError: If the configuration is empty or invalid.
    """

    if not CONFIG_PATH.is_file():

        raise FileNotFoundError(
            f"Configuration file not found: {CONFIG_PATH}"
        )

    with open(CONFIG_PATH, mode="r", encoding="utf-8") as file:

        config = yaml.safe_load(file)

    if not isinstance(config, dict) or not config:

        raise ValueError(
            "Configuration must be a non-empty dictionary"
        )

    validate_config(config)

    return config

if __name__ == "__main__":

    config = load_config()

    print(type(config))

    print(config)