"""Relatório de dados da fila tbl_Fila_Proc_Performer (status = NEW).

Uso:
    RelatorioDadosFila().gerar()
"""

import ast
import json
import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger(__name__)


class RelatorioDadosFila:
    """Gera um Excel com os dados de info_adicionais da fila com status NEW."""

    CAMINHO_BANCO = Path(
        r"C:\Armazenamento\ID01_2_ConcEst_TratarDados"
        r"\Banco Dados\banco_dados.db"
    )
    DIRETORIO_SAIDA = Path(
        r"C:\Armazenamento\ID01_3_ConcEst_LanctoRPS\Relatorios"
    )
    TABELA = "tbl_Fila_Proc_Performer"
    STATUS_ALVO = "NEW"

    def gerar(self) -> Path | None:
        """Gera o relatório dados_fila_<timestamp>.xlsx.

        Returns:
            Caminho do arquivo gerado, ou None se não houver dados.
        """
        try:
            textos = self._ler_info_adicionais()
            logger.info("%d linha(s) com status %s.", len(textos),
                        self.STATUS_ALVO)

            dataframe = self._montar_dataframe(textos)
            if dataframe.empty:
                logger.warning("Nenhum dado válido. Arquivo não gerado.")
                return None

            destino = self._salvar_excel(dataframe)
            logger.info("Arquivo gerado: %s (%d registros)", destino,
                        len(dataframe))
            return destino
        except Exception as err:
            logger.exception("Falha ao gerar relatório da fila: %s", err)
            raise

    def _ler_info_adicionais(self) -> list[str]:
        """Lê info_adicionais das linhas NEW (banco em modo somente leitura)."""
        if not self.CAMINHO_BANCO.exists():
            raise FileNotFoundError(
                f"Banco não encontrado: {self.CAMINHO_BANCO}"
            )

        uri = f"{self.CAMINHO_BANCO.as_uri()}?mode=ro"
        consulta = (
            f"SELECT info_adicionais FROM {self.TABELA} "
            "WHERE status = ? AND info_adicionais IS NOT NULL"
        )
        with sqlite3.connect(uri, uri=True) as conexao:
            cursor = conexao.execute(consulta, (self.STATUS_ALVO,))
            return [linha[0] for linha in cursor.fetchall()]

    @staticmethod
    def _converter_info(texto: str) -> list[dict[str, Any]]:
        """Converte o texto de info_adicionais em lista de dicionários."""
        try:
            dados = json.loads(texto)
        except json.JSONDecodeError:
            dados = ast.literal_eval(texto)

        if isinstance(dados, dict):
            return [dados]
        if isinstance(dados, list):
            return [item for item in dados if isinstance(item, dict)]
        raise ValueError(
            f"Formato inesperado em info_adicionais: {type(dados)}"
        )

    def _montar_dataframe(self, textos: list[str]) -> pd.DataFrame:
        """Cria um DataFrame com uma coluna para cada chave dos dicionários."""
        registros: list[dict[str, Any]] = []
        for indice, texto in enumerate(textos, start=1):
            try:
                registros.extend(self._converter_info(texto))
            except Exception as err:
                logger.error(
                    "Linha %d ignorada - falha ao converter "
                    "info_adicionais: %s", indice, err,
                )
        return pd.DataFrame(registros)

    def _salvar_excel(self, dataframe: pd.DataFrame) -> Path:
        """Salva o DataFrame em dados_fila_<timestamp>.xlsx."""
        self.DIRETORIO_SAIDA.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        destino = self.DIRETORIO_SAIDA / f"dados_fila_{timestamp}.xlsx"
        dataframe.to_excel(destino, index=False, engine="openpyxl")
        return destino