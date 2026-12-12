"""Regras puras de validação e constantes de domínio."""

CAMPOS_OBRIGATORIOS = (
    "id_transacao_origem",
    "numero_documento",
    "data_despesa",
    "valor",
    "cnpj_fornecedor",
    "nome_fornecedor",
    "cod_centro_custo",
    "categoria",
    "matricula_aprovador",
)

MOTIVOS = {
    "CAMPO_OBRIGATORIO_NULO": "Campo obrigatório nulo ou vazio",
    "VALOR_INVALIDO": "Valor não numérico ou menor/igual a zero",
    "DATA_INVALIDA": "Data em formato inválido ou futura",
    "CNPJ_INVALIDO": "CNPJ sem 14 dígitos numéricos ou dígito verificador inválido",
}


def cnpj_valido(valor: str | None) -> bool:
    """Valida se a string possui exatamente 14 dígitos e DVs válidos."""
    if not isinstance(valor, str) or len(valor) != 14 or not valor.isdigit():
        return False
    if len(set(valor)) == 1:
        return False
    digs = [int(c) for c in valor]
    for pesos in (
        (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2),
        (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2),
    ):
        r = sum(d * p for d, p in zip(digs, pesos, strict=False)) % 11
        dv = 0 if r < 2 else 11 - r
        if digs[len(pesos)] != dv:
            return False
    return True
