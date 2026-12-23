import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.ml.classifier import TransactionClassifier  # noqa: E402


def main() -> None:
    clf = TransactionClassifier()
    meta = clf.train_and_evaluate(version="1.0.0")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
