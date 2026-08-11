"""
Plano de ação em nível de SKU (código de barras) — usado nos slides
"Categoria Prioritária — Ações em SKU", "Competitividade" e "Padrão de
Mercado" do PPTX.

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


def preco_acima_mercado(df_barra_grupo, df_barra_mercado, df_produto, categoria, price_index_min=110, top_n=4):
    """
    SKUs da categoria (todas as marcas) com venda real na rede e preço
    (Price Índex) price_index_min% ou mais acima da média do mercado.
    Ordenado pela venda da rede desc (relevância pra nós). Traz o PMV,
    Curva ABC (pela nossa própria venda) e "% PDVs com venda" (nossa
    distribuição) da rede, além do PMV e "% Venda Oferta" do mercado pra
    comparação direta no slide.
    """
    produtos_categoria = df_produto[df_produto["Categoria"] == categoria]
    if produtos_categoria.empty:
        return []

    ids = set(produtos_categoria["%IdProdutoBarra"])
    universo_grupo = df_barra_grupo[
        df_barra_grupo["%IdProdutoBarra"].isin(ids) & (df_barra_grupo["Venda"] > 0)
    ].copy()
    if universo_grupo.empty:
        return []
    universo_grupo["Curva Grupo"] = classificar_curva_abc(universo_grupo, "Venda")

    sub = universo_grupo[universo_grupo["Price Índex"] >= price_index_min]
    if sub.empty:
        return []
    sub = sub.sort_values("Venda", ascending=False).head(top_n)

    mercado_cols = df_barra_mercado.loc[
        df_barra_mercado["%IdProdutoBarra"].isin(ids), ["%IdProdutoBarra", "PMV", "% Venda Oferta"]
    ].rename(columns={"PMV": "PMV Mercado", "% Venda Oferta": "% Venda Oferta Mercado"})
    merged = (
        sub.merge(produtos_categoria[["%IdProdutoBarra", "Produto", "Marca"]], on="%IdProdutoBarra", how="left")
           .merge(mercado_cols, on="%IdProdutoBarra", how="left")
    )
    return [
        {
            "nome": row["Produto"],
            "codigo_barras": row["%IdProdutoBarra"],
            "marca": row["Marca"],
            "venda": row["Venda"],
            "price_index": row["Price Índex"],
            "pmv": row["PMV"],
            "pmv_mercado": row["PMV Mercado"],
            "venda_oferta": row["% Venda Oferta"],
            "venda_oferta_mercado": row["% Venda Oferta Mercado"],
            "curva_grupo": row["Curva Grupo"],
            "distribuicao": row["% PDVs com venda"],
        }
        for _, row in merged.iterrows()
    ]


def candidatos_sortimento(df_barra_grupo, df_barra_mercado, df_produto, categoria, top_n=3):
    """
    SKUs da categoria vendidos no mercado mas SEM nenhuma venda na rede
    (candidatos a cadastro). Ordenado pela venda do mercado desc.

    Rank/Curva são calculados sobre o UNIVERSO inteiro da categoria no
    mercado (não só os candidatos) - "rank_mercado" = posição de venda do
    item entre todos os produtos da categoria vendidos no mercado (1 = o
    mais vendido); "curva_mercado" = Curva ABC nesse mesmo universo;
    "distribuicao" = "% PDVs com venda" (presença nos concorrentes).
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

    universo_mercado = df_barra_mercado[
        df_barra_mercado["%IdProdutoBarra"].isin(ids) & (df_barra_mercado["Venda"] > 0)
    ].copy()
    if universo_mercado.empty:
        return []

    universo_mercado["Curva Mercado"] = classificar_curva_abc(universo_mercado, "Venda")
    universo_mercado = universo_mercado.sort_values("Venda", ascending=False).reset_index(drop=True)
    universo_mercado["Rank Mercado"] = universo_mercado.index + 1

    sub = universo_mercado[universo_mercado["%IdProdutoBarra"].isin(faltantes)].head(top_n)
    if sub.empty:
        return []

    merged = sub.merge(produtos_categoria[["%IdProdutoBarra", "Produto", "Marca"]],
                       on="%IdProdutoBarra", how="left")
    return [
        {
            "nome": row["Produto"],
            "codigo_barras": row["%IdProdutoBarra"],
            "marca": row["Marca"],
            "venda_mercado": row["Venda"],
            "variacao_mercado": (
                (row["Venda"] / row["Venda Ano Ant"] - 1) * 100 if row["Venda Ano Ant"] > 0 else None
            ),
            "pmv_mercado": row["PMV"],
            "rank_mercado": int(row["Rank Mercado"]),
            "curva_mercado": row["Curva Mercado"],
            "distribuicao": row["% PDVs com venda"],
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
    mercado_cols = mercado[["%IdProdutoBarra", "Venda", "PMV", "% Venda Oferta", "Curva Mercado"]].rename(
        columns={"Venda": "Venda Mercado", "PMV": "PMV Mercado", "% Venda Oferta": "% Venda Oferta Mercado"}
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
            "venda_oferta_mercado": row["% Venda Oferta Mercado"],
            "curva_grupo": row["Curva Grupo"],
            "curva_mercado": row["Curva Mercado"],
        }
        for _, row in merged.iterrows()
    ]


def padrao_preco_mercado(df_barra_grupo, df_barra_mercado, df_produto, categoria, largura_faixa=5, top_faixas=6):
    """
    Identifica o padrão de preço do MERCADO na categoria prioritária:
    agrupa os SKUs vendidos em faixas de PMV de largura fixa (em R$),
    definidas pelo PMV do MERCADO, e calcula participação na venda +
    variação vs. ano anterior por faixa - dos dois lados (mercado e
    grupo), pra comparar diretamente onde a rede está ganhando/perdendo
    espaço dentro de cada faixa de preço. As faixas do grupo usam a MESMA
    definição (baseada no PMV do mercado), pra comparar maçã com maçã -
    um item caro que a rede vende barato ainda cai na faixa "cara" dele.
    Só faz sentido pra UMA categoria por vez (a prioritária) - rodar pra
    todas seria ruído.
    """
    produtos_categoria = df_produto[df_produto["Categoria"] == categoria]
    if produtos_categoria.empty:
        return []

    ids = set(produtos_categoria["%IdProdutoBarra"])
    sub_mercado = df_barra_mercado[
        df_barra_mercado["%IdProdutoBarra"].isin(ids) & (df_barra_mercado["Venda"] > 0) & (df_barra_mercado["PMV"] > 0)
    ].copy()
    if sub_mercado.empty:
        return []

    maior_pmv = sub_mercado["PMV"].max()
    n_faixas = int(maior_pmv // largura_faixa) + 2
    bordas = [i * largura_faixa for i in range(n_faixas)]
    sub_mercado["Faixa"] = pd.cut(sub_mercado["PMV"], bins=bordas, right=False)

    faixa_por_sku = sub_mercado.set_index("%IdProdutoBarra")["Faixa"]
    sub_grupo = df_barra_grupo[df_barra_grupo["%IdProdutoBarra"].isin(ids) & (df_barra_grupo["Venda"] > 0)].copy()
    sub_grupo["Faixa"] = sub_grupo["%IdProdutoBarra"].map(faixa_por_sku)
    sub_grupo = sub_grupo.dropna(subset=["Faixa"])

    total_venda_mercado = sub_mercado["Venda"].sum()
    total_venda_grupo = sub_grupo["Venda"].sum()
    if total_venda_mercado <= 0:
        return []

    resultado = []
    for faixa, grupo_mercado in sub_mercado.groupby("Faixa", observed=True):
        venda_mercado = grupo_mercado["Venda"].sum()
        if venda_mercado <= 0:
            continue
        venda_ano_ant_mercado = grupo_mercado["Venda Ano Ant"].sum()
        variacao_mercado = (venda_mercado / venda_ano_ant_mercado - 1) * 100 if venda_ano_ant_mercado > 0 else None

        grupo_grupo = sub_grupo[sub_grupo["Faixa"] == faixa]
        venda_grupo = grupo_grupo["Venda"].sum()
        venda_ano_ant_grupo = grupo_grupo["Venda Ano Ant"].sum()
        variacao_grupo = (venda_grupo / venda_ano_ant_grupo - 1) * 100 if venda_ano_ant_grupo > 0 else None
        participacao_grupo = (venda_grupo / total_venda_grupo * 100) if total_venda_grupo > 0 else 0.0

        resultado.append({
            "faixa": f"R$ {faixa.left:.0f} a R$ {faixa.right:.0f}",
            "participacao_mercado": venda_mercado / total_venda_mercado * 100,
            "variacao_mercado": variacao_mercado,
            "participacao_grupo": participacao_grupo,
            "variacao_grupo": variacao_grupo,
        })

    resultado.sort(key=lambda r: r["participacao_mercado"], reverse=True)
    return resultado[:top_faixas]


def montar_dados_sku(df_barra_grupo, df_barra_mercado, df_produto, comprador, categoria_prioritaria):
    """
    Monta o dict de dados de SKU pra UM comprador/canal, usado pelos slides
    de plano de ação, competitividade e padrão de mercado do PPTX.

    df_barra_grupo/df_barra_mercado: fato_venda_nielsen_barra já filtrado
    pelo Canal (GTOP.../Mercado...) do canal em questão - filtrar uma vez
    só por canal (não por comprador) evita reprocessar as ~145 mil linhas
    do fato pra cada um dos ~20 compradores.
    """
    if categoria_prioritaria is not None:
        preco_alto = preco_acima_mercado(df_barra_grupo, df_barra_mercado, df_produto, categoria_prioritaria)
        sortimento = candidatos_sortimento(df_barra_grupo, df_barra_mercado, df_produto, categoria_prioritaria)
        padrao_mercado = padrao_preco_mercado(df_barra_grupo, df_barra_mercado, df_produto, categoria_prioritaria)
    else:
        preco_alto, sortimento, padrao_mercado = [], [], []

    competitividade = competitividade_curva_a(df_barra_grupo, df_barra_mercado, df_produto, comprador)

    return {
        "categoria_prioritaria": categoria_prioritaria,
        "preco_alto": preco_alto,
        "sortimento": sortimento,
        "padrao_mercado": padrao_mercado,
        "competitividade": competitividade,
    }
