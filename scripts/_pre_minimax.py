"""Charge le module ai.py d'une révision git donnée, importable dans le paquet chkobba."""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path


def load_pre_minimax_ai(commit: str = "b3caffd^"):
    """Version d'avant le minimax exact, chargée depuis l'historique git.

    Le module est importé sous le nom `chkobba.ai_pre_minimax` pour que ses
    imports relatifs (`from .engine import ...`) trouvent le paquet courant.
    """
    source = subprocess.run(
        ["git", "show", f"{commit}:chkobba/ai.py"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    if "_solve_endgame" in source:
        raise SystemExit(
            f"l'ia.py de {commit} contient déjà le minimax : témoin invalide"
        )
    path = Path(tempfile.gettempdir()) / "chkobba_ai_pre_minimax.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("chkobba.ai_pre_minimax", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
