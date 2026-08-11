"""
Análise final: seleciona as maiores oportunidades, detalha por marca
e monta o resumo de texto usado como entrada para a IA.
"""

import pandas as pd

import tratamento


def selecionar_top_oportunidades(df, coluna_agrupamento, n=10, coluna_unica=None):
    """
    Filtra oportunidades negativas e pega as N maiores por grupo (Comprador, por padrão).

    coluna_unica: quando informada (ex: "Marca"), garante que cada valor apareça
    só uma vez por grupo - sem isso, uma mesma Marca pode ocupar várias posições
    do Top 10 de um Comprador (ela se repete em várias Categorias), o que dava
    a impressão de "duplicidade" na aba por Marca.
    """
    df_ordenado = (
        df
        .loc[df["Oportunidade Calculada"] < 0]
        .sort_values([coluna_agrupamento, "Oportunidade Calculada"])
    )
    if coluna_unica is not None:
        df_ordenado = df_ordenado.drop_duplicates(subset=[coluna_agrupamento, coluna_unica])
    return (
        df_ordenado
        .groupby(coluna_agrupamento)
        .head(n)
        .reset_index(drop=True)
    )


def resumo_marcas_por_categoria(df_marca_bruto, categorias_top, canal_grupo="GTOP Varejo", canal_mercado="Mercado Varejo", n=3):
    """
    Para cada categoria, as N marcas com maior oportunidade NEGATIVA (maior
    queda) e as N marcas com maior oportunidade POSITIVA (maior destaque),
    ambas ordenadas por relevância em R$ (mesmo critério usado no resto do
    relatório). % já multiplicado por 100, "oportunidade" já com sinal
    (negativo pra queda, positivo/zero pra destaque) - mesma escala usada
    nos slides do PPTX.

    Devolve {categoria: {"negativas": [...], "positivas": [...]}}, cada
    item {"nome", "grupo", "mercado", "oportunidade"}.
    """
    df_marca = tratamento.montar_oportunidade(df_marca_bruto, ["Categoria", "Marca"], canal_grupo, canal_mercado)
    df_marca = df_marca[df_marca["Categoria"].isin(categorias_top)]
    # "Na" é o valor que a Nielsen usa quando o produto não tem marca própria
    # (hortifrúti, por exemplo) - categorias como as do Sonemar (frutas e
    # verduras) não têm marca de verdade, então não faz sentido destacá-la.
    df_marca = df_marca[df_marca["Marca"] != "Na"]

    def _linhas(grupo):
        return [
            {"nome": r["Marca"], "grupo": r["Var.% Grupo"] * 100,
             "mercado": r["Var.% Mercado"] * 100, "oportunidade": r["Oportunidade Calculada"]}
            for _, r in grupo.iterrows()
        ]

    negativas = (
        df_marca[df_marca["Oportunidade Calculada"] < 0]
        .sort_values(["Categoria", "Oportunidade Calculada"])  # mais negativa primeiro
        .groupby("Categoria").head(n)
    )
    positivas = (
        df_marca[df_marca["Oportunidade Calculada"] >= 0]
        .sort_values(["Categoria", "Oportunidade Calculada"], ascending=[True, False])  # maior superávit primeiro
        .groupby("Categoria").head(n)
    )

    resultado = {categoria: {"negativas": [], "positivas": []} for categoria in categorias_top}
    for categoria, grupo in negativas.groupby("Categoria"):
        resultado[categoria]["negativas"] = _linhas(grupo)
    for categoria, grupo in positivas.groupby("Categoria"):
        resultado[categoria]["positivas"] = _linhas(grupo)
    return resultado


def formatar_resumo_marcas(marcas_por_categoria):
    """
    Formata um dict já calculado (analise.resumo_marcas_por_categoria) como
    o texto-resumo (só as marcas em queda) usado na coluna "Resumo Marcas"
    do Excel final. Separado da consulta pra quem já tem o dict pronto
    (main_analise.py) não precisar reconsultar os dados brutos.
    """
    linhas = [
        {
            "Categoria": categoria,
            "Resumo Marcas": " | ".join(
                f"{m['nome']}: Mercado {m['mercado']:.1f}%, Rede {m['grupo']:.1f}%"
                for m in info["negativas"]
            ),
        }
        for categoria, info in marcas_por_categoria.items()
    ]
    return pd.DataFrame(linhas, columns=["Categoria", "Resumo Marcas"])


def salvar_resultado_final(
    df_final_varejo, df_final_marca_varejo,
    df_final_atacado, df_final_marca_atacado,
    caminho_saida,
):
    """Salva as quatro abas (Varejo e Atacado, cada um por Categoria e por Marca) no Excel final consumido pelo n8n."""
    with pd.ExcelWriter(caminho_saida) as writer:
        df_final_varejo.to_excel(writer, sheet_name="Sheet1", index=False)
        df_final_marca_varejo.to_excel(writer, sheet_name="Top10_Marca", index=False)
        df_final_atacado.to_excel(writer, sheet_name="Atacado_Categoria", index=False)
        df_final_marca_atacado.to_excel(writer, sheet_name="Atacado_Marca", index=False)