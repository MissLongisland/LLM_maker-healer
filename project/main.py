import sys
from config import Config
from core.pipeline import Pipeline

if __name__ == "__main__":
    config = Config()
    pipeline = Pipeline(config)
    is_success = pipeline.run()
    sys.exit(0 if is_success else 1)