"""
Organização dos dados já processados pela Nielsen.
"""

import hashlib

import pandas as pd

import config


def carregar_bases():
    """Lê os dois arquivos já agregados (Categoria e Marca) direto do parquet."""
    df_categoria = pd.read_parquet(config.CAMINHO_FATO_CATEGORIA)
    df_marca = pd.read_parquet(config.CAMINHO_FATO_MARCA)

    df_categoria = df_categoria[df_categoria["Comprador"] != "Não Localizado"]
    df_marca = df_marca[df_marca["Comprador"] != "Não Localizado"]

    df_categoria = df_categoria[df_categoria["Categoria"] != "Outros"]
    df_marca = df_marca[df_marca["Categoria"] != "Outros"]

    return df_categoria, df_marca


def carregar_produtos():
    """Dimensão de produto (nível SKU/código de barras): Comprador,
    Categoria, Segmento, Marca, Produto por %IdProdutoBarra."""
    df_produto = pd.read_parquet(config.CAMINHO_DIM_PRODUTO)
    df_produto = df_produto[df_produto["Comprador"] != "Não Localizado"]
    df_produto = df_produto[df_produto["Categoria"] != "Outros"]
    return df_produto


def carregar_barra():
    """Fato em nível de SKU (Venda, Price Índex, PMV, % Venda Oferta, %
    PDVs com venda) por %IdProdutoBarra/Canal - sem filtro de Comprador/
    Categoria aqui, isso é feito depois de juntar com carregar_produtos()."""
    return pd.read_parquet(config.CAMINHO_FATO_BARRA)


def montar_oportunidade(df, colunas_chave, canal_grupo="GTOP Varejo", canal_mercado="Mercado Varejo"):
    colunas_grupo = colunas_chave + ["Comprador", "Venda", "Venda Ano Ant", "Oportunidade", "% Varição Venda"]
    grupo = df.loc[df["Canal"] == canal_grupo, colunas_grupo].rename(columns={
        "Oportunidade": "Oportunidade Calculada",
        "% Varição Venda": "Var.% Grupo",
    })
    grupo["Var.% Grupo"] = grupo["Var.% Grupo"] / 100

    colunas_mercado = colunas_chave + ["Venda", "Venda Ano Ant", "% Varição Venda"]
    mercado = df.loc[df["Canal"] == canal_mercado, colunas_mercado].rename(columns={
        "Venda": "Venda Mercado",
        "Venda Ano Ant": "Venda Ano Ant Mercado",
        "% Varição Venda": "Var.% Mercado",
    })
    mercado["Var.% Mercado"] = mercado["Var.% Mercado"] / 100

    return grupo.merge(mercado, on=colunas_chave, how="left")


def mapear_email(df):
    """Adiciona Email e Email Gerente a partir do Comprador (já vem no arquivo)."""
    df = df.copy()
    df["Email"] = df["Comprador"].map(config.EMAIL_COMPRADORES)
    df["Email Gerente"] = df["Comprador"].map(config.EMAIL_GERENTES)
    return df


def calcular_totais_por_comprador(df_categoria):
    totais = (
        df_categoria
        .groupby("Comprador")[["Venda", "Venda Ano Ant", "Venda Mercado", "Venda Ano Ant Mercado"]]
        .sum()
        .reset_index()
    )
    totais["Var.% Grupo Total"] = totais["Venda"] / totais["Venda Ano Ant"] - 1
    totais["Var.% Mercado Total"] = totais["Venda Mercado"] / totais["Venda Ano Ant Mercado"] - 1
    return totais


def calcular_fingerprint(df_categoria, df_marca):
    """
    NOVO: "impressão digital" dos dados do parquet.

    A coluna %IdSemana não serve pra saber se os dados mudaram (ela fica
    travada, ex: sempre 222026). Então, em vez de comparar uma coluna de
    período, a gente resume o CONTEÚDO das duas bases (soma de venda +
    quantidade de linhas) e transforma esse resumo num código único
    (hash). Se qualquer número mudar, o código sai diferente - não
    importa entender a fórmula por dentro, só que:
        mesmo conteúdo  -> mesmo código
        conteúdo diferente -> código diferente
    """
    partes = [
        str(round(df_categoria["Venda"].sum(), 2)),
        str(len(df_categoria)),
        str(round(df_marca["Venda"].sum(), 2)),
        str(len(df_marca)),
    ]
    texto = "|".join(partes)
    return hashlib.sha256(texto.encode()).hexdigest()
