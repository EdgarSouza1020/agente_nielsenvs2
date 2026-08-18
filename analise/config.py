"""
Configurações e dados fixos do projeto.
Nada de lógica aqui — só constantes, caminhos e credenciais.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent  # .../analise (usado em app.py pro cwd do subprocess)
REPO_ROOT = BASE_DIR.parent  # .../nielsen_em_producao

# DADOS_DIR aponta pra pasta que contém bi_montado/, fontedados/ e saida_final/.
# Cada máquina (seu Windows, o servidor Linux) tem seu próprio ".env" com o
# caminho certo — assim o código não muda entre ambientes. Sem ".env", cai no
# padrão de assumir que essas pastas estão na raiz do repositório.
load_dotenv(REPO_ROOT / ".env")
DADOS_DIR = Path(os.environ.get("DADOS_DIR", REPO_ROOT))

PASTA_FONTEDADOS = DADOS_DIR / "fontedados"
PASTA_SAIDA = DADOS_DIR / "saida_final"
# Cria a pasta de saída se não existir. fontedados NÃO recebe o mesmo tratamento
# de propósito: se ela não existir, é sinal de que o mount/sync não está no ar,
# e é melhor a análise falhar alto a criar uma pasta vazia e mascarar o problema.
PASTA_SAIDA.mkdir(parents=True, exist_ok=True)

# Dentro de PASTA_FONTEDADOS (espelho de \\bi\analytics), os parquet de fato
# e o de dimensão agora ficam em subpastas separadas (nielsen\fato e
# nielsen\dimensao), em vez de soltos na raiz.
PASTA_FONTEDADOS_FATO = PASTA_FONTEDADOS / "nielsen" / "fato"
PASTA_FONTEDADOS_DIMENSAO = PASTA_FONTEDADOS / "nielsen" / "dimensao"

CAMINHO_FATO_CATEGORIA = PASTA_FONTEDADOS_FATO / "fato_venda_nielsen_categoria.parquet"
CAMINHO_FATO_MARCA = PASTA_FONTEDADOS_FATO / "fato_venda_nielsen_marca.parquet"
# Nível SKU (código de barras) - usado no plano de ação do PPTX (preço vs.
# mercado, candidatos a sortimento, competitividade). CAMINHO_DIM_PRODUTO
# tem a dimensão (Comprador/Categoria/Marca/Produto por código de barras);
# CAMINHO_FATO_BARRA tem Venda/Price Índex/PMV/% Venda Oferta por semana e canal.
CAMINHO_DIM_PRODUTO = PASTA_FONTEDADOS_DIMENSAO / "dim_produto_nielsen.parquet"
CAMINHO_FATO_BARRA = PASTA_FONTEDADOS_FATO / "fato_venda_nielsen_barra.parquet"
CAMINHO_SAIDA_FINAL = PASTA_SAIDA / "arquivo_final_n8n.xlsx"

# NOVO: onde fica salvo o "fingerprint" (impressão digital) do último
# parquet que já foi processado com sucesso pela análise. É contra esse
# valor que /verificar-parquet compara pra saber se o conteúdo mudou.
CAMINHO_ESTADO_ANALISE = PASTA_SAIDA / "_estado_analise.json"

# Status gravado pelo raspagem.py (raspagem/config.py::CAMINHO_STATUS_EXECUCAO)
# com a semana REAL da Nielsen (ex: "S31") - a coluna "%IdSemana" dos
# parquet fica travada (sempre "222026"), então essa é a única fonte
# confiável da semana. Usado só pra popular a coluna "Semana" do Excel.
CAMINHO_STATUS_RASPAGEM = DADOS_DIR / "bi_montado" / "Nielsen" / "_status_ultima_execucao.json"

# ============================================================
# APRESENTAÇÃO (PPTX por comprador/canal, anexada ao e-mail pelo n8n)
# ============================================================
# Template oficial é ativo de código/marca (fica dentro do repo, versionado),
# diferente dos dados em DADOS_DIR que são sincronizados/gerados em runtime.
CAMINHO_TEMPLATE_PPTX = BASE_DIR / "template_oficial.pptx"
PASTA_APRESENTACOES = PASTA_SAIDA / "apresentacoes"
PASTA_APRESENTACOES.mkdir(parents=True, exist_ok=True)

# Nome do grupo exibido no PPTX, varia por canal (mesma "Rede Top" de CNPJ,
# mas com razão social diferente por canal de atuação).
GRUPO_NOME_POR_CANAL = {
    "Varejo": "Rede Top",
    "Atacado": "Preceiro",
}

# ============================================================
# MAPEAMENTO DE E-MAIL (compradores e gerentes)
# ============================================================
EMAIL_COMPRADORES = {
    "Erica Duarte": "erica.duarte@redetop.com.br",
    "Juliana Masson": "juliana.masson@redetop.com.br",
    "Luiz Putka": "luiz.putka@redetop.com.br",
    "Luciano Giacomini": "luciano.giacomini@redetop.com.br",
    "Lucas Otavio Bueno": "lucas.bueno@redetop.com.br",
    "Camila Petry Caitano": "camila.caitano@redetop.com.br",
    "Sérgio Carlini": "ervino.carlini@redetop.com.br",
    "Gabriel Figurski": "gabriel.figurski@redetop.com.br",
    "Marlon Luis Dos Santos": "marlon.santos@redetop.com.br",
    "Mariane Goncalves": "mariane.goncalves@redetop.com.br",
    #"Gabriel Arthur - Pad. Ind.": "gabriel.arthur@redetop.com.br",
    "Sonemar Lotti": "sonemar.lotti@redetop.com.br",
    #"Gabriel Arthur - Inf Sabor": "gabriel.arthur@redetop.com.br",
    #"Thales Ramon Saldanha": "thales.saldanha@redetop.com.br",
    "Elisa Henkels - Almoxarifado": "elisa.henkels@redetop.com.br",
}

EMAIL_GERENTES = {
    "Erica Duarte": "erica.duarte@redetop.com.br",
    "Juliana Masson": "erica.duarte@redetop.com.br",
    "Mariane Goncalves": "erica.duarte@redetop.com.br",
    #"Gabriel Arthur - Pad. Ind.": "erica.duarte@redetop.com.br",
    #"Gabriel Arthur - Inf Sabor": "erica.duarte@redetop.com.br",
    "Elisa Henkels - Almoxarifado": "erica.duarte@redetop.com.br",
    "Luiz Putka": "eduardo.bernz@redetop.com.br",
    "Luciano Giacomini": "eduardo.bernz@redetop.com.br",
    "Lucas Otavio Bueno": "eduardo.bernz@redetop.com.br",
    "Camila Petry Caitano": "eduardo.bernz@redetop.com.br",
    "Sérgio Carlini": "eduardo.bernz@redetop.com.br",
    "Gabriel Figurski": "eduardo.bernz@redetop.com.br",
    "Marlon Luis Dos Santos": "eduardo.bernz@redetop.com.br",
    #"Thales Ramon Saldanha": "eduardo.bernz@redetop.com.br",
    "Sonemar Lotti": "douglas.campestrini@redetop.com.br",
}
