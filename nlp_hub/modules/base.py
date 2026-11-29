"""The contract every NLP feature follows."""
from abc import ABC, abstractmethod


class NLPModule(ABC):
    """Subclass this to add a feature.

    name        URL slug: the feature is served at POST /api/<name>
    title       label shown in the UI
    description one line shown under the title
    nav_label   optional shorter label for the navigation bar
    icon        optional icon name from nlp_hub/templates/partials/icons.html
    sample      optional example text for the "Use sample text" button
    """

    name: str
    title: str
    description: str
    order: int = 100  # position of the feature in the UI
    nav_label: str = ""
    icon: str = "spark"
    sample: str = ""

    @abstractmethod
    def run(self, text: str) -> dict:
        """Analyse text and return a JSON-serialisable dict.

        Raise ValueError for input the user can fix.
        """
