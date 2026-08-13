"""
Análise final: seleciona as maiores oportunidades, detalha por marca
e monta o resumo de texto usado como entrada para a IA.
"""

import numpy as np
import pandas as pd

import tratamento


def selecionar_top_oportunidades(df, coluna_agrupamento, n=10):
    """
    Filtra oportunidades negativas e pega as N maiores por grupo (Comprador, por padrão).
    """
    return (
        df
        .loc[df["Oportunidade Calculada"] < 0]
        .sort_values([coluna_agrupamento, "Oportunidade Calculada"])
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
    item {"nome", "grupo", "mercado", "oportunidade", "venda", "venda_ano_ant"}
    - "venda"/"venda_ano_ant" (grupo, em R$) vêm junto pra quem for exibir
    a variação distinguir os casos especiais de -100% (saiu do sortimento)
    e "sem venda no ano anterior" (sem base de comparação) de uma queda ou
    alta comum.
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
             "mercado": r["Var.% Mercado"] * 100, "oportunidade": r["Oportunidade Calculada"],
             "venda": r["Venda"], "venda_ano_ant": r["Venda Ano Ant"]}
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


def agregar_marcas(df_marca, colunas_grupo):
    """
    Agrega df_marca (uma linha por Categoria x colunas_grupo) pra UMA linha
    por colunas_grupo, somando Venda/Venda Ano Ant (grupo e mercado) por
    inteiro e RECALCULANDO "Oportunidade Calculada" a partir desses totais -
    não soma direto a "Oportunidade Calculada" de cada categoria.

    Motivo: "Oportunidade" é Venda - Venda Ano Ant * (1 + Var.% Mercado), e
    cada categoria tem seu próprio Var.% Mercado (uma pode estar em alta
    enquanto outra cai). Somar as oportunidades por categoria mistura essas
    taxas de mercado diferentes e dá um total que não bate com o valor que a
    própria Nielsen mostra pra marca (ela recalcula com a variação de
    mercado ponderada do conjunto, não soma as parcelas por categoria).
    """
    agrupado = df_marca.groupby(colunas_grupo, as_index=False).agg(
        Venda=("Venda", "sum"),
        **{"Venda Ano Ant": ("Venda Ano Ant", "sum")},
        **{"Venda Mercado": ("Venda Mercado", "sum")},
        **{"Venda Ano Ant Mercado": ("Venda Ano Ant Mercado", "sum")},
    )
    # Sem venda no ano anterior = sem base de comparação (marca nova, por
    # exemplo) - guarda contra divisão por zero em vez de virar inf; o
    # sinal de "sem base" pra exibição vem do "Venda Ano Ant" == 0, não
    # dessa variação (que fica 0.0 só pra não quebrar o resto do pipeline).
    agrupado["Var.% Grupo"] = np.where(
        agrupado["Venda Ano Ant"] > 0, agrupado["Venda"] / agrupado["Venda Ano Ant"] - 1, 0.0
    )
    agrupado["Var.% Mercado"] = np.where(
        agrupado["Venda Ano Ant Mercado"] > 0, agrupado["Venda Mercado"] / agrupado["Venda Ano Ant Mercado"] - 1, 0.0
    )
    agrupado["Oportunidade Calculada"] = (
        agrupado["Venda"] - agrupado["Venda Ano Ant"] * (1 + agrupado["Var.% Mercado"])
    )
    return agrupado


def agregar_marcas_por_comprador(df_marca_cpr):
    """
    Atalho de agregar_marcas() pro caso do PPTX, onde df_marca_cpr já vem
    filtrado a UM comprador - agrupa só por Marca.

    Sem essa agregação, uma marca vendida em várias categorias do mesmo
    comprador podia aparecer ao mesmo tempo na tabela de "Oportunidades" (a
    linha da categoria onde ela vai mal) e na de "Destaques Positivos" (a
    linha da categoria onde ela vai bem) - correto por linha, mas
    contraditório pra quem olha as duas tabelas juntas. Agregando primeiro
    e classificando pelo resultado NET, cada marca cai em uma tabela só.
    """
    return agregar_marcas(df_marca_cpr, ["Marca"])


def montar_top_marcas_por_comprador(df_marca_completo, n=10):
    """
    Agrega TODAS as categorias de cada Marca por Comprador (mesma lógica de
    agregar_marcas_por_comprador, usada no slide "Marcas - Oportunidades" do
    PPTX) e seleciona as N marcas com maior oportunidade negativa por
    Comprador - o que alimenta a aba Top10_Marca/Atacado_Marca do Excel.

    Sem essa agregação, a oportunidade de uma marca vendida em várias
    categorias do mesmo comprador ficava presa a UMA categoria (a linha
    mais negativa) - batendo com a Nielsen só por acaso, quando a marca só
    vendia numa categoria.

    "Categoria" fica vazia no resultado (mantida só pra não mudar a
    estrutura da planilha que o n8n consome): a oportunidade aqui já é da
    marca inteira, olhando todas as categorias do comprador - não faz
    sentido apontar uma categoria só.
    """
    colunas_extra = ["Comprador", "Email", "Email Gerente", "Var.% Grupo Total",
                     "Var.% Mercado Total", "Venda Total Grupo", "Venda Ano Ant Total Grupo"]
    info_comprador = df_marca_completo[colunas_extra].drop_duplicates(subset=["Comprador"])

    marcas_agregadas = agregar_marcas(df_marca_completo, ["Comprador", "Marca"])
    marcas_agregadas = marcas_agregadas.merge(info_comprador, on="Comprador", how="left")
    marcas_agregadas["Categoria"] = ""

    top_marcas = selecionar_top_oportunidades(marcas_agregadas, "Comprador", n=n)
    return top_marcas[[
        "Categoria", "Marca", "Comprador", "Venda", "Venda Ano Ant", "Oportunidade Calculada",
        "Var.% Grupo", "Venda Mercado", "Venda Ano Ant Mercado", "Var.% Mercado",
        "Email", "Email Gerente", "Var.% Grupo Total", "Var.% Mercado Total",
        "Venda Total Grupo", "Venda Ano Ant Total Grupo",
    ]]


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