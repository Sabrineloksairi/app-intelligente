from livrai.cli import main
from livrai.config import ROOT

EXEMPLE = ROOT / "exemples" / "commandes_du_jour.csv"


def test_commandes_triees_par_risque(entraine, capsys):
    assert main([str(EXEMPLE), "--toutes"]) == 0
    *lignes, resume = capsys.readouterr().out.splitlines()
    risques = [int(ligne.split()[1].rstrip("%")) for ligne in lignes]
    assert len(risques) == 150 and risques == sorted(risques, reverse=True)
    main([str(EXEMPLE)])
    alertes = capsys.readouterr().out.splitlines()[:-1]
    assert resume == f"{len(alertes)} alertes sur 150 commandes"
    assert all("ne rien changer" not in ligne for ligne in alertes)


def test_erreurs_claires(entraine, tmp_path, monkeypatch, capsys):
    assert main([str(tmp_path / "absent.csv")]) == 1
    assert "absent.csv" in capsys.readouterr().err
    (tmp_path / "vide.csv").write_text("a,b\n1,2\n", "utf-8")
    assert main([str(tmp_path / "vide.csv")]) == 1
    assert "Colonnes manquantes" in capsys.readouterr().err
    monkeypatch.setenv("LIVRAI_MODELS_DIR", str(tmp_path))
    assert main([str(EXEMPLE)]) == 1
    assert "LIVRAI_MODELS_DIR" in capsys.readouterr().err
