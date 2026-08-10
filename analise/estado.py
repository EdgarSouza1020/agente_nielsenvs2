"""
"Memória" em disco entre uma execução e outra.

O Python esquece tudo quando o script termina de rodar. Pra saber, na
próxima vez, "qual foi a última semana que eu já vi" ou "qual foi o
resultado da última execução", a gente salva isso num arquivo .json
simples e lê ele de novo na execução seguinte.
"""

import json
from pathlib import Path


def ler_estado(caminho):
    """Lê o arquivo de estado. Se ainda não existir (1ª execução), devolve vazio."""
    caminho = Path(caminho)
    if not caminho.exists():
        return {}
    with open(caminho, "r", encoding="utf-8") as f:
        return json.load(f)


def salvar_estado(caminho, dados):
    """Salva (sobrescrevendo) o arquivo de estado com os dados atuais."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)
