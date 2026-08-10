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


def top3_marcas_por_categoria(df_marca_bruto, categorias_top, canal_grupo="GTOP Varejo", canal_mercado="Mercado Varejo"):
    """
    Para as categorias que entraram no Top 10, pega a Var.% (Grupo e Mercado)
    por Marca - já calculada pela Nielsen - e devolve as 3 marcas com pior
    oportunidade em cada categoria, em formato numérico (% já multiplicado
    por 100, mesma escala usada nos slides do PPTX).

    Devolve {categoria: [{"nome", "grupo", "mercado"}, ...]}.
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

    resultado = {}
    for categoria, grupo in top3_marcas.groupby("Categoria"):
        resultado[categoria] = [
            {"nome": marca, "grupo": var_grupo * 100, "mercado": var_mercado * 100}
            for marca, var_grupo, var_mercado in zip(
                grupo["Marca"], grupo["Var.% Grupo"], grupo["Var.% Mercado"]
            )
        ]
    return resultado


def formatar_resumo_marcas(marcas_por_categoria):
    """
    Formata um dict já calculado (analise.top3_marcas_por_categoria) como o
    texto-resumo usado na coluna "Resumo Marcas" do Excel final. Separado
    da consulta pra quem já tem o dict pronto (main_analise.py) não
    precisar reconsultar os dados brutos.
    """
    linhas = [
        {
            "Categoria": categoria,
            "Resumo Marcas": " | ".join(
                f"{m['nome']}: Mercado {m['mercado']:.1f}%, Rede {m['grupo']:.1f}%"
                for m in marcas
            ),
        }
        for categoria, marcas in marcas_por_categoria.items()
    ]
    return pd.DataFrame(linhas, columns=["Categoria", "Resumo Marcas"])


def detalhar_top3_marcas_por_categoria(df_marca_bruto, categorias_top, canal_grupo="GTOP Varejo", canal_mercado="Mercado Varejo"):
    """
    Mesma informação de top3_marcas_por_categoria, formatada como o
    texto-resumo usado na coluna "Resumo Marcas" do Excel final.
    """
    marcas_por_categoria = top3_marcas_por_categoria(df_marca_bruto, categorias_top, canal_grupo, canal_mercado)
    return formatar_resumo_marcas(marcas_por_categoria)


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