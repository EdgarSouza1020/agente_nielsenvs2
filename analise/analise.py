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


def detalhar_top3_marcas_por_categoria(df_marca_bruto, categorias_top, canal_grupo="GTOP Varejo", canal_mercado="Mercado Varejo"):
    """
    Para as categorias que entraram no Top 10, pega a Var.% (Grupo e Mercado)
    por Marca - já calculada pela Nielsen - e devolve o texto-resumo das
    3 marcas com pior oportunidade em cada categoria.
    """
    df_marca = tratamento.montar_oportunidade(df_marca_bruto, ["Categoria", "Marca"], canal_grupo, canal_mercado)
    df_marca = df_marca[df_marca["Categoria"].isin(categorias_top)]
    # "Na" é o valor que a Nielsen usa quando o produto não tem marca própria
    # (hortifrúti, por exemplo) - categorias como as do Sonemar (frutas e
    # verduras) não têm marca de verdade, então não faz sentido destacá-la
    # como se fosse uma das "3 piores marcas" da categoria.
    df_marca = df_marca[df_marca["Marca"] != "Na"]

    top3_marcas = (
        df_marca
        .loc[df_marca["Oportunidade Calculada"] < 0]
        .sort_values(["Categoria", "Oportunidade Calculada"])
        .groupby("Categoria")
        .head(3)
    )

    resumo_marcas = (
        top3_marcas
        .groupby("Categoria")
        .apply(
            lambda x: " | ".join(
                f"{marca}: Mercado {mercado:.1%}, Rede {grupo:.1%}"
                for marca, mercado, grupo in zip(x["Marca"], x["Var.% Mercado"], x["Var.% Grupo"])
            ),
            include_groups=False,
        )
        .rename("Resumo Marcas")
        .reset_index()
    )

    return resumo_marcas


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





print("Hello World!")