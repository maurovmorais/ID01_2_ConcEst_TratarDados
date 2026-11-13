INSERT INTO tbl_dados_estruturados (
    "Nomenclatura SoftCase", adquirente, empresa, SIGLA, data_processamento,
    forma_pagto, Dia_Comp, bandeira, valor_lancamento, valor_taxa,
    taxa_adquirente, data_atualizacao, ID_UNICO, "Razao Social", CNPJ,
    ultima_atualizacao
)

WITH base AS (
    SELECT 
        emp."Nomenclatura SoftCase" AS nomenclatura_softcase,
        aux.adquirente,
        aux.empresa,
        emp.SIGLA,
        aux.data_processamento,
        aux.forma_pagto AS forma_pagto_raw,
        CASE
            WHEN aux.adquirente = 'Veloe' AND aux.forma_pagto = 'CREDITO' THEN 'TAG'
            WHEN aux.forma_pagto IS NULL
                 AND aux.adquirente IN ('ConectCar', 'Greenpass', 'SemParar', 'Veloe')
            THEN 'TAG'
            WHEN aux.forma_pagto IN ('Débito à vista', 'Débito pré-pago') THEN 'DEBITO'
            WHEN aux.adquirente = 'Bradesco'
                 AND aux.forma_pagto = 'CRED PIX QR CODE DINAMIC' THEN 'PIX'
            ELSE aux.forma_pagto
        END AS forma_pagto,
        CASE
            WHEN aux.forma_pagto = 'Crédito à vista' THEN 31
            WHEN aux.forma_pagto = 'Crédito pré-pago' THEN 2
            WHEN aux.forma_pagto = 'Crédito conversor de moedas' THEN 5
            ELSE NULL
        END AS Dia_Comp,
        aux.bandeira,
        aux.valor_lancamento,
        ABS(aux.valor_taxa) AS valor_taxa,
        CASE
            WHEN aux.adquirente = 'Cielo'
                THEN REPLACE(printf('%.2f', CAST(REPLACE(tcielo.Taxa, ',', '.') AS REAL) * 100), '.', ',')
            WHEN aux.adquirente = 'ConectCar' THEN REPLACE(printf('%.2f', CAST(REPLACE(tax.CONECTCAR, ',', '.') AS REAL) * 100), '.', ',')
            WHEN aux.adquirente = 'Veloe' THEN REPLACE(printf('%.2f', CAST(REPLACE(tax.VELOE, ',', '.') AS REAL) * 100), '.', ',')
            WHEN aux.adquirente = 'Greenpass' THEN REPLACE(printf('%.2f', CAST(REPLACE(tax.GREENPASS, ',', '.') AS REAL) * 100), '.', ',')
            WHEN aux.adquirente = 'SemParar' THEN REPLACE(printf('%.2f', CAST(REPLACE(tax.SEMPARAR, ',', '.') AS REAL) * 100), '.', ',')
            ELSE NULL
        END AS taxa_adquirente,
        aux.data_atualizacao,
        emp.ID_UNICO,
        emp."Razao Social" AS razao_social,
        emp.CNPJ
    FROM tbl_empresas AS emp
    INNER JOIN tbl_aux_dados AS aux
        ON (
            CASE 
                WHEN aux.empresa LIKE '% - %' 
                    THEN TRIM(SUBSTR(aux.empresa, INSTR(aux.empresa, ' - ') + 3))
                ELSE TRIM(aux.empresa)
            END = emp.Cielo
        )
        OR (
            CASE 
                WHEN aux.empresa LIKE '% - %' 
                    THEN TRIM(SUBSTR(aux.empresa, INSTR(aux.empresa, ' - ') + 3))
                ELSE TRIM(aux.empresa)
            END = emp.Veloe
        )
        OR (
            CASE 
                WHEN aux.empresa LIKE '% - %' 
                    THEN TRIM(SUBSTR(aux.empresa, INSTR(aux.empresa, ' - ') + 3))
                ELSE TRIM(aux.empresa)
            END = emp.SemParar
        )
        OR (
            CASE 
                WHEN aux.empresa LIKE '% - %' 
                    THEN TRIM(SUBSTR(aux.empresa, INSTR(aux.empresa, ' - ') + 3))
                ELSE TRIM(aux.empresa)
            END = emp.Greenpass
        )
        OR (
            CASE 
                WHEN aux.empresa LIKE '% - %' 
                    THEN TRIM(SUBSTR(aux.empresa, INSTR(aux.empresa, ' - ') + 3))
                ELSE TRIM(aux.empresa)
            END = emp.ConectCar
        )
        OR (
            CASE 
                WHEN aux.empresa LIKE '% - %' 
                    THEN TRIM(SUBSTR(aux.empresa, INSTR(aux.empresa, ' - ') + 3))
                ELSE TRIM(aux.empresa)
            END = emp.Bradesco
        )
    LEFT JOIN tbl_TaxaAdquirentes AS tax
        ON tax."Sigla Empresa" = emp.SIGLA
    LEFT JOIN tbl_TaxaCielo AS tcielo
        ON aux.adquirente = 'Cielo'
        AND tcielo."TAXAS CIELO" = CASE
            WHEN aux.forma_pagto IN ('Débito à vista', 'Débito pré-pago') THEN 'DÉBITO'
            WHEN aux.forma_pagto IN ('Crédito à vista', 'Crédito pré-pago') THEN 'CRÉDITO'
            WHEN aux.forma_pagto = 'Pix' THEN 'PIX'
            ELSE aux.forma_pagto
        END
        AND UPPER(tcielo.Bandeira) = UPPER(aux.bandeira)
    WHERE NOT (aux.adquirente = 'Veloe' AND aux.forma_pagto = 'DEBITO')
),
pix_combined AS (
    SELECT
        MAX(nomenclatura_softcase) AS nomenclatura_softcase,
        adquirente,
        empresa,
        SIGLA,
        data_processamento,
        'PIX' AS forma_pagto,
        MAX(Dia_Comp) AS Dia_Comp,
        MAX(bandeira) AS bandeira,
        -- soma os CRED e soma as DEVOLUCOES separadamente; depois faz a diferença
        SUM(CASE WHEN forma_pagto_raw = 'CRED PIX QR CODE DINAMIC'
                 THEN valor_lancamento ELSE 0 END)
        - ABS(SUM(CASE WHEN forma_pagto_raw IN ('DEVOLUCAO PIX', 'DEVOLUCOES PIX')
                       THEN valor_lancamento ELSE 0 END)) AS valor_lancamento,
        SUM(CASE WHEN forma_pagto_raw = 'CRED PIX QR CODE DINAMIC'
                 THEN valor_taxa ELSE 0 END) AS valor_taxa,
        MAX(taxa_adquirente) AS taxa_adquirente,
        MAX(data_atualizacao) AS data_atualizacao,
        MAX(ID_UNICO) AS ID_UNICO,
        MAX(razao_social) AS razao_social,
        MAX(CNPJ) AS CNPJ
    FROM base
    WHERE adquirente = 'Bradesco'
      AND forma_pagto_raw IN ('CRED PIX QR CODE DINAMIC', 'DEVOLUCAO PIX', 'DEVOLUCOES PIX')
    GROUP BY adquirente, empresa, SIGLA, data_processamento
    HAVING SUM(forma_pagto_raw = 'CRED PIX QR CODE DINAMIC') > 0
       AND SUM(forma_pagto_raw IN ('DEVOLUCAO PIX', 'DEVOLUCOES PIX')) > 0
),
pix_pairs AS (
    SELECT empresa, SIGLA, data_processamento
    FROM pix_combined
)
SELECT 
    nomenclatura_softcase, adquirente, empresa, SIGLA, data_processamento,
    forma_pagto, Dia_Comp, bandeira, valor_lancamento, valor_taxa,
    taxa_adquirente, data_atualizacao, ID_UNICO, razao_social, CNPJ,
    datetime('now', 'localtime') AS ultima_atualizacao
FROM base
WHERE NOT (
    adquirente = 'Bradesco'
    AND forma_pagto_raw IN ('CRED PIX QR CODE DINAMIC', 'DEVOLUCAO PIX', 'DEVOLUCOES PIX')
    AND (empresa, SIGLA, data_processamento) IN (SELECT empresa, SIGLA, data_processamento FROM pix_pairs)
)
UNION ALL
SELECT 
    nomenclatura_softcase, adquirente, empresa, SIGLA, data_processamento,
    forma_pagto, Dia_Comp, bandeira, valor_lancamento, valor_taxa,
    taxa_adquirente, data_atualizacao, ID_UNICO, razao_social, CNPJ,
    datetime('now', 'localtime') AS ultima_atualizacao
FROM pix_combined;