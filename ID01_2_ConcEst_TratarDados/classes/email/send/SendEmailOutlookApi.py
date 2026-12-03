# Imports dos módulos internos do projeto
# Carrega o InitAllSettings. Precisa ser o primeiro a ser carregado
from ID01_2_ConcEst_TratarDados.classes.framework.InitAllSettings import InitAllSettings
from ID01_2_ConcEst_TratarDados.classes.utils.Log import Log, LogLevel, ErrorType
# Imports dos pacotes externos
import base64
import os
import re
from urllib.parse import urlparse

import msal
import requests
import win32cred  # pip install pywin32


class SendEmailOutlookApi:
    """
    Classe responsável por enviar emails usando a API do Microsoft Graph.
    As credenciais são lidas das Credenciais Genéricas do Windows:
    GRAPH_BASE_URL, GRAPH_CLIENT_ID, GRAPH_CLIENT_SECRET e GRAPH_TENANT_ID.
    """

    _config = InitAllSettings.config
    _timeout_request = int(_config.get('MaxTimeoutRequests', 30))

    @staticmethod
    def _ler_credencial_windows(nome: str) -> str:
        """
        Lê uma Credencial Genérica do Gerenciador de Credenciais do Windows.

        Parâmetros:
        - nome (str): Endereço da Internet ou de rede (nome) da credencial.

        Retorna:
        - valor (str): Senha/valor armazenado na credencial.
        """
        try:
            cred = win32cred.CredRead(
                TargetName=nome,
                Type=win32cred.CRED_TYPE_GENERIC,
            )
            return cred["CredentialBlob"].decode("utf-16-le")
        except Exception as err:
            Log.write_log(
                f"Erro ao ler a credencial '{nome}' do Windows: {str(err)}",
                log_level=LogLevel.ERROR,
                error_type=ErrorType.APP_ERROR,
            )
            raise err

    @staticmethod
    def _montar_destinatarios(enderecos: str | list[str] | None) -> list[dict]:
        """
        Converte um ou mais endereços de email na estrutura de destinatários do Graph.

        Aceita uma string com vários endereços separados por ';', ',' ou espaço,
        ou uma lista de strings.

        Parâmetros:
        - enderecos (str | list[str] | None): Endereço(s) de email.

        Retorna:
        - destinatarios (list[dict]): Lista no formato esperado pela API.
        """
        if not enderecos:
            return []

        if isinstance(enderecos, str):
            enderecos = [enderecos]

        lista = []
        for item in enderecos:
            lista.extend(
                parte.strip()
                for parte in re.split(r"[;,\s]+", item)
                if parte.strip()
            )

        return [{"emailAddress": {"address": endereco}} for endereco in lista]

    @classmethod
    def configure_email(cls):
        """
        Inicializa as variáveis de configuração a partir das credenciais do Windows.
        """
        try:
            cls.base_url = cls._ler_credencial_windows("GRAPH_BASE_URL").rstrip("/")
            cls.client_id = cls._ler_credencial_windows("GRAPH_CLIENT_ID")
            cls.client_secret = cls._ler_credencial_windows("GRAPH_CLIENT_SECRET")
            cls.tenant_id = cls._ler_credencial_windows("GRAPH_TENANT_ID")
            # Caixa postal remetente (não é segredo, continua no config)
            cls.usuario = cls._config['EmailCredenciais']
        except Exception as err:
            Log.write_log(f"Erro na configuração: {str(err)}", log_level=LogLevel.ERROR)
            raise err

    @classmethod
    def _conectar_api(cls):
        """
        Conecta na API do Microsoft Graph.
        """
        try:
            cls.app = msal.ConfidentialClientApplication(
                cls.client_id,
                authority=f"https://login.microsoftonline.com/{cls.tenant_id}",
                client_credential=cls.client_secret,
            )
        except Exception as err:
            Log.write_log(f"Erro ao conectar API: {str(err)}", log_level=LogLevel.ERROR, error_type=ErrorType.APP_ERROR)
            raise err

    @classmethod
    def _obter_token(cls) -> str:
        """
        Captura o token de acesso (fluxo client credentials).

        Retorna:
        - token_acesso (str): Token de acesso.
        """
        try:
            cls._conectar_api()

            # Ex.: https://graph.microsoft.com/v1.0 -> https://graph.microsoft.com/.default
            url = urlparse(cls.base_url)
            escopo = f"{url.scheme}://{url.netloc}/.default"

            result = cls.app.acquire_token_for_client(scopes=[escopo])

            token_acesso = result.get("access_token")
            if not token_acesso:
                raise Exception(
                    f"Token não obtido: {result.get('error')} - {result.get('error_description')}"
                )

            return token_acesso
        except Exception as err:
            Log.write_log(f"Erro ao obter token: {str(err)}", log_level=LogLevel.ERROR, error_type=ErrorType.APP_ERROR)
            raise err

    @classmethod
    def send_email(cls, para: str | list[str], assunto: str, corpo_email: str, cc: str | list[str] = None, anexos: list = None):
        """
        Envia um email usando a API do Microsoft Graph.

        Parâmetros:
        - para (str | list[str]): Destinatário(s). Aceita vários endereços
          separados por ';' ou ',' ou uma lista.
        - assunto (str): Assunto do email.
        - corpo_email (str): Corpo do email em formato HTML.
        - cc (str | list[str]): Endereço(s) de email para cópia (opcional).
        - anexos (list): Lista de caminhos para arquivos anexos (opcional).
        """
        try:
            destinatarios = cls._montar_destinatarios(para)
            if not destinatarios:
                raise ValueError("Nenhum destinatário informado em 'para'.")

            cls.configure_email()
            cls.token_acesso = cls._obter_token()

            headers = {
                "Authorization": f"Bearer {cls.token_acesso}",
                "Content-Type": "application/json"
            }

            email = {
                "message": {
                    "subject": assunto,
                    "body": {"contentType": "HTML", "content": corpo_email},
                    "toRecipients": destinatarios,
                    "ccRecipients": cls._montar_destinatarios(cc),
                    "attachments": []
                }
            }

            if anexos:
                for caminho_anexo in anexos:
                    with open(caminho_anexo, "rb") as arquivo:
                        conteudo_anexo = base64.b64encode(arquivo.read()).decode('utf-8')
                    email["message"]["attachments"].append({
                        "@odata.type": "#microsoft.graph.fileAttachment",
                        "name": os.path.basename(caminho_anexo),
                        "contentBytes": conteudo_anexo
                    })

            response = requests.post(
                f"{cls.base_url}/users/{cls.usuario}/sendMail",
                headers=headers,
                json=email,
                timeout=cls._timeout_request,
            )

            if response.status_code == 202:
                Log.write_log("Email enviado com sucesso.")
            else:
                raise Exception(f"Falha ao enviar email: {response.text}")

        except Exception as err:
            Log.write_log(f"Erro ao enviar email: {str(err)}", log_level=LogLevel.ERROR, error_type=ErrorType.APP_ERROR)
            raise