from proofcv.config import load_settings
from proofcv.storage import Storage


def main():
    settings = load_settings()
    Storage(settings.data_dir / "proofcv.sqlite3").initialize()
    print(f"ProofCV storage ready. Provider: {settings.provider}")


if __name__ == "__main__":
    main()
