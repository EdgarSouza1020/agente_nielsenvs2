"""
Orquestra o pipeline de análise: lê os dados já calculados pela Nielsen
(Categoria e Marca), organiza por Comprador, seleciona o Top 10 de
oportunidades e salva o Excel final.

Rodar depois que o coordenador atualizar os arquivos na pasta de rede.
"""

import config
import tratamento
import analise


def montar_canal(df_categoria_bruto, df_marca_bruto, canal_grupo, canal_mercado):
    """
    Roda o pipeline completo (Categoria + Marca, Top 10, resumo de marcas)
    para um canal (Varejo ou Atacado). canal_grupo/canal_mercado apontam
    pro par GTOP/Mercado correspondente dentro das mesmas bases da Nielsen.
    """
    # Organiza Categoria (junta GTOP x Mercado lado a lado, sem recalcular nada)
    df_final = tratamento.montar_oportunidade(df_categoria_bruto, ["Categoria"], canal_grupo, canal_mercado)
    df_final = tratamento.mapear_email(df_final)

    # Organiza Marca, mesma lógica
    # "Na" é o valor que a Nielsen usa quando o produto não tem marca própria
    # (hortifrúti, por exemplo) - análise por marca não faz sentido nesse caso.
    df_final_marca = tratamento.montar_oportunidade(df_marca_bruto, ["Categoria", "Marca"], canal_grupo, canal_mercado)
    df_final_marca = df_final_marca[df_final_marca["Marca"] != "Na"]
    df_final_marca = tratamento.mapear_email(df_final_marca)

    # Totais por comprador (soma simples, reaproveitada nas duas abas)
    totais = tratamento.calcular_totais_por_comprador(df_final)
    colunas_totais = ["Comprador", "Var.% Grupo Total", "Var.% Mercado Total"]
    df_final = df_final.merge(totais[colunas_totais], on="Comprador", how="left")
    df_final_marca = df_final_marca.merge(totais[colunas_totais], on="Comprador", how="left")

    # Top 10 oportunidades por Comprador, em cada aba
    df_final = analise.selecionar_top_oportunidades(df_final, "Comprador", n=10)
    df_final_marca = analise.selecionar_top_oportunidades(df_final_marca, "Comprador", n=10, coluna_unica="Marca")

    # Detalhamento das 3 piores marcas por categoria (texto pra IA), só para o Top 10 de categorias
    categorias_top = df_final["Categoria"].unique()
    resumo_marcas = analise.detalhar_top3_marcas_por_categoria(df_marca_bruto, categorias_top, canal_grupo, canal_mercado)
    df_final = df_final.merge(resumo_marcas, on="Categoria", how="left")
    # Categorias sem marca própria (hortifrúti, por exemplo) não geram
    # resumo - preenche com texto neutro em vez de deixar vazio/NaN.
    df_final["Resumo Marcas"] = df_final["Resumo Marcas"].fillna("Sem marca cadastrada nesta categoria")

    return df_final, df_final_marca


def main():
    # 1. Leitura
    df_categoria_bruto, df_marca_bruto = tratamento.carregar_bases()

    # 2. Monta o pipeline pra cada canal (as bases já trazem GTOP/Mercado de Varejo e de Atacado)
    df_final_varejo, df_final_marca_varejo = montar_canal(
        df_categoria_bruto, df_marca_bruto, "GTOP Varejo", "Mercado Varejo"
    )
    df_final_atacado, df_final_marca_atacado = montar_canal(
        df_categoria_bruto, df_marca_bruto, "GTOP Atacado", "Mercado Atacado"
    )

    # 3. Salva o resultado final (4 abas: Varejo e Atacado, cada um por Categoria e por Marca)
    analise.salvar_resultado_final(
        df_final_varejo, df_final_marca_varejo,
        df_final_atacado, df_final_marca_atacado,
        config.CAMINHO_SAIDA_FINAL,
    )
    print(f"Arquivo final salvo em: {config.CAMINHO_SAIDA_FINAL}")


if __name__ == "__main__":
    main()
