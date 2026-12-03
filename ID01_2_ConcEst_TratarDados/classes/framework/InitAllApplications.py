# Imports dos módulos internos do projeto
# Carrega o InitAllSettingsSettings Precisa ser o primeiro a ser carregado
from ID01_2_ConcEst_TratarDados.classes.framework.InitAllSettings import InitAllSettings
from ID01_2_ConcEst_TratarDados.classes.utils.Log import Log, LogLevel, ErrorType
from ID01_2_ConcEst_TratarDados.classes.utils.Exceptions import BusinessRuleException
from ID01_2_ConcEst_TratarDados.classes.queue.QueueManager import QueueManager
from ID01_2_ConcEst_TratarDados.classes.queue.QueueManagerPerformer import QueueManagerPerformer
import ID01_2_ConcEst_TratarDados.classes.utils.GenericReusable as GenericReusable
from ID01_2_ConcEst_TratarDados.classes.sqlite.manipular_tabelas import ler_todas_planilhas,processar_depara
from ID01_2_ConcEst_TratarDados.classes.sqlite.config import CAMINHO_ARQUIVO_DEPARA,CAMINHO_BANCO_DADOS
from ID01_2_ConcEst_TratarDados.classes.sqlite.manipular_tabelas import atualizar_dados_estruturados
from ID01_2_ConcEst_TratarDados.classes.sqlite.sqlite import GerenciadorSQLite
from ID01_2_ConcEst_TratarDados.classes.excel.leitura_relat_adquirentes import (LeitorRelatoriosAdquirentes,)
from ID01_2_ConcEst_TratarDados.classes.sqlite.gravador_tbl_aux_dados import (GravadorTblAuxDados,)

from datetime import date, timedelta
from contextlib import closing


class InitAllApplications:
    """
    Classe feita para Iniciar as aplicações de inicio de processo e também preencher a fila caso seja um processo simples para capturar
    itens que vão para a fila.
        
    Parâmetros:

    Retorna:
    """
    _config:dict = InitAllSettings.config


    @classmethod
    def add_to_queue(cls):
        """
        Adiciona itens à fila no início do processo, se necessário.

        Observação:
        - Código placeholder.
        - Se o seu projeto precisa de mais do que um método simples para subir a sua fila, considere fazer um projeto dispatcher.

        Parâmetros:
        """
        
        #Ler DEPARA e Popular Tabelas
        processar_depara(caminho_arquivo_depara=CAMINHO_ARQUIVO_DEPARA,caminho_banco_dados=CAMINHO_BANCO_DADOS)

        #Abandona fila remanescente
        QueueManagerPerformer.abandon_queue()

        # Subtrai 1 dia da data de hoje
        ontem = date.today() - timedelta(days=1)
        
        # Formata para o padrão brasileiro
        data_processamento = ontem.strftime("%d/%m/%Y")

        #Ler os arquivos dos Adquirentes
        leitor = LeitorRelatoriosAdquirentes()
        dados_consolidados = leitor.processar_todos()
        
        #Retira os espaços da string
        dados_consolidados["empresa"] = dados_consolidados["empresa"].str.strip()

        #Salvar na tabela tbl_aux_dados
        gravador = GravadorTblAuxDados()
        gravador.gravar_tbl_aux_dados(dados_consolidados)

        #Popular tabela tbl_dados_estruturados com dados atualizados
        with closing(GerenciadorSQLite.criar_conexao(CAMINHO_BANCO_DADOS)) as conexao:
            atualizar_dados_estruturados(conexao)

        #Criar Fila Unica
        # lista_adquirentes = ['ConectCar','Cielo','Greenpass','SemParar','Veloe','Bradesco']
        # for adquirentes in lista_adquirentes:
        #     info_adicional = {'Adquirentes':adquirentes}
        #     QueueManager.insert_new_queue_item(referencia=data_processamento ,inf_adicional=info_adicional)
        info_adicional = ['ConectCar','Cielo','Greenpass','SemParar','Veloe','Bradesco']
        QueueManager.insert_new_queue_item(referencia=data_processamento ,inf_adicional=info_adicional)

        
    @classmethod
    def execute(cls, first_run=False):
        """
        Executa a inicialização dos aplicativos necessários.

        
        Parâmetros:
        - first_run (bool): indica se é a primeira execução (default=False).
        
        Observação:
        - Edite o valor da variável `max_tentativas` no arquivo Config.xlsx.
        
        Retorna:
        """
      

        Log.write_log("InitAllApplications Started")

        #Chama o método para subir a fila, apenas se for a primeira vez
        if(first_run):
            cls.add_to_queue()

        #Edite o valor dessa variável a no arquivo Config.xlsx
        max_tentativas = cls._config["MaxRetryNumber"]
        
        for tentativa in range(max_tentativas):
            try:
                Log.write_log("Iniciando aplicativos, tentativa " + (tentativa+1).__str__())
 

            except BusinessRuleException as err:
                raise err
            except Exception as err:
                Log.write_log(GenericReusable.get_computer_usage())
                Log.write_log(mensagem_log="Erro, tentativa " + (tentativa+1).__str__() + ": " + str(err), log_level=LogLevel.ERROR, error_type=ErrorType.APP_ERROR)

                if(tentativa+1 == max_tentativas): 
                    raise err
                else: 
                    # Inclua aqui o código responsável para reiniciar ao estado indicado para iniciar as aplicações novamente
                    continue
            else:
                Log.write_log("InitAllApplications Finished")
                break
            
