"""
Plano de ação em nível de SKU (código de barras) — usado nos slides
"Categoria Prioritária — Ações em SKU" e "Competitividade" do PPTX.

Cruza dim_produto_nielsen.parquet (Comprador/Categoria/Marca/Produto por
código de barras) com fato_venda_nielsen_barra.parquet (Venda, Price Índex,
PMV, % Venda Oferta por código de barras e canal).
"""

import pandas as pd


def classificar_curva_abc(df, coluna_valor):
    """
    Curva ABC clássica (Pareto): ordena por coluna_valor desc, calcula %
    acumulado sobre o total, rotula "A" (acumulado <= 80%), "B" (<= 95%),
    "C" (resto). Devolve uma Series alinhada ao índice de df.
    """
    ordenado = df[coluna_valor].sort_values(ascending=False)
    total = ordenado.sum()
    if total <= 0:
        return pd.Series("C", index=df.index)
    acumulado = ordenado.cumsum() / total
    curva = pd.cut(acumulado, bins=[-float("inf"), 0.8, 0.95, float("inf")], labels=["A", "B", "C"])
    return curva.reindex(df.index)


def preco_acima_mercado(df_barra_grupo, df_produto, categoria, price_index_min=110, top_n=4):
    """
    SKUs da categoria (todas as marcas) com venda real na rede e preço
    (Price Índex) price_index_min% ou mais acima da média do mercado.
    Ordenado pela venda da rede desc (relevância pra nós).
    """
    produtos_categoria = df_produto[df_produto["Categoria"] == categoria]
    if produtos_categoria.empty:
        return []

    ids = set(produtos_categoria["%IdProdutoBarra"])
    sub = df_barra_grupo[
        df_barra_grupo["%IdProdutoBarra"].isin(ids)
        & (df_barra_grupo["Venda"] > 0)
        & (df_barra_grupo["Price Índex"] >= price_index_min)
    ]
    if sub.empty:
        return []

    sub = sub.sort_values("Venda", ascending=False).head(top_n)
    merged = sub.merge(produtos_categoria[["%IdProdutoBarra", "Produto", "Marca"]],
                       on="%IdProdutoBarra", how="left")
    return [
        {
            "nome": row["Produto"],
            "codigo_barras": row["%IdProdutoBarra"],
            "marca": row["Marca"],
            "venda": row["Venda"],
            "price_index": row["Price Índex"],
            "pmv": row["PMV"],
            "venda_oferta": row["% Venda Oferta"],
        }
        for _, row in merged.iterrows()
    ]


def candidatos_sortimento(df_barra_grupo, df_barra_mercado, df_produto, categoria, top_n=3):
    """
    SKUs da categoria vendidos no mercado mas SEM nenhuma venda na rede
    (candidatos a cadastro). Ordenado pela venda do mercado desc.
    """
    produtos_categoria = df_produto[df_produto["Categoria"] == categoria]
    if produtos_categoria.empty:
        return []

    ids = set(produtos_categoria["%IdProdutoBarra"])
    ids_com_venda_grupo = set(
        df_barra_grupo.loc[
            df_barra_grupo["%IdProdutoBarra"].isin(ids) & (df_barra_grupo["Venda"] > 0),
            "%IdProdutoBarra",
        ]
    )
    faltantes = ids - ids_com_venda_grupo
    if not faltantes:
        return []

    sub = df_barra_mercado[
        df_barra_mercado["%IdProdutoBarra"].isin(faltantes)
        & (df_barra_mercado["Venda"] > 0)
    ]
    if sub.empty:
        return []

    sub = sub.sort_values("Venda", ascending=False).head(top_n)
    merged = sub.merge(produtos_categoria[["%IdProdutoBarra", "Produto", "Marca"]],
                       on="%IdProdutoBarra", how="left")
    return [
        {
            "nome": row["Produto"],
            "codigo_barras": row["%IdProdutoBarra"],
            "marca": row["Marca"],
            "venda_mercado": row["Venda"],
            "pmv_mercado": row["PMV"],
        }
        for _, row in merged.iterrows()
    ]


def competitividade_curva_a(df_barra_grupo, df_barra_mercado, df_produto, comprador, price_index_min=110, top_n=20):
    """
    Universo = todos os SKUs das categorias desse comprador. Curva ABC por
    venda da rede E por venda do mercado (mesmo universo, dois rankings
    independentes); fica só quem é Curva A nos dois E está com preço
    price_index_min% ou mais acima do mercado. Ordenado pela venda do
    mercado desc (relevância no mercado) - limitado aos top_n mais
    relevantes pra manter a tabela apresentável (o universo pode ter
    dezenas de itens elegíveis num comprador com muitas categorias).
    """
    produtos_comprador = df_produto[df_produto["Comprador"] == comprador]
    if produtos_comprador.empty:
        return []

    ids = set(produtos_comprador["%IdProdutoBarra"])
    grupo = df_barra_grupo[df_barra_grupo["%IdProdutoBarra"].isin(ids) & (df_barra_grupo["Venda"] > 0)].copy()
    mercado = df_barra_mercado[df_barra_mercado["%IdProdutoBarra"].isin(ids) & (df_barra_mercado["Venda"] > 0)].copy()
    if grupo.empty or mercado.empty:
        return []

    grupo["Curva Grupo"] = classificar_curva_abc(grupo, "Venda")
    mercado["Curva Mercado"] = classificar_curva_abc(mercado, "Venda")
    mercado_cols = mercado[["%IdProdutoBarra", "Venda", "PMV", "Curva Mercado"]].rename(
        columns={"Venda": "Venda Mercado", "PMV": "PMV Mercado"}
    )

    combinado = grupo.merge(mercado_cols, on="%IdProdutoBarra", how="inner")
    combinado = combinado[
        (combinado["Curva Grupo"] == "A")
        & (combinado["Curva Mercado"] == "A")
        & (combinado["Price Índex"] >= price_index_min)
    ]
    if combinado.empty:
        return []

    combinado = combinado.sort_values("Venda Mercado", ascending=False).head(top_n)
    merged = combinado.merge(produtos_comprador[["%IdProdutoBarra", "Produto", "Marca", "Categoria"]],
                             on="%IdProdutoBarra", how="left")
    return [
        {
            "nome": row["Produto"],
            "codigo_barras": row["%IdProdutoBarra"],
            "marca": row["Marca"],
            "categoria": row["Categoria"],
            "pmv_grupo": row["PMV"],
            "pmv_mercado": row["PMV Mercado"],
            "price_index": row["Price Índex"],
            "venda_oferta": row["% Venda Oferta"],
        }
        for _, row in merged.iterrows()
    ]


def montar_dados_sku(df_barra_grupo, df_barra_mercado, df_produto, comprador, categoria_prioritaria):
    """
    Monta o dict de dados de SKU pra UM comprador/canal, usado pelos slides
    de plano de ação e competitividade do PPTX.

    df_barra_grupo/df_barra_mercado: fato_venda_nielsen_barra já filtrado
    pelo Canal (GTOP.../Mercado...) do canal em questão - filtrar uma vez
    só por canal (não por comprador) evita reprocessar as ~145 mil linhas
    do fato pra cada um dos ~20 compradores.
    """
    if categoria_prioritaria is not None:
        preco_alto = preco_acima_mercado(df_barra_grupo, df_produto, categoria_prioritaria)
        sortimento = candidatos_sortimento(df_barra_grupo, df_barra_mercado, df_produto, categoria_prioritaria)
    else:
        preco_alto, sortimento = [], []

    competitividade = competitividade_curva_a(df_barra_grupo, df_barra_mercado, df_produto, comprador)

    return {
        "categoria_prioritaria": categoria_prioritaria,
        "preco_alto": preco_alto,
        "sortimento": sortimento,
        "competitividade": competitividade,
    }
