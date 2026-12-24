import pytest

from livrai import __version__
from livrai.config import ROOT


@pytest.mark.parametrize("document", ["rapport.md", "fiche-modele.md"])
def test_les_documents_donnent_la_version_du_code(document):
    assert f"Version : {__version__}\n" in (ROOT / "docs" / document).read_text("utf-8")
