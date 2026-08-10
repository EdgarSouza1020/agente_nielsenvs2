"""
Configurações e caminhos do serviço de raspagem.
Nada de lógica aqui — só constantes e caminhos.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent  # .../raspagem
REPO_ROOT = BASE_DIR.parent  # .../nielsen_em_producao

# DADOS_DIR aponta pra pasta que contém bi_montado/, fontedados/ e saida_final/.
# Cada máquina (seu Windows, o servidor Linux) tem seu próprio ".env" com o
# caminho certo — assim o código não muda entre ambientes. Sem ".env", cai no
# padrão de assumir que essas pastas estão na raiz do repositório.
load_dotenv(REPO_ROOT / ".env")
DADOS_DIR = Path(os.environ.get("DADOS_DIR", REPO_ROOT))

PASTA_DOWNLOAD_TEMP = BASE_DIR / "downloads_temp"  # scratch local do Selenium, não sincronizado
PASTA_DEBUG = BASE_DIR / "debug"  # screenshots/html quando algo dá errado

PASTA_SAIDA_BASE = DADOS_DIR / "bi_montado" / "Nielsen"
CAMINHO_ESTADO_RASPAGEM = PASTA_SAIDA_BASE / "_estado_raspagem.json"
CAMINHO_STATUS_EXECUCAO = PASTA_SAIDA_BASE / "_status_ultima_execucao.json"
