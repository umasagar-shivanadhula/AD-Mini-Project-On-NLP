"""Entry point: python app.py"""
from pathlib import Path

from dotenv import load_dotenv

from nlp_hub import create_app

load_dotenv(Path(__file__).with_name(".env"))

app = create_app()

if __name__ == "__main__":
    app.run(debug=False, port=5000)
