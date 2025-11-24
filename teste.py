import requests
import calendar
from datetime import datetime
import pandas as pd
import plotly.express as px
import plotly.io # Necessário para salvar o gráfico como arquivo HTML

# URL base da API PTAX do Banco Central do Brasil (BCB)
BASE_URL = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata/CotacaoDolarPeriodo(dataInicial=@dataInicial,dataFinal=@dataFinal)"
# Parâmetros de consulta (solicita cotação de venda e data/hora da cotação)
QUERY_PARAMS = {
    '$format': 'json',
    '$select': 'cotacaoVenda,dataHoraCotacao'
}

def plotar_cotacao_dolar(mes_ano_str: str):
    """
    Busca a cotação PTAX de venda do dólar para um mês/ano específico ("MMYYYY"), 
    preenche os dias sem cotação com o valor do dia útil anterior (imputação) 
    e plota um gráfico de linha interativo usando Plotly.

    Args:
        mes_ano_str (str): Mês e ano no formato "MMYYYY" (ex: "012014").
    """
    try:
        # 1. Determinar o período inicial e final (Dia 1 e Último Dia do Mês)
        
        # Converte a string "MMYYYY" para o primeiro dia do mês
        data_inicial_dt = datetime.strptime(mes_ano_str, "%m%Y")
        
        # Encontra o último dia do mês e cria o objeto datetime final
        _, ultimo_dia = calendar.monthrange(data_inicial_dt.year, data_inicial_dt.month)
        data_final_dt = data_inicial_dt.replace(day=ultimo_dia)
        
        # Formato exigido pela API do BCB: 'MM-DD-YYYY' (com aspas simples na URL)
        data_inicial_api = data_inicial_dt.strftime("%m-%d-%Y")
        data_final_api = data_final_dt.strftime("%m-%d-%Y")
        
        print(f"Buscando cotações para: {data_inicial_dt.strftime('%B de %Y')}")

        # 2. Construir a URL e fazer a requisição à API
        
        # Cria a URL com as datas formatadas para os parâmetros @dataInicial e @dataFinal
        url_com_datas = BASE_URL.replace("@dataInicial", f"'{data_inicial_api}'").replace("@dataFinal", f"'{data_final_api}'")
        
        # Faz a requisição HTTP GET para obter os dados em JSON
        response = requests.get(url_com_datas, params=QUERY_PARAMS)
        response.raise_for_status() # Verifica se a requisição foi bem-sucedida
        
        dados_api = response.json()

        if not dados_api.get('value'):
            print(f"Não foram encontradas cotações para o período {mes_ano_str}. O BCB pode não ter dados para esta faixa.")
            return

        # 3. Processamento e Imputação dos Dados
        
        # Converte os dados da API para um DataFrame do Pandas
        df_cotacoes = pd.DataFrame(dados_api['value'])
        
        # Cria uma coluna 'Data' com o tipo datetime
        df_cotacoes['Data'] = pd.to_datetime(df_cotacoes['dataHoraCotacao'].str[:10], format='%Y-%m-%d')
        
        # Mapeia as cotações existentes para acesso rápido
        cotacoes_map = df_cotacoes.set_index('Data')['cotacaoVenda'].to_dict()

        # Cria um DataFrame de referência com TODOS os dias do mês
        dias_do_mes = pd.date_range(start=data_inicial_dt, end=data_final_dt, freq='D')
        df_final = pd.DataFrame(dias_do_mes, columns=['Data'])
        
        # Preenchimento (Imputação): Substituir dias sem cotação pela última cotação válida
        ultima_cotacao_valida = None
        cotacoes_preenchidas = []
        for index, row in df_final.iterrows():
            data_atual = row['Data']
            
            if data_atual in cotacoes_map:
                # Se a cotação existe (dia útil), usa e armazena como a última válida
                cotacao = cotacoes_map[data_atual]
                ultima_cotacao_valida = cotacao
            elif ultima_cotacao_valida is not None:
                # Se a cotação não existe (fim de semana/feriado), usa a última válida (regra do exercício)
                cotacao = ultima_cotacao_valida
            else:
                # Caso extremo: o primeiro dia do mês não tem cotação e não há anterior
                cotacao = None 
            
            cotacoes_preenchidas.append(cotacao)

        df_final['Cotacao_PTAX_Venda'] = cotacoes_preenchidas
        
        # Remove qualquer linha que não pôde ser preenchida (geralmente só a primeira, se aplicável)
        df_final.dropna(inplace=True) 
        
        # 4. Geração do Gráfico de Linha com Plotly
        
        titulo_grafico = f"Cotação PTAX de Venda do Dólar (R$) - {data_inicial_dt.strftime('%B de %Y').upper()}"
        
        # Cria o gráfico de linha interativo
        fig = px.line(
            df_final, 
            x='Data', 
            y='Cotacao_PTAX_Venda', 
            title=titulo_grafico,
            labels={
                'Data': 'Dia do Mês',
                'Cotacao_PTAX_Venda': 'Cotação PTAX de Venda (R$)'
            }
        )
        
        # Configurações estéticas
        fig.update_traces(mode='lines+markers', marker=dict(size=5, color='darkblue'))
        fig.update_layout(
            xaxis_title="Dia do Mês",
            yaxis_title="Cotação (R$)",
            hovermode="x unified",
            template="plotly_white", # Um tema limpo
            font=dict(family="Arial, sans-serif")
        )
        
        # Exibe o gráfico no ambiente de visualização
        fig.show()
        
        # Salva o gráfico como um arquivo HTML para uso em blog ou site
        plotly.io.write_html(fig, 'cotacao_dolar.html', auto_open=False)
        print("\nGráfico interativo salvo com sucesso em 'cotacao_dolar.html'.")
        
    except requests.exceptions.RequestException as e:
        print(f"Erro ao acessar a API do BCB: Verifique a conexão ou se a data é válida. Detalhe: {e}")
    except ValueError as e:
        print(f"Erro no formato da data. Certifique-se de que é 'MMYYYY'. Detalhe: {e}")
    except Exception as e:
        print(f"Ocorreu um erro inesperado durante o processamento: {e}")

# =========================================================================
# --- Execução Principal ---
# =========================================================================

# VVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVVV
# ** PONTO DE ALTERAÇÃO: Mude a string abaixo para o mês e ano desejados. **
# O formato deve ser sempre "MMYYYY" (Mês Mês Ano Ano Ano Ano)
DATA_DO_ALUNO = "012014" 
# ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

print(f"--- Rotina Iniciada: Gerando Cotação PTAX para {DATA_DO_ALUNO} ---")

# Chama a função principal com a data definida
plotar_cotacao_dolar(DATA_DO_ALUNO)
    
print("------------------------------------------------------------------")